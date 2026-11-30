"""`pctx merge` commands: export this database, import another one for review."""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

from people_context.adapters.filesystem.private_file import atomic_write_private_text
from people_context.adapters.runtime import ApplicationRuntime
from people_context.app.imports.models import ImportPipelineError
from people_context.cli.portability import PLAINTEXT_BUNDLE_WARNING
from people_context.domain.merge_bundle import MERGE_BUNDLE_FILENAME, MERGE_ENTITY_TYPES, render_merge_bundle_json
from people_context.domain.sync_bundle import SyncBundleError


def cmd_merge_export(runtime: ApplicationRuntime, args: argparse.Namespace) -> int:
    """Write one merge bundle as an owner-only file."""
    document = runtime.use_cases.export_merge_bundle.execute()
    directory = Path(args.output).expanduser()
    try:
        directory.mkdir(parents=True, exist_ok=True)
        destination = atomic_write_private_text(directory / MERGE_BUNDLE_FILENAME, render_merge_bundle_json(document))
    except OSError as exc:
        print(f"Cannot write the merge bundle to {directory}: {exc.strerror or exc}", file=sys.stderr)
        return 1
    counts: Counter[str] = Counter(row.entity_type for row in document.rows)
    print(f"Wrote merge bundle to {destination}.")
    print(
        ", ".join(f"{entity_type.replace('_', ' ')} {counts[entity_type]}" for entity_type in MERGE_ENTITY_TYPES) + "."
    )
    print(
        f"Forget markers {len(document.forget_markers)}, merge redirects {len(document.merge_redirects)}, "
        f"dataset {document.dataset_id}."
    )
    print(PLAINTEXT_BUNDLE_WARNING)
    return 0


def cmd_merge_import(runtime: ApplicationRuntime, args: argparse.Namespace) -> int:
    """Reconcile one merge bundle with this database and stage what needs review."""
    source = Path(args.input).expanduser()
    if source.is_dir():
        source = source / MERGE_BUNDLE_FILENAME
    try:
        text = source.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"Cannot read the merge bundle at {source}: {exc.strerror or exc}", file=sys.stderr)
        return 1
    except UnicodeDecodeError:
        print(f"Cannot read the merge bundle at {source}: the file is not UTF-8 text.", file=sys.stderr)
        return 1
    use_case = runtime.use_cases.import_merge_bundle
    try:
        document = use_case.parse(text)
    except SyncBundleError as exc:
        print(f"Refusing to merge {source} ({exc.code}):", file=sys.stderr)
        for detail in exc.details:
            print(f"  {detail}", file=sys.stderr)
        print("No changes were made.", file=sys.stderr)
        return 1
    try:
        result = use_case.execute(document, replace=args.replace)
    except ImportPipelineError as exc:
        print(f"Refusing to merge {source} ({exc.code}): {exc}", file=sys.stderr)
        if exc.details.get("batch_id"):
            print(
                f"  Pending batch {exc.details['batch_id']}: review it with `pctx import review "
                f"{exc.details['batch_id']}`, or run again with --replace to withdraw it.",
                file=sys.stderr,
            )
        print("No changes were made.", file=sys.stderr)
        return 1
    applied, staged = result.applied, result.staged
    print(f"Merged from dataset {result.peer}.")
    print(
        f"Applied without review: {applied['forgotten']} forgotten, {applied['updated']} updated, "
        f"{applied['linked']} linked; {result.dropped} dropped."
    )
    if result.batch_id is None:
        print("Nothing needs review.")
        return 0
    print(
        f"Staged for review: {staged['people']} people ({staged['strong']} strong matches), "
        f"{staged['records']} records, {staged['conflicts']} conflicts, {staged['removals']} removals, "
        f"{staged['local_merges']} local merges."
    )
    print(f"Batch {result.batch_id}.")
    print(f"Review with: pctx import review {result.batch_id}")
    print(f"Confirm all strong matches with: pctx import commit {result.batch_id} --accept-strong")
    return 0
