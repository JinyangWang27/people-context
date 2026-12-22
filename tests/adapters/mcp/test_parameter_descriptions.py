"""Tests for the parameter descriptions published in the live MCP tool schemas."""

from __future__ import annotations

import re
from pathlib import Path

import anyio
import pytest
from mcp.client import Client

from people_context.adapters.mcp.server import build_server
from people_context.app.exports.reminders_ics import SUPPORTED_RECURRENCES
from people_context.app.people.forget import _RECORD_TYPES
from people_context.app.records.corrections import CORRECTABLE_FIELDS
from people_context.app.semantic.search import _SUPPORTED_KINDS
from people_context.domain.reminder import ReminderStatus

_DESCRIBED = {
    "find_connection": {"person_a", "person_b"},
    "get_relationship_graph": {"types"},
    "get_stale_relationships": {"category"},
    "semantic_search": {"kinds"},
    "amend_candidate": {"patch"},
    "merge_people": {"primary_id", "duplicate_id"},
    "forget": {"target", "scope"},
    "list_reminders": {"due_before", "status"},
    "set_reminder": {"due_at", "recurrence"},
    "set_relationship": {"subject_id", "type", "valid_from", "valid_to"},
    "record_fact": {"valid_from", "valid_to"},
    "record_observation": {"observed_at"},
    "record_interaction": {"occurred_at"},
    "correct_record": {"entity_type", "fields"},
}


@pytest.fixture
def descriptions(tmp_path: Path) -> dict[str, dict[str, str]]:
    async def main() -> dict[str, dict[str, str]]:
        async with Client(build_server(db_path=tmp_path / "t.db")) as client:
            return {
                tool.name: {
                    name: schema["description"]
                    for name, schema in tool.input_schema["properties"].items()
                    if schema.get("description")
                }
                for tool in (await client.list_tools()).tools
            }

    return anyio.run(main)


def test_unclear_parameters_are_described(descriptions: dict[str, dict[str, str]]) -> None:
    for tool, parameters in _DESCRIBED.items():
        assert parameters <= descriptions[tool].keys(), tool


@pytest.mark.parametrize(
    ("tool", "parameter", "allowed"),
    [
        ("forget", "target", _RECORD_TYPES | {"person", "record", "entity_type:entity_id"}),
        ("correct_record", "entity_type", CORRECTABLE_FIELDS.keys()),
        ("semantic_search", "kinds", _SUPPORTED_KINDS),
        ("list_reminders", "status", set(ReminderStatus)),
        ("set_reminder", "recurrence", SUPPORTED_RECURRENCES.keys() | {"occasion"}),
    ],
)
def test_described_values_match_the_accepted_ones(
    descriptions: dict[str, dict[str, str]], tool: str, parameter: str, allowed: set[str]
) -> None:
    assert set(re.findall(r"`([^`]+)`", descriptions[tool][parameter])) == set(allowed)
