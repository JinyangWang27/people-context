"""Source import orchestration, review, amendment, withdrawal, and selective commit."""

from __future__ import annotations

import json
from dataclasses import replace
from typing import Any, Final

from people_context.app._mutation import (
    OrganizationNotFoundError,
    audit_mutation,
    transactional,
    unit_of_work_for,
)
from people_context.app.groups.commands import (
    AddGroupMembership,
    AddGroupMembershipInput,
    CreateGroup,
    CreateGroupInput,
)
from people_context.app.imports.amendment import (
    BatchEdit,
    batch_digest,
    project_match_candidates,
    project_possible_matches,
    require_unchanged_batch,
    validate_batch_edit,
)
from people_context.app.imports.identity import (
    MatchDisposition,
    candidate_identity_tokens,
    match_person_candidate,
)
from people_context.app.imports.limits import (
    CLI_IMPORT_BUDGET,
    STAGED_PAYLOAD_TOO_LARGE,
    UNBOUNDED_IMPORT_BUDGET,
    ImportBudget,
    resource_limit_error,
)
from people_context.app.imports.models import (
    MAX_MATCH_CANDIDATE_NAME_CHARS,
    MAX_MATCH_CANDIDATES,
    MAX_POSSIBLE_MATCHES,
    CommitImportResult,
    ImportBatchResult,
    ImportPipelineError,
    ImportReviewResult,
    ImportReviewRow,
    MatchCandidate,
)
from people_context.app.imports.sources import (
    build_source_claim,
    candidate_mapping_snapshot,
    source_session_snapshot,
)
from people_context.app.imports.staging import CandidateStager
from people_context.app.people.remember import AliasInput, RememberPerson, RememberPersonInput
from people_context.app.records.affiliations import SetAffiliation, SetAffiliationInput
from people_context.app.records.education import RecordEducation, RecordEducationInput
from people_context.app.records.facts import RecordFact, RecordFactInput
from people_context.app.records.interactions import RecordInteraction, RecordInteractionInput
from people_context.app.records.observations import RecordObservation, RecordObservationInput
from people_context.app.records.trait_evidence import TraitEvidenceError, resolve_trait_evidence
from people_context.app.records.traits import RecordTrait, RecordTraitInput
from people_context.app.relationships.commands import SetRelationship, SetRelationshipInput
from people_context.domain.group import TemporalBasis
from people_context.domain.import_provenance import (
    STAGING_STATUS_PENDING,
    STAGING_STATUS_REJECTED,
)
from people_context.domain.person import AliasKind, is_email_shaped, kind_for_name
from people_context.domain.shared import new_id, normalize_name
from people_context.domain.trait_evidence import TRAIT_EVIDENCE_TYPES
from people_context.ports.audit_log import AuditLog
from people_context.ports.clock import Clock
from people_context.ports.evidence import EvidenceReference, TraitEvidenceReader
from people_context.ports.imports import (
    ExtractedImport,
    ImportExtractor,
    ImportStagingStore,
    StableSourceExtractor,
    StagedImportRow,
)
from people_context.ports.records import RecordReader
from people_context.ports.repository import PersonReader
from people_context.ports.sources import (
    DISPOSITION_ENTITY,
    STATUS_COMMITTED,
    STATUS_PARTIALLY_COMMITTED,
    STATUS_STAGED,
    STATUS_WITHDRAWN,
    CandidateMappingRow,
    ImportSourceStore,
    SourceSessionClaim,
    SourceSessionRow,
)

#: Candidate types that commit against exactly one batch-local person.
_PERSON_SCOPED_TYPES = ("affiliation", "education", "fact", "observation", "trait")


class ImportContent:
    """Extract a source, match existing people, and stage candidate JSON atomically."""

    def __init__(
        self,
        people: PersonReader,
        extractor: ImportExtractor,
        staging: ImportStagingStore,
        clock: Clock,
        candidate_stager: CandidateStager | None = None,
        stable_extractor: StableSourceExtractor | None = None,
    ) -> None:
        self._people = people
        self._extractor = extractor
        self._stable_extractor = stable_extractor
        self._candidate_stager = candidate_stager or CandidateStager(people, staging, clock)

    def execute(
        self,
        source_type: str,
        content: str | None = None,
        path: str | None = None,
        self_sender: str | None = None,
        budget: ImportBudget | None = None,
        *,
        label: str | None = None,
        external_source_id: str | None = None,
        forced: bool = False,
    ) -> ImportBatchResult:
        """Stage header-derived people followed by interaction candidates.

        ``self_sender`` is an optional explicit label — such as ``You`` or a bare phone number —
        for sources that identify the user by display label rather than by address.

        ``budget`` is the calling boundary's resource ceiling and defaults to the released
        unbounded contract. When one is supplied it bounds the source read and the staged
        batch alike, so an over-budget import fails before it reaches durable staging.

        A ``path`` import is source-tracked when a verifying extractor is wired: it is read as one
        stable snapshot, given a receipt keyed on that snapshot and the extraction configuration,
        and refused as a duplicate rather than staged twice. ``forced`` is the explicit escape
        hatch for intentional reprocessing of exactly that claim — it creates a distinct
        processing session and never weakens the default uniqueness rule.

        Inline ``content`` has no source artifact to identify, so it stays untracked and behaves
        exactly as it did before source receipts existed. Supplying both remains the refusal it
        always was: source tracking narrows what a path import promises, never what one accepts.
        """
        limits = budget or UNBOUNDED_IMPORT_BUDGET
        source = f"import/{source_type}"
        self_addresses, self_names = self._self_identity()
        extracted, claim = self._extract(
            source_type,
            content=content,
            path=path,
            self_addresses=self_addresses,
            self_names=self_names,
            self_sender=self_sender,
            limits=limits,
            label=label,
            external_source_id=external_source_id,
            forced=forced,
        )
        if not extracted.people and not extracted.interactions and not extracted.candidates:
            raise ImportPipelineError(
                "no_candidates",
                "source contains no external import candidates",
                skipped_cards=extracted.skipped_cards,
            )
        candidates = list(extracted.candidates)
        if not candidates:
            for candidate in extracted.people:
                aliases = [{"value": candidate.email, "kind": AliasKind.HANDLE.value}]
                aliases.extend({"value": name, "kind": AliasKind.OTHER.value} for name in candidate.alternate_names)
                candidates.append(
                    {
                        "type": "person",
                        "ref": candidate.email,
                        "name": candidate.name,
                        "aliases": aliases,
                        "message_id": candidate.message_id,
                        "date": candidate.date,
                    }
                )
            candidates.extend(
                {
                    "type": "interaction",
                    "summary": "Email correspondence",
                    "participant_refs": candidate.participant_emails,
                    "channel": "email",
                    "message_id": candidate.message_id,
                    "date": candidate.occurred_at,
                }
                for candidate in extracted.interactions
            )
        return self._candidate_stager.execute(
            source,
            candidates,
            skipped_message_ids=extracted.skipped_message_ids,
            skipped_without_id=extracted.skipped_without_id,
            skipped_cards=extracted.skipped_cards,
            budget=limits,
            claim=claim,
        )

    def _extract(
        self,
        source_type: str,
        *,
        content: str | None,
        path: str | None,
        self_addresses: set[str],
        self_names: set[str],
        self_sender: str | None,
        limits: ImportBudget,
        label: str | None,
        external_source_id: str | None,
        forced: bool,
    ) -> tuple[ExtractedImport, SourceSessionClaim | None]:
        """Extract the source, returning the receipt claim its snapshot supports.

        The digest and the candidates come out of the same verified pass, so the claim can never
        describe bytes other than the ones these candidates were parsed from. Nothing durable is
        written here: an extraction that could not be pinned to a stable snapshot raises before
        any receipt, batch, or candidate row exists.

        A request carrying inline content *and* a path is not a path import, so it never reaches
        the stable route. The released contract is exactly one input, and the source adapters own
        that rule and its `invalid_source` refusal; sending an ill-formed request down the ordinary
        route lets the layer that owns the rule refuse it with the message it always did. Choosing
        the path here instead would silently discard the caller's content and then persist a claim
        for a file they may not have meant to import at all.
        """
        if path is None or content is not None or self._stable_extractor is None:
            extracted = self._extractor.extract(
                source_type,
                content=content,
                path=path,
                self_addresses=self_addresses,
                self_names=self_names,
                self_sender=self_sender,
                max_source_bytes=limits.max_source_bytes,
                max_candidates=limits.max_candidates,
                max_retained_parse_records=limits.max_retained_parse_records,
            )
            return extracted, None
        identity = self._stable_extractor.extraction_identity(
            source_type,
            self_addresses=self_addresses,
            self_names=self_names,
            self_sender=self_sender,
        )
        stable = self._stable_extractor.extract_stable(
            source_type,
            path=path,
            self_addresses=self_addresses,
            self_names=self_names,
            self_sender=self_sender,
            max_source_bytes=limits.max_source_bytes,
            max_candidates=limits.max_candidates,
            max_retained_parse_records=limits.max_retained_parse_records,
        )
        claim = build_source_claim(
            source_kind=source_type,
            content_digest=stable.content_digest,
            extraction_fingerprint=identity.fingerprint,
            extraction_contract_revision=identity.contract_revision,
            label=label,
            external_source_id=external_source_id,
            forced=forced,
        )
        return stable.extracted, claim

    def _self_identity(self) -> tuple[set[str], set[str]]:
        """Return the self person's handle aliases and normalized canonical name plus alias values."""
        person = self._people.get_self()
        if person is None:
            return set(), set()
        addresses = {alias.value for alias in person.aliases if alias.kind == AliasKind.HANDLE}
        values = {person.canonical_name, *(alias.value for alias in person.aliases)}
        names = {normalized for value in values if (normalized := normalize_name(value))}
        return addresses, names


