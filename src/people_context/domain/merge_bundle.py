"""The merge bundle: a state snapshot one database offers another for reviewed merging.

Unlike the bootstrap bundle, which restores one database verbatim into an empty one, a merge
bundle is read by a database that already has its own people under its own ids. Every row
therefore travels with what the receiver needs to reconcile it rather than to copy it: its
sender id, a content hash so a later merge can tell whether it changed, and an origin pointer
when the sender itself received the row from a third database. Forget markers and person-merge
redirects travel beside the rows, never any content of what was forgotten.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Mapping
from typing import Any, Final, Literal

from pydantic import ValidationError, model_validator

from people_context.domain.shared import Sensitivity
from people_context.domain.sync_bundle import (
    BundleAffiliation,
    BundleEducation,
    BundleFact,
    BundleGroup,
    BundleGroupMembership,
    BundleInteraction,
    BundleObservation,
    BundleOrganization,
    BundlePerson,
    BundleRelationship,
    BundleRelationshipVocabulary,
    BundleReminder,
    BundleTrait,
    BundleTraitEvidence,
    Identifier,
    StrictBundleModel,
    SyncBundleError,
    UtcDatetime,
)

MERGE_BUNDLE_FORMAT: Final = "people-context-merge-bundle"
MERGE_BUNDLE_VERSION: Final = 1
MERGE_BUNDLE_FILENAME: Final = "people-context-merge-bundle.json"

#: Every entity a merge carries, in dependency order: a row only names rows listed before it.
MERGE_ENTITY_TYPES: Final[tuple[str, ...]] = (
    "person",
    "organization",
    "group",
    "affiliation",
    "education",
    "fact",
    "observation",
    "interaction",
    "trait",
    "relationship",
    "reminder",
    "group_membership",
)

ROW_MODELS: Final[dict[str, type[StrictBundleModel]]] = {
    "person": BundlePerson,
    "organization": BundleOrganization,
    "group": BundleGroup,
    "affiliation": BundleAffiliation,
    "education": BundleEducation,
    "fact": BundleFact,
    "observation": BundleObservation,
    "interaction": BundleInteraction,
    "trait": BundleTrait,
    "relationship": BundleRelationship,
    "reminder": BundleReminder,
    "group_membership": BundleGroupMembership,
}

#: Scalar reference fields per entity type, and the entity type each one names.
REFERENCE_FIELDS: Final[dict[str, dict[str, str]]] = {
    "group": {"organization_id": "organization"},
    "affiliation": {"person_id": "person", "org_id": "organization"},
    "education": {"person_id": "person", "org_id": "organization"},
    "fact": {"person_id": "person"},
    "observation": {"person_id": "person"},
    "trait": {"person_id": "person"},
    "relationship": {"subject_id": "person", "object_id": "person"},
    "reminder": {"person_id": "person"},
    "group_membership": {"person_id": "person", "group_id": "group"},
}

#: Bookkeeping that changes without the assertion changing, so it never counts as an edit.
_HASH_EXCLUDED: Final = frozenset({"id", "created_at", "updated_at", "recorded_at"})


class InvalidMergeBundleError(SyncBundleError):
    """The document is not a well-formed, internally consistent merge bundle."""

    code = "invalid_merge_bundle"


class MergeOrigin(StrictBundleModel):
    """Where a row was first authored, when the sender received it through an earlier merge."""

    dataset_id: Identifier
    id: Identifier


class MergeRow(StrictBundleModel):
    """One record as the sender holds it."""

    entity_type: Literal[
        "person",
        "organization",
        "group",
        "affiliation",
        "education",
        "fact",
        "observation",
        "interaction",
        "trait",
        "relationship",
        "reminder",
        "group_membership",
    ]
    id: Identifier
    hash: str
    origin: MergeOrigin | None = None
    row: dict[str, Any]

    @model_validator(mode="after")
    def _check_row(self) -> MergeRow:
        parsed = ROW_MODELS[self.entity_type].model_validate(self.row)
        if parsed.id != self.id:  # type: ignore[attr-defined]
            raise ValueError("row id must equal the entity id")
        self.row = parsed.model_dump(mode="json")
        if content_hash(self.entity_type, self.row) != self.hash:
            raise ValueError("hash does not match row")
        return self

    def references(self) -> list[tuple[str, str]]:
        """Return the (entity_type, id) pairs this row names."""
        return row_references(self.entity_type, self.row)


class MergeForgetMarker(StrictBundleModel):
    """A hard forget, named by the dataset that minted the forgotten id."""

    origin_dataset_id: Identifier
    entity_type: str
    entity_id: Identifier
    scope: Literal["person", "record"]


class MergeRedirectRow(StrictBundleModel):
    """A person merge in the dataset that minted both ids."""

    origin_dataset_id: Identifier
    absorbed_id: Identifier
    surviving_id: Identifier


class MergeBundleDocument(StrictBundleModel):
    """One complete merge bundle."""

    format: Literal["people-context-merge-bundle"]
    version: Literal[1]
    dataset_id: Identifier
    created_at: UtcDatetime
    scope: Literal["all"]
    max_sensitivity: Sensitivity
    rows: list[MergeRow]
    trait_evidence: list[BundleTraitEvidence]
    relationship_vocabulary: BundleRelationshipVocabulary
    forget_markers: list[MergeForgetMarker]
    merge_redirects: list[MergeRedirectRow]

    def rows_of(self, entity_type: str) -> list[MergeRow]:
        return [row for row in self.rows if row.entity_type == entity_type]


def content_hash(entity_type: str, row: Mapping[str, Any]) -> str:
    """Return the hash of what a row asserts, ignoring ids, key order, and bookkeeping times."""
    body = {key: value for key, value in row.items() if key not in _HASH_EXCLUDED}
    if entity_type == "person":
        # Alias ids are per database; the names are what the row asserts.
        body["aliases"] = sorted(
            ({k: v for k, v in alias.items() if k != "id"} for alias in body.get("aliases", [])),
            key=lambda alias: json.dumps(alias, sort_keys=True, ensure_ascii=False),
        )
    if entity_type == "interaction":
        body["participant_ids"] = sorted(body.get("participant_ids", []))
    text = json.dumps({"type": entity_type, "row": body}, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def row_references(entity_type: str, row: Mapping[str, Any]) -> list[tuple[str, str]]:
    """Return the (entity_type, id) pairs a portable row names."""
    found = [
        (target, row[field])
        for field, target in REFERENCE_FIELDS.get(entity_type, {}).items()
        if row.get(field) is not None
    ]
    if entity_type == "interaction":
        found.extend(("person", person_id) for person_id in row.get("participant_ids", []))
    return found


def parse_merge_bundle(text: str) -> MergeBundleDocument:
    """Return the validated document, or raise ``InvalidMergeBundleError`` naming fields, never values."""
    try:
        payload = json.loads(text)
    except ValueError as exc:
        raise InvalidMergeBundleError(["document: bundle is not valid JSON"]) from exc
    if not isinstance(payload, dict):
        raise InvalidMergeBundleError(["document: bundle must be a JSON object"])
    if payload.get("format") != MERGE_BUNDLE_FORMAT:
        raise InvalidMergeBundleError(["format: not a people-context merge bundle"])
    if payload.get("version") != MERGE_BUNDLE_VERSION:
        raise InvalidMergeBundleError([f"version: only version {MERGE_BUNDLE_VERSION} is supported"])
    try:
        document = MergeBundleDocument.model_validate(payload)
    except ValidationError as exc:
        raise InvalidMergeBundleError(_structural_details(exc)) from exc
    details = consistency_details(document)
    if details:
        raise InvalidMergeBundleError(details)
    return document


def consistency_details(document: MergeBundleDocument) -> list[str]:
    """Return every internal-reference problem, naming ids only."""
    keys = Counter((row.entity_type, row.id) for row in document.rows)
    details = [
        f"{entity_type} {entity_id}: listed more than once" for (entity_type, entity_id), n in keys.items() if n > 1
    ]
    known = set(keys)
    for row in document.rows:
        details.extend(
            f"{row.entity_type} {row.id}: names {target} {target_id}, which the bundle does not carry"
            for target, target_id in row.references()
            if (target, target_id) not in known
        )
    for link in document.trait_evidence:
        if ("trait", link.trait_id) not in known:
            details.append(f"trait evidence names trait {link.trait_id}, which the bundle does not carry")
        if (link.evidence_type, link.evidence_id) not in known:
            details.append(
                f"trait evidence names {link.evidence_type} {link.evidence_id}, which the bundle does not carry"
            )
    return details


def render_merge_bundle_json(document: MergeBundleDocument) -> str:
    """Render one bundle as canonical JSON text."""
    return json.dumps(document.model_dump(mode="json"), indent=2, ensure_ascii=False, sort_keys=True) + "\n"


def build_row(entity_type: str, row: Mapping[str, Any], origin: MergeOrigin | None = None) -> MergeRow:
    """Validate one portable row and wrap it with its id and hash."""
    parsed = ROW_MODELS[entity_type].model_validate(dict(row)).model_dump(mode="json")
    return MergeRow(
        entity_type=entity_type,  # type: ignore[arg-type]
        id=parsed["id"],
        hash=content_hash(entity_type, parsed),
        origin=origin,
        row=parsed,
    )


def _structural_details(error: ValidationError) -> list[str]:
    return [f"{_location(issue['loc'])}: {issue['msg']}" for issue in error.errors()]


def _location(location: tuple[int | str, ...]) -> str:
    parts: list[str] = []
    for part in location:
        if isinstance(part, int):
            parts.append(f"[{part}]")
        else:
            parts.append(f".{part}" if parts else str(part))
    return "".join(parts) or "document"


__all__ = [
    "MERGE_BUNDLE_FILENAME",
    "MERGE_BUNDLE_FORMAT",
    "MERGE_BUNDLE_VERSION",
    "MERGE_ENTITY_TYPES",
    "REFERENCE_FIELDS",
    "ROW_MODELS",
    "InvalidMergeBundleError",
    "MergeBundleDocument",
    "MergeForgetMarker",
    "MergeOrigin",
    "MergeRedirectRow",
    "MergeRow",
    "build_row",
    "consistency_details",
    "content_hash",
    "parse_merge_bundle",
    "render_merge_bundle_json",
    "row_references",
]
