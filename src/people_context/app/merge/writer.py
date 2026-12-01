"""Write merged rows into this database, full fidelity, audited as merge writes."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, cast

from pydantic import BaseModel

from people_context.app._mutation import audit_mutation, snapshot
from people_context.app.merge.plan import LocalState, local_state
from people_context.app.relationships.policy import normalize_relationship
from people_context.domain.education import Education
from people_context.domain.fact import Fact
from people_context.domain.group import Group, GroupMembership
from people_context.domain.interaction import Interaction
from people_context.domain.merge_bundle import REFERENCE_FIELDS
from people_context.domain.observation import Observation
from people_context.domain.organization import Affiliation, Organization
from people_context.domain.person import Alias, Person
from people_context.domain.relationship import Relationship
from people_context.domain.relationship_vocabulary import RelationshipType
from people_context.domain.reminder import Reminder
from people_context.domain.shared import Sensitivity, new_id, normalize_name
from people_context.domain.tenure import TenurePeriod
from people_context.domain.trait import Trait
from people_context.domain.trait_evidence import trait_evidence_key
from people_context.ports.audit_log import AuditLog
from people_context.ports.clock import Clock
from people_context.ports.evidence import TraitEvidenceLink
from people_context.ports.merge_links import LinkDecision, MergeExportReader, MergeLink

MODELS: dict[str, type[BaseModel]] = {
    "person": Person,
    "organization": Organization,
    "group": Group,
    "affiliation": Affiliation,
    "education": Education,
    "fact": Fact,
    "observation": Observation,
    "interaction": Interaction,
    "trait": Trait,
    "relationship": Relationship,
    "reminder": Reminder,
    "group_membership": GroupMembership,
}

_SENSITIVITY_ORDER = [Sensitivity.PUBLIC, Sensitivity.PERSONAL, Sensitivity.SENSITIVE, Sensitivity.RESTRICTED]


class VocabularyConflictError(Exception):
    """A relationship type means something different here than in the other database."""


@dataclass
class MergeStores:
    """Every store a merge writes through. All share one connection and one transaction."""

    links: Any
    reader: MergeExportReader
    people: Any
    records: Any
    organizations: Any
    groups: Any
    relationships: Any
    vocabulary: Any
    evidence: Any
    audit: AuditLog
    clock: Clock


class MergeWriter:
    """Create, update, and link merged rows, collecting the links to write once hashes are known."""

    def __init__(self, stores: MergeStores, peer: str) -> None:
        self._s = stores
        self.peer = peer
        self.source = f"merge:{peer}"
        self._pending: dict[tuple[str, str], MergeLink] = {}
        self.transaction_id = new_id()

    # -- links -----------------------------------------------------------

    def resolve(self, entity_type: str, foreign_id: str) -> str | None:
        """Return the local id one foreign record maps to, from links written or pending."""
        pending = self._pending.get((entity_type, foreign_id))
        if pending is not None:
            return pending.local_id if pending.decision in ("linked", "created") else None
        for link in self._s.links.links_for_peer(self.peer):
            if (
                link.entity_type == entity_type
                and link.foreign_id == foreign_id
                and link.decision in ("linked", "created")
            ):
                return link.local_id
        return None

    def link(
        self,
        entity_type: str,
        foreign_id: str,
        local_id: str | None,
        decision: str,
        remote_hash: str | None,
        rejected_local_id: str | None = None,
        *,
        origin: Mapping[str, str] | None | bool = False,
    ) -> None:
        """Record what one foreign row became. `origin` is the row's origin pointer (None when the
        sender authored it, so the sender is the origin); False means "keep what is stored"."""
        if origin is False:
            stored = next(
                (
                    known
                    for known in self._s.links.links_for_peer(self.peer)
                    if (known.entity_type, known.foreign_id) == (entity_type, foreign_id)
                    and known.decision != "distinct"
                ),
                None,
            )
            is_origin = stored.is_origin if stored is not None else False
        else:
            is_origin = origin is None
        link = MergeLink(
            self.peer,
            entity_type,
            foreign_id,
            local_id,
            cast(LinkDecision, decision),
            rejected_local_id,
            remote_hash,
            None,
            is_origin,
        )
        if decision == "distinct":
            self._s.links.upsert_link(link)
            return
        self._pending[(entity_type, foreign_id)] = link

    def link_origin(self, entity_type: str, origin: Mapping[str, str] | None, local_id: str) -> None:
        """Also remember the row under the dataset that first authored it, so chains resolve."""
        if origin and origin.get("dataset_id") not in (None, self.peer, self._s.links.dataset_id()):
            self._s.links.upsert_link(
                MergeLink(origin["dataset_id"], entity_type, origin["id"], local_id, "linked", is_origin=True)
            )

    def flush_links(self) -> None:
        """Write every pending link with the local hash of what the merge left behind."""
        if not self._pending:
            return
        hashes = self.local().hashes
        for link in self._pending.values():
            local_hash = hashes.get((link.entity_type, link.local_id)) if link.local_id else None
            self._s.links.upsert_link(
                MergeLink(
                    link.peer_dataset_id,
                    link.entity_type,
                    link.foreign_id,
                    link.local_id,
                    link.decision,
                    link.rejected_local_id,
                    link.remote_hash,
                    local_hash,
                    link.is_origin,
                )
            )
        self._pending.clear()

    def local(self) -> LocalState:
        return local_state(self._s.reader.read_merge_source(), self._s.links.forget_markers())

    # -- translation -----------------------------------------------------

    def translate(self, entity_type: str, row: Mapping[str, Any]) -> dict[str, Any] | None:
        """Return the row in local ids, or None when a reference has no local counterpart yet."""
        out = dict(row)
        for field_name, target in REFERENCE_FIELDS.get(entity_type, {}).items():
            if out.get(field_name) is None:
                continue
            local_id = self.resolve(target, out[field_name])
            if local_id is None:
                return None
            out[field_name] = local_id
        if entity_type == "interaction":
            participants = [self.resolve("person", person) for person in out["participant_ids"]]
            if any(person is None for person in participants):
                return None
            out["participant_ids"] = participants
        return out

    # -- writes ----------------------------------------------------------

    def create(self, entity_type: str, translated: Mapping[str, Any]) -> str:
        """Insert one translated row under a new local id and audit it."""
        data = {**translated, "id": new_id()}
        if entity_type == "person":
            data["is_self"] = False
            data["deleted_at"] = None
            data["aliases"] = [{**alias, "id": new_id()} for alias in data.get("aliases", [])]
        if entity_type == "relationship":
            data = self._normalized_relationship(data)
        model = MODELS[entity_type].model_validate(data)
        self._save(entity_type, model)
        self._audit("create", entity_type, model)
        return str(data["id"])

    def update(self, entity_type: str, local_id: str, translated: Mapping[str, Any]) -> None:
        """Replace one local record's content with the translated row and audit it."""
        data = {**translated, "id": local_id}
        if entity_type == "person":
            current = self._s.people.get(local_id)
            if current is None:
                return
            # A merge never renames anyone: the other side's name becomes an alias here.
            incoming = list(data.get("aliases", []))
            if normalize_name(data["canonical_name"]) != normalize_name(current.canonical_name):
                incoming.append({"value": data["canonical_name"], "kind": "other", "lang": None, "script": None})
            data["canonical_name"] = current.canonical_name
            data["is_self"] = current.is_self
            data["created_at"] = current.created_at
            data["aliases"] = _union_aliases(current.aliases, incoming)
        if entity_type == "relationship":
            data = self._normalized_relationship(data)
        current_record = (
            None
            if entity_type in ("person", "organization", "group", "group_membership")
            else (self._s.records.get_record(entity_type, local_id))
        )
        if current_record is not None and hasattr(current_record, "sensitivity") and "sensitivity" in data:
            data["sensitivity"] = _stricter(current_record.sensitivity, data["sensitivity"])
        model = MODELS[entity_type].model_validate(data)
        self._save(entity_type, model, existing=True)
        self._audit("update", entity_type, model)

    def absorb_person(self, local_id: str, remote_row: Mapping[str, Any]) -> None:
        """Link a confirmed match: add the other side's names, never rename the local person."""
        person = self._s.people.get(local_id)
        if person is None:
            return
        aliases = _union_aliases(person.aliases, list(remote_row.get("aliases", [])))
        known = {normalize_name(name) for name in person.all_names()}
        remote_name = remote_row["canonical_name"]
        if normalize_name(remote_name) not in known:
            aliases.append({"id": new_id(), "value": remote_name, "kind": "other", "lang": None, "script": None})
        if len(aliases) == len(person.aliases):
            return
        updated = person.model_copy(update={"aliases": [Alias.model_validate(a) for a in aliases]})
        updated.updated_at = self._s.clock.now()
        self._s.people.save_person(updated)
        self._audit("update", "person", updated)

    def existing_duplicate(self, entity_type: str, translated: Mapping[str, Any]) -> str | None:
        """Return a local record that already asserts this, so it is linked, not duplicated.

        An affiliation, like a relationship, is the same assertion when its role matches and its period overlaps:
        one side often records a role without the dates the other side knows. An identical row wins over an
        overlapping one; a separate, non-overlapping tenure in the same role stays its own row.
        """
        if entity_type == "affiliation":
            period = TenurePeriod.model_validate(translated["period"])
            key = (translated["person_id"], translated["org_id"], translated["role"])
            found = self._s.records.find_affiliation(*key, period)
            if found is None:
                found = next(
                    (row for row in self._s.records.list_role_affiliations(*key) if row.period.overlaps(period)),
                    None,
                )
            return found.id if found is not None else None
        if entity_type == "education":
            period = TenurePeriod.model_validate(translated["period"])
            found = self._s.records.find_education(
                translated["person_id"],
                translated["org_id"],
                translated.get("degree"),
                translated.get("field_of_study"),
                period,
            )
            return found.id if found is not None else None
        if entity_type == "relationship":
            candidate = Relationship.model_validate({**self._normalized_relationship(dict(translated)), "id": "probe"})
            for existing in self._s.relationships.list_relationships():
                if (existing.subject_id, existing.object_id, existing.type) == (
                    candidate.subject_id,
                    candidate.object_id,
                    candidate.type,
                ) and existing.period.overlaps(candidate.period):
                    return existing.id
        return None

    def ensure_vocabulary(self, relationship_type: str, bundled: list[Mapping[str, Any]]) -> None:
        """Add a custom type the other database uses, or refuse when it means something else here."""
        incoming = next((row for row in bundled if row["type"] == relationship_type), None)
        local = self._s.vocabulary.resolve(relationship_type)
        if incoming is None:
            return
        if local is None:
            rows = [incoming]
            inverse = incoming.get("inverse")
            if inverse and self._s.vocabulary.resolve(inverse) is None:
                rows.extend(row for row in bundled if row["type"] == inverse)
            self._s.vocabulary.add([RelationshipType.model_validate({**row, "synonyms": []}) for row in rows])
            return
        if local.type == incoming["type"] and (local.inverse, local.symmetric) != (
            incoming.get("inverse"),
            incoming.get("symmetric"),
        ):
            raise VocabularyConflictError(relationship_type)

    def link_evidence(self, links: list[TraitEvidenceLink]) -> None:
        """Persist and journal each citation, one audit and changelog effect per link, as `RecordTrait` does."""
        if not links:
            return
        self._s.evidence.link_trait_evidence(links)
        for link in links:
            key = {"trait_id": link.trait_id, "evidence_type": link.evidence_type, "evidence_id": link.evidence_id}
            audit_mutation(
                self._s.audit,
                self._s.clock,
                op="create",
                entity_type="trait_evidence",
                entity_id=trait_evidence_key(link.trait_id, link.evidence_type, link.evidence_id),
                payload=key,
                replay_payload={**key, "created_at": link.created_at.isoformat()},
                changed_fields=["created_at", "evidence_id", "evidence_type", "trait_id"],
                source=self.source,
                transaction_id=self.transaction_id,
            )

    # -- internals -------------------------------------------------------

    def _normalized_relationship(self, data: dict[str, Any]) -> dict[str, Any]:
        normalized = normalize_relationship(data["subject_id"], data["object_id"], data["type"], self._s.vocabulary)
        return {**data, "subject_id": normalized.subject_id, "object_id": normalized.object_id, "type": normalized.type}

    def _save(self, entity_type: str, model: BaseModel, *, existing: bool = False) -> None:
        if entity_type == "person":
            self._s.people.save_person(model)
        elif entity_type == "organization":
            self._s.organizations.save(model)
        elif entity_type == "group":
            (self._s.groups.update_group if existing else self._s.groups.save_group)(model)
        elif entity_type == "group_membership":
            (self._s.groups.update_membership if existing else self._s.groups.save_membership)(model)
        else:
            getattr(self._s.records, f"save_{entity_type}")(model)

    def _audit(self, op: str, entity_type: str, model: BaseModel) -> None:
        audit_mutation(
            self._s.audit,
            self._s.clock,
            op=op,
            entity_type=entity_type,
            entity_id=str(model.id),  # type: ignore[attr-defined]
            payload=snapshot(model),
            source=self.source,
            transaction_id=self.transaction_id,
        )


def _union_aliases(current: list[Alias], incoming: list[Mapping[str, Any]]) -> list[dict[str, Any]]:
    out = [alias.model_dump(mode="json") for alias in current]
    known = {normalize_name(alias.value) for alias in current}
    for alias in incoming:
        key = normalize_name(alias["value"])
        if key and key not in known:
            known.add(key)
            out.append({**alias, "id": new_id()})
    return out


def _stricter(a: Sensitivity | str, b: Sensitivity | str) -> Sensitivity:
    left, right = Sensitivity(a), Sensitivity(b)
    return max(left, right, key=_SENSITIVITY_ORDER.index)
