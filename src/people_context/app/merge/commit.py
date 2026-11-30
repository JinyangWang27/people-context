"""Commit, decline, and amend the review rows a merge import staged."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from people_context.app._mutation import audit_mutation, snapshot
from people_context.app.imports.models import CommitImportResult, ImportPipelineError
from people_context.app.imports.sources import candidate_mapping_snapshot, source_session_snapshot
from people_context.app.merge.writer import MergeStores, MergeWriter, VocabularyConflictError
from people_context.domain.import_provenance import STAGING_STATUS_PENDING
from people_context.domain.merge_bundle import MERGE_ENTITY_TYPES
from people_context.ports.evidence import TraitEvidenceLink
from people_context.ports.imports import ImportStagingStore, StagedImportRow
from people_context.ports.sources import DISPOSITION_ENTITY, CandidateMappingRow, ImportSourceStore, SourceSessionRow

#: The only fields a reviewer may change on a merge row, per type.
_AMENDABLE = {"merge_person": {"matched_person_id"}, "merge_record": {"group_id"}}


def is_merge_batch(session: SourceSessionRow | None) -> bool:
    return session is not None and session.source_kind == "merge_bundle"


class MergeCommitter:
    """Turn accepted merge rows into records and links; turn withdrawn ones into remembered answers."""

    def __init__(
        self,
        stores: MergeStores,
        staging: ImportStagingStore,
        sources: ImportSourceStore,
        merge_people: Any,
        forget: Any,
    ) -> None:
        self._stores = stores
        self._staging = staging
        self._sources = sources
        self._merge_people = merge_people
        self._forget = forget

    # -- commit ---------------------------------------------------------

    def commit(
        self, batch_id: str, rows: list[StagedImportRow], accepted: set[str], session: SourceSessionRow
    ) -> CommitImportResult:
        open_rows = [row for row in rows if row.id in accepted and row.status == STAGING_STATUS_PENDING]
        skipped = [row.id for row in rows if row.id in accepted and row.status == "committed"]
        if not open_rows:
            return CommitImportResult(batch_id=batch_id, skipped_ids=skipped)
        writer = MergeWriter(self._stores, str(open_rows[0].candidate["peer"]))
        committed: list[str] = []
        unresolved: list[str] = []

        def done(row: StagedImportRow, entity_type: str, entity_id: str) -> None:
            # The outcome mapping is what restore, provenance, and forget cleanup all read.
            self._map(session, batch_id, row.id, entity_type, entity_id, writer.transaction_id)
            committed.append(row.id)

        for row in _of_type(open_rows, "merge_person"):
            person_id = self._commit_person(row, writer)
            if person_id is None:
                unresolved.append(row.id)
            else:
                done(row, "person", person_id)
        for row in _of_type(open_rows, "merge_local_merge"):
            candidate = row.candidate
            if self._active(candidate["absorbed_local_id"]) and self._active(candidate["surviving_local_id"]):
                self._merge_people.execute(
                    candidate["surviving_local_id"], candidate["absorbed_local_id"], source=writer.source
                )
                done(row, "person", candidate["surviving_local_id"])
            else:
                unresolved.append(row.id)
        records = _of_type(open_rows, "merge_record")
        evidence: list[tuple[str, list[dict[str, str]]]] = []
        for entity_type in MERGE_ENTITY_TYPES:
            for row in (r for r in records if r.candidate["entity_type"] == entity_type):
                local_id = self._commit_record(row, writer)
                if local_id is None:
                    unresolved.append(row.id)
                    continue
                done(row, entity_type, local_id)
                if entity_type == "trait" and row.candidate.get("evidence"):
                    evidence.append((local_id, row.candidate["evidence"]))
        for row in _of_type(open_rows, "merge_conflict"):
            if self._take_remote(row, writer):
                done(row, row.candidate["entity_type"], row.candidate["local_id"])
            else:
                unresolved.append(row.id)
        for row in _of_type(open_rows, "merge_removal"):
            # Mapped before the removal, so forgetting the record also erases this row's outcome.
            done(row, row.candidate["entity_type"], row.candidate["local_id"])
            self._remove(row, writer)

        now = self._stores.clock.now()
        writer.link_evidence(
            [
                TraitEvidenceLink(trait_id, link["evidence_type"], local_evidence, now)
                for trait_id, links in evidence
                for link in links
                if (local_evidence := writer.resolve(link["evidence_type"], link["evidence_id"])) is not None
            ]
        )
        writer.flush_links()
        self._staging.mark_committed(committed)
        self._settle(session, batch_id)
        order = {row.id: index for index, row in enumerate(rows)}
        return CommitImportResult(
            batch_id=batch_id,
            committed_ids=sorted(committed, key=order.__getitem__),
            unresolved_ids=sorted(unresolved, key=order.__getitem__),
            skipped_ids=skipped,
        )

    def _commit_person(self, row: StagedImportRow, writer: MergeWriter) -> str | None:
        candidate = row.candidate
        matched = candidate.get("matched_person_id")
        if matched:
            if not self._active(matched):
                return None
            writer.absorb_person(matched, candidate["row"])
            writer.link(
                "person", candidate["foreign_id"], matched, "linked", candidate["hash"], origin=candidate.get("origin")
            )
            local_id = matched
        elif (already := writer.resolve("person", candidate["foreign_id"])) is not None and self._active(already):
            # Another batch from this peer already brought this person in; never create a second one.
            local_id = already
            writer.link(
                "person", candidate["foreign_id"], local_id, "linked", candidate["hash"], origin=candidate.get("origin")
            )
        else:
            local_id = writer.create("person", candidate["row"])
            writer.link(
                "person",
                candidate["foreign_id"],
                local_id,
                "created",
                candidate["hash"],
                origin=candidate.get("origin"),
            )
        writer.link_origin("person", candidate.get("origin"), local_id)
        return local_id

    def _commit_record(self, row: StagedImportRow, writer: MergeWriter) -> str | None:
        candidate = row.candidate
        entity_type, foreign_id = candidate["entity_type"], candidate["foreign_id"]
        if entity_type == "group" and candidate.get("group_id"):
            writer.link(
                "group", foreign_id, candidate["group_id"], "linked", candidate["hash"], origin=candidate.get("origin")
            )
            return str(candidate["group_id"])
        translated = writer.translate(entity_type, candidate["row"])
        if translated is None:
            return None
        if entity_type == "relationship":
            try:
                writer.ensure_vocabulary(translated["type"], candidate.get("vocabulary") or [])
            except VocabularyConflictError:
                return None
        existing = writer.existing_duplicate(entity_type, translated)
        if existing is not None:
            writer.link(entity_type, foreign_id, existing, "linked", candidate["hash"], origin=candidate.get("origin"))
            local_id = existing
        else:
            local_id = writer.create(entity_type, translated)
            writer.link(entity_type, foreign_id, local_id, "created", candidate["hash"], origin=candidate.get("origin"))
        writer.link_origin(entity_type, candidate.get("origin"), local_id)
        return local_id

    def _take_remote(self, row: StagedImportRow, writer: MergeWriter) -> bool:
        candidate = row.candidate
        translated = writer.translate(candidate["entity_type"], candidate["row"])
        if translated is None:
            return False
        writer.update(candidate["entity_type"], candidate["local_id"], translated)
        writer.link(
            candidate["entity_type"], candidate["foreign_id"], candidate["local_id"], "linked", candidate["hash"]
        )
        return True

    def _remove(self, row: StagedImportRow, writer: MergeWriter) -> None:
        candidate = row.candidate
        entity_type, local_id = candidate["entity_type"], candidate["local_id"]
        if entity_type == "person":
            person = self._stores.people.get(local_id)
            if person is not None and person.deleted_at is None:
                deleted = person.model_copy(update={"deleted_at": self._stores.clock.now()})
                self._stores.people.save_person(deleted)
                audit_mutation(
                    self._stores.audit,
                    self._stores.clock,
                    op="delete",
                    entity_type="person",
                    entity_id=local_id,
                    payload=snapshot(deleted),
                    source=writer.source,
                    transaction_id=writer.transaction_id,
                )
        elif entity_type != "organization" and self._stores.records.get_record(entity_type, local_id) is not None:
            self._forget.execute(f"{entity_type}:{local_id}", "record", source=writer.source)
        self._stores.links.delete_link(writer.peer, entity_type, candidate["foreign_id"])

    # -- decline (withdrawal) -------------------------------------------

    def decline(self, rows: list[StagedImportRow]) -> list[str]:
        """Remember what a reviewer withdrew so the next merge does not ask again.

        Returns the ids of dependent rows withdrawn along with them.
        """
        if not rows:
            return []
        declined_people = {row.candidate["foreign_id"] for row in rows if row.candidate["type"] == "merge_person"}
        if declined_people:
            # A record about a person who is not coming has nothing to attach to; it goes with them.
            dependents = [
                row
                for row in self._staging.list_batch(rows[0].batch_id)
                if row.status == STAGING_STATUS_PENDING
                and row.candidate.get("type") == "merge_record"
                and declined_people & set(row.candidate.get("waits_on", []))
            ]
            self._staging.mark_status([row.id for row in dependents], "rejected")
            rows = [*rows, *dependents]
        else:
            dependents = []
        writer = MergeWriter(self._stores, str(rows[0].candidate["peer"]))
        for row in rows:
            candidate = row.candidate
            kind = candidate["type"]
            if kind == "merge_person":
                for suggestion in candidate.get("suggestions", []):
                    writer.link("person", candidate["foreign_id"], None, "distinct", None, suggestion["local_id"])
                writer.link("person", candidate["foreign_id"], None, "declined", candidate["hash"])
            elif kind == "merge_record":
                writer.link(candidate["entity_type"], candidate["foreign_id"], None, "declined", candidate["hash"])
            elif kind == "merge_conflict":
                writer.link(
                    candidate["entity_type"],
                    candidate["foreign_id"],
                    candidate["local_id"],
                    "linked",
                    candidate["hash"],
                )
            elif kind == "merge_removal":
                writer.link(candidate["entity_type"], candidate["foreign_id"], candidate["local_id"], "declined", None)
            elif kind == "merge_local_merge":
                key = f"{candidate['absorbed_local_id']}>{candidate['surviving_local_id']}"
                writer.link("local_merge", key, None, "declined", None)
        writer.flush_links()
        return [row.id for row in dependents]

    # -- amend ----------------------------------------------------------

    def amend(self, row: StagedImportRow, patch: dict[str, Any]) -> dict[str, Any]:
        """Return the row's candidate with a reviewer's identity choice applied, or refuse."""
        kind = str(row.candidate.get("type"))
        allowed = _AMENDABLE.get(kind, set())
        if not isinstance(patch, dict) or not patch or set(patch) - allowed:
            raise ImportPipelineError(
                "invalid_merge_amendment",
                f"a {kind} row accepts only: {', '.join(sorted(allowed)) or 'no changes'}",
                candidate_id=row.id,
            )
        if row.status != STAGING_STATUS_PENDING:
            raise ImportPipelineError("candidate_not_pending", "only a pending row can be amended", candidate_id=row.id)
        if kind == "merge_record" and row.candidate.get("entity_type") != "group":
            raise ImportPipelineError(
                "invalid_merge_amendment", "only a group row can be pointed at a local group", candidate_id=row.id
            )
        target = patch.get("matched_person_id")
        if target is not None and not self._active(str(target)):
            raise ImportPipelineError(
                "unknown_person", "matched_person_id must name an active local person", candidate_id=row.id
            )
        return {**row.candidate, **patch}

    # -- internals ------------------------------------------------------

    def _map(
        self,
        session: SourceSessionRow,
        batch_id: str,
        candidate_id: str,
        entity_type: str,
        entity_id: str,
        transaction_id: str,
    ) -> None:
        mapping = CandidateMappingRow(
            candidate_id=candidate_id,
            batch_id=batch_id,
            source_session_id=session.id,
            disposition=DISPOSITION_ENTITY,
            entity_type=entity_type,
            entity_id=entity_id,
            created_at=self._stores.clock.now(),
        )
        self._sources.record_mappings([mapping])
        audit_mutation(
            self._stores.audit,
            self._stores.clock,
            op="create",
            entity_type="import_candidate_mapping",
            entity_id=candidate_id,
            payload={
                "batch_id": batch_id,
                "source_session_id": session.id,
                "disposition": DISPOSITION_ENTITY,
                "entity_type": entity_type,
                "entity_id": entity_id,
            },
            replay_payload=candidate_mapping_snapshot(mapping),
            changed_fields=["disposition", "entity_id", "entity_type"],
            transaction_id=transaction_id,
            source="import",
        )

    def _active(self, person_id: str) -> bool:
        person = self._stores.people.get(person_id)
        return person is not None and person.deleted_at is None

    def _settle(self, session: SourceSessionRow, batch_id: str) -> None:
        statuses = [row.status for row in self._staging.list_batch(batch_id)]
        if STAGING_STATUS_PENDING in statuses:
            status = "partially_committed" if "committed" in statuses else "staged"
        else:
            status = "committed" if "committed" in statuses else "withdrawn"
        if status == session.status:
            return
        self._sources.set_session_status(session.id, status)
        audit_mutation(
            self._stores.audit,
            self._stores.clock,
            op="update",
            entity_type="import_source_session",
            entity_id=session.id,
            payload={"status": status},
            replay_payload=source_session_snapshot(replace(session, status=status)),
            changed_fields=["status"],
            source="import",
        )


def _of_type(rows: list[StagedImportRow], kind: str) -> list[StagedImportRow]:
    return [row for row in rows if row.candidate.get("type") == kind]


__all__ = ["MergeCommitter", "is_merge_batch"]
