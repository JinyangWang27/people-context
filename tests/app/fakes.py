"""In-memory fake implementations of the ports (proves Liskov substitutability).

These are plain Python objects backed by dicts/lists that structurally satisfy the
PersonReader / PersonWriter / AuditLog / Clock Protocols, so use cases can be exercised
without the SQLite adapter.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from people_context.domain.education import Education
from people_context.domain.fact import Fact
from people_context.domain.group import Group, GroupKind, GroupMembership
from people_context.domain.interaction import Interaction
from people_context.domain.observation import Observation
from people_context.domain.organization import Affiliation, Organization
from people_context.domain.person import Person
from people_context.domain.relationship import Relationship
from people_context.domain.reminder import Reminder, ReminderStatus
from people_context.domain.shared import Sensitivity, normalize_name
from people_context.domain.tenure import TenurePeriod
from people_context.domain.trait import Trait
from people_context.ports.audit_log import AuditEntry
from people_context.ports.changelog import ChangelogCursor, ChangelogEntry
from people_context.ports.consolidation import (
    ConsolidationAffiliationRow,
    ConsolidationFactRow,
    ConsolidationObservationRow,
    ConsolidationTraitRow,
)
from people_context.ports.context import AffiliationRecord, EducationRecord, RelationshipRecord, TraitEvidenceRecord
from people_context.ports.curation import DeletedPersonReference, FactAssertion, NameUsage
from people_context.ports.export import ExportSnapshot
from people_context.ports.insights import RecencySignal
from people_context.ports.repository import PersonFilterOption, PersonPageQuery, SearchHit
from people_context.ports.semantic import (
    SemanticEntity,
    SemanticIndexMetadata,
    VectorSearchHit,
)
from people_context.ports.stats import StoreInventory
from people_context.ports.sync_bundle import BundleSource
from people_context.ports.timeline import TimelineEvidenceRow, TimelineRow


class FakeClock:
    """A clock returning a fixed, advanceable time."""

    def __init__(self, now: datetime | None = None) -> None:
        self._now = now or datetime(2025, 1, 1, 12, 0, 0, tzinfo=UTC)

    def now(self) -> datetime:
        return self._now

    def set(self, now: datetime) -> None:
        self._now = now


class FakeAuditLog:
    """An in-memory append-only audit log."""

    def __init__(self) -> None:
        self.entries: list[AuditEntry] = []

    def append(self, entry: AuditEntry) -> None:
        self.entries.append(entry)

    def list_entries(self, limit: int = 100) -> list[AuditEntry]:
        return list(reversed(self.entries))[:limit]


class FakePeopleRepository:
    """An in-memory `PeopleRepository` backed by a dict.

    `search_names` does containment matching with a length-ratio score by default.
    Tests can force exact hits per query via `forced_hits` to control scores precisely.
    """

    def __init__(self) -> None:
        self._people: dict[str, Person] = {}
        self.forced_hits: dict[str, list[SearchHit]] = {}

    # -- writer ------------------------------------------------------------

    def save_person(self, person: Person) -> None:
        self._people[person.id] = person

    # -- reader ------------------------------------------------------------

    def get(self, person_id: str) -> Person | None:
        return self._people.get(person_id)

    def get_self(self) -> Person | None:
        for person in self._people.values():
            if person.is_self and person.deleted_at is None:
                return person
        return None

    def list_people(self, include_deleted: bool = False, limit: int | None = None) -> list[Person]:
        people = [p for p in self._people.values() if include_deleted or p.deleted_at is None]
        people.sort(key=lambda p: (p.canonical_name, p.id))
        return people[:limit] if limit is not None else people

    def page_people(
        self, *, limit: int, after_person_id: str | None, where: PersonPageQuery | None = None
    ) -> list[Person] | None:
        where = where or PersonPageQuery()
        # The fake stores no affiliations or groups, so it cannot honour those filters.
        assert where.organization_id is None and where.group_id is None
        descending = where.sort != "name"

        def key(person: Person) -> tuple[str, str]:
            if where.sort == "name":
                return (normalize_name(person.display_name), person.id)
            stamp = person.created_at if where.sort == "created" else person.updated_at
            return (stamp.isoformat(), person.id)

        def matches(person: Person) -> bool:
            if not where.text:
                return True
            names = [normalize_name(name) for name in person.searchable_names()]
            return any(where.text in name for name in names) or where.text in (person.summary or "").lower()

        after: tuple[str, str] | None = None
        if after_person_id is not None:
            anchor = self._people.get(after_person_id)
            if anchor is None:
                return None
            after = key(anchor)
        active = sorted(
            (p for p in self._people.values() if p.deleted_at is None and matches(p)), key=key, reverse=descending
        )
        return [p for p in active if after is None or (key(p) < after if descending else key(p) > after)][:limit]

    def person_filter_options(
        self, *, include_sensitive: bool
    ) -> tuple[list[PersonFilterOption], list[PersonFilterOption]]:
        return ([], [])

    def organization_names(self, person_ids: list[str], as_of: date) -> dict[str, list[str]]:
        return {}

    def find_by_normalized_name(self, normalized: str) -> list[Person]:
        matches: list[Person] = []
        for person in self._people.values():
            if person.deleted_at is not None:
                continue
            names = {normalize_name(name) for name in person.all_names()}
            if normalized in names:
                matches.append(person)
        return matches

    def search_names(self, query: str, limit: int = 10) -> list[SearchHit]:
        if query in self.forced_hits:
            return self.forced_hits[query][:limit]

        normalized_query = normalize_name(query)
        hits: list[SearchHit] = []
        for person in self._people.values():
            if person.deleted_at is not None:
                continue
            hit = self._best_containment(person, normalized_query)
            if hit is not None:
                hits.append(hit)
        hits.sort(key=lambda h: (-h.score, h.person.canonical_name))
        return hits[:limit]

    # -- search indexer ----------------------------------------------------

    def rebuild_person_search(self) -> tuple[int, int]:
        """Report what a rebuild would index; the fake's search needs no stored index."""
        active = [person for person in self._people.values() if person.deleted_at is None]
        return len(active), sum(len(person.all_names()) for person in active)

    @staticmethod
    def _best_containment(person: Person, normalized_query: str) -> SearchHit | None:
        best: SearchHit | None = None
        candidates = [(person.canonical_name, "canonical"), *((a.value, "alias") for a in person.aliases)]
        for value, kind in candidates:
            normalized_value = normalize_name(value)
            if normalized_query and normalized_query in normalized_value:
                score = min(1.0, len(normalized_query) / len(normalized_value))
                if best is None or score > best.score:
                    best = SearchHit(person=person, score=score, matched_value=value, match_kind=kind)
        return best