#: Bytes one projected `match_candidates` entry is charged before any name is read.
#:
#: Charging a worst case up front is the point: the refusal has to come before the reads it
#: prevents, so an oversized ambiguous batch is refused like any other rather than rendered row by
#: row first. The three parts are stated separately because they are three different arguments.
_MATCH_CANDIDATE_WORST_CASE_BYTES: Final = (
    # The cut canonical name, at UTF-8's worst case: a cap in characters says nothing about bytes.
    (MAX_MATCH_CANDIDATE_NAME_CHARS * 4)
    # The person id, held to the same character bound. Ids this installation mints are short, and
    # a restored one is format-opaque, so the name's bound is the honest allowance for it too.
    + MAX_MATCH_CANDIDATE_NAME_CHARS
    # The JSON around the three fields.
    + 64
)


class ReviewImport:
    """Return review-safe rows for one known staging batch, plus what acting on it needs.

    Two things are computed here and never stored. `batch_digest` is a fingerprint of the rows as
    shown, so a caller that acts on this view can be told if the batch moved underneath it.
    `match_candidates` names the existing people an ambiguous person row could be, because "it is
    the Priya Sharma at Acme, not the other one" is a decision a reviewer cannot express through
    the candidate's own name and handles.

    Both are projections of state other things own — the staging rows, and the person table — so
    neither is written back, and the digest deliberately excludes the projection: an unrelated
    merge elsewhere must not invalidate a decision the reviewer just made.

    The person reader is optional for the same reason the source store is optional at commit:
    without one, this returns exactly what it returned before the projection existed. A caller
    that cannot read people cannot be handed a list of them, and inventing an empty one would say
    "no existing person matches" about a row that is ambiguous precisely because several do.

    The budget is the caller's, and it defaults to unbounded. `review_import` shipped with an
    unbounded read contract, and one instance of this use case serves both the MCP tools and the
    `pctx import` group, so a ceiling wired in here would silently narrow the released one. The
    CLI passes its own budget per call instead, beside the preflight it already runs.

    `possible_matches` is opt-in per call for the same reason: it is an additive MCP field, and the
    CLI review document, whose edited round trip is byte-bounded against what it rendered, does not
    carry it.
    """

    def __init__(
        self,
        staging: ImportStagingStore,
        people: PersonReader | None = None,
        budget: ImportBudget = UNBOUNDED_IMPORT_BUDGET,
    ) -> None:
        self._staging = staging
        self._people = people
        self._budget = budget

    def execute(
        self,
        batch_id: str,
        *,
        budget: ImportBudget | None = None,
        suggest_possible_matches: bool = False,
    ) -> ImportReviewResult:
        limits = budget or self._budget
        rows = self._staging.list_batch(batch_id)
        if not rows:
            raise ImportPipelineError("batch_not_found", f"import batch not found: {batch_id}", batch_id=batch_id)
        # Ordinals are only usable if the next read assigns the same ones, so the order is stated
        # here rather than inherited from whatever order a store happens to return.
        ordered = sorted(rows, key=lambda row: (row.created_at, row.id))
        ambiguous = [row for row in rows if _is_ambiguous_person(row.candidate)]
        unmatched = [row for row in rows if suggest_possible_matches and _is_unmatched_pending_person(row)]
        stored = _payload_bytes(rows)
        entries = len(ambiguous) * MAX_MATCH_CANDIDATES + len(unmatched) * MAX_POSSIBLE_MATCHES
        self._charge_worst_case(batch_id, stored, entries, limits)
        people = self._people
        projections = (
            {row.id: project_match_candidates(people, row.candidate) for row in ambiguous} if people is not None else {}
        )
        possible = (
            {row.id: project_possible_matches(people, row.candidate) for row in unmatched} if people is not None else {}
        )
        # Rows with no possible match carry no field at all, so a batch of new people costs nothing.
        possible = {row_id: page for row_id, page in possible.items() if page[0]}
        self._charge_projected(batch_id, stored, [*projections.values(), *possible.values()], limits)
        return ImportReviewResult(
            batch_id=batch_id,
            batch_digest=batch_digest(rows),
            candidates=[
                _review_row(
                    row,
                    ordinal,
                    projections.get(row.id),
                    possible.get(row.id),
                    name_is_email=suggest_possible_matches
                    and _is_unmatched_pending_person(row)
                    and is_email_shaped(str(row.candidate.get("name", ""))),
                )
                for ordinal, row in enumerate(ordered, start=1)
            ],
        )

    def _charge_worst_case(self, batch_id: str, stored: int, entries: int, limits: ImportBudget) -> None:
        """Refuse an ambiguous batch too large to render, before reading a single name.

        This is the cheap guard: it bounds the reads the projection is about to do, so a batch
        with a great many ambiguous rows is refused rather than paged through first. It cannot be
        the only guard, because what it charges per entry is an allowance rather than a
        measurement — see `_charge_projected`.
        """
        limit = limits.max_staged_payload_bytes
        if limit is None or self._people is None:
            return
        projected = entries * _MATCH_CANDIDATE_WORST_CASE_BYTES
        if stored + projected > limit:
            raise _oversized_review(batch_id, limit)

    def _charge_projected(
        self,
        batch_id: str,
        stored: int,
        projections: list[tuple[list[dict[str, Any]], bool]],
        limits: ImportBudget,
    ) -> None:
        """Refuse the batch again once the projection's real size is known.

        A person id has no length bound anywhere: the bundle's `Identifier` accepts any non-blank
        string, so a restored person can carry one far larger than the allowance charged above,
        and the projection renders it whole because a truncated id would select nobody. Measuring
        what was actually read is what keeps the ceiling a ceiling. The read itself was already
        bounded — ten entries per ambiguous row — so this is a second check, not a second read.
        """
        limit = limits.max_staged_payload_bytes
        if limit is None or not projections:
            return
        projected = sum(
            len(json.dumps(entries, ensure_ascii=False).encode("utf-8")) for entries, _truncated in projections
        )
        if stored + projected > limit:
            raise _oversized_review(batch_id, limit)


