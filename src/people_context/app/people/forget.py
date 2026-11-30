"""Atomic hard-delete and audit-redaction orchestration."""

from __future__ import annotations

from pydantic import BaseModel

from people_context.app._mutation import (
    PersonNotFoundError,
    RecordNotFoundError,
    audit_mutation,
    require_active_person,
    transactional,
    unit_of_work_for,
)
from people_context.ports.audit_log import AuditLog
from people_context.ports.clock import Clock
from people_context.ports.forget import ForgetPreviewStore, ForgetStore
from people_context.ports.lifecycle import ForgetStoreResult, LifecycleTargetNotFoundError
from people_context.ports.merge_links import ForgetMarker, MergeLinkStore
from people_context.ports.repository import PersonReader

_RECORD_TYPES = {
    "relationship",
    "affiliation",
    "education",
    "fact",
    "observation",
    "trait",
    "interaction",
    "reminder",
    "group",
    "group_membership",
}


class ForgetError(Exception):
    """Raised for invalid forget scopes or record targets."""

    def __init__(self, code: str, message: str, **details: str) -> None:
        self.code = code
        self.details = details
        super().__init__(message)


class ForgetResult(BaseModel):
    """Confirmation and per-table hard-delete counts."""

    scope: str
    target: str
    deleted: dict[str, int]


class Forget:
    """Validate and execute irreversible person or record deletion."""

    def __init__(
        self,
        people: PersonReader,
        lifecycle: ForgetStore,
        clock: Clock,
        audit: AuditLog,
        links: MergeLinkStore | None = None,
    ) -> None:
        self._people = people
        self._lifecycle = lifecycle
        self._clock = clock
        self._audit = audit
        self._links = links
        self._uow = unit_of_work_for(lifecycle, self._audit)

    @transactional
    def execute(self, target: str, scope: str, source: str = "agent") -> ForgetResult:
        """Forget one stored person or one validated record target atomically."""
        if scope == "person":
            if self._people.get(target) is None:
                raise PersonNotFoundError(target)
            store_result = self._lifecycle.forget_person(target)
            self._record_audit(scope, "person", target, target, store_result, source)
            self._propagate("person", "person", target, store_result)
            return ForgetResult(scope=scope, target=target, deleted=store_result.deleted)
        if scope != "record":
            raise ForgetError("invalid_scope", "scope must be 'person' or 'record'", scope=scope)
        entity_type, entity_id = self._parse_record_target(target)
        try:
            store_result = self._lifecycle.forget_record(entity_type, entity_id)
        except LifecycleTargetNotFoundError:
            raise RecordNotFoundError(entity_type, entity_id) from None
        self._record_audit(scope, entity_type, entity_id, target, store_result, source)
        self._propagate("record", entity_type, entity_id, store_result)
        return ForgetResult(scope=scope, target=target, deleted=store_result.deleted)

    def _propagate(self, scope: str, target_type: str, target_id: str, store_result: ForgetStoreResult) -> None:
        """Leave forget markers for merge peers and drop the links to what no longer exists.

        The target is marked under this database's own id, and every link that brought a deleted
        record here is marked under its peer's id, so the forget reaches whichever database minted
        the record and a later merge cannot bring it back.
        """
        if self._links is None:
            return
        now = self._clock.now()
        own = self._links.dataset_id()
        self._links.add_forget_marker(ForgetMarker(own, target_type, target_id, scope, now))  # type: ignore[arg-type]
        removed = [(entity.entity_type, entity.entity_id) for entity in store_result.affected_entities]
        if (target_type, target_id) not in removed:
            removed.append((target_type, target_id))
        for entity_type, entity_id in removed:
            for link in self._links.links_to_local(entity_id):
                if link.entity_type != entity_type or link.decision not in ("linked", "created"):
                    continue
                marker_scope = scope if (entity_type, entity_id) == (target_type, target_id) else "record"
                self._links.add_forget_marker(
                    ForgetMarker(link.peer_dataset_id, link.entity_type, link.foreign_id, marker_scope, now)  # type: ignore[arg-type]
                )
        self._links.delete_links_to_local([entity_id for _, entity_id in removed])

    @staticmethod
    def _parse_record_target(target: str) -> tuple[str, str]:
        entity_type, separator, entity_id = target.partition(":")
        if not separator or entity_type not in _RECORD_TYPES or not entity_id:
            raise ForgetError(
                "invalid_target",
                "record target must be a supported entity_type:entity_id",
                target=target,
            )
        return entity_type, entity_id

    def _record_audit(
        self,
        scope: str,
        target_type: str,
        target_id: str,
        audit_target: str,
        store_result: ForgetStoreResult,
        source: str,
    ) -> None:
        tombstone = {
            "scope": scope,
            "target_type": target_type,
            "target_id": target_id,
            "affected_entities": [
                {"entity_type": entity.entity_type, "entity_id": entity.entity_id}
                for entity in store_result.affected_entities
            ],
            "covered_op_ids": store_result.covered_op_ids,
            "covered_transaction_ids": store_result.covered_transaction_ids,
            # Receipts are replicated primary state, and emptying one is not the same instruction
            # as removing a mapping. A redacted receipt survives with its caller-authored metadata
            # scrubbed and a terminal status; a claimless one is gone entirely. A replica that
            # already holds the source has to be told which, or it keeps wording this forget
            # removed here. The two lists are omitted when empty so an ordinary forget of
            # untracked records carries the tombstone it always did.
            **_source_outcomes(store_result),
        }
        audit_mutation(
            self._audit,
            self._clock,
            op="forget",
            entity_type=scope,
            entity_id=audit_target,
            payload={"scope": scope, "deleted": store_result.deleted},
            replay_payload=tombstone,
            changed_fields=[],
            op_kind="forget",
            changelog_entity_type=target_type,
            changelog_entity_id=target_id,
            source=source,
        )


def _source_outcomes(store_result: ForgetStoreResult) -> dict[str, list[str]]:
    """Return the receipt outcomes a replica must apply, leaving out the ones that did not occur."""
    outcomes: dict[str, list[str]] = {}
    if store_result.redacted_source_ids:
        outcomes["redacted_source_sessions"] = store_result.redacted_source_ids
    if store_result.deleted_source_ids:
        outcomes["deleted_source_sessions"] = store_result.deleted_source_ids
    return outcomes


class ForgetPreview(BaseModel):
    """Person deletion preview for confirmation UIs."""

    person_id: str
    canonical_name: str
    deleted: dict[str, int]


class PreviewForget:
    """Return a non-mutating person-scope deletion preview."""

    def __init__(self, people: PersonReader, lifecycle: ForgetPreviewStore) -> None:
        self._people = people
        self._lifecycle = lifecycle

    def execute(self, person_id: str) -> ForgetPreview:
        person = require_active_person(self._people, person_id)
        return ForgetPreview(
            person_id=person.id,
            canonical_name=person.canonical_name,
            deleted=self._lifecycle.preview_person_forget(person.id),
        )
