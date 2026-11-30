"""Local merge and forget keep merge links true."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from people_context.adapters.runtime import ApplicationRuntime, build_runtime
from people_context.app.people import RememberPersonInput
from people_context.app.records.facts import RecordFactInput
from people_context.ports.merge_links import MergeLink


@pytest.fixture
def runtime(tmp_path: Path) -> Iterator[ApplicationRuntime]:
    built = build_runtime(tmp_path / "a.db")
    yield built
    built.close()


def _person(runtime: ApplicationRuntime, name: str) -> str:
    return runtime.use_cases.remember_person.execute(RememberPersonInput(name=name)).person.id


def _fact(runtime: ApplicationRuntime, person_id: str, value: str = "SRE") -> str:
    return runtime.use_cases.record_fact.execute(RecordFactInput(person_id=person_id, predicate="role", value=value)).id


def test_merging_people_repoints_their_links_and_records_a_redirect(runtime: ApplicationRuntime) -> None:
    primary, duplicate = _person(runtime, "Xing Lin"), _person(runtime, "Lin Xing")
    runtime.merge_links.upsert_link(MergeLink("PEER", "person", "F1", duplicate, "linked"))

    runtime.use_cases.merge_people.execute(primary, duplicate)

    assert runtime.merge_links.links_for_peer("PEER")[0].local_id == primary
    own = runtime.merge_links.dataset_id()
    assert [(r.origin_dataset_id, r.absorbed_id, r.surviving_id) for r in runtime.merge_links.redirects()] == [
        (own, duplicate, primary)
    ]


def test_forgetting_a_person_deletes_their_links_and_leaves_markers_for_own_and_peer_ids(
    runtime: ApplicationRuntime,
) -> None:
    person = _person(runtime, "Hiba")
    fact = _fact(runtime, person)
    runtime.merge_links.upsert_link(MergeLink("PEER", "person", "F1", person, "created"))
    runtime.merge_links.upsert_link(MergeLink("PEER", "fact", "F2", fact, "created"))

    runtime.use_cases.forget.execute(person, "person")

    own = runtime.merge_links.dataset_id()
    markers = {(m.origin_dataset_id, m.entity_type, m.entity_id, m.scope) for m in runtime.merge_links.forget_markers()}
    assert markers == {
        (own, "person", person, "person"),
        ("PEER", "person", "F1", "person"),
        ("PEER", "fact", "F2", "record"),
    }
    assert runtime.merge_links.links_for_peer("PEER") == []


def test_forgetting_one_record_removes_only_that_records_link(runtime: ApplicationRuntime) -> None:
    person = _person(runtime, "Hiba")
    kept, gone = _fact(runtime, person, "SRE"), _fact(runtime, person, "Lead")
    runtime.merge_links.upsert_link(MergeLink("PEER", "fact", "K", kept, "created"))
    runtime.merge_links.upsert_link(MergeLink("PEER", "fact", "G", gone, "created"))

    runtime.use_cases.forget.execute(f"fact:{gone}", "record")

    assert [link.foreign_id for link in runtime.merge_links.links_for_peer("PEER")] == ["K"]
    assert runtime.merge_links.is_forgotten("PEER", "fact", "G")
    assert runtime.merge_links.is_forgotten(runtime.merge_links.dataset_id(), "fact", gone)


def test_a_failed_merge_leaves_links_untouched(runtime: ApplicationRuntime, monkeypatch: pytest.MonkeyPatch) -> None:
    primary, duplicate = _person(runtime, "Xing Lin"), _person(runtime, "Lin Xing")
    runtime.merge_links.upsert_link(MergeLink("PEER", "person", "F1", duplicate, "linked"))

    def _boom(*_args: object) -> None:
        raise RuntimeError("injected")

    monkeypatch.setattr(runtime.merge_links, "add_redirect", _boom)
    with pytest.raises(RuntimeError):
        runtime.use_cases.merge_people.execute(primary, duplicate)

    assert runtime.merge_links.links_for_peer("PEER")[0].local_id == duplicate
    assert runtime.repo.get(duplicate) is not None
