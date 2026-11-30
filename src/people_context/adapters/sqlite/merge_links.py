"""SQLite persistence for merge links, forget markers, and person-merge redirects."""

from __future__ import annotations

import sqlite3
from datetime import datetime

from people_context.adapters.sqlite.unit_of_work import SqliteUnitOfWork
from people_context.ports.merge_links import ForgetMarker, MergeLink, MergeRedirect

_LINK_COLUMNS = (
    "peer_dataset_id, entity_type, foreign_id, local_id, decision, rejected_local_id, remote_hash, local_hash"
)


class SqliteMergeLinkStore:
    """Read and write the merge bookkeeping tables on one connection.

    Writes join whatever transaction the caller holds, so a link is committed or rolled back with
    the records it describes.
    """

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    @property
    def unit_of_work(self) -> SqliteUnitOfWork:
        return SqliteUnitOfWork(self._conn)

    def dataset_id(self) -> str:
        row = self._conn.execute("SELECT id FROM dataset_identity ORDER BY created_at, id LIMIT 1").fetchone()
        if row is None:
            raise RuntimeError("this database has no dataset identity")
        return str(row["id"])

    def links_for_peer(self, peer_dataset_id: str) -> list[MergeLink]:
        rows = self._conn.execute(
            f"SELECT {_LINK_COLUMNS} FROM merge_links WHERE peer_dataset_id = ? "  # noqa: S608 - fixed constants
            "ORDER BY entity_type, foreign_id, decision, rejected_local_id",
            (peer_dataset_id,),
        ).fetchall()
        return [_link(row) for row in rows]

    def all_links(self) -> list[MergeLink]:
        rows = self._conn.execute(
            f"SELECT {_LINK_COLUMNS} FROM merge_links "  # noqa: S608 - fixed constants
            "ORDER BY peer_dataset_id, entity_type, foreign_id, decision, rejected_local_id"
        ).fetchall()
        return [_link(row) for row in rows]

    def links_to_local(self, local_id: str) -> list[MergeLink]:
        rows = self._conn.execute(
            f"SELECT {_LINK_COLUMNS} FROM merge_links WHERE local_id = ? "  # noqa: S608 - fixed constants
            "ORDER BY peer_dataset_id, entity_type, foreign_id",
            (local_id,),
        ).fetchall()
        return [_link(row) for row in rows]

    def upsert_link(self, link: MergeLink) -> None:
        with SqliteUnitOfWork(self._conn):
            if link.decision != "distinct":
                self._conn.execute(
                    "DELETE FROM merge_links WHERE peer_dataset_id = ? AND entity_type = ? AND foreign_id = ? "
                    "AND decision != 'distinct'",
                    (link.peer_dataset_id, link.entity_type, link.foreign_id),
                )
            self._conn.execute(
                f"INSERT OR REPLACE INTO merge_links ({_LINK_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",  # noqa: S608
                (
                    link.peer_dataset_id,
                    link.entity_type,
                    link.foreign_id,
                    link.local_id,
                    link.decision,
                    link.rejected_local_id or "",
                    link.remote_hash,
                    link.local_hash,
                ),
            )

    def delete_link(self, peer_dataset_id: str, entity_type: str, foreign_id: str) -> None:
        with SqliteUnitOfWork(self._conn):
            self._conn.execute(
                "DELETE FROM merge_links WHERE peer_dataset_id = ? AND entity_type = ? AND foreign_id = ? "
                "AND decision != 'distinct'",
                (peer_dataset_id, entity_type, foreign_id),
            )

    def repoint_local(self, old_local_id: str, new_local_id: str) -> int:
        with SqliteUnitOfWork(self._conn):
            moved = self._conn.execute(
                "UPDATE merge_links SET local_id = ? WHERE local_id = ?", (new_local_id, old_local_id)
            ).rowcount
            # A "not this person" answer about the absorbed person now applies to the survivor.
            self._conn.execute(
                "UPDATE OR IGNORE merge_links SET rejected_local_id = ? WHERE rejected_local_id = ?",
                (new_local_id, old_local_id),
            )
            self._conn.execute("DELETE FROM merge_links WHERE rejected_local_id = ?", (old_local_id,))
        return int(moved)

    def delete_links_to_local(self, local_ids: list[str]) -> int:
        if not local_ids:
            return 0
        with SqliteUnitOfWork(self._conn):
            deleted = 0
            for local_id in local_ids:
                deleted += self._conn.execute(
                    "DELETE FROM merge_links WHERE local_id = ? OR rejected_local_id = ?", (local_id, local_id)
                ).rowcount
        return deleted

    def add_forget_marker(self, marker: ForgetMarker) -> None:
        with SqliteUnitOfWork(self._conn):
            self._conn.execute(
                """INSERT OR IGNORE INTO merge_forget_markers
                   (origin_dataset_id, entity_type, entity_id, scope, created_at) VALUES (?, ?, ?, ?, ?)""",
                (
                    marker.origin_dataset_id,
                    marker.entity_type,
                    marker.entity_id,
                    marker.scope,
                    marker.created_at.isoformat(),
                ),
            )

    def forget_markers(self) -> list[ForgetMarker]:
        rows = self._conn.execute(
            """SELECT origin_dataset_id, entity_type, entity_id, scope, created_at FROM merge_forget_markers
               ORDER BY origin_dataset_id, entity_type, entity_id"""
        ).fetchall()
        return [
            ForgetMarker(
                origin_dataset_id=row["origin_dataset_id"],
                entity_type=row["entity_type"],
                entity_id=row["entity_id"],
                scope=row["scope"],
                created_at=datetime.fromisoformat(row["created_at"]),
            )
            for row in rows
        ]

    def is_forgotten(self, origin_dataset_id: str, entity_type: str, entity_id: str) -> bool:
        row = self._conn.execute(
            "SELECT 1 FROM merge_forget_markers WHERE origin_dataset_id = ? AND entity_type = ? AND entity_id = ?",
            (origin_dataset_id, entity_type, entity_id),
        ).fetchone()
        return row is not None

    def add_redirect(self, redirect: MergeRedirect) -> None:
        with SqliteUnitOfWork(self._conn):
            self._conn.execute(
                """INSERT OR REPLACE INTO merge_redirects (origin_dataset_id, absorbed_id, surviving_id, created_at)
                   VALUES (?, ?, ?, ?)""",
                (
                    redirect.origin_dataset_id,
                    redirect.absorbed_id,
                    redirect.surviving_id,
                    redirect.created_at.isoformat(),
                ),
            )
            # A chain A->B then B->C must read as A->C, or a peer would re-point to a gone person.
            self._conn.execute(
                "UPDATE merge_redirects SET surviving_id = ? WHERE origin_dataset_id = ? AND surviving_id = ?",
                (redirect.surviving_id, redirect.origin_dataset_id, redirect.absorbed_id),
            )

    def redirects(self) -> list[MergeRedirect]:
        rows = self._conn.execute(
            """SELECT origin_dataset_id, absorbed_id, surviving_id, created_at FROM merge_redirects
               ORDER BY origin_dataset_id, absorbed_id"""
        ).fetchall()
        return [
            MergeRedirect(
                origin_dataset_id=row["origin_dataset_id"],
                absorbed_id=row["absorbed_id"],
                surviving_id=row["surviving_id"],
                created_at=datetime.fromisoformat(row["created_at"]),
            )
            for row in rows
        ]


def _link(row: sqlite3.Row) -> MergeLink:
    return MergeLink(
        peer_dataset_id=row["peer_dataset_id"],
        entity_type=row["entity_type"],
        foreign_id=row["foreign_id"],
        local_id=row["local_id"],
        decision=row["decision"],
        rejected_local_id=row["rejected_local_id"] or None,
        remote_hash=row["remote_hash"],
        local_hash=row["local_hash"],
    )