def _payload_bytes(rows: list[StagedImportRow]) -> int:
    """Measure a batch the way the store measures it: staged source plus candidate JSON."""
    return sum(
        len(row.source.encode("utf-8")) + len(json.dumps(row.candidate, ensure_ascii=False).encode("utf-8"))
        for row in rows
    )


def _oversized_review(batch_id: str, limit: int) -> ImportPipelineError:
    return resource_limit_error(
        STAGED_PAYLOAD_TOO_LARGE,
        f"import batch exceeds the {limit} byte reviewable payload this command can read",
        batch_id=batch_id,
        limit=limit,
    )


def _is_ambiguous_person(candidate: dict[str, Any]) -> bool:
    """Whether this row is the one case a reviewer is owed an identity decision on."""
    return candidate.get("type") == "person" and candidate.get("match_disposition") == MatchDisposition.AMBIGUOUS.value


def _is_unmatched_pending_person(row: StagedImportRow) -> bool:
    """Whether this row would commit as a new person, so a possible duplicate is worth showing."""
    return (
        row.status == STAGING_STATUS_PENDING
        and row.candidate.get("type") == "person"
        and not row.candidate.get("matched_person_id")
        and row.candidate.get("match_disposition") != MatchDisposition.AMBIGUOUS.value
    )


def _review_row(
    row: StagedImportRow,
    ordinal: int,
    projection: tuple[list[dict[str, Any]], bool] | None,
    possible: tuple[list[dict[str, Any]], bool] | None = None,
    *,
    name_is_email: bool = False,
) -> ImportReviewRow:
    """Project one staging row for review, attaching its match options only where one is owed."""
    review = ImportReviewRow(id=row.id, source=row.source, status=row.status, candidate=row.candidate, ordinal=ordinal)
    if projection is not None:
        entries, truncated = projection
        review.match_candidates = [MatchCandidate.model_validate(entry) for entry in entries]
        review.match_candidates_truncated = truncated
    if possible is not None:
        entries, truncated = possible
        review.possible_matches = [MatchCandidate.model_validate(entry) for entry in entries]
        review.possible_matches_truncated = truncated
    if name_is_email:
        review.name_is_email = True
    return review


class _BatchEditor:
    """Shared plumbing for the two verbs that edit a staged batch in place.

    Amendment and withdrawal differ in what they write and in whether they can move durable
    state; everything before that is the same work in the same order. Both read the batch, check
    it is the batch the caller was shown, validate the whole result rather than the changed row,
    and write inside one transaction that took the write lock before it read — because a deferred
    `BEGIN` would let another writer act between the read and the decision based on it.

    Neither audits the staging rows it touches. Nothing has been asserted about anybody until
    commit, which is the same reason staging a candidate never wrote an audit entry either.
    """

    def __init__(
        self,
        staging: ImportStagingStore,
        review: ReviewImport,
        people: PersonReader,
        sources: ImportSourceStore | None = None,
        audit: AuditLog | None = None,
        clock: Clock | None = None,
        budget: ImportBudget = CLI_IMPORT_BUDGET,
        merge: Any = None,
    ) -> None:
        self._staging = staging
        self._review = review
        self._people = people
        self._sources = sources
        self._audit = audit
        self._clock = clock
        self._budget = budget
        # A merge batch's rows are decided by the merge committer, not by the candidate rules.
        self._merge = merge
        # The source store's boundary reserves the write lock, for exactly the reason this needs
        # one: it reads state and then acts on what it read.
        self._uow = unit_of_work_for(sources, staging, audit)

    def _load(self, batch_id: str) -> tuple[list[StagedImportRow], SourceSessionRow | None]:
        rows = self._staging.list_batch(batch_id)
        if not rows:
            raise ImportPipelineError("batch_not_found", f"import batch not found: {batch_id}", batch_id=batch_id)
        session = self._sources.session_for_batch(batch_id) if self._sources is not None else None
        return rows, session

    def _validate(
        self,
        rows: list[StagedImportRow],
        edit: BatchEdit,
        session: SourceSessionRow | None,
        expected_batch_digest: str | None,
    ) -> Any:
        require_unchanged_batch(rows, expected_batch_digest)
        return validate_batch_edit(
            rows,
            edit,
            people=self._people,
            tracked=session is not None,
            budget=self._budget,
        )

    def _settle_receipt(
        self,
        session: SourceSessionRow,
        rows: list[StagedImportRow],
        withdrawn: list[str],
    ) -> None:
        """Advance the receipt to what this batch now means, journalling any change.

        An unchanged status writes nothing, so withdrawing one row out of many is as silent as it
        should be. A withdrawal that empties the batch is not: the receipt becomes `committed` if
        anything was committed and terminal `withdrawn` if nothing was, and either is a durable
        transition a peer replaying this database has to see.
        """
        if self._sources is None or self._audit is None or self._clock is None:
            return
        status = _session_status(rows, rejected=withdrawn)
        if status == session.status:
            return
        self._sources.set_session_status(session.id, status)
        audit_mutation(
            self._audit,
            self._clock,
            op="update",
            entity_type="import_source_session",
            entity_id=session.id,
            payload={"status": status},
            replay_payload=source_session_snapshot(replace(session, status=status)),
            changed_fields=["status"],
            source="import",
        )


