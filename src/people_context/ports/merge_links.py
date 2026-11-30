"""Ports for merging independently built databases."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol, runtime_checkable

LinkDecision = Literal["linked", "created", "distinct", "declined"]
ForgetScope = Literal["person", "record"]


@dataclass(frozen=True)
class MergeLink:
    """What one record of a peer dataset became here, or a reviewed refusal to link it."""

    peer_dataset_id: str
    entity_type: str
    foreign_id: str
    local_id: str | None
    decision: LinkDecision
    rejected_local_id: str | None = None
    remote_hash: str | None = None
    local_hash: str | None = None


@dataclass(frozen=True)
class ForgetMarker:
    """A hard forget, keyed by the dataset that minted the forgotten id. Carries no content."""

    origin_dataset_id: str
    entity_type: str
    entity_id: str
    scope: ForgetScope
    created_at: datetime


@dataclass(frozen=True)
class MergeRedirect:
    """A local person merge: the absorbed id now lives on as the surviving id."""

    origin_dataset_id: str
    absorbed_id: str
    surviving_id: str
    created_at: datetime


@runtime_checkable
class MergeLinkStore(Protocol):
    """Persist merge links, forget markers, and person-merge redirects."""

    def dataset_id(self) -> str: ...

    def links_for_peer(self, peer_dataset_id: str) -> list[MergeLink]: ...

    def links_to_local(self, local_id: str) -> list[MergeLink]: ...

    def upsert_link(self, link: MergeLink) -> None: ...

    def repoint_local(self, old_local_id: str, new_local_id: str) -> int: ...

    def delete_links_to_local(self, local_ids: list[str]) -> int: ...

    def add_forget_marker(self, marker: ForgetMarker) -> None: ...

    def forget_markers(self) -> list[ForgetMarker]: ...

    def is_forgotten(self, origin_dataset_id: str, entity_type: str, entity_id: str) -> bool: ...

    def add_redirect(self, redirect: MergeRedirect) -> None: ...

    def redirects(self) -> list[MergeRedirect]: ...
