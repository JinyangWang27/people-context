"""Identity evidence tiers for merging."""

from __future__ import annotations

from typing import Any

from people_context.domain.merge_identity import IdentityTier, person_facts, suggest_identities


def _row(person_id: str, name: str, *handles: str, is_self: bool = False, aliases: tuple[str, ...] = ()) -> Any:
    return person_facts(
        {
            "id": person_id,
            "canonical_name": name,
            "is_self": is_self,
            "aliases": [{"value": h, "kind": "handle"} for h in handles]
            + [{"value": a, "kind": "nickname"} for a in aliases],
        }
    )


def _tiers(incoming: Any, *local: Any, excluded: frozenset[str] = frozenset()) -> list[tuple[str, IdentityTier]]:
    return [(s.local_id, s.tier) for s in suggest_identities(incoming, list(local), excluded)]


def test_a_shared_email_with_compatible_names_is_strong() -> None:
    assert _tiers(_row("F", "Xing Lin", "x@p.ai"), _row("L", "Lin Xing", "x@p.ai")) == [("L", IdentityTier.STRONG)]


def test_a_shared_email_with_different_names_is_a_conflict() -> None:
    assert _tiers(_row("F", "Xing Lin", "x@p.ai"), _row("L", "Hiba Saleh", "x@p.ai")) == [("L", IdentityTier.CONFLICT)]


def test_one_handle_on_two_local_people_flags_both() -> None:
    incoming = _row("F", "Xing Lin", "x@p.ai")
    assert _tiers(incoming, _row("L1", "Xing Lin", "x@p.ai"), _row("L2", "Xing", "x@p.ai")) == [
        ("L1", IdentityTier.CONFLICT),
        ("L2", IdentityTier.CONFLICT),
    ]


def test_same_full_name_without_handles_is_medium() -> None:
    assert _tiers(_row("F", "Xing Lin"), _row("L", "xing  lin")) == [("L", IdentityTier.MEDIUM)]


def test_same_name_with_different_handles_on_both_sides_is_not_medium() -> None:
    assert _tiers(_row("F", "Xing Lin", "a@p.ai"), _row("L", "Xing Lin", "b@q.ai")) == [("L", IdentityTier.WEAK)]


def test_two_local_people_with_the_incoming_name_are_both_conflicts() -> None:
    assert _tiers(_row("F", "Hiba"), _row("L1", "Hiba"), _row("L2", "Hiba")) == [
        ("L1", IdentityTier.CONFLICT),
        ("L2", IdentityTier.CONFLICT),
    ]


def test_first_name_only_overlap_is_weak() -> None:
    assert _tiers(_row("F", "Alexander Petrov"), _row("L", "Alex Morgan")) == [("L", IdentityTier.WEAK)]
    assert _tiers(_row("F", "Xing Lin"), _row("L", "Hiba")) == []


def test_two_selves_pair_strongly_and_self_never_ranks_above_weak_otherwise() -> None:
    assert _tiers(_row("F", "Jinyang", is_self=True), _row("L", "Jin", is_self=True)) == [("L", IdentityTier.STRONG)]
    assert _tiers(_row("F", "Jinyang Wang"), _row("L", "Jinyang Wang", is_self=True)) == [("L", IdentityTier.WEAK)]


def test_distinct_decisions_are_never_suggested_again() -> None:
    assert _tiers(_row("F", "Hiba", "h@p.ai"), _row("L", "Hiba", "h@p.ai"), excluded=frozenset({"L"})) == []
