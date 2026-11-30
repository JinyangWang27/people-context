"""Reconcile another database's merge bundle with this one."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from people_context.app._mutation import PersonNotFoundError, RecordNotFoundError, transactional, unit_of_work_for
from people_context.app.imports.models import ImportPipelineError
from people_context.app.merge.plan import MergePlan, plan_merge
from people_context.app.merge.writer import MergeStores, MergeWriter
from people_context.domain.import_provenance import STAGING_STATUS_PENDING, STAGING_STATUS_REJECTED
from people_context.domain.merge_bundle import MergeBundleDocument, parse_merge_bundle
from people_context.domain.merge_identity import IdentityTier
from people_context.domain.shared import new_id
from people_context.ports.imports import ImportStagingStore, StagedImportRow
from people_context.ports.merge_links import ForgetMarker, MergeLink
from people_context.ports.sources import ImportSourceStore, SourceSessionClaim

MERGE_SOURCE_KIND = "merge_bundle"
MERGE_SELF_BUNDLE = "merge_self_bundle"
MERGE_BATCH_PENDING = "merge_batch_pending"


class MergeImportResult(BaseModel):
    """What one import applied directly and what it left for review."""

    peer: str
    batch_id: str | None = None
    applied: dict[str, int] = Field(default_factory=dict)
    staged: dict[str, int] = Field(default_factory=dict)
    dropped: int = 0


class ImportMergeBundle:
    """Apply what needs no decision and stage the rest as one review batch.

    Applied directly: forget markers, person-merge redirects (as link moves), rows both databases
    already agree on or that only the other side changed, and organizations, which are matched by
    name like everywhere else. Everything else — every first-contact person, every new record,
    every two-sided change, every removal, every proposed local merge — waits for review.
    """

    def __init__(
        self,
        stores: MergeStores,
        staging: ImportStagingStore,
        sources: ImportSourceStore,
        forget: Any,
    ) -> None:
        self._stores = stores
        self._staging = staging
        self._sources = sources
        self._forget = forget
        self._uow = unit_of_work_for(sources, staging)

    def parse(self, text: str) -> MergeBundleDocument:
        return parse_merge_bundle(text)

    @transactional
    def execute(self, document: MergeBundleDocument, *, replace: bool = False) -> MergeImportResult:
        links = self._stores.links
        peer = document.dataset_id
        if peer == links.dataset_id():
            raise ImportPipelineError(MERGE_SELF_BUNDLE, "this bundle was exported from this database")
        pending = links.pending_merge_batch(peer)
        if pending is not None:
            if not replace:
                raise ImportPipelineError(
                    MERGE_BATCH_PENDING,
                    "a merge batch from this database is still pending review",
                    batch_id=pending[1],
                )
            self._withdraw(pending)

        writer = MergeWriter(self._stores, peer)
        applied = {"forgotten": 0, "updated": 0, "linked": 0}

        first = plan_merge(document, links.all_links(), writer.local())
        forgotten: set[tuple[str, str]] = set()
        for forget in first.forgets:
            marker = forget.marker
            links.add_forget_marker(
                ForgetMarker(
                    marker.origin_dataset_id,
                    marker.entity_type,
                    marker.entity_id,
                    marker.scope,
                    self._stores.clock.now(),
                )
            )
            if forget.local_id is None or (marker.entity_type, forget.local_id) in forgotten:
                continue
            # One record can be named by several markers (its id here and its id there), and a
            # person forget already took that person's records with it.
            forgotten.add((marker.entity_type, forget.local_id))
            target = forget.local_id if marker.scope == "person" else f"{marker.entity_type}:{forget.local_id}"
            try:
                self._forget.execute(target, marker.scope, source=writer.source)
            except (PersonNotFoundError, RecordNotFoundError, LookupError):
                continue
            applied["forgotten"] += 1
        for absorbed, surviving in first.relinks:
            self._relink(peer, absorbed, surviving)

        plan = plan_merge(document, links.all_links(), writer.local())
        applied["linked"], applied["updated"] = self._apply_direct(plan, writer)
        writer.flush_links()
        rows = self._stage_rows(plan, document)
        result = MergeImportResult(
            peer=peer,
            applied=applied,
            staged=_staged_counts(rows),
            dropped=len(plan.records_with("dropped")),
        )
        if rows:
            batch_id, session_id = new_id(), new_id()
            now = self._stores.clock.now()
            staged = [
                StagedImportRow(
                    id=new_id(),
                    batch_id=batch_id,
                    source=writer.source,
                    candidate=candidate,
                    status=STAGING_STATUS_PENDING,
                    created_at=now,
                )
                for candidate in rows
            ]
            self._sources.claim_and_stage(
                SourceSessionClaim(source_kind=MERGE_SOURCE_KIND, external_source_id=peer, forced=True),
                staged,
                session_id=session_id,
                batch_id=batch_id,
                created_at=now,
            )
            result.batch_id = batch_id
        return result

    # -- direct application -------------------------------------------

    def _apply_direct(self, plan: MergePlan, writer: MergeWriter) -> tuple[int, int]:
        linked = updated = 0
        for record in plan.records:
            row = record.row
            if record.action == "absorb" and record.local_id is not None:
                writer.absorb_person(record.local_id, row.row)
                writer.link(row.entity_type, row.id, record.local_id, "linked", row.hash, origin=_origin(row))
                linked += 1
            elif record.action == "skip" and record.write_link and record.local_id is not None:
                writer.link(row.entity_type, row.id, record.local_id, "linked", row.hash, origin=_origin(row))
                linked += 1
            elif record.action == "auto_update" and record.local_id is not None:
                translated = writer.translate(row.entity_type, row.row)
                if translated is None:
                    continue
                writer.update(row.entity_type, record.local_id, translated)
                writer.link(row.entity_type, row.id, record.local_id, "linked", row.hash, origin=_origin(row))
                updated += 1
            elif record.action == "new" and row.entity_type == "organization":
                # An organization is a name, not a person: it is created, as `set_affiliation` would.
                local_id = writer.create("organization", row.row)
                writer.link("organization", row.id, local_id, "created", row.hash, origin=_origin(row))
        return linked, updated

    def _relink(self, peer: str, absorbed: str, surviving: str) -> None:
        links = self._stores.links
        decided = {
            link.foreign_id: link
            for link in links.links_for_peer(peer)
            if link.entity_type == "person" and link.decision in ("linked", "created")
        }
        absorbed_link = decided.get(absorbed)
        if absorbed_link is None:
            return
        surviving_link = decided.get(surviving)
        if surviving_link is not None and surviving_link.local_id != absorbed_link.local_id:
            # Two local people: the proposed local merge is undecided, and this link is what lets
            # every later import (a `--replace` included) propose it again until it is settled.
            return
        links.delete_link(peer, "person", absorbed)
        if surviving_link is None:
            # The survivor is new to us: the absorbed person's local record now stands for it.
            links.upsert_link(
                MergeLink(
                    peer,
                    "person",
                    surviving,
                    absorbed_link.local_id,
                    absorbed_link.decision,
                    None,
                    None,
                    absorbed_link.local_hash,
                )
            )

    def _withdraw(self, pending: tuple[str, str]) -> None:
        session_id, batch_id = pending
        rows = [row.id for row in self._staging.list_batch(batch_id) if row.status == STAGING_STATUS_PENDING]
        self._staging.mark_status(rows, STAGING_STATUS_REJECTED)
        self._sources.set_session_status(session_id, "withdrawn")

    # -- staging ------------------------------------------------------

    def _stage_rows(self, plan: MergePlan, document: MergeBundleDocument) -> list[dict[str, Any]]:
        names = {person.id: person.canonical_name for person in self._stores.people.list_people()}
        rows: list[dict[str, Any]] = []
        for person in plan.people:
            strong = [s for s in person.suggestions if s.tier is IdentityTier.STRONG]
            rows.append(
                {
                    "type": "merge_person",
                    "peer": plan.peer,
                    "foreign_id": person.row.id,
                    "name": person.row.row["canonical_name"],
                    "row": person.row.row,
                    "hash": person.row.hash,
                    "origin": person.row.origin.model_dump() if person.row.origin else None,
                    "suggestions": [
                        {
                            "local_id": s.local_id,
                            "name": names.get(s.local_id, ""),
                            "tier": s.tier.value,
                            "reasons": list(s.reasons),
                        }
                        for s in person.suggestions
                    ],
                    "matched_person_id": strong[0].local_id if len(strong) == 1 else None,
                }
            )
        for record in plan.records:
            row = record.row
            if record.action == "new" and row.entity_type != "organization":
                rows.append(
                    {
                        "type": "merge_record",
                        "peer": plan.peer,
                        "entity_type": row.entity_type,
                        "foreign_id": row.id,
                        "row": row.row,
                        "hash": row.hash,
                        "origin": row.origin.model_dump() if row.origin else None,
                        "waits_on": list(record.waits_on),
                        "note": record.note,
                        **_extras(row, document),
                    }
                )
            elif record.action == "conflict" and record.local_id is not None:
                rows.append(
                    {
                        "type": "merge_conflict",
                        "peer": plan.peer,
                        "entity_type": row.entity_type,
                        "foreign_id": row.id,
                        "local_id": record.local_id,
                        "row": row.row,
                        "hash": row.hash,
                    }
                )
        for link in plan.removals:
            rows.append(
                {
                    "type": "merge_removal",
                    "peer": plan.peer,
                    "entity_type": link.entity_type,
                    "foreign_id": link.foreign_id,
                    "local_id": link.local_id,
                }
            )
        for merge in plan.local_merges:
            rows.append(
                {
                    "type": "merge_local_merge",
                    "peer": plan.peer,
                    "absorbed_local_id": merge.absorbed_local_id,
                    "surviving_local_id": merge.surviving_local_id,
                }
            )
        return rows


def _origin(row: Any) -> dict[str, str] | None:
    return row.origin.model_dump() if row.origin is not None else None


def _extras(row: Any, document: MergeBundleDocument) -> dict[str, Any]:
    """Carry what commit needs beside a row: vocabulary for a relationship, citations for a trait."""
    if row.entity_type == "relationship":
        wanted = {row.row["type"]}
        types = [t.model_dump(mode="json") for t in document.relationship_vocabulary.types]
        wanted.update(t["inverse"] for t in types if t["type"] in wanted and t.get("inverse"))
        return {"vocabulary": [t for t in types if t["type"] in wanted]}
    if row.entity_type == "trait":
        cited = [
            {"evidence_type": link.evidence_type, "evidence_id": link.evidence_id}
            for link in document.trait_evidence
            if link.trait_id == row.id
        ]
        return {"evidence": cited} if cited else {}
    return {}


def _staged_counts(rows: list[dict[str, Any]]) -> dict[str, int]:
    people = [row for row in rows if row["type"] == "merge_person"]
    return {
        "people": len(people),
        "strong": sum(1 for row in people if row["matched_person_id"]),
        "records": sum(1 for row in rows if row["type"] == "merge_record"),
        "conflicts": sum(1 for row in rows if row["type"] == "merge_conflict"),
        "removals": sum(1 for row in rows if row["type"] == "merge_removal"),
        "local_merges": sum(1 for row in rows if row["type"] == "merge_local_merge"),
    }