class FakeContextReader:
    """In-memory context reader with the same active-record semantics as SQLite."""

    def __init__(self) -> None:
        self.relationships: list[RelationshipRecord] = []
        self.affiliations: list[AffiliationRecord] = []
        self.education: list[EducationRecord] = []
        self.facts: list[Fact] = []
        self.observations: list[Observation] = []
        self.traits: list[Trait] = []
        self.interactions: list[Interaction] = []
        self.reminders: list[Reminder] = []
        self.trait_evidence: list[TraitEvidenceRecord] = []

    def list_active_relationships(self, person_id: str, as_of: date) -> list[RelationshipRecord]:
        return [
            record
            for record in self.relationships
            if person_id in (record.relationship.subject_id, record.relationship.object_id)
            and (record.relationship.period.valid_to is None or record.relationship.period.valid_to >= as_of)
        ]

    def list_active_relationships_between(
        self, person_a_id: str, person_b_id: str, as_of: date, limit: int
    ) -> list[Relationship]:
        pair = {person_a_id, person_b_id}
        rows = [
            record.relationship
            for record in self.list_active_relationships(person_a_id, as_of)
            if {record.relationship.subject_id, record.relationship.object_id} == pair
        ]
        return sorted(rows, key=lambda relationship: relationship.id)[: limit + 1]

    def list_active_affiliations(self, person_id: str, as_of: date) -> list[AffiliationRecord]:
        return [
            record
            for record in self.affiliations
            if record.affiliation.person_id == person_id
            and (record.affiliation.period.valid_to is None or record.affiliation.period.valid_to >= as_of)
        ]

    def list_education(self, person_id: str) -> list[EducationRecord]:
        return [record for record in self.education if record.education.person_id == person_id]

    def list_facts(self, person_id: str) -> list[Fact]:
        return [record for record in self.facts if record.person_id == person_id]

    def list_observations(self, person_id: str) -> list[Observation]:
        return [record for record in self.observations if record.person_id == person_id]

    def list_traits(self, person_id: str) -> list[Trait]:
        return [record for record in self.traits if record.person_id == person_id]

    def list_interactions(self, person_id: str) -> list[Interaction]:
        return [record for record in self.interactions if person_id in record.participant_ids]

    def list_active_reminders(self, person_id: str) -> list[Reminder]:
        return [
            record
            for record in self.reminders
            if record.person_id == person_id and record.status == ReminderStatus.ACTIVE
        ]

    def list_trait_evidence(self, person_id: str) -> list[TraitEvidenceRecord]:
        traits = {trait.id for trait in self.list_traits(person_id)}
        return sorted(
            (record for record in self.trait_evidence if record.trait_id in traits),
            key=lambda record: (record.trait_id, record.evidence_type, record.evidence_id),
        )


