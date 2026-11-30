"""`pctx merge` commands: export this database, import another one for review."""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

from people_context.adapters.filesystem.private_file import atomic_write_private_text
from people_context.adapters.runtime import ApplicationRuntime
from people_context.cli.portability import PLAINTEXT_BUNDLE_WARNING
from people_context.domain.merge_bundle import MERGE_BUNDLE_FILENAME, MERGE_ENTITY_TYPES, render_merge_bundle_json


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
    counts = Counter(row.entity_type for row in document.rows)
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
    """Reconcile one merge bundle with this database."""
    raise NotImplementedError