class AmendStagedCandidate(_BatchEditor):
    """Correct one staged candidate in place, under every rule staging applied to it.

    Editing is amendment on the existing row, not a new revision: the row keeps its id, its batch,
    its receipt, and its position in the batch's staging order, so an id printed before an
    amendment still selects the same candidate after one. There is no amendment history, because
    storing one would make review state durable state — and what survives review is the committed
    record, whose history the changelog already owns.
    """

    @transactional
    def execute(
        self,
        batch_id: str,
        candidate_id: str,
        patch: dict[str, Any],
        *,
        expected_batch_digest: str | None = None,
    ) -> ImportReviewResult:
        rows, session = self._load(batch_id)
        if self._merge is not None and _is_merge_session(session):
            require_unchanged_batch(rows, expected_batch_digest)
            target = next((row for row in rows if row.id == candidate_id), None)
            if target is None:
                raise ImportPipelineError(
                    "candidate_not_in_batch", "candidate does not belong to batch", candidate_ids=[candidate_id]
                )
            self._staging.update_candidate(candidate_id, self._merge.amend(target, patch))
            return self._review.execute(batch_id, budget=self._budget)
        validated = self._validate(rows, BatchEdit(amendments={candidate_id: patch}), session, expected_batch_digest)
        for amended_id, candidate in validated.amended.items():
            self._staging.update_candidate(amended_id, candidate)
        return self._review.execute(batch_id, budget=self._budget)


class WithdrawStagedCandidates(_BatchEditor):
    """Drop staged candidates from consideration without deleting what was dropped.

    A withdrawn row moves to `rejected`, stays in its batch, keeps being listed by review, and is
    never committed. It is deliberately not deleted: a reviewer who cannot see what they dropped
    cannot check that they dropped the right thing, and its still-pending dependents keep
    referring to it.

    A withdrawal is the one review verb that can change durable state. When it takes the last
    pending row off a source-tracked batch, the receipt no longer means what it meant, so the
    receipt is recomputed in the same transaction and journalled through the ordinary mutation
    seam — exactly as commit journals the transitions it makes.
    """

    @transactional
    def execute(
        self,
        batch_id: str,
        candidate_ids: list[str],
        *,
        expected_batch_digest: str | None = None,
    ) -> ImportReviewResult:
        withdrawn = list(dict.fromkeys(candidate_ids))
        if not withdrawn:
            raise ImportPipelineError(
                "invalid_candidates",
                "name at least one candidate to withdraw",
                batch_id=batch_id,
            )
        rows, session = self._load(batch_id)
        self._validate(rows, BatchEdit(amendments={}, withdrawals=tuple(withdrawn)), session, expected_batch_digest)
        self._staging.mark_status(withdrawn, STAGING_STATUS_REJECTED)
        if self._merge is not None and _is_merge_session(session):
            wanted = set(withdrawn)
            withdrawn.extend(
                self._merge.decline([row for row in rows if row.id in wanted and row.status == STAGING_STATUS_PENDING])
            )
        if session is not None:
            self._settle_receipt(session, rows, withdrawn)
        return self._review.execute(batch_id, budget=self._budget)


class ApplyReviewEdits(_BatchEditor):
    """Apply every edit an operator made to one rendered review document, or none of them.

    Calling amend and withdraw row by row cannot keep the all-or-nothing promise an edited
    document makes: each would commit its own transaction before a later row's refusal was found.
    This validates every amendment and withdrawal against the batch as it would stand after all
    of them, then writes them inside one unit of work that took the write lock before it read.

    The digest is required rather than optional. A document is by definition a view rendered
    earlier, so there is always a stale view to be refused.
    """

    @transactional
    def execute(
        self,
        batch_id: str,
        amendments: dict[str, dict[str, Any]],
        withdrawals: list[str],
        *,
        expected_batch_digest: str,
    ) -> ImportReviewResult:
        withdrawn = list(dict.fromkeys(withdrawals))
        rows, session = self._load(batch_id)
        validated = self._validate(
            rows, BatchEdit(amendments=amendments, withdrawals=tuple(withdrawn)), session, expected_batch_digest
        )
        for amended_id, candidate in validated.amended.items():
            self._staging.update_candidate(amended_id, candidate)
        if withdrawn:
            self._staging.mark_status(withdrawn, STAGING_STATUS_REJECTED)
            if session is not None:
                self._settle_receipt(session, rows, withdrawn)
        return self._review.execute(batch_id, budget=self._budget)


