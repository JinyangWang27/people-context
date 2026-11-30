"""Merge bundle document: strict shape, hashes, and internal references."""

from __future__ import annotations

import json
from typing import Any

import pytest

from people_context.domain.merge_bundle import (
    MERGE_BUNDLE_FORMAT,
    MERGE_BUNDLE_VERSION,
    InvalidMergeBundleError,
    build_row,
    content_hash,
    parse_merge_bundle,
    render_merge_bundle_json,
)

_PROVENANCE = {"source": "cli", "session": None, "stated_by": None}


def _person(person_id: str = "P1", name: str = "Xing Lin") -> dict[str, Any]:
    return {
        "id": person_id,
        "canonical_name": name,
        "preferred_name": None,
        "given_name": None,
        "family_name": None,
        "family_name_first": False,
        "is_self": False,
        "summary": None,
        "aliases": [{"id": "A1", "value": "xing.lin@example.com", "kind": "handle", "lang": None, "script": None}],
        "created_at": "2026-01-01T00:00:00Z",
        "updated_at": "2026-01-01T00:00:00Z",
        "deleted_at": None,
    }


def _fact(fact_id: str = "F1", person_id: str = "P1", value: str = "SRE") -> dict[str, Any]:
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


def _document(rows: list[dict[str, Any]] | None = None, **overrides: Any) -> dict[str, Any]:
    built = rows if rows is not None else [build_row("person", _person()).model_dump(mode="json")]
    return {
        "format": MERGE_BUNDLE_FORMAT,
        "version": MERGE_BUNDLE_VERSION,
        "dataset_id": "DATASET",
        "created_at": "2026-11-30T00:00:00Z",
        "scope": "all",
        "max_sensitivity": "restricted",
        "rows": built,
        "trait_evidence": [],
        "relationship_vocabulary": {"types": [], "synonyms": []},
        "forget_markers": [],
        "merge_redirects": [],
        **overrides,
    }


def _parse(payload: dict[str, Any]) -> Any:
    return parse_merge_bundle(json.dumps(payload))


def test_content_hash_ignores_bookkeeping_and_key_order() -> None:
    a = _fact("1")
    b = {**_fact("2"), "recorded_at": "2026-02-02T00:00:00Z"}
    assert content_hash("fact", a) == content_hash("fact", dict(reversed(list(b.items()))))
    assert content_hash("fact", a) != content_hash("fact", _fact("1", value="Lead"))


def test_person_hash_ignores_alias_ids_and_order() -> None:
    person = _person()
    renumbered = {**person, "aliases": [{**person["aliases"][0], "id": "OTHER"}]}
    assert content_hash("person", person) == content_hash("person", renumbered)


def test_a_valid_document_parses() -> None:
    document = _parse(_document())
    assert [row.id for row in document.rows] == ["P1"]


def test_a_row_must_match_its_entity_types_strict_shape() -> None:
    row = build_row("fact", _fact()).model_dump(mode="json")
    row["row"]["secret_extra"] = "Hiba's diagnosis"
    payload = _document([build_row("person", _person()).model_dump(mode="json"), row])
    with pytest.raises(InvalidMergeBundleError) as caught:
        _parse(payload)
    assert any("rows[1]" in detail for detail in caught.value.details)
    assert "diagnosis" not in str(caught.value)


def test_a_stated_hash_that_does_not_match_the_row_is_refused() -> None:
    row = build_row("person", _person()).model_dump(mode="json")
    row["hash"] = "0" * 64
    with pytest.raises(InvalidMergeBundleError) as caught:
        _parse(_document([row]))
    assert any("hash does not match row" in detail for detail in caught.value.details)


def test_duplicate_entity_ids_are_refused() -> None:
    row = build_row("person", _person()).model_dump(mode="json")
    with pytest.raises(InvalidMergeBundleError, match="listed more than once"):
        _parse(_document([row, row]))


def test_a_row_referencing_a_person_the_bundle_does_not_carry_is_refused() -> None:
    row = build_row("fact", _fact(person_id="GONE")).model_dump(mode="json")
    with pytest.raises(InvalidMergeBundleError, match="names person GONE"):
        _parse(_document([row]))


def test_unknown_version_and_format_are_refused() -> None:
    with pytest.raises(InvalidMergeBundleError, match="version"):
        _parse(_document(version=2))
    with pytest.raises(InvalidMergeBundleError, match="format"):
        _parse(_document(format="people-context-sync-bundle"))


def test_render_then_parse_round_trips_byte_identically() -> None:
    document = _parse(_document([build_row("person", _person()).model_dump(mode="json")]))
    text = render_merge_bundle_json(document)
    assert render_merge_bundle_json(parse_merge_bundle(text)) == text
