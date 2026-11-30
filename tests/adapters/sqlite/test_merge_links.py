"""Merge link, forget marker, and redirect persistence."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from people_context.adapters.sqlite import SqliteMergeLinkStore, open_db
from people_context.cli import main
from people_context.ports.merge_links import ForgetMarker, MergeLink, MergeRedirect

_NOW = datetime(2026, 11, 30, 12, tzinfo=UTC)


@pytest.fixture
def store(tmp_path: Path) -> SqliteMergeLinkStore:
    return SqliteMergeLinkStore(open_db(tmp_path / "a.db"))


def _dataset_id(path: Path) -> str:
    conn = open_db(path)
    try:
        return SqliteMergeLinkStore(conn).dataset_id()
    finally:
        conn.close()


def test_a_new_database_has_one_stable_dataset_id(tmp_path: Path) -> None:
    first = _dataset_id(tmp_path / "a.db")
    assert _dataset_id(tmp_path / "a.db") == first
    conn = open_db(tmp_path / "a.db")
    assert conn.execute("SELECT COUNT(*) FROM dataset_identity").fetchone()[0] == 1
    conn.close()


def test_two_databases_have_different_dataset_ids(tmp_path: Path) -> None:
    assert _dataset_id(tmp_path / "a.db") != _dataset_id(tmp_path / "b.db")


def test_upsert_then_repoint_moves_every_link_to_the_survivor(store: SqliteMergeLinkStore) -> None:
    store.upsert_link(MergeLink("PEER", "person", "F1", "L1", "linked", None, "h1", "h2"))
    assert store.repoint_local("L1", "L2") == 1
    assert store.links_for_peer("PEER")[0].local_id == "L2"


def test_repointing_carries_a_rejection_over_to_the_survivor(store: SqliteMergeLinkStore) -> None:
    store.upsert_link(MergeLink("PEER", "person", "F1", None, "distinct", "L1"))
    store.repoint_local("L1", "L2")
    assert [link.rejected_local_id for link in store.links_for_peer("PEER")] == ["L2"]


def test_distinct_links_allow_several_rejections_for_one_foreign_person(store: SqliteMergeLinkStore) -> None:
    store.upsert_link(MergeLink("PEER", "person", "F1", None, "distinct", "L1"))
    store.upsert_link(MergeLink("PEER", "person", "F1", None, "distinct", "L2"))
    store.upsert_link(MergeLink("PEER", "person", "F1", "L3", "created"))
    links = store.links_for_peer("PEER")
    assert sorted((link.decision, link.rejected_local_id) for link in links) == [
        ("created", None),
        ("distinct", "L1"),
        ("distinct", "L2"),
    ]


def test_a_second_non_distinct_link_for_one_foreign_id_replaces_the_first(store: SqliteMergeLinkStore) -> None:
    store.upsert_link(MergeLink("PEER", "fact", "F1", None, "declined", remote_hash="h1"))
    store.upsert_link(MergeLink("PEER", "fact", "F1", "L1", "created", remote_hash="h2", local_hash="h3"))
    assert store.links_for_peer("PEER") == [MergeLink("PEER", "fact", "F1", "L1", "created", None, "h2", "h3")]


def test_deleting_links_to_a_local_record_leaves_others(store: SqliteMergeLinkStore) -> None:
    store.upsert_link(MergeLink("PEER", "fact", "F1", "L1", "created"))
    store.upsert_link(MergeLink("PEER", "fact", "F2", "L2", "created"))
    assert store.delete_links_to_local(["L1"]) == 1
    assert [link.foreign_id for link in store.links_for_peer("PEER")] == ["F2"]


def test_forget_markers_are_idempotent_and_queryable(store: SqliteMergeLinkStore) -> None:
    marker = ForgetMarker("PEER", "fact", "F9", "record", _NOW)
    store.add_forget_marker(marker)
    store.add_forget_marker(marker)
    assert store.is_forgotten("PEER", "fact", "F9")
    assert not store.is_forgotten("PEER", "fact", "F8")
    assert store.forget_markers() == [marker]


def test_redirect_chains_collapse_to_the_final_survivor(store: SqliteMergeLinkStore) -> None:
    store.add_redirect(MergeRedirect("ME", "A", "B", _NOW))
    store.add_redirect(MergeRedirect("ME", "B", "C", _NOW))
    assert sorted((r.absorbed_id, r.surviving_id) for r in store.redirects()) == [("A", "C"), ("B", "C")]


def test_sync_pull_into_a_fresh_database_keeps_the_destinations_dataset_id(tmp_path: Path) -> None:
    source, target = tmp_path / "a.db", tmp_path / "b.db"
    source_id, target_id = _dataset_id(source), _dataset_id(target)
    assert main(["--db", str(source), "sync", "push", "--output", str(tmp_path / "out")]) == 0
    assert main(["--db", str(target), "sync", "pull", "--input", str(tmp_path / "out"), "--yes"]) == 0
    assert _dataset_id(target) == target_id != source_id