class CommitImport:
    """Commit accepted people first, then every accepted candidate whose people resolved.

    Each candidate type is written through the use case that already owns it, so an imported
    record is indistinguishable from a directly recorded one: the same validation, the same
    provenance, and the same audit and changelog seam. Import has no privileged write path.

    One invocation is one logical transaction. Every child entity write, every candidate commit
    mapping, and any source-session status change share a single non-empty ``transaction_id`` and
    roll back together, so a peer replaying this commit sees one atomic unit rather than a set of
    unrelated writes that happen to be adjacent in time.

    Source tracking is opt-in through the ports: without a source store, an audit log, and a
    clock, this commits exactly what it committed before receipts existed.
    """

    def __init__(
        self,
        people: PersonReader,
        staging: ImportStagingStore,
        remember_person: RememberPerson,
        record_interaction: RecordInteraction,
        set_affiliation: SetAffiliation,
        record_fact: RecordFact,
        record_observation: RecordObservation,
        record_trait: RecordTrait,
        set_relationship: SetRelationship,
        sources: ImportSourceStore | None = None,
        audit: AuditLog | None = None,
        clock: Clock | None = None,
        evidence: TraitEvidenceReader | None = None,
        create_group: CreateGroup | None = None,
        add_group_membership: AddGroupMembership | None = None,
        records: RecordReader | None = None,
        record_education: RecordEducation | None = None,
        merge: Any = None,
    ) -> None:
        self._merge = merge
        self._people = people
        self._staging = staging
        self._remember_person = remember_person
        self._record_interaction = record_interaction
        self._set_affiliation = set_affiliation
        self._record_fact = record_fact
        self._record_observation = record_observation
        self._record_trait = record_trait
        self._set_relationship = set_relationship
        self._sources = sources
        self._audit = audit
        self._clock = clock
        self._evidence = evidence
        self._create_group = create_group
        self._add_group_membership = add_group_membership
        self._records = records
        self._record_education = record_education
        # The source store's boundary reserves the write lock. Commit always writes, so taking it
        # at `BEGIN` rather than at the first write changes nothing about what this does — but it
        # is what makes an `expected_batch_digest` mean anything, because a deferred `BEGIN` lets
        # another writer act between reading the rows and deciding on them.
        self._uow = unit_of_work_for(sources, staging, audit)

    @property
    def _tracking(self) -> bool:
        """Whether this commit can record durable provenance for what it writes."""
        return self._sources is not None and self._audit is not None and self._clock is not None

    @transactional
    def execute(
        self,
        batch_id: str,
        accepted_ids: list[str],
        *,
        expected_batch_digest: str | None = None,
    ) -> CommitImportResult:
        rows = self._staging.list_batch(batch_id)
        if not rows:
            raise ImportPipelineError("batch_not_found", f"import batch not found: {batch_id}", batch_id=batch_id)
        require_unchanged_batch(rows, expected_batch_digest)
        by_id = {row.id: row for row in rows}
        accepted = set(accepted_ids)
        invalid_ids = sorted(accepted - by_id.keys())
        if invalid_ids:
            raise ImportPipelineError(
                "candidate_not_in_batch",
                "accepted candidate does not belong to batch",
                batch_id=batch_id,
                candidate_ids=invalid_ids,
            )
        # Naming a withdrawn candidate refuses the whole commit, as naming an unknown one does.
        # Both mean the same thing — the caller is working from a list that has moved — and
        # committing the part that still resolves would act on a selection nobody made.
        withdrawn_ids = sorted({row.id for row in rows if row.id in accepted and row.status == STAGING_STATUS_REJECTED})
        if withdrawn_ids:
            raise ImportPipelineError(
                "candidate_withdrawn",
                "accepted candidate was withdrawn from this batch",
                batch_id=batch_id,
                candidate_ids=withdrawn_ids,
            )
        session = self._sources.session_for_batch(batch_id) if self._tracking and self._sources else None
        if self._merge is not None and session is not None and _is_merge_session(session):
            return self._merge.commit(batch_id, rows, accepted, session)
        stored_mappings = (
            {mapping.candidate_id: mapping for mapping in self._sources.mappings_for_batch(batch_id)}
            if session is not None and self._sources is not None
            else {}
        )
        transaction_id = new_id()
        # Rows are placed in this list at the point their type is *considered*, and the write may
        # happen later. That separation is what lets a trait be written after the interactions it
        # cites while `committed_ids` and `unresolved_ids` keep the order they always reported.
        sequence: list[str] = []
        produced: dict[str, tuple[str, str]] = {}
        unresolved_rows: set[str] = set()
        skipped = [row.id for row in rows if row.id in accepted and row.status == "committed"]
        resolution = self._existing_resolution(rows, stored_mappings)
        for row in rows:
            if not _committable(row, accepted, "person"):
                continue
            sequence.append(row.id)
            person_id = self._commit_person(row, transaction_id)
            if person_id is None:
                unresolved_rows.add(row.id)
                continue
            resolution[row.id] = person_id
            produced[row.id] = ("person", person_id)
        # A trait may cite observations and interactions staged in this same batch, and an agent
        # is free to list the conclusion before the material it rests on. Traits are therefore
        # considered here, in their staged position, but written in a final pass — after every
        # record they could cite has its outcome.
        deferred_traits: list[tuple[StagedImportRow, str]] = []
        for row in rows:
            if row.id not in accepted or row.status != STAGING_STATUS_PENDING:
                continue
            candidate_type = row.candidate.get("type")
            if candidate_type not in _PERSON_SCOPED_TYPES:
                continue
            sequence.append(row.id)
            person_candidate_id = row.candidate["person_candidate_id"]
            person_id = resolution.get(person_candidate_id)
            if person_id is None:
                unresolved_rows.add(row.id)
                continue
            if candidate_type == "trait":
                deferred_traits.append((row, person_id))
                continue
            if candidate_type == "education" and self._record_education is None:
                # Unwired, as a membership is without its writer: left pending, never guessed at.
                unresolved_rows.add(row.id)
                continue
            entity_id = self._commit_person_scoped(str(candidate_type), person_id, row, transaction_id)
            produced[row.id] = (str(candidate_type), entity_id)
        # Groups depend on nothing, so they are committed before the memberships that name them.
        # A membership whose group was not accepted, or whose group failed, stays unresolved and
        # is committable on a later pass — the same "not yet, never wrong" rule traits follow.
        groups: dict[str, str] = {}
        for row in rows:
            if not _committable(row, accepted, "group"):
                continue
            sequence.append(row.id)
            group_id = self._commit_group(row, transaction_id)
            if group_id is None:
                unresolved_rows.add(row.id)
                continue
            groups[row.id] = group_id
            produced[row.id] = ("group", group_id)
        for row in rows:
            if not _committable(row, accepted, "group_membership"):
                continue
            sequence.append(row.id)
            writer = self._add_group_membership
            person_id = resolution.get(row.candidate["person_candidate_id"])
            group_id = groups.get(row.candidate["group_candidate_id"]) or _mapped_group_id(
                stored_mappings.get(row.candidate["group_candidate_id"])
            )
            if person_id is None or group_id is None or writer is None:
                unresolved_rows.add(row.id)
                continue
            membership_id = _commit_membership(writer, row, person_id, group_id, transaction_id)
            produced[row.id] = ("group_membership", membership_id)
        for row in rows:
            if not _committable(row, accepted, "relationship"):
                continue
            subject_id = resolution.get(row.candidate["from_candidate_id"])
            object_id = resolution.get(row.candidate["to_candidate_id"])
            # Staging refuses a candidate whose two refs are the same string, but two distinct
            # refs can still resolve to one person — agents are told to stage a candidate for
            # every participant, so a name and a matching handle routinely describe the same
            # existing identity. Committing that would write the self-loop `merge_people` has
            # to clean up, so the edge stays unresolved and a corrected batch can be re-staged.
            sequence.append(row.id)
            if subject_id is None or object_id is None or subject_id == object_id:
                unresolved_rows.add(row.id)
                continue
            relationship = self._set_relationship.execute(
                SetRelationshipInput(
                    subject_id=subject_id,
                    object_id=object_id,
                    type=row.candidate["relationship_type"],
                    confidence=row.candidate.get("confidence"),
                    source=row.source,
                ),
                transaction_id=transaction_id,
            )
            produced[row.id] = ("relationship", relationship.id)
        for row in rows:
            if not _committable(row, accepted, "interaction"):
                continue
            sequence.append(row.id)
            refs = row.candidate["participant_candidate_ids"]
            participant_ids = [resolution[ref] for ref in refs if ref in resolution]
            if len(participant_ids) != len(refs):
                unresolved_rows.add(row.id)
                continue
            interaction = self._record_interaction.execute(
                RecordInteractionInput(
                    summary=row.candidate["summary"],
                    participant_ids=participant_ids,
                    occurred_at=row.candidate["date"],
                    channel=row.candidate.get("channel"),
                    sensitivity=row.candidate.get("sensitivity", "personal"),
                    source=row.source,
                    session=row.candidate.get("message_id"),
                ),
                transaction_id=transaction_id,
            )
            produced[row.id] = ("interaction", interaction.id)
        for row, person_id in deferred_traits:
            evidence_ids = self._trait_evidence_ids(row, person_id, stored_mappings, produced)
            if evidence_ids is None:
                unresolved_rows.add(row.id)
                continue
            produced[row.id] = ("trait", self._commit_trait(person_id, row, evidence_ids, transaction_id))
        committed = [row_id for row_id in sequence if row_id in produced]
        unresolved = [row_id for row_id in sequence if row_id in unresolved_rows]
        outcomes = [(row_id, *produced[row_id]) for row_id in committed]
        self._staging.mark_committed(committed)
        if session is not None:
            self._record_provenance(session, batch_id, rows, committed, outcomes, transaction_id)
        return CommitImportResult(
            batch_id=batch_id,
            committed_ids=committed,
            unresolved_ids=unresolved,
            skipped_ids=skipped,
        )

    def _commit_group(self, row: StagedImportRow, transaction_id: str) -> str | None:
        """Return the durable group this candidate names, creating one unless it names an existing.

        `group_id` is the only way a candidate reuses a stored group, and it is verified here
        rather than trusted: a group deleted between staging and commit leaves the candidate
        unresolved, which a corrected batch can still fix, instead of silently creating a second
        group under the same name — the merge M28 deliberately does not offer.

        An organization that no longer resolves is the same kind of answer. `CreateGroup` refuses
        it before writing anything, and letting that refusal escape would abort the whole commit:
        `commit_import` turns only `ImportPipelineError` into a result, so a caller would get a
        tool failure and a batch whose rows are immutable and now uncommittable. Unresolved keeps
        the promise every other dependency here makes — not yet, never wrong.
        """
        if self._create_group is None:
            return None
        existing = row.candidate.get("group_id")
        if isinstance(existing, str):
            if self._records is None or self._records.get_record("group", existing) is None:
                return None
            return existing
        try:
            group = self._create_group.execute(
                CreateGroupInput(
                    name=row.candidate["name"],
                    kind=row.candidate["kind"],
                    organization_id=row.candidate.get("organization_id"),
                    sensitivity=row.candidate.get("sensitivity", "personal"),
                    source=row.source,
                    stated_by=row.candidate.get("stated_by"),
                ),
                transaction_id=transaction_id,
            )
        except OrganizationNotFoundError:
            # Raised before any write, and the inner unit of work joins this transaction rather
            # than owning it, so nothing already committed in this pass is disturbed.
            return None
        return group.id

    def _trait_evidence_ids(
        self,
        row: StagedImportRow,
        person_id: str,
        stored_mappings: dict[str, CandidateMappingRow],
        produced: dict[str, tuple[str, str]],
    ) -> list[EvidenceReference] | None:
        """Return the durable records one accepted trait cites, or None if it cannot cite them.

        None means *not yet*, never *drop the link*. A trait whose evidence has not committed,
        no longer resolves to a live record, or turns out to belong to somebody else stays in
        `unresolved_ids` and remains committable once the batch is corrected or the missing
        candidate is accepted. Writing it without its grounding would produce a trait that claims
        evidence it does not have — the one outcome the relation exists to prevent.

        Batch-local citations resolve through the M18.1 commit mapping, so evidence committed in
        an earlier partial commit and evidence committed moments ago in this same invocation are
        answered by the same lookup rather than by two heuristics. Each carries the record *type*
        that candidate produced, not just its id: ids are unique only within their own table, so a
        restored store may hold an observation and an interaction sharing one, and resolving by id
        alone could ground the trait in the record the candidate never made.
        """
        candidate = row.candidate
        references = list(candidate.get("evidence_candidate_ids", ()))
        durable = list(candidate.get("evidence_ids", ()))
        if not references and not durable:
            return []
        if self._evidence is None:
            # The trait asks for grounding this commit has no way to record. Declining leaves it
            # committable by a wired caller instead of storing an ungrounded claim.
            return None
        resolved: list[EvidenceReference] = []
        for reference in references:
            outcome = _committed_evidence(produced.get(reference)) or _mapped_evidence(stored_mappings.get(reference))
            if outcome is None:
                return None
            resolved.append(outcome)
        # A durable id the caller supplied names no type; it is an opaque token, resolved in the
        # documented order like any other.
        resolved.extend(EvidenceReference(evidence_id) for evidence_id in durable)
        try:
            records = resolve_trait_evidence(self._evidence, person_id, resolved)
        except TraitEvidenceError:
            return None
        return [EvidenceReference(record.evidence_id, record.evidence_type) for record in records]

    def _commit_trait(
        self,
        person_id: str,
        row: StagedImportRow,
        evidence: list[EvidenceReference],
        transaction_id: str,
    ) -> str:
        candidate = row.candidate
        return self._record_trait.execute(
            RecordTraitInput(
                person_id=person_id,
                category=candidate["category"],
                value=candidate["value"],
                evidence_note=candidate["evidence_note"],
                confidence=candidate["confidence"],
                sensitivity=candidate.get("sensitivity", "personal"),
                source=row.source,
            ),
            transaction_id=transaction_id,
            evidence=evidence,
        ).id

    def _record_provenance(
        self,
        session: SourceSessionRow,
        batch_id: str,
        rows: list[StagedImportRow],
        committed: list[str],
        outcomes: list[tuple[str, str, str]],
        transaction_id: str,
    ) -> None:
        """Persist this commit's outcome mappings and advance the receipt's status.

        The mappings are written in the same unit of work as the durable writes they describe and
        as the staging rows' transition to committed, so a committed status can never become
        visible without the mapping that says what it produced.
        """
        if self._sources is None or self._audit is None or self._clock is None:
            return
        now = self._clock.now()
        mappings = [
            CandidateMappingRow(
                candidate_id=candidate_id,
                batch_id=batch_id,
                source_session_id=session.id,
                disposition=DISPOSITION_ENTITY,
                entity_type=entity_type,
                entity_id=entity_id,
                created_at=now,
            )
            for candidate_id, entity_type, entity_id in outcomes
        ]
        self._sources.record_mappings(mappings)
        for mapping in mappings:
            audit_mutation(
                self._audit,
                self._clock,
                op="create",
                entity_type="import_candidate_mapping",
                entity_id=mapping.candidate_id,
                payload={
                    "batch_id": mapping.batch_id,
                    "source_session_id": mapping.source_session_id,
                    "disposition": mapping.disposition,
                    "entity_type": mapping.entity_type,
                    "entity_id": mapping.entity_id,
                },
                replay_payload=candidate_mapping_snapshot(mapping),
                changed_fields=["disposition", "entity_id", "entity_type"],
                transaction_id=transaction_id,
                source="import",
            )
        status = _session_status(rows, committed)
        if status == session.status:
            return
        self._sources.set_session_status(session.id, status)
        audit_mutation(
            self._audit,
            self._clock,
            op="update",
            entity_type="import_source_session",
            entity_id=session.id,
            payload={"status": status},
            # The after-image is the whole row at its new status, as it is for every other update
            # here: a replay consumer applies an image, it does not patch one field into a row it
            # would have to have kept.
            replay_payload=source_session_snapshot(replace(session, status=status)),
            changed_fields=["status"],
            transaction_id=transaction_id,
            source="import",
        )

    def _commit_person_scoped(
        self,
        candidate_type: str,
        person_id: str,
        row: StagedImportRow,
        transaction_id: str,
    ) -> str:
        """Write one resolved person-scoped candidate through its own audited use case.

        Traits do not arrive here: they are written by `_commit_trait` after the evidence pass,
        because their grounding may name records this same commit has not written yet.

        `stated_by` rides into the record's existing provenance beside `source` and `session`
        without displacing either: the batch still records which process wrote the row and which
        run it belonged to, and the attribution says only who asserted the claim. A candidate that
        carries none — every candidate staged before M22.1 among them — leaves it `None`, which is
        the value these inputs already defaulted to.
        """
        candidate = row.candidate
        if candidate_type == "affiliation":
            return self._set_affiliation.execute(
                SetAffiliationInput(
                    person_id=person_id,
                    org=candidate["org"],
                    role=candidate["role"],
                    valid_from=candidate.get("valid_from"),
                    valid_to=candidate.get("valid_to"),
                    confidence=candidate.get("confidence"),
                    source=row.source,
                    session=candidate.get("message_id"),
                    stated_by=candidate.get("stated_by"),
                ),
                transaction_id=transaction_id,
            ).id
        if candidate_type == "education" and self._record_education is not None:
            return self._record_education.execute(
                RecordEducationInput(
                    person_id=person_id,
                    institution=candidate["institution"],
                    degree=candidate.get("degree"),
                    field_of_study=candidate.get("field_of_study"),
                    valid_from=candidate.get("valid_from"),
                    valid_to=candidate.get("valid_to"),
                    confidence=candidate.get("confidence"),
                    source=row.source,
                    session=candidate.get("message_id"),
                    stated_by=candidate.get("stated_by"),
                ),
                transaction_id=transaction_id,
            ).id
        if candidate_type == "fact":
            return self._record_fact.execute(
                RecordFactInput(
                    person_id=person_id,
                    predicate=candidate["predicate"],
                    value=candidate["value"],
                    valid_from=candidate.get("valid_from"),
                    valid_to=candidate.get("valid_to"),
                    confidence=candidate.get("confidence"),
                    sensitivity=candidate.get("sensitivity", "personal"),
                    source=row.source,
                    session=candidate.get("message_id"),
                    stated_by=candidate.get("stated_by"),
                ),
                transaction_id=transaction_id,
            ).id
        # `observed_at` is absent when the source established no event time; the released
        # `RecordObservation` clock behavior is what fills it in, not a guess made here.
        return self._record_observation.execute(
            RecordObservationInput(
                person_id=person_id,
                text=candidate["text"],
                observed_at=candidate.get("observed_at"),
                sensitivity=candidate.get("sensitivity", "personal"),
                source=row.source,
            ),
            transaction_id=transaction_id,
        ).id

    def _existing_resolution(
        self,
        rows: list[StagedImportRow],
        stored_mappings: dict[str, CandidateMappingRow],
    ) -> dict[str, str]:
        """Resolve person candidates this batch already committed in an earlier invocation.

        A durable mapping is the answer whenever there is one: it records exactly which person
        the earlier commit produced or reused, so a later dependent candidate resolves to that
        identity instead of to whatever the name happens to match now. The name heuristic below
        it remains for batches staged before receipts existed, which have no mapping to consult.
        """
        resolution: dict[str, str] = {}
        for row in rows:
            if row.candidate.get("type") != "person":
                continue
            if row.status == STAGING_STATUS_REJECTED:
                # Checked before the stored match, not after it. A withdrawn person row may still
                # carry the `matched_person_id` staging gave it, and resolving dependants through
                # that would commit them to a person the reviewer just declined to record.
                continue
            matched_id = row.candidate.get("matched_person_id")
            if matched_id and self._is_active(matched_id):
                resolution[row.id] = matched_id
                continue
            if row.status != "committed":
                continue
            mapped = _mapped_person_id(stored_mappings.get(row.id))
            if mapped is not None and self._is_active(mapped):
                resolution[row.id] = mapped
                continue
            resolved = self._rematch(row.candidate)
            if resolved is not None:
                resolution[row.id] = resolved
        return resolution

    def _is_active(self, person_id: str) -> bool:
        """Whether a resolved identity can still receive records.

        A dependant resolved through a retired identity would pass this stage and then be refused
        by the child write's own active-person check, failing the whole commit. Declining to
        resolve leaves it unresolved and committable later, which is what every other unresolvable
        identity here does.
        """
        person = self._people.get(person_id)
        return person is not None and person.deleted_at is None

    def _rematch(self, candidate: dict[str, Any]) -> str | None:
        """Re-derive one already-committed person candidate's identity from stored names.

        A row staged by an extraction batch is re-derived with the matcher that staged it, so
        the answer cannot change merely because it is being asked at commit time; anything
        older keeps the released first-unique-token behavior it was staged under.
        """
        aliases = list(candidate.get("aliases", []))
        name = str(candidate["name"])
        if candidate.get("match_disposition") is not None:
            match = match_person_candidate(self._people, candidate_identity_tokens(name, aliases))
            return match.person_id
        values = [str(alias["value"]) for alias in aliases]
        values.append(name)
        for value in values:
            matches = self._people.find_by_normalized_name(normalize_name(value))
            if len(matches) == 1:
                return matches[0].id
        return None

    def _commit_person(self, row: StagedImportRow, transaction_id: str) -> str | None:
        """Commit one accepted person candidate, or report that its identity is still open.

        An ambiguous candidate is the one case that can decline to commit. It never falls
        through to `RememberPerson`: "several people this could be" is not evidence of a new
        person, and creating one would durably invent the duplicate the ambiguity warned about.
        Re-running the same deterministic match is what can resolve it later — after a merge or
        a correction leaves exactly one active person — and until then the candidate and every
        accepted dependant that needs it stay unresolved, ready for a later commit.
        """
        candidate = row.candidate
        matched_id = candidate.get("matched_person_id")
        if candidate.get("match_disposition") == MatchDisposition.AMBIGUOUS.value:
            tokens = candidate_identity_tokens(candidate["name"], candidate.get("aliases", []))
            match = match_person_candidate(self._people, tokens)
            if match.disposition is not MatchDisposition.MATCHED:
                return None
            matched_id = match.person_id
        matched = self._people.get(matched_id) if matched_id else None
        # A batch staged before emails had to be handles may still carry one as `other`; it was
        # accepted then, so commit files it as the handle it is rather than refusing the batch.
        aliases = [
            AliasInput.model_validate(
                {**alias, "kind": kind_for_name(str(alias["value"]), AliasKind(alias.get("kind", AliasKind.OTHER)))}
            )
            for alias in candidate["aliases"]
        ]
        if matched is not None:
            name = candidate["name"]
            aliases.insert(0, AliasInput(value=name, kind=kind_for_name(name, AliasKind.OTHER)))
            name = matched.canonical_name
        else:
            name = candidate["name"]
            # A row staged before email names were refused would create a person named by an address;
            # it stays unresolved until a reviewer amends the name, as review flags it. An address that
            # now belongs to someone as a handle still updates them, as `RememberPerson` resolves it.
            if is_email_shaped(name) and not self._people.find_by_normalized_name(normalize_name(name)):
                return None
        result = self._remember_person.execute(
            RememberPersonInput(
                name=name,
                aliases=aliases,
                summary=candidate.get("summary"),
                **{
                    field: candidate[field]
                    for field in ("preferred_name", "given_name", "family_name", "family_name_first")
                    if field in candidate
                },
                source=row.source,
                session=candidate.get("message_id"),
                # The matched identity is passed as an id rather than left to be re-derived from
                # the name. Since M29.1 a reviewer may choose one of several people who share a
                # name, and resolving by name would raise the ambiguity their choice settled.
                person_id=matched.id if matched is not None else None,
            ),
            transaction_id=transaction_id,
        )
        return result.person.id