class FakeRecencyReader:
    """In-memory RecencyReader returning pre-built stored aggregates."""

    def __init__(self, signals: list[RecencySignal] | None = None) -> None:
        self.signals = signals or []
        self.calls: list[tuple[date, str | None]] = []

    def list_recency_signals(self, *, as_of: date, category: str | None = None) -> list[RecencySignal]:
        self.calls.append((as_of, category))
        return [signal for signal in self.signals if category is None or category in signal.categories]


class FakePersonTimelineReader:
    """In-memory PersonTimelineReader returning pre-built projection rows.

    The fake reproduces the two contract details the application depends on: only rows at one of
    the requested levels (or carrying none) participate, and one row past `limit` is returned so
    the use case can report truncation without counting.
    """

    def __init__(
        self,
        rows: list[TimelineRow] | None = None,
        evidence: dict[str, list[tuple[Sensitivity | None, TimelineEvidenceRow]]] | None = None,
    ) -> None:
        self.rows = rows or []
        # Each citation is stored beside the level of the record it cites, which is what the real
        # reader filters on in SQL before the application ever sees the row.
        self.evidence = evidence or {}
        self.calls: list[tuple[str, int, tuple[Sensitivity, ...]]] = []
        self.evidence_calls: list[tuple[str, int, tuple[Sensitivity, ...]]] = []

    def list_timeline_rows(
        self,
        person_id: str,
        *,
        limit: int,
        sensitivities: tuple[Sensitivity, ...],
    ) -> list[TimelineRow]:
        self.calls.append((person_id, limit, sensitivities))
        visible = [row for row in self.rows if row.sensitivity is None or row.sensitivity in sensitivities]
        return visible[: limit + 1]

    def list_trait_evidence(
        self,
        trait_id: str,
        *,
        limit: int,
        sensitivities: tuple[Sensitivity, ...],
    ) -> list[TimelineEvidenceRow]:
        self.evidence_calls.append((trait_id, limit, sensitivities))
        disclosable = [
            row for level, row in self.evidence.get(trait_id, []) if level is not None and level in sensitivities
        ]
        return disclosable[: limit + 1]


