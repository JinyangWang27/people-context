"""Event times stored without a UTC offset travel through every bundle exactly as stored.

The write contract accepts an event time with no offset (an agent recording "2025-06-05"), and
readers never guess a timezone for one: ordering reads it as UTC, the iCalendar export omits it.
A bundle therefore carries it verbatim rather than inventing an offset, so the receiving database
holds the same value and behaves the same way. Timestamps the clock writes stay strictly UTC.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from people_context.adapters.runtime import ApplicationRuntime, build_runtime
from people_context.app.exports.sync_bundle import render_bundle_json
from people_context.app.merge.import_bundle import MergeImportResult
from people_context.app.people import RememberPersonInput
from people_context.app.records.interactions import RecordInteractionInput
from people_context.app.records.observations import RecordObservationInput
from people_context.app.records.reminders import SetReminderInput
from people_context.domain.merge_bundle import render_merge_bundle_json
from people_context.domain.reminder import ReminderKind
from people_context.domain.sync_bundle import InvalidBundleError

#: What the write path stores for the bare date "2025-06-05": a datetime with no offset.
_FLOATING = "2025-06-05T00:00:00"

_EVENT_TIMES = [
    ("observations", "observed_at"),
    ("interactions", "occurred_at"),
    ("reminders", "due_at"),
]


@pytest.fixture
def source(tmp_path: Path) -> Iterator[ApplicationRuntime]:
    runtime = build_runtime(tmp_path / "source.db")
    person = runtime.use_cases.remember_person.execute(RememberPersonInput(name="Xing Lin")).person.id
    runtime.use_cases.record_observation.execute(
        RecordObservationInput(person_id=person, text="Prefers mornings", observed_at="2025-06-05")
    )
    runtime.use_cases.record_interaction.execute(
        RecordInteractionInput(summary="Coffee", participant_ids=[person], occurred_at="2025-06-05")
    )
    runtime.use_cases.set_reminder.execute(
        SetReminderInput(person_id=person, text="Follow up", kind=ReminderKind.FOLLOW_UP, due_at="2025-06-05")
    )
    yield runtime
    runtime.close()


@pytest.fixture
def target(tmp_path: Path) -> Iterator[ApplicationRuntime]:
    runtime = build_runtime(tmp_path / "target.db")
    yield runtime
    runtime.close()


def _stored(runtime: ApplicationRuntime, table: str, column: str) -> list[str]:
    return [row[0] for row in runtime.conn.execute(f"SELECT {column} FROM {table}").fetchall()]  # noqa: S608


def _merge(source: ApplicationRuntime, target: ApplicationRuntime) -> MergeImportResult:
    use_case = target.use_cases.import_merge_bundle
    bundle = render_merge_bundle_json(source.use_cases.export_merge_bundle.execute())
    return use_case.execute(use_case.parse(bundle))


def _commit_all(runtime: ApplicationRuntime, batch_id: str) -> None:
    rows = runtime.use_cases.review_import.execute(batch_id).candidates
    runtime.use_cases.commit_import.execute(batch_id, [row.id for row in rows if row.status == "pending"])


@pytest.mark.parametrize(("table", "column"), _EVENT_TIMES)
def test_the_source_really_stores_the_event_time_without_an_offset(
    source: ApplicationRuntime, table: str, column: str
) -> None:
    assert _stored(source, table, column) == [_FLOATING]


@pytest.mark.parametrize(("table", "column"), _EVENT_TIMES)
def test_merge_carries_a_floating_event_time_verbatim(
    source: ApplicationRuntime, target: ApplicationRuntime, table: str, column: str
) -> None:
    result = _merge(source, target)
    assert result.batch_id is not None
    _commit_all(target, result.batch_id)

    assert _stored(target, table, column) == [_FLOATING]


def test_a_floating_event_time_hashes_alike_on_both_sides(
    source: ApplicationRuntime, target: ApplicationRuntime
) -> None:
    first = _merge(source, target)
    assert first.batch_id is not None
    _commit_all(target, first.batch_id)

    again = _merge(source, target)

    assert again.batch_id is None
    assert again.applied == {"forgotten": 0, "updated": 0, "linked": 0}


def test_a_database_holding_floating_event_times_can_receive_a_merge(
    source: ApplicationRuntime, target: ApplicationRuntime
) -> None:
    """The reported failure: the receiving side's own floating rows broke planning."""
    target.use_cases.remember_person.execute(RememberPersonInput(name="Hiba"))

    result = _merge(target, source)

    assert result.batch_id is not None


@pytest.mark.parametrize(("table", "column"), _EVENT_TIMES)
def test_sync_restore_carries_a_floating_event_time_verbatim(
    source: ApplicationRuntime, target: ApplicationRuntime, table: str, column: str
) -> None:
    restore = target.use_cases.restore_sync_bundle
    restore.execute(restore.parse(render_bundle_json(source.use_cases.export_sync_bundle.execute())))

    assert _stored(target, table, column) == [_FLOATING]


def _sync_payload(source: ApplicationRuntime) -> dict[str, Any]:
    return json.loads(render_bundle_json(source.use_cases.export_sync_bundle.execute()))


def test_a_clock_written_timestamp_without_an_offset_is_still_refused(source: ApplicationRuntime) -> None:
    payload = _sync_payload(source)
    payload["snapshot"]["people"][0]["created_at"] = _FLOATING

    with pytest.raises(InvalidBundleError) as refused:
        source.use_cases.restore_sync_bundle.parse(json.dumps(payload))

    assert any("people.0.created_at" in detail for detail in refused.value.details)


def test_a_numeric_event_time_is_still_refused(source: ApplicationRuntime) -> None:
    payload = _sync_payload(source)
    payload["snapshot"]["observations"][0]["observed_at"] = 1749081600

    with pytest.raises(InvalidBundleError) as refused:
        source.use_cases.restore_sync_bundle.parse(json.dumps(payload))

    assert any("observations.0.observed_at" in detail for detail in refused.value.details)


def test_an_event_time_with_an_offset_is_still_normalized_to_utc(source: ApplicationRuntime) -> None:
    payload = _sync_payload(source)
    payload["snapshot"]["observations"][0]["observed_at"] = "2025-06-05T09:00:00+04:00"

    document = source.use_cases.restore_sync_bundle.parse(json.dumps(payload))

    assert document.snapshot.observations[0].observed_at.isoformat() == "2025-06-05T05:00:00+00:00"