def _committed_evidence(outcome: tuple[str, str] | None) -> EvidenceReference | None:
    """Return the record a candidate produced in this invocation, if a trait may cite it."""
    if outcome is None or outcome[0] not in TRAIT_EVIDENCE_TYPES:
        return None
    return EvidenceReference(outcome[1], outcome[0])


def _mapped_evidence(mapping: CandidateMappingRow | None) -> EvidenceReference | None:
    """Return the record a candidate produced in an earlier commit, if a trait may cite it.

    A terminal `merged_away` mapping is history rather than a reference, and no other entity type
    is citable, so both leave the trait unresolved rather than pointing it at nothing.
    """
    if mapping is None or mapping.disposition != DISPOSITION_ENTITY:
        return None
    if mapping.entity_type not in TRAIT_EVIDENCE_TYPES or mapping.entity_id is None:
        return None
    return EvidenceReference(mapping.entity_id, mapping.entity_type)


def _commit_membership(
    writer: AddGroupMembership,
    row: StagedImportRow,
    person_id: str,
    group_id: str,
    transaction_id: str,
) -> str:
    """Record one membership, passing its staged temporal basis through unchanged.

    The basis was resolved at staging from the dates the source actually gave, so it is sent
    explicitly rather than re-derived: re-deriving it would turn a caller's deliberate `ongoing`
    back into a bare `period`, and an unknown date is never filled in on the way.
    """
    membership = writer.execute(
        AddGroupMembershipInput(
            person_id=person_id,
            group_id=group_id,
            role=row.candidate.get("role", "member"),
            valid_from=row.candidate.get("valid_from"),
            valid_to=row.candidate.get("valid_to"),
            temporal_basis=TemporalBasis(row.candidate["temporal_basis"]),
            confidence=row.candidate.get("confidence"),
            sensitivity=row.candidate.get("sensitivity", "personal"),
            source=row.source,
            stated_by=row.candidate.get("stated_by"),
        ),
        transaction_id=transaction_id,
    )
    return membership.id


