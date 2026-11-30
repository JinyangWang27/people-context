"""The pure merge plan."""

from __future__ import annotations

from typing import Any

from people_context.app.merge.plan import LocalState, plan_merge, translate
from people_context.domain.merge_bundle import (
    MergeBundleDocument,
    MergeForgetMarker,
    MergeOrigin,
    MergeRedirectRow,
    build_row,
    content_hash,
)
from people_context.domain.merge_identity import IdentityTier, person_facts
from people_context.ports.merge_links import MergeLink

PEER, ME = "PEER", "ME"
_PROVENANCE = {"source": "cli", "session": None, "stated_by": None}


def _person(person_id: str, name: str = "Xing Lin", *handles: str, is_self: bool = False) -> dict[str, Any]:
    return {
        "id": person_id,
        "canonical_name": name,
        "preferred_name": None,
        "given_name": None,
        "family_name": None,
        "family_name_first": False,
        "is_self": is_self,
        "summary": None,
        "aliases": [
            {"id": f"{person_id}-{h}", "value": h, "kind": "handle", "lang": None, "script": None} for h in handles
        ],
        "created_at": "2026-01-01T00:00:00Z",
        "updated_at": "2026-01-01T00:00:00Z",
        "deleted_at": None,
    }


def _fact(fact_id: str, person_id: str, value: str = "SRE") -> dict[str, Any]:
    return {
        "id": fact_id,
        "person_id": person_id,
        "predicate": "role",
        "value": value,
        "period": {"valid_from": None, "valid_to": None},
        "recorded_at": "2026-01-01T00:00:00Z",
        "confidence": 1.0,
        "sensitivity": "personal",
        "provenance": _PROVENANCE,
    }


def _relationship(rel_id: str, subject: str, obj: str) -> dict[str, Any]:
    return {
        "id": rel_id,
        "subject_id": subject,
        "object_id": obj,
        "type": "colleague_of",
        "label": None,
        "period": {"valid_from": None, "valid_to": None},
        "confidence": 1.0,
        "provenance": _PROVENANCE,
        "created_at": "2026-01-01T00:00:00Z",
    }


def _doc(*rows: Any, markers: list[MergeForgetMarker] | None = None, redirects: list[Any] | None = None) -> Any:
    return MergeBundleDocument(
        format="people-context-merge-bundle",
        version=1,
        dataset_id=PEER,
        created_at="2026-11-30T00:00:00Z",
        scope="all",
        max_sensitivity="restricted",
        rows=list(rows),
        trait_evidence=[],
        relationship_vocabulary={"types": [], "synonyms": []},
        forget_markers=markers or [],
        merge_redirects=redirects or [],
    )


def _local(*people: dict[str, Any], records: dict[tuple[str, str], dict[str, Any]] | None = None, **extra: Any) -> Any:
    records = records or {}
    ids: dict[str, set[str]] = {"person": {p["id"] for p in people}}
    hashes = {("person", p["id"]): content_hash("person", p) for p in people}
    for (entity_type, entity_id), row in records.items():
        ids.setdefault(entity_type, set()).add(entity_id)
        hashes[(entity_type, entity_id)] = content_hash(entity_type, row)
    return LocalState(
        dataset_id=ME,
        ids_by_type={k: frozenset(v) for k, v in ids.items()},
        hashes=hashes,
        people=[person_facts(p) for p in people],
        **extra,
    )


def _actions(plan: Any) -> list[tuple[str, str, str]]:
    return [(r.row.entity_type, r.row.id, r.action) for r in plan.records]


def test_first_contact_people_go_to_review_with_suggestions() -> None:
    plan = plan_merge(
        _doc(build_row("person", _person("F1", "Xing Lin", "x@p.ai"))), [], _local(_person("L1", "Xing Lin", "x@p.ai"))
    )
    assert [p.row.id for p in plan.people] == ["F1"]
    assert [(s.local_id, s.tier) for s in plan.people[0].suggestions] == [("L1", IdentityTier.STRONG)]


def test_a_shared_record_id_links_without_review() -> None:
    person = _person("P1")
    plan = plan_merge(_doc(build_row("person", person)), [], _local(person))
    assert plan.people == []
    assert [(r.action, r.link_reason, r.write_link) for r in plan.records] == [("skip", "shared_id", True)]


