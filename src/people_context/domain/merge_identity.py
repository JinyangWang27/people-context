"""How strongly an incoming person from another database matches a local one.

The tiers only ever *suggest*: the receiver reviews every first-contact identity, and only a
strong suggestion is pre-ticked. Name equality alone is never strong, because unrelated people
share names; a shared handle (an email address, say) is, unless the names around it disagree.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from people_context.domain.nicknames import given_name_variants
from people_context.domain.shared import normalize_name


class IdentityTier(StrEnum):
    STRONG = "strong"
    MEDIUM = "medium"
    WEAK = "weak"
    CONFLICT = "conflict"


_RANK = {IdentityTier.STRONG: 0, IdentityTier.CONFLICT: 1, IdentityTier.MEDIUM: 2, IdentityTier.WEAK: 3}


@dataclass(frozen=True)
class PersonFacts:
    """The identity evidence of one person, normalized."""

    id: str
    canonical_name: str
    names: frozenset[str]
    handles: frozenset[str]
    given_names: frozenset[str]
    is_self: bool = False


@dataclass(frozen=True)
class IdentitySuggestion:
    local_id: str
    tier: IdentityTier
    reasons: tuple[str, ...]


def person_facts(row: Mapping[str, Any]) -> PersonFacts:
    """Return the identity evidence of one portable person row."""
    aliases = row.get("aliases", [])
    names = {normalize_name(row["canonical_name"])}
    names.update(normalize_name(alias["value"]) for alias in aliases if alias.get("kind") != "handle")
    if row.get("preferred_name"):
        names.add(normalize_name(row["preferred_name"]))
    handles = frozenset(normalize_name(alias["value"]) for alias in aliases if alias.get("kind") == "handle")
    given = {normalize_name(row["given_name"])} if row.get("given_name") else set()
    given.update(name.split(" ")[0] for name in names if name)
    return PersonFacts(
        id=row["id"],
        canonical_name=row["canonical_name"],
        names=frozenset(name for name in names if name),
        handles=handles,
        given_names=frozenset(name for name in given if name),
        is_self=bool(row.get("is_self")),
    )


def suggest_identities(
    incoming: PersonFacts,
    local: Sequence[PersonFacts],
    excluded: frozenset[str] = frozenset(),
) -> list[IdentitySuggestion]:
    """Return every local person the incoming one could be, strongest first."""
    candidates = [person for person in local if person.id not in excluded]
    suggestions: dict[str, IdentitySuggestion] = {}

    def offer(person: PersonFacts, tier: IdentityTier, reason: str) -> None:
        current = suggestions.get(person.id)
        if current is None or _RANK[tier] < _RANK[current.tier]:
            suggestions[person.id] = IdentitySuggestion(person.id, tier, (reason,))

    if incoming.is_self:
        for person in candidates:
            if person.is_self:
                offer(person, IdentityTier.STRONG, "both are you")

    handle_holders = [person for person in candidates if person.handles & incoming.handles]
    for person in handle_holders:
        if len(handle_holders) > 1:
            offer(person, IdentityTier.CONFLICT, "handle on several people")
        elif _names_compatible(incoming, person):
            offer(person, IdentityTier.STRONG, "shared handle")
        else:
            offer(person, IdentityTier.CONFLICT, "shared handle, different names")

    canonical = normalize_name(incoming.canonical_name)
    namesakes = [
        person
        for person in candidates
        if normalize_name(person.canonical_name) == canonical
        and not (person.handles and incoming.handles and not person.handles & incoming.handles)
    ]
    for person in namesakes:
        if len(namesakes) > 1:
            offer(person, IdentityTier.CONFLICT, "several people share this name")
        else:
            offer(person, IdentityTier.MEDIUM, "same full name")

    for person in candidates:
        if person.id in suggestions:
            continue
        if _given_names_overlap(incoming, person):
            offer(person, IdentityTier.WEAK, "shares a first name")

    if not incoming.is_self:
        # The self person is only ever a weak suggestion for someone who is not you.
        for person in candidates:
            current = suggestions.get(person.id)
            if person.is_self and current is not None and current.tier is not IdentityTier.WEAK:
                suggestions[person.id] = IdentitySuggestion(person.id, IdentityTier.WEAK, current.reasons)

    return sorted(suggestions.values(), key=lambda s: (_RANK[s.tier], s.local_id))


def _names_compatible(a: PersonFacts, b: PersonFacts) -> bool:
    if a.names & b.names:
        return True
    words_a = {word for name in a.names for word in name.split(" ")}
    words_b = {word for name in b.names for word in name.split(" ")}
    return bool(words_a & words_b)


def _given_names_overlap(a: PersonFacts, b: PersonFacts) -> bool:
    if a.given_names & b.given_names:
        return True
    return any(given_name_variants(name) & b.given_names for name in a.given_names)