class FakePersonConsolidationReader:
    """In-memory PersonConsolidationReader returning pre-built maintenance rows.

    The fake reproduces the two contract details the application depends on: only rows at one of the
    requested levels participate — the real reader filters in SQL, before the page is cut — and one
    row past `limit` is returned so the use case can report truncation without counting.
    """

    def __init__(
        self,
        facts: list[ConsolidationFactRow] | None = None,
        traits: list[ConsolidationTraitRow] | None = None,
        observations: list[ConsolidationObservationRow] | None = None,
        affiliations: list[ConsolidationAffiliationRow] | None = None,
        evidence: dict[str, list[tuple[Sensitivity | None, TimelineEvidenceRow]]] | None = None,
    ) -> None:
        self.facts = facts or []
        self.traits = traits or []
        self.observations = observations or []
        self.affiliations = affiliations or []
        # Each citation is stored beside the level of the record it cites, which is what the real
        # reader filters on in SQL before the application ever sees the row.
        self.evidence = evidence or {}
        self.calls: list[tuple[str, str, int, tuple[Sensitivity, ...]]] = []
        # Affiliations carry no disclosure level, so their call is recorded without one rather than
        # with an empty tuple that would read as "nothing may be disclosed".
        self.affiliation_calls: list[tuple[str, int]] = []
        self.evidence_calls: list[tuple[str, int, tuple[Sensitivity, ...]]] = []

    def list_consolidation_facts(
        self,
        person_id: str,
        *,
        limit: int,
        sensitivities: tuple[Sensitivity, ...],
    ) -> list[ConsolidationFactRow]:
        self.calls.append(("facts", person_id, limit, sensitivities))
        return [row for row in self.facts if row.sensitivity in sensitivities][: limit + 1]

    def list_consolidation_traits(
        self,
        person_id: str,
        *,
        limit: int,
        sensitivities: tuple[Sensitivity, ...],
    ) -> list[ConsolidationTraitRow]:
        self.calls.append(("traits", person_id, limit, sensitivities))
        return [row for row in self.traits if row.sensitivity in sensitivities][: limit + 1]

    def list_consolidation_observations(
        self,
        person_id: str,
        *,
        limit: int,
        sensitivities: tuple[Sensitivity, ...],
    ) -> list[ConsolidationObservationRow]:
        self.calls.append(("observations", person_id, limit, sensitivities))
        return [row for row in self.observations if row.sensitivity in sensitivities][: limit + 1]

    def list_consolidation_affiliations(
        self,
        person_id: str,
        *,
        limit: int,
    ) -> list[ConsolidationAffiliationRow]:
        """Return one row past `limit`, with no level filtering — the real read has none either."""
        self.affiliation_calls.append((person_id, limit))
        return self.affiliations[: limit + 1]

    def list_trait_evidence(
        self,
        trait_id: str,
        *,
        limit: int,
        sensitivities: tuple[Sensitivity, ...],
    ) -> list[TimelineEvidenceRow]:
        self.evidence_calls.append((trait_id, limit, sensitivities))
        disclosable = [
            row for level, row in self.evidence.get(trait_id, []) if level is not None and level in sensitivities
        ]
        return disclosable[: limit + 1]


class FakeCurationReader:
    """In-memory CurationReader returning pre-built candidate evidence."""

    def __init__(
        self,
        *,
        shared_handles: list[NameUsage] | None = None,
        shared_names: list[NameUsage] | None = None,
        conflicting_facts: list[FactAssertion] | None = None,
        deleted_references: list[DeletedPersonReference] | None = None,
        at_aliases: list[NameUsage] | None = None,
        at_canonical_names: list[NameUsage] | None = None,
        at_facts: list[FactAssertion] | None = None,
    ) -> None:
        self.at_aliases = at_aliases or []
        self.at_canonical_names = at_canonical_names or []
        self.at_facts = at_facts or []
        self.shared_handles = shared_handles or []
        self.shared_names = shared_names or []
        self.conflicting_facts = conflicting_facts or []
        self.deleted_references = deleted_references or []
        self.calls: list[str] = []

    def list_shared_handles(self) -> list[NameUsage]:
        self.calls.append("list_shared_handles")
        return list(self.shared_handles)

    def list_shared_names(self) -> list[NameUsage]:
        self.calls.append("list_shared_names")
        return list(self.shared_names)

    def list_non_handle_at_aliases(self) -> list[NameUsage]:
        self.calls.append("list_non_handle_at_aliases")
        return list(self.at_aliases)

    def list_at_canonical_names(self) -> list[NameUsage]:
        self.calls.append("list_at_canonical_names")
        return list(self.at_canonical_names)

    def list_at_facts_without_handle(self) -> list[FactAssertion]:
        self.calls.append("list_at_facts_without_handle")
        return list(self.at_facts)

    def list_conflicting_facts(self) -> list[FactAssertion]:
        self.calls.append("list_conflicting_facts")
        return list(self.conflicting_facts)

    def list_deleted_person_references(self) -> list[DeletedPersonReference]:
        self.calls.append("list_deleted_person_references")
        return list(self.deleted_references)