def _mapped_group_id(mapping: CandidateMappingRow | None) -> str | None:
    """Return the group a group candidate already produced, for a membership committed later.

    A batch is routinely committed in parts — accept the groups today, the placements once the
    dates are confirmed — and the second commit no longer sees the first one's in-memory map.
    The stored mapping is what makes the group reference resolve across that gap, exactly as it
    does for a trait citing an interaction committed in an earlier pass.
    """
    if mapping is None or mapping.disposition != DISPOSITION_ENTITY or mapping.entity_type != "group":
        return None
    return mapping.entity_id


def _mapped_person_id(mapping: CandidateMappingRow | None) -> str | None:
    """Return the person a stored mapping resolves to, if it names a live one."""
    if mapping is None or mapping.disposition != DISPOSITION_ENTITY or mapping.entity_type != "person":
        return None
    return mapping.entity_id


def _is_merge_session(session: SourceSessionRow | None) -> bool:
    """Whether a batch was staged by `pctx merge import`, whose rows the merge committer decides."""
    return session is not None and session.source_kind == "merge_bundle"


def _committable(row: StagedImportRow, accepted: set[str], candidate_type: str) -> bool:
    """Whether one row of the wanted type is still open for this commit to write.

    Accepted, still pending, and of this pass's type. `pending` is the condition rather than "not
    committed", so a withdrawn row is skipped here exactly as an already-committed one is: both
    are decisions already taken, and neither is this commit's to revisit.
    """
    return row.id in accepted and row.status == STAGING_STATUS_PENDING and row.candidate.get("type") == candidate_type