def test_a_linked_unchanged_record_is_skipped() -> None:
    remote, local = _person("F1"), _person("L1")
    row = build_row("person", remote)
    links = [MergeLink(PEER, "person", "F1", "L1", "linked", None, row.hash, content_hash("person", local))]
    plan = plan_merge(_doc(row), links, _local(local))
    assert [(r.action, r.write_link) for r in plan.records] == [("skip", False)]


def test_a_remote_only_change_is_an_auto_update() -> None:
    local_person, local_fact = _person("L1"), _fact("LF", "L1", "SRE")
    old_remote = build_row("fact", _fact("FF", "F1", "SRE"))
    links = [
        MergeLink(
            PEER,
            "person",
            "F1",
            "L1",
            "linked",
            None,
            build_row("person", _person("F1")).hash,
            content_hash("person", local_person),
        ),
        MergeLink(PEER, "fact", "FF", "LF", "created", None, old_remote.hash, content_hash("fact", local_fact)),
    ]
    plan = plan_merge(
        _doc(build_row("person", _person("F1")), build_row("fact", _fact("FF", "F1", "Lead"))),
        links,
        _local(local_person, records={("fact", "LF"): local_fact}),
    )
    update = plan.records_with("auto_update")[0]
    assert (update.local_id, update.translated["person_id"], update.translated["value"]) == ("LF", "L1", "Lead")


def test_changes_on_both_sides_are_a_conflict() -> None:
    local_fact = _fact("LF", "L1", "Manager")
    links = [
        MergeLink(PEER, "person", "F1", "L1", "linked"),
        MergeLink(PEER, "fact", "FF", "LF", "created", None, "old-remote", "old-local"),
    ]
    plan = plan_merge(
        _doc(build_row("person", _person("F1")), build_row("fact", _fact("FF", "F1", "Lead"))),
        links,
        _local(_person("L1"), records={("fact", "LF"): local_fact}),
    )
    assert ("fact", "FF", "conflict") in _actions(plan)


def test_a_remote_rename_is_an_update_that_keeps_the_local_name() -> None:
    local = _person("L1", "Xing Lin")
    links = [MergeLink(PEER, "person", "F1", "L1", "linked", None, "old", content_hash("person", local))]
    plan = plan_merge(_doc(build_row("person", _person("F1", "Lin Xing"))), links, _local(local))
    assert _actions(plan) == [("person", "F1", "auto_update")]


def test_an_echoed_row_maps_back_to_its_own_local_record() -> None:
    mine = _person("L1")
    echoed = build_row("person", _person("A1"), MergeOrigin(dataset_id=ME, id="L1"))
    plan = plan_merge(_doc(echoed), [], _local(mine))
    assert [(r.local_id, r.link_reason, r.action) for r in plan.records] == [("L1", "echo", "skip")]


def test_an_echoed_fact_agrees_once_its_person_is_translated() -> None:
    person, fact = _person("L1"), _fact("LF", "L1")
    rows = (
        build_row("person", _person("A1"), MergeOrigin(dataset_id=ME, id="L1")),
        build_row("fact", _fact("AF", "A1"), MergeOrigin(dataset_id=ME, id="LF")),
    )
    plan = plan_merge(_doc(*rows), [], _local(person, records={("fact", "LF"): fact}))
    assert [r.action for r in plan.records] == ["skip", "skip"]


def test_a_row_originating_in_a_third_dataset_uses_that_datasets_link() -> None:
    row = build_row("person", _person("B1"), MergeOrigin(dataset_id="THIRD", id="C1"))
    plan = plan_merge(_doc(row), [MergeLink("THIRD", "person", "C1", "L1", "created")], _local(_person("L1")))
    assert [(r.local_id, r.link_reason) for r in plan.records] == [("L1", "origin")]


def test_a_linked_row_missing_from_the_bundle_is_a_removal() -> None:
    links = [MergeLink(PEER, "fact", "GONE", "LF", "created")]
    plan = plan_merge(_doc(), links, _local(records={("fact", "LF"): _fact("LF", "L1")}))
    assert [link.foreign_id for link in plan.removals] == ["GONE"]