class FakeStatsReader:
    """In-memory StatsReader returning one pre-built aggregate inventory."""

    def __init__(self, inventory: StoreInventory | None = None) -> None:
        self.inventory = inventory or StoreInventory()
        self.calls = 0

    def read_inventory(self) -> StoreInventory:
        self.calls += 1
        return self.inventory


class FakeRecordStore:
    """In-memory RecordReader + RecordWriter for write-use-case tests."""

    def __init__(self) -> None:
        self.records: dict[tuple[str, str], Any] = {}

    def save_relationship(self, relationship: Relationship) -> None:
        self.records[("relationship", relationship.id)] = relationship

    def save_affiliation(self, affiliation: Affiliation) -> None:
        self.records[("affiliation", affiliation.id)] = affiliation

    def find_affiliation(self, person_id: str, org_id: str, role: str, period: TenurePeriod) -> Affiliation | None:
        matches = [
            record
            for (kind, _), record in self.records.items()
            if kind == "affiliation"
            and (record.person_id, record.org_id, record.role, record.period) == (person_id, org_id, role, period)
        ]
        return min(matches, key=lambda record: (record.created_at, record.id), default=None)

    def list_role_affiliations(self, person_id: str, org_id: str, role: str) -> list[Affiliation]:
        matches = [
            record
            for (kind, _), record in self.records.items()
            if kind == "affiliation" and (record.person_id, record.org_id, record.role) == (person_id, org_id, role)
        ]
        return sorted(matches, key=lambda record: (record.created_at, record.id))

    def save_education(self, education: Education) -> None:
        self.records[("education", education.id)] = education

    def find_education(
        self,
        person_id: str,
        org_id: str,
        degree: str | None,
        field_of_study: str | None,
        period: TenurePeriod,
    ) -> Education | None:
        claim = (person_id, org_id, degree, field_of_study, period)
        matches = [
            record
            for (kind, _), record in self.records.items()
            if kind == "education"
            and (record.person_id, record.org_id, record.degree, record.field_of_study, record.period) == claim
        ]
        return min(matches, key=lambda record: (record.created_at, record.id), default=None)

    def save_fact(self, fact: Fact) -> None:
        self.records[("fact", fact.id)] = fact

    def save_observation(self, observation: Observation) -> None:
        self.records[("observation", observation.id)] = observation

    def save_trait(self, trait: Trait) -> None:
        self.records[("trait", trait.id)] = trait

    def save_interaction(self, interaction: Interaction) -> None:
        self.records[("interaction", interaction.id)] = interaction

    def save_reminder(self, reminder: Reminder) -> None:
        self.records[("reminder", reminder.id)] = reminder

    def get_record(self, entity_type: str, entity_id: str) -> Any | None:
        return self.records.get((entity_type, entity_id))

    def update_record_fields(self, entity_type: str, entity_id: str, fields: dict[str, Any]) -> Any | None:
        current = self.get_record(entity_type, entity_id)
        if current is None:
            return None
        data = current.model_dump()
        if "valid_from" in fields or "valid_to" in fields:
            period = current.period.model_dump()
            period.update({key: value for key, value in fields.items() if key in ("valid_from", "valid_to")})
            data["period"] = period
        data.update({key: value for key, value in fields.items() if key not in ("valid_from", "valid_to")})
        updated = type(current).model_validate(data)
        self.records[(entity_type, entity_id)] = updated
        return updated

    def list_reminders(
        self,
        person_id: str | None = None,
        due_before: datetime | None = None,
        status: ReminderStatus | None = ReminderStatus.ACTIVE,
    ) -> list[Reminder]:
        reminders = [record for (entity_type, _), record in self.records.items() if entity_type == "reminder"]
        reminders = [
            reminder
            for reminder in reminders
            if (person_id is None or reminder.person_id == person_id)
            and (
                due_before is None
                or (reminder.due_at is not None and reminder.due_at <= due_before)
                or (reminder.due_at is None and reminder.kind.value == "communication_note")
            )
            and (status is None or reminder.status == status)
        ]
        # SQLite stores `due_at` as ISO text and orders it as text, so the fake compares the
        # same spelling. Comparing the values as datetimes instead would raise as soon as a
        # store holds both a naive and an aware timestamp, which the write contract allows.
        return sorted(
            reminders,
            key=lambda reminder: (
                reminder.due_at is None,
                "" if reminder.due_at is None else reminder.due_at.isoformat(),
                reminder.id,
            ),
        )