def _session_status(
    rows: list[StagedImportRow],
    committed: list[str] | None = None,
    *,
    rejected: list[str] | None = None,
) -> str:
    """Return the receipt status implied by this batch's staging rows after one commit or withdrawal.

    Status summarizes reviewability rather than duplicating candidate-row truth, and reviewability
    is one rule: **only a `pending` row is reviewable**. A withdrawn row is a decision taken, so it
    no longer holds a receipt open any more than a committed one does.

    That makes four outcomes rather than three. Rows still pending leave the receipt `staged` or
    `partially_committed` as before. Nothing pending and something committed is `committed`,
    exactly as a final commit has always reported. Nothing pending and nothing committed — every
    candidate withdrawn — is the new terminal `withdrawn`: there is nothing left to review and
    nothing was recorded, which neither of the other two says.
    """
    newly_committed = set(committed or ())
    newly_rejected = set(rejected or ())
    reviewable = [
        row
        for row in rows
        if row.status == STAGING_STATUS_PENDING and row.id not in newly_committed and row.id not in newly_rejected
    ]
    anything_committed = bool(newly_committed) or any(row.status == "committed" for row in rows)
    if reviewable:
        return STATUS_PARTIALLY_COMMITTED if anything_committed else STATUS_STAGED
    return STATUS_COMMITTED if anything_committed else STATUS_WITHDRAWN
