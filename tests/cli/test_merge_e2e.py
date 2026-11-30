"""End-to-end repeated merge between two databases, driven only through the CLI."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest

from people_context.adapters.runtime import build_runtime
from people_context.app.people import RememberPersonInput
from people_context.app.people.remember import AliasInput
from people_context.app.records.corrections import CorrectRecordInput
from people_context.app.records.facts import RecordFactInput
from people_context.cli import main


def _seed(db: Path, people: list[tuple[str, list[str], str | None]], *, self_name: str) -> dict[str, str]:
    runtime = build_runtime(db)
    try:
        runtime.use_cases.remember_person.execute(RememberPersonInput(name=self_name, is_self=True))
        ids = {}
        for name, emails, fact in people:
            person = runtime.use_cases.remember_person.execute(
                RememberPersonInput(name=name, aliases=[AliasInput(value=e, kind="handle") for e in emails])
            ).person
            ids[name] = person.id
            if fact:
                runtime.use_cases.record_fact.execute(
                    RecordFactInput(person_id=person.id, predicate="role", value=fact)
                )
        return ids
    finally:
        runtime.close()


def _merge(source: Path, target: Path, tmp_path: Path, capsys: pytest.CaptureFixture) -> str | None:
    out = tmp_path / "bundle"
    shutil.rmtree(out, ignore_errors=True)
    assert main(["--db", str(source), "merge", "export", "--output", str(out)]) == 0
    capsys.readouterr()
    assert main(["--db", str(target), "merge", "import", "--input", str(out)]) == 0
    printed = capsys.readouterr().out
    found = re.search(r"^Batch (\S+)\.$", printed, re.M)
    return found.group(1) if found else None


def _query(db: Path, sql: str) -> list[str]:
    runtime = build_runtime(db)
    try:
        return sorted(str(row[0]) for row in runtime.conn.execute(sql).fetchall())
    finally:
        runtime.close()


def _names(db: Path) -> list[str]:
    return _query(db, "SELECT canonical_name FROM persons WHERE deleted_at IS NULL")


def _facts(db: Path) -> list[str]:
    return _query(db, "SELECT value FROM facts")


def test_repeated_merges_round_trips_local_merges_and_forgets(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    a, b = tmp_path / "a.db", tmp_path / "b.db"
    _seed(a, [("Xing Lin", ["xing.lin@presight.ai"], "UI fixes")], self_name="Jinyang")
    b_ids = _seed(
        b,
        [("Xing Lin", ["xing.lin@presight.ai"], "Keycloak themes"), ("Hiba", [], "GSOC developer")],
        self_name="Jinyang Wang",
    )

    # 1. First merge: self and Xing Lin are strong; Hiba is new. --accept-strong, then accept Hiba.
    batch = _merge(b, a, tmp_path, capsys)
    assert batch is not None
    assert main(["--db", str(a), "import", "commit", batch, "--accept-strong"]) == 0
    assert main(["--db", str(a), "import", "commit", batch, "--all"]) == 0
    assert _names(a) == ["Hiba", "Jinyang", "Xing Lin"]
    assert _facts(a) == ["GSOC developer", "Keycloak themes", "UI fixes"]

    # 2. An edit on B alone arrives without review; only B's new person is staged.
    runtime = build_runtime(b)
    fact = runtime.conn.execute("SELECT id FROM facts WHERE value = 'Keycloak themes'").fetchone()[0]
    runtime.use_cases.correct_record.execute(
        CorrectRecordInput(entity_type="fact", entity_id=fact, fields={"value": "Keycloak custom themes"})
    )
    runtime.use_cases.remember_person.execute(RememberPersonInput(name="Yevheniia Kryklyvets"))
    runtime.close()
    batch = _merge(b, a, tmp_path, capsys)
    assert batch is not None
    assert "Keycloak custom themes" in _facts(a)
    assert main(["--db", str(a), "import", "commit", batch, "--all"]) == 0
    assert "Yevheniia Kryklyvets" in _names(a)

    # 3. A round trip back into B duplicates nothing B authored.
    batch = _merge(a, b, tmp_path, capsys)
    if batch is not None:
        assert main(["--db", str(b), "import", "commit", batch, "--all"]) == 0
    assert _names(b) == ["Hiba", "Jinyang Wang", "Xing Lin", "Yevheniia Kryklyvets"]
    assert _facts(b) == ["GSOC developer", "Keycloak custom themes", "UI fixes"]

    # 4. A local merge in A, then another merge from B, does not bring the duplicate back.
    runtime = build_runtime(a)
    duplicate = runtime.use_cases.remember_person.execute(RememberPersonInput(name="Yev K")).person.id
    yev = runtime.conn.execute("SELECT id FROM persons WHERE canonical_name = 'Yevheniia Kryklyvets'").fetchone()[0]
    runtime.use_cases.merge_people.execute(duplicate, yev)
    runtime.close()
    batch = _merge(b, a, tmp_path, capsys)
    assert batch is None
    assert _names(a).count("Yevheniia Kryklyvets") + _names(a).count("Yev K") == 1

    # 5. Forgetting Hiba in B removes her from A, and a stale bundle cannot bring her back.
    stale = tmp_path / "stale"
    assert main(["--db", str(b), "merge", "export", "--output", str(stale)]) == 0
    runtime = build_runtime(b)
    runtime.use_cases.forget.execute(b_ids["Hiba"], "person")
    runtime.close()
    _merge(b, a, tmp_path, capsys)
    assert "Hiba" not in _names(a) and "GSOC developer" not in _facts(a)
    assert main(["--db", str(a), "merge", "import", "--input", str(stale)]) == 0
    assert "Hiba" not in _names(a)


def test_merge_import_refuses_a_malformed_bundle_without_echoing_it(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    bundle = tmp_path / "people-context-merge-bundle.json"
    bundle.write_text('{"format": "people-context-merge-bundle", "version": 1, "secret": "Hiba diagnosis"}')
    assert main(["--db", str(tmp_path / "a.db"), "merge", "import", "--input", str(bundle)]) == 1
    err = capsys.readouterr().err
    assert "invalid_merge_bundle" in err and "diagnosis" not in err