class FakeGroupStore:
    """In-memory `GroupStore` sharing a `FakeRecordStore`, so correction and closure see its rows.

    Reads copy the adapter contract: disclosure is applied before the limit, a membership is
    visible only with its group, and one row past `limit` is returned.
    """

    def __init__(self, records: FakeRecordStore) -> None:
        self.records = records

    def save_group(self, group: Group) -> None:
        self.records.records[("group", group.id)] = group

    def save_membership(self, membership: GroupMembership) -> None:
        self.records.records[("group_membership", membership.id)] = membership

    def _all(self, entity_type: str) -> list[Any]:
        return [record for (kind, _), record in self.records.records.items() if kind == entity_type]

    def find_groups(
        self,
        *,
        name: str | None,
        kind: GroupKind | None,
        limit: int,
        sensitivities: tuple[Sensitivity, ...],
    ) -> list[Group]:
        rows = [
            group
            for group in self._all("group")
            if group.sensitivity in sensitivities
            and (name is None or normalize_name(name) in normalize_name(group.name))
            and (kind is None or group.kind == kind)
        ]
        return sorted(rows, key=lambda group: (normalize_name(group.name), group.id))[: limit + 1]

    def _visible(self, membership: GroupMembership, sensitivities: tuple[Sensitivity, ...]) -> bool:
        group = self.records.get_record("group", membership.group_id)
        return membership.sensitivity in sensitivities and group is not None and group.sensitivity in sensitivities

    @staticmethod
    def _order(membership: GroupMembership) -> tuple[bool, str, str]:
        start = membership.period.valid_from
        return (start is None, start.isoformat() if start else "", membership.id)

    def list_group_memberships(
        self, group_id: str, *, limit: int, sensitivities: tuple[Sensitivity, ...]
    ) -> list[GroupMembership]:
        rows = [m for m in self._all("group_membership") if m.group_id == group_id and self._visible(m, sensitivities)]
        return sorted(rows, key=self._order)[: limit + 1]

    def list_person_memberships(
        self, person_id: str, *, limit: int, sensitivities: tuple[Sensitivity, ...]
    ) -> list[tuple[GroupMembership, Group]]:
        rows = [
            m for m in self._all("group_membership") if m.person_id == person_id and self._visible(m, sensitivities)
        ]
        return [(m, self.records.get_record("group", m.group_id)) for m in sorted(rows, key=self._order)[: limit + 1]]


class FakeOrganizationStore:
    """In-memory organization store."""

    def __init__(self) -> None:
        self.organizations: dict[str, Organization] = {}

    def get(self, org_id: str) -> Organization | None:
        return self.organizations.get(org_id)

    def get_by_normalized_name(self, normalized_name: str) -> Organization | None:
        return next(
            (org for org in self.organizations.values() if normalize_name(org.name) == normalized_name),
            None,
        )

    def save(self, organization: Organization) -> None:
        self.organizations[organization.id] = organization


class FakePreferencesStore:
    """In-memory string preference store."""

    def __init__(self) -> None:
        self.values: dict[str, str] = {}

    def get(self, key: str) -> str | None:
        return self.values.get(key)

    def set(self, key: str, value: str) -> None:
        self.values[key] = value


