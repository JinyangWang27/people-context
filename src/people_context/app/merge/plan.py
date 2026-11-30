"""Classify every row of a merge bundle against what this database already decided.

The plan is pure: it reads the bundle, the stored links, and a summary of local state, and says
what should happen to each row. Nothing here writes. Hashes are compared in two ways on purpose:
the raw remote hash against the one stored at the last merge says whether the *sender* changed a
row, and the remote row translated into local ids against the local row says whether the two
copies already agree, which is the only meaningful comparison for a row whose references are
named differently on each side.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

from people_context.domain.merge_bundle import (
    MERGE_ENTITY_TYPES,
    REFERENCE_FIELDS,
    ROW_MODELS,
    MergeBundleDocument,
    MergeForgetMarker,
    MergeRow,
    content_hash,
)
from people_context.domain.merge_identity import IdentitySuggestion, PersonFacts, person_facts, suggest_identities
from people_context.domain.shared import normalize_name
from people_context.ports.merge_links import ForgetMarker, MergeLink, MergeSource

RecordAction = Literal["new", "skip", "auto_update", "conflict", "dropped"]
LinkReason = Literal["linked", "echo", "origin", "shared_id", "name", "declined"]

_PENDING = "\0pending"


@dataclass(frozen=True)
class LocalState:
    """What the plan needs to know about this database."""

    dataset_id: str
    ids_by_type: Mapping[str, frozenset[str]]
    hashes: Mapping[tuple[str, str], str]
    people: list[PersonFacts]
    org_ids_by_name: Mapping[str, str] = field(default_factory=dict)
    interaction_keys: Mapping[tuple[frozenset[str], str], str] = field(default_factory=dict)
    forgotten: frozenset[tuple[str, str, str]] = frozenset()


@dataclass(frozen=True)
class PlannedPerson:
    """A first-contact person, for identity review."""

    row: MergeRow
    suggestions: list[IdentitySuggestion]


@dataclass(frozen=True)
class PlannedRecord:
    """What to do with one row whose identity needs no review.

    `translated` is the row in local terms when every reference resolved; `waits_on` names the
    foreign people under review that a new row needs before it can be written. `link_reason` says
    why the row is known locally, and `write_link` whether the link table must be (re)written even
    though the row itself is skipped.
    """

    row: MergeRow
    action: RecordAction
    local_id: str | None = None
    translated: dict[str, Any] | None = None
    waits_on: tuple[str, ...] = ()
    link_reason: LinkReason | None = None
    write_link: bool = False
    note: str | None = None
    declined: bool = False


@dataclass(frozen=True)
class PlannedForget:
    marker: MergeForgetMarker
    local_id: str | None


@dataclass(frozen=True)
class PlannedLocalMerge:
    absorbed_local_id: str
    surviving_local_id: str


@dataclass(frozen=True)
class MergePlan:
    peer: str
    forgets: list[PlannedForget]
    local_merges: list[PlannedLocalMerge]
    relinks: list[tuple[str, str]]
    people: list[PlannedPerson]
    records: list[PlannedRecord]
    removals: list[MergeLink]

    def records_with(self, action: RecordAction) -> list[PlannedRecord]:
        return [record for record in self.records if record.action == action]


def plan_merge(document: MergeBundleDocument, links: list[MergeLink], local: LocalState) -> MergePlan:
    """Return the plan for one bundle. `links` are every stored link, for every peer."""
    peer = document.dataset_id
    decided = {
        (link.peer_dataset_id, link.entity_type, link.foreign_id): link for link in links if link.decision != "distinct"
    }
    distinct: dict[str, set[str]] = {}
    for link in links:
        if link.decision == "distinct" and link.peer_dataset_id == peer and link.rejected_local_id:
            distinct.setdefault(link.foreign_id, set()).add(link.rejected_local_id)

    forgotten = set(local.forgotten)
    forgotten.update((m.origin_dataset_id, m.entity_type, m.entity_id) for m in document.forget_markers)

    forgets = [PlannedForget(marker, _forget_target(marker, decided, local)) for marker in document.forget_markers]
    relinks, local_merges = _redirects(document, decided)
    relinked = {absorbed for absorbed, _ in relinks}

    resolved: dict[tuple[str, str], str | None] = {}
    people: list[PlannedPerson] = []
    records: list[PlannedRecord] = []
    for entity_type in MERGE_ENTITY_TYPES:
        for row in document.rows_of(entity_type):
            planned = _plan_row(row, peer, decided, local, forgotten, resolved)
            if planned is None:
                excluded = frozenset(distinct.get(row.id, set()))
                people.append(PlannedPerson(row, suggest_identities(person_facts(row.row), local.people, excluded)))
                resolved[(entity_type, row.id)] = _PENDING
                continue
            records.append(planned)
            resolved[(entity_type, row.id)] = planned.local_id if planned.action != "dropped" else None
            if planned.action == "new":
                resolved[(entity_type, row.id)] = _PENDING

    carried = {(row.entity_type, row.id) for row in document.rows}
    removals = [
        link
        for (link_peer, entity_type, foreign_id), link in sorted(decided.items())
        if link_peer == peer
        and link.decision in ("linked", "created")
        and (entity_type, foreign_id) not in carried
        and (peer, entity_type, foreign_id) not in forgotten
        and foreign_id not in relinked
    ]
    return MergePlan(peer, forgets, local_merges, relinks, people, records, removals)


def translate(
    entity_type: str, row: Mapping[str, Any], resolve: Mapping[tuple[str, str], str | None]
) -> dict[str, Any]:
    """Return the row with every reference replaced by its local id. Ids not in `resolve` stay as given."""
    out = dict(row)
    for field_name, target in REFERENCE_FIELDS.get(entity_type, {}).items():
        if out.get(field_name) is not None:
            out[field_name] = resolve.get((target, out[field_name]), out[field_name])
    if entity_type == "interaction":
        out["participant_ids"] = [resolve.get(("person", p), p) for p in out["participant_ids"]]
    return out


def _plan_row(
    row: MergeRow,
    peer: str,
    decided: Mapping[tuple[str, str, str], MergeLink],
    local: LocalState,
    forgotten: set[tuple[str, str, str]],
    resolved: dict[tuple[str, str], str | None],
) -> PlannedRecord | None:
    """Return the plan for one row, or None for a person that needs identity review."""
    entity_type = row.entity_type
    keys = [(peer, entity_type, row.id), (local.dataset_id, entity_type, row.id)]
    if row.origin is not None:
        keys.append((row.origin.dataset_id, entity_type, row.origin.id))
    if any(key in forgotten for key in keys):
        return PlannedRecord(row, "dropped")

    references = row.references()
    if any((target, ref_id) in resolved and resolved[(target, ref_id)] is None for target, ref_id in references):
        return PlannedRecord(row, "dropped")
    waits_on = tuple(
        sorted(
            {
                ref_id
                for target, ref_id in references
                if target == "person" and resolved.get((target, ref_id)) == _PENDING
            }
        )
    )
    pending_refs = any(resolved.get(ref) == _PENDING for ref in references)

    local_id, reason, link = _known_locally(row, peer, decided, local)
    if reason == "declined":
        assert link is not None
        if link.remote_hash == row.hash:
            return PlannedRecord(row, "skip", link_reason="declined")
        if entity_type == "person":
            return None
        return PlannedRecord(row, "new", waits_on=waits_on, declined=True, note="changed since you declined it")
    if local_id is None and reason is not None:
        # Known here once, gone now: this database removed it, and a merge never resurrects it.
        return PlannedRecord(row, "dropped")
    if local_id is None:
        if entity_type == "person":
            return None
        note = _interaction_note(row, resolved, local) if entity_type == "interaction" and not pending_refs else None
        return PlannedRecord(row, "new", waits_on=waits_on, note=note)

    if pending_refs:
        # Its people are still under review, so the local copy cannot be compared yet.
        return PlannedRecord(row, "skip", local_id=local_id, link_reason=reason)
    translated = translate(entity_type, row.row, resolved)
    translated["id"] = local_id
    agree = content_hash(entity_type, translated) == local.hashes.get((entity_type, local_id))
    local_hash = local.hashes.get((entity_type, local_id))
    write_link = link is None or link.remote_hash != row.hash or (agree and link.local_hash != local_hash)
    if agree:
        return PlannedRecord(row, "skip", local_id, translated, link_reason=reason, write_link=write_link)
    remote_changed = link is None or link.remote_hash != row.hash
    local_changed = link is None or link.local_hash != local_hash
    if not remote_changed:
        return PlannedRecord(row, "skip", local_id, translated, link_reason=reason)
    if local_changed or (entity_type == "person" and _renames(translated, local, local_id)):
        return PlannedRecord(row, "conflict", local_id, translated, link_reason=reason)
    return PlannedRecord(row, "auto_update", local_id, translated, link_reason=reason)


def _known_locally(
    row: MergeRow,
    peer: str,
    decided: Mapping[tuple[str, str, str], MergeLink],
    local: LocalState,
) -> tuple[str | None, LinkReason | None, MergeLink | None]:
    entity_type = row.entity_type
    live = local.ids_by_type.get(entity_type, frozenset())
    link = decided.get((peer, entity_type, row.id))
    if link is not None:
        if link.decision == "declined":
            return None, "declined", link
        return (link.local_id if link.local_id in live else None), "linked", link
    if row.origin is not None:
        if row.origin.dataset_id == local.dataset_id:
            return (row.origin.id if row.origin.id in live else None), "echo", None
        origin_link = decided.get((row.origin.dataset_id, entity_type, row.origin.id))
        if origin_link is not None and origin_link.decision in ("linked", "created"):
            return (origin_link.local_id if origin_link.local_id in live else None), "origin", None
    if row.id in live:
        return row.id, "shared_id", None
    if entity_type == "organization":
        named = local.org_ids_by_name.get(normalize_name(row.row["name"]))
        if named is not None:
            return named, "name", None
    return None, None, None


def _renames(translated: Mapping[str, Any], local: LocalState, local_id: str) -> bool:
    current = next((person for person in local.people if person.id == local_id), None)
    return current is not None and normalize_name(current.canonical_name) != normalize_name(
        translated["canonical_name"]
    )


def _interaction_note(row: MergeRow, resolved: Mapping[tuple[str, str], str | None], local: LocalState) -> str | None:
    participants = frozenset(resolved.get(("person", p)) or p for p in row.row["participant_ids"])
    day = str(row.row["occurred_at"])[:10]
    return "possible duplicate interaction" if (participants, day) in local.interaction_keys else None


def _forget_target(
    marker: MergeForgetMarker, decided: Mapping[tuple[str, str, str], MergeLink], local: LocalState
) -> str | None:
    live = local.ids_by_type.get(marker.entity_type, frozenset())
    if marker.origin_dataset_id == local.dataset_id:
        return marker.entity_id if marker.entity_id in live else None
    link = decided.get((marker.origin_dataset_id, marker.entity_type, marker.entity_id))
    if link is not None and link.decision in ("linked", "created") and link.local_id in live:
        return link.local_id
    return marker.entity_id if marker.entity_id in live else None


def _redirects(
    document: MergeBundleDocument, decided: Mapping[tuple[str, str, str], MergeLink]
) -> tuple[list[tuple[str, str]], list[PlannedLocalMerge]]:
    relinks: list[tuple[str, str]] = []
    merges: list[PlannedLocalMerge] = []
    for redirect in document.merge_redirects:
        absorbed = decided.get((redirect.origin_dataset_id, "person", redirect.absorbed_id))
        surviving = decided.get((redirect.origin_dataset_id, "person", redirect.surviving_id))
        if absorbed is None or absorbed.decision not in ("linked", "created"):
            continue
        relinks.append((redirect.absorbed_id, redirect.surviving_id))
        declined_key = (
            document.dataset_id,
            "local_merge",
            f"{absorbed.local_id}>{surviving.local_id if surviving is not None else ''}",
        )
        if declined_key in decided:
            continue
        if (
            surviving is not None
            and surviving.decision in ("linked", "created")
            and surviving.local_id
            and absorbed.local_id
            and surviving.local_id != absorbed.local_id
        ):
            merges.append(PlannedLocalMerge(absorbed.local_id, surviving.local_id))
    return relinks, merges


def portable(entity_type: str, row: Mapping[str, Any]) -> dict[str, Any]:
    """Return a stored row in exactly the normalized shape a bundle row has, so hashes compare."""
    return ROW_MODELS[entity_type].model_validate(dict(row)).model_dump(mode="json")


def local_state(source: MergeSource, markers: Sequence[ForgetMarker] = ()) -> LocalState:
    """Summarize this database for planning: live ids, content hashes, identity evidence."""
    deleted = {row["id"] for row in source.rows["person"] if row.get("deleted_at") is not None}
    ids: dict[str, frozenset[str]] = {}
    hashes: dict[tuple[str, str], str] = {}
    for entity_type, rows in source.rows.items():
        live = [row for row in rows if not (entity_type == "person" and row["id"] in deleted)]
        ids[entity_type] = frozenset(row["id"] for row in live)
        hashes.update(((entity_type, row["id"]), content_hash(entity_type, portable(entity_type, row))) for row in live)
    people = [person_facts(row) for row in source.rows["person"] if row["id"] not in deleted]
    return LocalState(
        dataset_id=source.dataset_id,
        ids_by_type=ids,
        hashes=hashes,
        people=people,
        org_ids_by_name={normalize_name(row["name"]): row["id"] for row in source.rows["organization"]},
        interaction_keys={
            (frozenset(row["participant_ids"]), str(row["occurred_at"])[:10]): row["id"]
            for row in source.rows["interaction"]
        },
        forgotten=frozenset((m.origin_dataset_id, m.entity_type, m.entity_id) for m in markers),
    )
