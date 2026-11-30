"""Merge bundle export."""

from __future__ import annotations

import json
import os
import stat
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest

from people_context.adapters.runtime import ApplicationRuntime, build_runtime
from people_context.app.people import RememberPersonInput
from people_context.app.records.facts import RecordFactInput
from people_context.cli import main
from people_context.domain.merge_bundle import MERGE_BUNDLE_FILENAME, parse_merge_bundle, render_merge_bundle_json
from people_context.ports.merge_links import MergeLink

_NOW = datetime(2026, 11, 30, 12, tzinfo=UTC)


class _Clock:
    def now(self) -> datetime:
        return _NOW


@pytest.fixture
def runtime(tmp_path: Path) -> Iterator[ApplicationRuntime]:
    built = build_runtime(tmp_path / "a.db", clock=_Clock())
    yield built
    built.close()


def _person(runtime: ApplicationRuntime, name: str) -> str:
    return runtime.use_cases.remember_person.execute(RememberPersonInput(name=name)).person.id


def test_export_carries_every_live_row_with_a_valid_hash(runtime: ApplicationRuntime) -> None:
    person = _person(runtime, "Xing Lin")
    runtime.use_cases.record_fact.execute(RecordFactInput(person_id=person, predicate="role", value="SRE"))
    document = runtime.use_cases.export_merge_bundle.execute()

    assert [(row.entity_type, row.id) for row in document.rows if row.entity_type == "person"] == [("person", person)]
    assert [row.row["value"] for row in document.rows_of("fact")] == ["SRE"]
    assert document.dataset_id == runtime.merge_links.dataset_id()
    # Round-trips through the strict parser, which re-checks every hash and reference.
    parse_merge_bundle(render_merge_bundle_json(document))


def test_soft_deleted_people_and_their_records_are_not_exported(runtime: ApplicationRuntime) -> None:
    kept, gone = _person(runtime, "Xing Lin"), _person(runtime, "Hiba")
    runtime.use_cases.record_fact.execute(RecordFactInput(person_id=gone, predicate="role", value="Dev"))
    runtime.conn.execute("UPDATE persons SET deleted_at = ? WHERE id = ?", (_NOW.isoformat(), gone))
    runtime.conn.commit()

    document = runtime.use_cases.export_merge_bundle.execute()

    assert [row.id for row in document.rows_of("person")] == [kept]
    assert document.rows_of("fact") == []


def test_a_row_that_came_from_a_peer_carries_its_origin(runtime: ApplicationRuntime) -> None:
    person = _person(runtime, "Xing Lin")
    runtime.merge_links.upsert_link(MergeLink("AAA", "person", "A1", person, "linked"))
    runtime.merge_links.upsert_link(MergeLink("PEER", "person", "F1", person, "created", is_origin=True))

    document = runtime.use_cases.export_merge_bundle.execute()

    origin = document.rows_of("person")[0].origin
    assert origin is not None and (origin.dataset_id, origin.id) == ("PEER", "F1")


def test_a_row_only_echoed_by_a_peer_carries_no_origin(runtime: ApplicationRuntime) -> None:
    person = _person(runtime, "Xing Lin")
    runtime.merge_links.upsert_link(MergeLink("PEER", "person", "F1", person, "linked"))

    assert runtime.use_cases.export_merge_bundle.execute().rows_of("person")[0].origin is None


def test_export_is_byte_identical_for_one_state_and_clock(runtime: ApplicationRuntime) -> None:
    _person(runtime, "Xing Lin")
    first = render_merge_bundle_json(runtime.use_cases.export_merge_bundle.execute())
    assert render_merge_bundle_json(runtime.use_cases.export_merge_bundle.execute()) == first


def test_cli_merge_export_writes_an_owner_only_file_and_warns(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    db, out = tmp_path / "a.db", tmp_path / "out"
    seeded = build_runtime(db)
    _person(seeded, "Xing Lin")
    seeded.close()

    assert main(["--db", str(db), "merge", "export", "--output", str(out)]) == 0

    bundle = out / MERGE_BUNDLE_FILENAME
    assert stat.S_IMODE(os.stat(bundle).st_mode) == 0o600
    assert json.loads(bundle.read_text(encoding="utf-8"))["format"] == "people-context-merge-bundle"
    printed = capsys.readouterr().out
    assert "person 1," in printed
    assert "encrypted" in printed