class FakeEmbeddingProvider:
    """Deterministic embedding provider with call tracking."""

    def __init__(self, model_id: str = "test/model", dimension: int = 3) -> None:
        self.model_id = model_id
        self.dimension = dimension
        self.calls: list[list[str]] = []

    def embed(self, texts: list[str]) -> list[list[float]]:
        self.calls.append(texts)
        return [[float(len(text)), *([0.0] * (self.dimension - 1))] for text in texts]


class FakeVectorIndex:
    """In-memory vector port with controlled search results."""

    def __init__(self) -> None:
        self.vectors: dict[str, tuple[str, list[float]]] = {}
        self.search_hits: dict[str, list[VectorSearchHit]] = {}

    def upsert(self, kind: str, entity_id: str, vector: list[float]) -> None:
        self.vectors[entity_id] = (kind, vector)

    def delete(self, entity_id: str) -> None:
        self.vectors.pop(entity_id, None)

    def search(self, kind: str, vector: list[float], limit: int) -> list[VectorSearchHit]:
        return self.search_hits.get(kind, [])[:limit]


class FakeSemanticMetadataReader:
    """Configurable semantic metadata port."""

    def __init__(self, metadata: SemanticIndexMetadata | None = None) -> None:
        self.metadata = metadata

    def get_metadata(self) -> SemanticIndexMetadata | None:
        return self.metadata


class FakeSemanticEntityReader:
    """In-memory safe semantic hydration port."""

    def __init__(self) -> None:
        self.entities: dict[tuple[str, str], SemanticEntity] = {}

    def get_semantic_entity(self, kind: str, entity_id: str) -> SemanticEntity | None:
        return self.entities.get((kind, entity_id))


class FakeBundleReader:
    """A bundle read port returning one fixed, pre-built snapshot."""

    def __init__(self, source: BundleSource) -> None:
        self.source = source
        self.calls = 0

    def read_bundle(self) -> BundleSource:
        self.calls += 1
        return self.source


class FakeExportReader:
    """An export read port returning one fixed portable snapshot."""

    def __init__(self, snapshot: ExportSnapshot) -> None:
        self.snapshot = snapshot
        self.calls = 0

    def read_export(self) -> ExportSnapshot:
        self.calls += 1
        return self.snapshot


class FakeChangelog:
    """An in-memory Changelog holding entries in arbitrary insertion order.

    Ordering is applied on read from the stored comparison keys, exactly as the SQLite
    adapter does, so a use case cannot pass by accidentally depending on append order.
    """

    def __init__(self, entries: list[ChangelogEntry] | None = None) -> None:
        self.entries: list[ChangelogEntry] = list(entries or [])
        self.after_calls: list[tuple[ChangelogCursor | None, int]] = []

    def append(self, entry: ChangelogEntry) -> None:
        self.entries.append(entry)

    def list_entries(self, limit: int | None = 100, entity_id: str | None = None) -> list[ChangelogEntry]:
        selected = [entry for entry in self.entries if entity_id is None or entry.entity_id == entity_id]
        selected.sort(key=ChangelogEntry.comparison_key, reverse=True)
        return selected if limit is None else selected[:limit]

    def list_entries_after(self, cursor: ChangelogCursor | None, limit: int = 100) -> list[ChangelogEntry]:
        self.after_calls.append((cursor, limit))
        selected = sorted(self.entries, key=ChangelogEntry.comparison_key)
        if cursor is not None:
            selected = [entry for entry in selected if entry.comparison_key() > cursor]
        return selected[:limit]


class FakeSleeper:
    """A sleeper that records every pause and can stop an unbounded tail.

    Raising after a fixed number of pauses is how a test ends a stream that would
    otherwise poll forever, without a real delay or a subprocess to kill.
    """

    class Stopped(Exception):
        """Raised in place of the pause that exceeds `stop_after`."""

    def __init__(self, stop_after: int | None = None) -> None:
        self.stop_after = stop_after
        self.pauses: list[float] = []

    def sleep(self, seconds: float) -> None:
        if self.stop_after is not None and len(self.pauses) >= self.stop_after:
            raise FakeSleeper.Stopped
        self.pauses.append(seconds)