def test_a_forgotten_row_is_dropped_even_when_the_bundle_still_carries_it() -> None:
    plan = plan_merge(
        _doc(build_row("person", _person("F1"))), [], _local(forgotten=frozenset({(PEER, "person", "F1")}))
    )
    assert plan.people == [] and _actions(plan) == [("person", "F1", "dropped")]


def test_a_forget_marker_in_the_bundle_targets_the_linked_person() -> None:
    marker = MergeForgetMarker(origin_dataset_id=PEER, entity_type="person", entity_id="F1", scope="person")
    plan = plan_merge(_doc(markers=[marker]), [MergeLink(PEER, "person", "F1", "L1", "linked")], _local(_person("L1")))
    assert [(f.local_id, f.marker.scope) for f in plan.forgets] == [("L1", "person")]


def test_a_declined_row_is_restaged_only_when_its_content_changes() -> None:
    row = build_row("person", _person("F1"))
    fact = build_row("fact", _fact("FF", "F1"))
    links = [
        MergeLink(PEER, "person", "F1", "L1", "linked"),
        MergeLink(PEER, "fact", "FF", None, "declined", None, fact.hash),
    ]
    assert ("fact", "FF", "skip") in _actions(plan_merge(_doc(row, fact), links, _local(_person("L1"))))
    changed = build_row("fact", _fact("FF", "F1", "Lead"))
    restaged = plan_merge(_doc(row, changed), links, _local(_person("L1"))).records_with("new")
    assert [(r.row.id, r.declined) for r in restaged] == [("FF", True)]


def test_records_of_a_person_under_review_wait_on_that_person() -> None:
    plan = plan_merge(_doc(build_row("person", _person("F1")), build_row("fact", _fact("FF", "F1"))), [], _local())
    assert [(r.row.id, r.action, r.waits_on) for r in plan.records] == [("FF", "new", ("F1",))]


def test_relationship_with_a_dropped_endpoint_is_dropped() -> None:
    plan = plan_merge(
        _doc(
            build_row("person", _person("F1")),
            build_row("person", _person("F2", "Hiba")),
            build_row("relationship", _relationship("R", "F1", "F2")),
        ),
        [],
        _local(forgotten=frozenset({(PEER, "person", "F2")})),
    )
    assert ("relationship", "R", "dropped") in _actions(plan)


def test_a_redirect_between_two_linked_people_proposes_a_local_merge() -> None:
    redirect = MergeRedirectRow(origin_dataset_id=PEER, absorbed_id="F2", surviving_id="F1")
    links = [MergeLink(PEER, "person", "F1", "L1", "linked"), MergeLink(PEER, "person", "F2", "L2", "created")]
    plan = plan_merge(
        _doc(build_row("person", _person("F1")), redirects=[redirect]), links, _local(_person("L1"), _person("L2"))
    )
    assert [(m.absorbed_local_id, m.surviving_local_id) for m in plan.local_merges] == [("L2", "L1")]
    assert plan.relinks == [("F2", "F1")]
    assert plan.removals == []


def test_planning_the_same_bundle_after_commit_yields_only_skips() -> None:
    person, fact = _person("F1"), _fact("FF", "F1")
    rows = [build_row("person", person), build_row("fact", fact)]
    local_person, local_fact = {**person, "id": "L1"}, {**fact, "id": "LF", "person_id": "L1"}
    links = [
        MergeLink(PEER, "person", "F1", "L1", "created", None, rows[0].hash, content_hash("person", local_person)),
        MergeLink(PEER, "fact", "FF", "LF", "created", None, rows[1].hash, content_hash("fact", local_fact)),
    ]
    plan = plan_merge(_doc(*rows), links, _local(local_person, records={("fact", "LF"): local_fact}))
    assert [(r.action, r.write_link) for r in plan.records] == [("skip", False), ("skip", False)]
    assert plan.people == [] and plan.removals == []


def test_translate_replaces_references_with_local_ids() -> None:
    row = _relationship("R", "F1", "F2")
    out = translate("relationship", row, {("person", "F1"): "L1", ("person", "F2"): "L2"})
    assert (out["subject_id"], out["object_id"]) == ("L1", "L2")
