"""Build a merge bundle from this database."""

from __future__ import annotations

from typing import Any

from people_context.domain.merge_bundle import (
    MERGE_BUNDLE_FORMAT,
    MERGE_BUNDLE_VERSION,
    MERGE_ENTITY_TYPES,
    MergeBundleDocument,
    MergeForgetMarker,
    MergeOrigin,
    MergeRedirectRow,
    build_row,
    row_references,
)
from people_context.domain.shared import Sensitivity
from people_context.domain.sync_bundle import (
    BundleRelationshipSynonym,
    BundleRelationshipType,
    BundleRelationshipVocabulary,
    BundleTraitEvidence,
)
from people_context.ports.clock import Clock
from people_context.ports.merge_links import MergeExportReader


class ExportMergeBundle:
    """Return one canonical merge bundle of every live row, with origins, markers, and redirects.

    Soft-deleted people are left out together with every row that names them, so a receiver sees
    them as gone rather than receiving records that point nowhere. User preferences, audit history,
    the changelog, and import staging never travel: they describe this installation, not people.
    """

    def __init__(self, reader: MergeExportReader, clock: Clock) -> None:
        self._reader = reader
        self._clock = clock

    def execute(self) -> MergeBundleDocument:
        source = self._reader.read_merge_source()
        deleted_people = {row["id"] for row in source.rows["person"] if row.get("deleted_at") is not None}
        exported: set[tuple[str, str]] = set()
        rows = []
        for entity_type in MERGE_ENTITY_TYPES:
            for raw in source.rows[entity_type]:
                row = _live(entity_type, raw, deleted_people)
                if row is None or any(ref not in exported for ref in row_references(entity_type, row)):
                    continue
                origin = source.origins.get((entity_type, row["id"]))
                rows.append(
                    build_row(
                        entity_type,
                        row,
                        MergeOrigin(dataset_id=origin[0], id=origin[1]) if origin is not None else None,
                    )
                )
                exported.add((entity_type, row["id"]))
        relationship_types = {row.row["type"] for row in rows if row.entity_type == "relationship"}
        vocabulary_types = [
            row
            for row in source.relationship_types
            if row["type"] in relationship_types or row.get("inverse") in relationship_types
        ]
        kept_types = {row["type"] for row in vocabulary_types}
        return MergeBundleDocument(
            format=MERGE_BUNDLE_FORMAT,
            version=MERGE_BUNDLE_VERSION,
            dataset_id=source.dataset_id,
            created_at=self._clock.now(),
            scope="all",
            max_sensitivity=Sensitivity.RESTRICTED,
            rows=rows,
            trait_evidence=[
                BundleTraitEvidence.model_validate(link)
                for link in source.trait_evidence
                if ("trait", link["trait_id"]) in exported and (link["evidence_type"], link["evidence_id"]) in exported
            ],
            relationship_vocabulary=BundleRelationshipVocabulary(
                types=[BundleRelationshipType.model_validate(row) for row in vocabulary_types],
                synonyms=[
                    BundleRelationshipSynonym.model_validate(row)
                    for row in source.relationship_synonyms
                    if row["type"] in kept_types
                ],
            ),
            forget_markers=[
                MergeForgetMarker(
                    origin_dataset_id=marker.origin_dataset_id,
                    entity_type=marker.entity_type,
                    entity_id=marker.entity_id,
                    scope=marker.scope,
                )
                for marker in source.forget_markers
            ],
            merge_redirects=[
                MergeRedirectRow(
                    origin_dataset_id=redirect.origin_dataset_id,
                    absorbed_id=redirect.absorbed_id,
                    surviving_id=redirect.surviving_id,
                )
                for redirect in source.redirects
            ],
        )


def _live(entity_type: str, row: dict[str, Any], deleted_people: set[str]) -> dict[str, Any] | None:
    """Return the row as exported, or None when it belongs to a soft-deleted person."""
    if entity_type == "person":
        return None if row["id"] in deleted_people else row
    if entity_type == "interaction":
        participants = [person for person in row["participant_ids"] if person not in deleted_people]
        return {**row, "participant_ids": participants} if participants else None
    return row
