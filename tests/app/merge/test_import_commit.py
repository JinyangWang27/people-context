"""Importing a merge bundle, reviewing it, and committing it, between two real databases."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest

from people_context.adapters.runtime import ApplicationRuntime, build_runtime
from people_context.app.imports.models import ImportPipelineError
from people_context.app.people import RememberPersonInput
from people_context.app.people.remember import AliasInput
from people_context.app.records.corrections import CorrectRecordInput
from people_context.app.records.facts import RecordFactInput
from people_context.app.relationships import SetRelationshipInput
from people_context.domain.merge_bundle import render_merge_bundle_json


@dataclass
class Pair:
    a: ApplicationRuntime
    b: ApplicationRuntime

    def bundle(self, source: ApplicationRuntime) -> str:
        return render_merge_bundle_json(source.use_cases.export_merge_bundle.execute())

    def merge(self, source: ApplicationRuntime, target: ApplicationRuntime, *, replace: bool = False):
        use_case = target.use_cases.import_merge_bundle
        return use_case.execute(use_case.parse(self.bundle(source)), replace=replace)


@pytest.fixture
def pair(tmp_path: Path) -> Iterator[Pair]:
    a, b = build_runtime(tmp_path / "a.db"), build_runtime(tmp_path / "b.db")
    yield Pair(a, b)
    a.close()
    b.close()


def _person(runtime: ApplicationRuntime, name: str, *emails: str, is_self: bool = False) -> str:
    return runtime.use_cases.remember_person.execute(
        RememberPersonInput(name=name, aliases=[AliasInput(value=e, kind="handle") for e in emails], is_self=is_self)
    ).person.id


def _fact(runtime: ApplicationRuntime, person_id: str, value: str) -> str:
    return runtime.use_cases.record_fact.execute(RecordFactInput(person_id=person_id, predicate="role", value=value)).id


def _correct(runtime: ApplicationRuntime, fact_id: str, value: str) -> None:
    runtime.use_cases.correct_record.execute(
        CorrectRecordInput(entity_type="fact", entity_id=fact_id, fields={"value": value})
    )


def _people(runtime: ApplicationRuntime) -> list[str]:
    return sorted(person.canonical_name for person in runtime.repo.list_people())


def _facts(runtime: ApplicationRuntime) -> list[str]:
    return sorted(row["value"] for row in runtime.conn.execute("SELECT value FROM facts").fetchall())


def _rows(runtime: ApplicationRuntime, batch_id: str) -> list:
    return runtime.use_cases.review_import.execute(batch_id).candidates


def _commit_all(runtime: ApplicationRuntime, batch_id: str) -> None:
    ids = [row.id for row in _rows(runtime, batch_id) if row.status == "pending"]
    runtime.use_cases.commit_import.execute(batch_id, ids)


def test_first_import_stages_people_for_review_and_pre_ticks_strong_matches(pair: Pair) -> None:
    _person(pair.a, "Xing Lin", "xing.lin@presight.ai")
    xing_b = _person(pair.b, "Xing Lin", "xing.lin@presight.ai")
    _fact(pair.b, xing_b, "GSOC developer")
    _person(pair.b, "Hiba")

    result = pair.merge(pair.b, pair.a)

    assert result.staged["people"] == 2 and result.staged["strong"] == 1 and result.staged["records"] == 1
    rows = _rows(pair.a, result.batch_id)
    xing = next(row for row in rows if row.candidate.get("name") == "Xing Lin")
    assert xing.candidate["matched_person_id"] is not None
    assert next(row for row in rows if row.candidate.get("name") == "Hiba").candidate["matched_person_id"] is None


def test_committing_links_strong_matches_creates_new_people_and_their_records(pair: Pair) -> None:
    _person(pair.a, "Xing Lin", "xing.lin@presight.ai")
    xing_b = _person(pair.b, "Xing Lin", "xing.lin@presight.ai")
    _fact(pair.b, xing_b, "GSOC developer")
    _person(pair.b, "Hiba")

    _commit_all(pair.a, pair.merge(pair.b, pair.a).batch_id)

    assert _people(pair.a) == ["Hiba", "Xing Lin"]
    assert _facts(pair.a) == ["GSOC developer"]


def test_importing_the_same_bundle_twice_after_commit_changes_nothing(pair: Pair) -> None:
    xing_b = _person(pair.b, "Xing Lin", "xing.lin@presight.ai")
    _fact(pair.b, xing_b, "GSOC developer")
    _commit_all(pair.a, pair.merge(pair.b, pair.a).batch_id)

    again = pair.merge(pair.b, pair.a)

    assert again.batch_id is None
    assert again.applied == {"forgotten": 0, "updated": 0, "linked": 0}
    assert _people(pair.a) == ["Xing Lin"] and _facts(pair.a) == ["GSOC developer"]


def test_importing_your_own_bundle_is_refused(pair: Pair) -> None:
    with pytest.raises(ImportPipelineError) as caught:
        pair.merge(pair.a, pair.a)
    assert caught.value.code == "merge_self_bundle"


def test_a_second_import_while_a_batch_is_pending_is_refused_naming_it(pair: Pair) -> None:
    _person(pair.b, "Hiba")
    first = pair.merge(pair.b, pair.a)
    with pytest.raises(ImportPipelineError) as caught:
        pair.merge(pair.b, pair.a)
    assert caught.value.code == "merge_batch_pending"
    assert caught.value.details["batch_id"] == first.batch_id

    replaced = pair.merge(pair.b, pair.a, replace=True)
    assert replaced.batch_id not in (None, first.batch_id)
    assert {row.status for row in _rows(pair.a, first.batch_id)} == {"rejected"}


def test_a_remote_only_edit_applies_without_review_and_is_audited_as_merge(pair: Pair) -> None:
    xing_b = _person(pair.b, "Xing Lin", "xing.lin@presight.ai")
    fact_b = _fact(pair.b, xing_b, "GSOC developer")
    _commit_all(pair.a, pair.merge(pair.b, pair.a).batch_id)

    _correct(pair.b, fact_b, "GSOC lead")
    result = pair.merge(pair.b, pair.a)

    assert result.batch_id is None and result.applied["updated"] == 1
    assert _facts(pair.a) == ["GSOC lead"]
    sources = {row["source"] for row in pair.a.conn.execute("SELECT source FROM audit_log WHERE op = 'update'")}
    assert f"merge:{pair.b.merge_links.dataset_id()}" in sources


def test_edits_on_both_sides_become_a_conflict(pair: Pair) -> None:
    xing_b = _person(pair.b, "Xing Lin", "xing.lin@presight.ai")
    fact_b = _fact(pair.b, xing_b, "GSOC developer")
    _commit_all(pair.a, pair.merge(pair.b, pair.a).batch_id)
    fact_a = pair.a.conn.execute("SELECT id FROM facts").fetchone()["id"]

    _correct(pair.b, fact_b, "GSOC lead")
    _correct(pair.a, fact_a, "GSOC manager")
    result = pair.merge(pair.b, pair.a)

    assert result.staged["conflicts"] == 1
    _commit_all(pair.a, result.batch_id)
    assert _facts(pair.a) == ["GSOC lead"]


def test_a_withdrawn_person_is_not_proposed_again(pair: Pair) -> None:
    _person(pair.a, "Hiba")
    _person(pair.b, "Hiba")
    result = pair.merge(pair.b, pair.a)
    hiba = next(row for row in _rows(pair.a, result.batch_id) if row.candidate["type"] == "merge_person")

    pair.a.use_cases.withdraw_staged_candidates.execute(result.batch_id, [hiba.id])

    assert pair.merge(pair.b, pair.a).batch_id is None
    assert _people(pair.a) == ["Hiba"]


def test_rejecting_a_person_rejects_their_records_so_the_batch_can_close(pair: Pair) -> None:
    hiba = _person(pair.b, "Hiba")
    _fact(pair.b, hiba, "GSOC developer")
    result = pair.merge(pair.b, pair.a)
    person = next(row for row in _rows(pair.a, result.batch_id) if row.candidate["type"] == "merge_person")

    pair.a.use_cases.withdraw_staged_candidates.execute(result.batch_id, [person.id])

    assert {row.status for row in _rows(pair.a, result.batch_id)} == {"rejected"}
    assert pair.merge(pair.b, pair.a).batch_id is None


def test_amending_a_match_links_to_the_chosen_person(pair: Pair) -> None:
    local = _person(pair.a, "Xing Lin")
    _person(pair.b, "Xing Lin")
    result = pair.merge(pair.b, pair.a)
    row = next(r for r in _rows(pair.a, result.batch_id) if r.candidate["type"] == "merge_person")
    assert row.candidate["suggestions"][0]["tier"] == "medium" and row.candidate["matched_person_id"] is None

    pair.a.use_cases.amend_staged_candidate.execute(result.batch_id, row.id, {"matched_person_id": local})
    _commit_all(pair.a, result.batch_id)

    assert _people(pair.a) == ["Xing Lin"]


def test_a_round_trip_does_not_duplicate_anything(pair: Pair) -> None:
    xing_b = _person(pair.b, "Xing Lin", "xing.lin@presight.ai")
    _fact(pair.b, xing_b, "GSOC developer")
    _commit_all(pair.a, pair.merge(pair.b, pair.a).batch_id)
    xing_a = pair.a.repo.list_people()[0].id
    _fact(pair.a, xing_a, "Keycloak themes")

    back = pair.merge(pair.a, pair.b)

    assert back.staged["people"] == 0
    _commit_all(pair.b, back.batch_id)
    assert _people(pair.b) == ["Xing Lin"]
    assert _facts(pair.b) == ["GSOC developer", "Keycloak themes"]


def test_a_forget_on_the_other_side_removes_the_linked_person_and_stays_forgotten(pair: Pair) -> None:
    hiba_b = _person(pair.b, "Hiba")
    _fact(pair.b, hiba_b, "GSOC developer")
    old_bundle = pair.bundle(pair.b)
    _commit_all(pair.a, pair.merge(pair.b, pair.a).batch_id)

    pair.b.use_cases.forget.execute(hiba_b, "person")
    result = pair.merge(pair.b, pair.a)

    assert result.applied["forgotten"] == 1 and _people(pair.a) == [] and _facts(pair.a) == []
    stale = pair.a.use_cases.import_merge_bundle
    replay = stale.execute(stale.parse(old_bundle))
    assert replay.batch_id is None and _people(pair.a) == []


def test_a_bootstrap_copy_links_by_shared_id_without_review(tmp_path: Path) -> None:
    from people_context.cli import main

    a = build_runtime(tmp_path / "a.db")
    _person(a, "Xing Lin")
    a.close()
    assert main(["--db", str(tmp_path / "a.db"), "sync", "push", "--output", str(tmp_path / "out")]) == 0
    assert main(["--db", str(tmp_path / "c.db"), "sync", "pull", "--input", str(tmp_path / "out"), "--yes"]) == 0
    a, c = build_runtime(tmp_path / "a.db"), build_runtime(tmp_path / "c.db")
    try:
        result = Pair(a, c).merge(c, a)
        assert result.batch_id is None and result.applied["linked"] == 1
    finally:
        a.close()
        c.close()


def test_inverse_relationships_converge_on_one_edge(pair: Pair) -> None:
    lead_a, dev_a = _person(pair.a, "Ahmad", "ahmad@p.ai"), _person(pair.a, "Hiba", "hiba@p.ai")
    pair.a.use_cases.set_relationship.execute(
        SetRelationshipInput(subject_id=lead_a, object_id=dev_a, type="manager_of")
    )
    lead_b, dev_b = _person(pair.b, "Ahmad", "ahmad@p.ai"), _person(pair.b, "Hiba", "hiba@p.ai")
    pair.b.use_cases.set_relationship.execute(
        SetRelationshipInput(subject_id=dev_b, object_id=lead_b, type="reports_to")
    )

    _commit_all(pair.a, pair.merge(pair.b, pair.a).batch_id)

    assert pair.a.conn.execute("SELECT COUNT(*) FROM relationships").fetchone()[0] == 1
