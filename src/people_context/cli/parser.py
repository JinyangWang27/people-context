"""Argument parser for the human CLI."""

from __future__ import annotations

import argparse
from datetime import datetime
from typing import get_args

from people_context import __version__
from people_context.adapters.importers.router import SUPPORTED_IMPORT_SOURCES
from people_context.app.capture import CaptureKind
from people_context.app.exports import DEFAULT_VCARD_VERSION
from people_context.app.groups.queries import DEFAULT_GROUP_LIMIT, MAX_GROUP_LIMIT, MIN_GROUP_LIMIT
from people_context.app.imports import (
    DEFAULT_SOURCE_PAGE_LIMIT,
    MAX_SOURCE_PAGE_LIMIT,
    MIN_SOURCE_PAGE_LIMIT,
)
from people_context.app.insights import (
    DEFAULT_STALE_LIMIT,
    DEFAULT_THRESHOLD_DAYS,
    DEFAULT_TIMELINE_LIMIT,
    DEFAULT_WINDOW_DAYS,
    MAX_STALE_LIMIT,
    MAX_THRESHOLD_DAYS,
    MAX_TIMELINE_LIMIT,
    MAX_WINDOW_DAYS,
    MIN_STALE_LIMIT,
    MIN_THRESHOLD_DAYS,
    MIN_TIMELINE_LIMIT,
    MIN_WINDOW_DAYS,
)
from people_context.app.records import FINDING_CODES
from people_context.app.sync import (
    DEFAULT_INTERVAL_SECONDS,
    MAX_INTERVAL_SECONDS,
    MIN_INTERVAL_SECONDS,
)
from people_context.cli.setup import CLIENTS, SCOPES, TOOL_SETS
from people_context.domain.group import GroupKind, MembershipRole, TemporalBasis
from people_context.domain.person import AliasKind
from people_context.domain.shared import Sensitivity
from people_context.domain.trait import TraitCategory
from people_context.ports.vcard import SUPPORTED_VCARD_VERSIONS

CAPTURE_KINDS: tuple[str, ...] = tuple(get_args(CaptureKind))


def _person_name(value: str) -> str:
    """Reject a blank name at the boundary, where the other bad arguments are already reported.

    `remember` is the one person-addressed command that builds a validated model, so a blank name
    reached Pydantic and printed its error where every sibling command prints a diagnostic.
    """
    stripped = value.strip()
    if not stripped:
        raise argparse.ArgumentTypeError("a person name is required; got only whitespace")
    return stripped


def _timestamp(value: str) -> datetime:
    """Parse an ISO 8601 argument, so a typo is argparse's usage error rather than a traceback."""
    try:
        return datetime.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"{value!r} is not an ISO 8601 date or datetime (for example 2026-08-20 or 2026-08-20T15:00:00Z)"
        ) from exc


def _add_page_arguments(parser: argparse.ArgumentParser, subject: str) -> None:
    """Add the shared bounded-page arguments to one inspection command.

    Both source commands page the same way and are validated by the same application rules, so
    they declare the same two flags rather than two spellings of one contract.
    """
    parser.add_argument(
        "--limit",
        type=int,
        default=DEFAULT_SOURCE_PAGE_LIMIT,
        help=f"Maximum {subject} in one page ({MIN_SOURCE_PAGE_LIMIT}-{MAX_SOURCE_PAGE_LIMIT}).",
    )
    parser.add_argument(
        "--cursor",
        default=None,
        help="Opaque cursor from a previous page's `next_cursor`; omit it to start from the first page.",
    )


def _add_group_parser(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Add `pctx group` and its management and read subcommands (M28.1)."""
    group_cmd = subparsers.add_parser("group", help="Manage identified groups and membership assertions.")
    commands = group_cmd.add_subparsers(dest="group_command", required=True)
    levels = [level.value for level in Sensitivity]

    def json_flag(parser: argparse.ArgumentParser, what: str) -> None:
        parser.add_argument("--json", action="store_true", help=f"Print {what} as JSON instead of text.")

    def read_flags(parser: argparse.ArgumentParser, subject: str) -> None:
        parser.add_argument(
            "--limit",
            type=int,
            default=DEFAULT_GROUP_LIMIT,
            help=f"Maximum {subject} in one page ({MIN_GROUP_LIMIT}..{MAX_GROUP_LIMIT}).",
        )
        parser.add_argument(
            "--include-sensitive",
            action="store_true",
            help="Include sensitive and restricted groups and memberships, which MCP reads never disclose.",
        )
        json_flag(parser, "the versioned JSON document")

    create = commands.add_parser("create", help="Create a new group; an equal name never reuses an existing one.")
    create.add_argument("name", help="Group name, e.g. 'Class 1, Grade 6'.")
    create.add_argument("--kind", required=True, choices=[kind.value for kind in GroupKind], help="Kind of group.")
    create.add_argument("--organization", default=None, help="Existing organization id to place the group under.")
    create.add_argument("--sensitivity", choices=levels, default=Sensitivity.PERSONAL.value)
    json_flag(create, "the created group")

    find = commands.add_parser("find", help="List candidate groups by name; matches are not identity.")
    find.add_argument("name", nargs="?", default=None, help="Text the normalized group name contains.")
    find.add_argument("--kind", default=None, choices=[kind.value for kind in GroupKind])
    read_flags(find, "groups")

    show = commands.add_parser("show", help="Show one group and a bounded page of its memberships.")
    show.add_argument("group_id", help="Group id.")
    read_flags(show, "memberships")

    add_member = commands.add_parser("add-member", help="Record that a person held a role in a group.")
    add_member.add_argument("group_id", help="Group id.")
    add_member.add_argument("person", help="A person id, or a name to resolve.")
    add_member.add_argument("--role", choices=[role.value for role in MembershipRole], default="member")
    add_member.add_argument("--from", dest="valid_from", default=None, help="Known start date (YYYY-MM-DD).")
    add_member.add_argument("--to", dest="valid_to", default=None, help="Known end date (YYYY-MM-DD).")
    add_member.add_argument(
        "--basis",
        choices=[basis.value for basis in TemporalBasis],
        default=None,
        help="What the dates assert; inferred from them when omitted, except `ongoing`.",
    )
    add_member.add_argument("--confidence", type=float, default=None)
    add_member.add_argument("--sensitivity", choices=levels, default=Sensitivity.PERSONAL.value)
    add_member.add_argument("--stated-by", default=None, help="Who asserted this membership.")
    json_flag(add_member, "the created membership")

    close_member = commands.add_parser("close-member", help="Record the last day a membership held.")
    close_member.add_argument("membership_id", help="Membership id.")
    close_member.add_argument("--ended-on", required=True, help="Last day of the membership (YYYY-MM-DD).")
    json_flag(close_member, "the closed membership")

    correct = commands.add_parser("correct", help="Correct an erroneous group or membership in place.")
    correct.add_argument("entity", choices=["group", "membership"])
    correct.add_argument("entity_id", help="Group or membership id.")
    correct.add_argument(
        "--set",
        action="append",
        required=True,
        metavar="FIELD=VALUE",
        help="Field to correct; repeatable. An empty value clears an optional field.",
    )
    json_flag(correct, "the corrected record")

    memberships = commands.add_parser("memberships", help="List one person's memberships with each group.")
    memberships.add_argument("person", help="A person id, or a name to resolve.")
    read_flags(memberships, "memberships")

    shared = commands.add_parser("shared", help="Explain how two people share groups, and when (M28.2).")
    shared.add_argument("person_a", help="A person id, or a name to resolve.")
    shared.add_argument("person_b", help="A person id, or a name to resolve.")
    read_flags(shared, "connections and direct relationships")


def build_parser() -> argparse.ArgumentParser:
    """Build the top-level argparse parser and its subcommands."""
    parser = argparse.ArgumentParser(prog="pctx", description="Inspect and search your people data.")
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
        help="Print the installed people-context version and exit.",
    )
    parser.add_argument("--db", default=None, help="Explicit database path, overriding other resolution sources.")
    parser.add_argument(
        "--encrypted",
        action="store_true",
        help=(
            "Open the database with SQLCipher using the PEOPLE_CONTEXT_DB_KEY environment variable; "
            "refuses to run without a non-empty key."
        ),
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    db_path = subparsers.add_parser("db-path", help="Print the resolved database path.")
    db_path.add_argument("-v", "--verbose", action="store_true", help="Show the full resolution trace.")

    subparsers.add_parser(
        "health",
        help="Check uv, dependencies, your database (read-only), and an MCP handshake on a temporary database.",
    )

    list_cmd = subparsers.add_parser("list", help="List known people.")
    list_cmd.add_argument("--all", action="store_true", help="Include soft-deleted people.")
    list_cmd.add_argument("--limit", type=int, default=None, help="Maximum number of people to list.")
    list_cmd.add_argument(
        "--json",
        action="store_true",
        help="Print the versioned person-index JSON document instead of the table.",
    )

    brief = subparsers.add_parser("brief", help="Compose one person's deterministic brief.")
    brief.add_argument("person", help="A person id, or a name to resolve.")
    brief.add_argument(
        "--include-sensitive",
        action="store_true",
        help="Widen the context records to sensitive and restricted ones; guidance stays ordinary.",
    )
    brief.add_argument(
        "--include-history",
        action="store_true",
        help="Add a bounded newest-first history section composed from this person's timeline.",
    )
    brief.add_argument(
        "--history-limit",
        type=int,
        default=None,
        help=(
            f"Entries in the history section ({MIN_TIMELINE_LIMIT}..{MAX_TIMELINE_LIMIT}, "
            f"default {DEFAULT_TIMELINE_LIMIT}); requires --include-history."
        ),
    )
    brief.add_argument(
        "--json",
        action="store_true",
        help="Print the versioned brief JSON document instead of Markdown.",
    )
    brief.add_argument("--output", default=None, help="Write to this owner-only file instead of stdout.")

    browse = subparsers.add_parser(
        "browse",
        help="Serve a local page to browse people and review import batches on 127.0.0.1 until Ctrl-C.",
    )
    browse.add_argument("--open", action="store_true", help="Open the printed URL in the default browser.")
    browse.add_argument(
        "--port",
        type=int,
        default=0,
        help="Loopback port to listen on (default: an ephemeral port). There is no host option.",
    )
    browse.add_argument(
        "--lang",
        default=None,
        help="Language the page opens in: en or zh-CN (default: PEOPLE_CONTEXT_BROWSE_LANG, then "
        "browse_lang in config.toml, then en). The page's 中文 / EN button switches it while open.",
    )

    search = subparsers.add_parser("search", help="Ranked search results for a name query.")
    search.add_argument("query")
    search.add_argument("--limit", type=int, default=10, help="Maximum number of results.")

    remember = subparsers.add_parser(
        "remember",
        help="Record one statement about one person: resolves the name, creates them if new, writes once.",
    )
    remember.add_argument(
        "person", type=_person_name, help="An active person id, or a name or alias as you would say it."
    )
    remember.add_argument("note", nargs="?", default=None, help="What to remember; classified unless --kind is given.")
    remember.add_argument("--kind", choices=CAPTURE_KINDS, default="auto", help="Record kind (default: auto).")
    remember.add_argument(
        "--occurred-at",
        default=None,
        type=_timestamp,
        metavar="WHEN",
        help="When an interaction happened (ISO 8601); required when the note says it was earlier.",
    )
    remember.add_argument("--org", default=None, help="Organisation; records an affiliation.")
    remember.add_argument("--role", default=None, help="Role at --org (default: member).")
    remember.add_argument("--relationship", default=None, help="How you relate to them, e.g. manager_of.")
    remember.add_argument(
        "--subject",
        default=None,
        help="An existing person (id or name) --relationship runs from instead of you, e.g. --subject Dmitrii "
        "--relationship reports_to.",
    )
    remember.add_argument("--predicate", default=None, help="Fact predicate (default: note).")
    remember.add_argument(
        "--trait-category",
        choices=[category.value for category in TraitCategory],
        default=None,
        help="Trait category when the note is a trait.",
    )
    remember.add_argument(
        "--sensitivity",
        choices=[level.value for level in Sensitivity],
        default=Sensitivity.PERSONAL.value,
        help="Disclosure level of the recorded note (default: personal).",
    )
    remember.add_argument("--json", action="store_true", help="Print the result document instead of a summary.")

    show = subparsers.add_parser("show", help="Show a person's full record.")
    show.add_argument("person", help="A person id, or a name to resolve.")

    stale = subparsers.add_parser("stale", help="Report people you have not interacted with recently.")
    stale.add_argument("--category", default=None, help="Only people with this relationship-to-self category.")
    stale.add_argument(
        "--threshold-days",
        type=int,
        default=DEFAULT_THRESHOLD_DAYS,
        help=f"Minimum days since the last ordinary interaction ({MIN_THRESHOLD_DAYS}..{MAX_THRESHOLD_DAYS}).",
    )
    stale.add_argument(
        "--limit",
        type=int,
        default=DEFAULT_STALE_LIMIT,
        help=f"Maximum number of reported people ({MIN_STALE_LIMIT}..{MAX_STALE_LIMIT}).",
    )
    stale.add_argument(
        "--interacted-only",
        action="store_true",
        help="Leave out people with no ordinary interaction at all.",
    )

    timeline = subparsers.add_parser(
        "timeline",
        help="Print one person's bounded chronology of durable records, newest first.",
    )
    timeline.add_argument("person", help="A person id, or a name to resolve.")
    timeline.add_argument(
        "--limit",
        type=int,
        default=DEFAULT_TIMELINE_LIMIT,
        help=f"Maximum entries in one page ({MIN_TIMELINE_LIMIT}..{MAX_TIMELINE_LIMIT}).",
    )
    timeline.add_argument(
        "--include-sensitive",
        action="store_true",
        help="Include sensitive and restricted records, which the MCP timeline never discloses.",
    )
    timeline.add_argument(
        "--json",
        action="store_true",
        help="Print the versioned timeline JSON document instead of the human table.",
    )

    upcoming = subparsers.add_parser("upcoming", help="Report birthdays and dated reminders coming up.")
    upcoming.add_argument(
        "--window-days",
        type=int,
        default=DEFAULT_WINDOW_DAYS,
        help=f"Inclusive number of days ahead to report ({MIN_WINDOW_DAYS}..{MAX_WINDOW_DAYS}).",
    )
    upcoming.add_argument("--person", default=None, help="Only this person; an id, or a name to resolve.")

    doctor = subparsers.add_parser("doctor", help="Report data-quality findings without repairing anything.")
    doctor.add_argument(
        "--json",
        action="store_true",
        help="Print the versioned doctor JSON document instead of the human report.",
    )
    doctor.add_argument(
        "--only",
        default=None,
        metavar="CODE[,CODE...]",
        help=f"Report only these finding codes ({', '.join(FINDING_CODES)}).",
    )

    stats = subparsers.add_parser("stats", help="Report aggregate-only counts and storage for this database.")
    stats.add_argument(
        "--json",
        action="store_true",
        help="Print the versioned stats JSON document instead of the human report.",
    )
    stats.add_argument(
        "--include-path",
        action="store_true",
        help="Include the resolved database path, which is redacted by default.",
    )

    export = subparsers.add_parser("export", help="JSON dump of all people.")
    export.add_argument("--output", default=None, help="Write to this file instead of stdout.")

    export_vault = subparsers.add_parser("export-vault", help="Export an Obsidian relationship vault.")
    export_vault.add_argument("--output", required=True, help="Empty or marker-owned output directory.")
    export_vault.add_argument(
        "--include-sensitive",
        action="store_true",
        help="Include sensitive and restricted facts in files outside server disclosure controls.",
    )

    export_vcard = subparsers.add_parser(
        "export-vcard",
        help="Export active people as deterministic vCards the bundled importer reads back.",
    )
    export_vcard.add_argument("--output", default=None, help="Write to this owner-only file instead of stdout.")
    export_vcard.add_argument(
        "--include-sensitive",
        action="store_true",
        help="Allow a sensitive or restricted birthday fact to supply BDAY.",
    )
    export_vcard.add_argument(
        "--version",
        choices=list(SUPPORTED_VCARD_VERSIONS),
        default=DEFAULT_VCARD_VERSION,
        help=f"vCard dialect to write (default {DEFAULT_VCARD_VERSION}).",
    )

    reminders_ics = subparsers.add_parser(
        "reminders-ics",
        help="Export active dated reminders as an owner-only iCalendar file.",
    )
    reminders_ics.add_argument(
        "--output",
        required=True,
        help="Destination .ics file; an existing file is atomically replaced.",
    )

    edit = subparsers.add_parser("edit", help="Edit a person's name fields or summary.")
    edit.add_argument("person", help="An active person id, or a name to resolve.")
    edit.add_argument("--name", default=None, help="New canonical name.")
    edit.add_argument("--summary", default=None, help="New summary.")
    edit.add_argument("--preferred-name", default=None, help="How you address them; empty clears it.")
    edit.add_argument("--given-name", default=None, help="Explicit given name; empty clears it.")
    edit.add_argument("--family-name", default=None, help="Explicit family name; empty clears it.")
    edit.add_argument(
        "--family-name-first",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Place the family name first in the generated full name.",
    )

    add_alias = subparsers.add_parser("add-alias", help="Add an alias to a person.")
    add_alias.add_argument("person", help="An active person id, or a name to resolve.")
    add_alias.add_argument("value")
    add_alias.add_argument("--kind", choices=[kind.value for kind in AliasKind], default=AliasKind.OTHER.value)
    add_alias.add_argument("--lang", default=None)
    add_alias.add_argument("--script", default=None)

    remove_alias = subparsers.add_parser("remove-alias", help="Remove an alias from a person.")
    remove_alias.add_argument("person", help="An active person id, or a name to resolve.")
    remove_alias.add_argument("value", help="The alias to remove, matched by normalized value.")

    update_alias = subparsers.add_parser("update-alias", help="Correct an alias of a person in place.")
    update_alias.add_argument("person", help="An active person id, or a name to resolve.")
    update_alias.add_argument("value", help="The alias to change, matched by normalized value.")
    update_alias.add_argument("--to", default=None, help="New alias value.")
    update_alias.add_argument("--kind", choices=[kind.value for kind in AliasKind], default=None)
    update_alias.add_argument("--lang", default=None)
    update_alias.add_argument("--script", default=None)

    set_cmd = subparsers.add_parser("set", help="Set a supported user preference.")
    set_cmd.add_argument("key")
    set_cmd.add_argument("value")

    delete = subparsers.add_parser("delete", help="Permanently forget a person and their linked data.")
    delete.add_argument("person", help="An active person id, or a name to resolve.")
    delete.add_argument("--yes", action="store_true", help="Skip the confirmation prompt.")

    relate = subparsers.add_parser(
        "relate",
        help="Record how one or more people relate to another, e.g. `relate Eli Pat reports_to Dana`.",
    )
    relate.add_argument("subjects", nargs="+", metavar="PERSON", help="An active person id, or a name to resolve.")
    relate.add_argument("type", help="Relationship type, e.g. reports_to, manages, colleague_of.")
    relate.add_argument("object", metavar="OTHER", help="An active person id, or a name to resolve.")
    relate.add_argument("--label", default=None, help="Free-text detail for the relationship.")
    relate.add_argument("--from", dest="valid_from", default=None, help="Known start date (YYYY-MM-DD).")
    relate.add_argument("--to", dest="valid_to", default=None, help="Known end date (YYYY-MM-DD).")

    relationship_types = subparsers.add_parser(
        "relationship-types",
        help="List relationship vocabulary or add a custom type.",
    )
    relationship_type_subcommands = relationship_types.add_subparsers(dest="relationship_types_command")
    relationship_type_add = relationship_type_subcommands.add_parser("add", help="Add custom vocabulary.")
    relationship_type_add.add_argument("type")
    relationship_type_add.add_argument("--category", required=True)
    direction = relationship_type_add.add_mutually_exclusive_group()
    direction.add_argument("--inverse", default=None)
    direction.add_argument("--symmetric", action="store_true")
    relationship_type_add.add_argument(
        "--synonym",
        action="append",
        default=[],
        help="Additional synonym; repeat for multiple values.",
    )

    normalize_relationships = subparsers.add_parser(
        "normalize-relationships",
        help="Preview or apply canonical rewrites to existing relationships.",
    )
    normalize_relationships.add_argument("--apply", action="store_true", help="Execute the reported rewrites.")

    sync = subparsers.add_parser("sync", help="Move this database to another device with a bootstrap bundle.")
    sync_subcommands = sync.add_subparsers(dest="sync_command", required=True)
    sync_push = sync_subcommands.add_parser(
        "push",
        help="Write one complete plaintext bootstrap bundle; store or transport it only when encrypted.",
    )
    sync_push.add_argument(
        "--output",
        required=True,
        help="Directory that receives the owner-only people-context-sync-bundle.json file.",
    )
    sync_pull = sync_subcommands.add_parser(
        "pull",
        help="Restore one bootstrap bundle into a freshly initialized, otherwise untouched database.",
    )
    sync_pull.add_argument(
        "--input",
        required=True,
        help="The bundle file, or a directory containing people-context-sync-bundle.json.",
    )
    sync_pull.add_argument("--yes", action="store_true", help="Skip the confirmation prompt.")

    merge = subparsers.add_parser(
        "merge", help="Merge another people-context database into this one, with review of every new identity."
    )
    merge_subcommands = merge.add_subparsers(dest="merge_command", required=True)
    merge_export = merge_subcommands.add_parser(
        "export",
        help="Write this database as a plaintext merge bundle; store or transport it only when encrypted.",
    )
    merge_export.add_argument(
        "--output",
        required=True,
        help="Directory that receives the owner-only people-context-merge-bundle.json file.",
    )
    merge_import = merge_subcommands.add_parser(
        "import",
        help="Reconcile another database's merge bundle with this one and stage what needs review.",
    )
    merge_import.add_argument(
        "--input",
        required=True,
        help="The bundle file, or a directory containing people-context-merge-bundle.json.",
    )
    merge_import.add_argument(
        "--replace",
        action="store_true",
        help="Withdraw a still-pending merge batch from the same database and stage this bundle instead.",
    )

    sync_log = subparsers.add_parser("sync-log", help="Inspect the local replayable changelog.")
    sync_log.add_argument("--limit", type=int, default=50, help="Maximum number of recent entries.")
    sync_log.add_argument("--entity", default=None, help="Filter by exact entity id.")
    sync_log.add_argument(
        "--payloads",
        action="store_true",
        help="Include full replay payloads; hidden by default because they may contain sensitive data.",
    )

    watch = subparsers.add_parser(
        "watch",
        help="Follow the local changelog, printing one JSON object per new entry.",
    )
    watch.add_argument(
        "--interval",
        type=float,
        default=DEFAULT_INTERVAL_SECONDS,
        help=f"Seconds between polls ({MIN_INTERVAL_SECONDS}..{MAX_INTERVAL_SECONDS}).",
    )
    watch.add_argument(
        "--from-start",
        action="store_true",
        help="Replay every existing entry before following new ones.",
    )

    reindex = subparsers.add_parser("reindex", help="Rebuild active-person full-text search rows.")
    reindex.add_argument(
        "--semantic",
        action="store_true",
        help="Explicitly download/cache the pinned multilingual model and atomically rebuild semantic vectors.",
    )

    import_cmd = subparsers.add_parser(
        "import",
        help="Stage a supported local export, review one batch, and commit accepted candidates.",
    )
    import_subcommands = import_cmd.add_subparsers(dest="import_command", required=True)

    import_stage = import_subcommands.add_parser(
        "stage",
        help="Extract one local export into a reviewable staging batch; nothing is committed.",
    )
    import_stage.add_argument("source", choices=list(SUPPORTED_IMPORT_SOURCES), help="Source format to extract.")
    import_stage.add_argument("path", help="Local export file to read.")
    import_stage.add_argument(
        "--self-sender",
        default=None,
        help="Explicit label identifying you in sources that name participants by display label.",
    )
    import_stage.add_argument(
        "--label",
        default=None,
        help="Optional short human label for this source, shown when inspecting import receipts.",
    )
    import_stage.add_argument(
        "--external-source-id",
        default=None,
        help="Optional stable identifier for this source in the system it came from.",
    )
    import_stage.add_argument(
        "--force",
        action="store_true",
        help="Reprocess this exact source again, creating a separate staging batch instead of "
        "reporting the existing one.",
    )
    import_stage.add_argument(
        "--json",
        action="store_true",
        help="Print the versioned staging JSON document instead of the human summary.",
    )

    import_stage_candidates = import_subcommands.add_parser(
        "stage-candidates",
        help="Stage strict agent-extracted candidate JSON into a reviewable batch; nothing is committed.",
    )
    import_stage_candidates.add_argument(
        "--source",
        required=True,
        help="Short label naming what the candidates were distilled from, such as a meeting or note.",
    )
    import_stage_candidates.add_argument(
        "--input",
        required=True,
        metavar="PATH",
        help="Candidate JSON file to read, or `-` to read candidate JSON from stdin.",
    )
    import_stage_candidates.add_argument(
        "--source-kind",
        default=None,
        help="Optional machine category of the material these candidates came from, such as "
        "`meeting_transcript`. Recording one creates an import receipt; it is a source class, "
        "never a person or a title.",
    )
    import_stage_candidates.add_argument(
        "--content-digest",
        default=None,
        metavar="SHA256",
        help="Optional SHA-256 you computed over the source artifact, as 64 lowercase hex "
        "characters. Supplying one lets repeat imports of that exact source be detected.",
    )
    import_stage_candidates.add_argument(
        "--extraction-fingerprint",
        default=None,
        metavar="SHA256",
        help="Optional 64-hex fingerprint of your own extraction configuration; omit it rather than inventing one.",
    )
    import_stage_candidates.add_argument(
        "--label",
        default=None,
        help="Optional short human label for this source, shown when inspecting import receipts.",
    )
    import_stage_candidates.add_argument(
        "--external-source-id",
        default=None,
        help="Optional stable identifier for this source in the system it came from.",
    )
    import_stage_candidates.add_argument(
        "--json",
        action="store_true",
        help="Print the versioned staging JSON document instead of the human summary.",
    )

    import_review = import_subcommands.add_parser("review", help="Show every staged candidate in one batch.")
    import_review.add_argument("batch_id", help="Batch id reported by `pctx import stage`.")
    review_output = import_review.add_mutually_exclusive_group()
    review_output.add_argument(
        "--json",
        action="store_true",
        help="Print the versioned review JSON document instead of the human listing.",
    )
    review_output.add_argument(
        "--interactive",
        action="store_true",
        help="Step through pending candidates: accept, skip, withdraw, or edit each, then commit the accepted set.",
    )

    import_amend = import_subcommands.add_parser(
        "amend",
        help="Correct one staged candidate before it is committed.",
    )
    import_amend.add_argument("batch_id", help="Batch id reported by `pctx import stage`.")
    import_amend.add_argument("candidate_id", help="Canonical candidate id shown by `pctx import review`.")
    import_amend.add_argument(
        "--patch",
        required=True,
        metavar="JSON",
        help="JSON object of candidate fields to replace, or `-` to read it from stdin.",
    )
    import_amend.add_argument(
        "--json",
        action="store_true",
        help="Print the refreshed review JSON document for the whole batch.",
    )

    import_reject = import_subcommands.add_parser(
        "reject",
        help="Withdraw staged candidates so they are never committed.",
    )
    import_reject.add_argument("batch_id", help="Batch id reported by `pctx import stage`.")
    import_reject.add_argument(
        "candidate_id",
        nargs="+",
        metavar="CANDIDATE_ID",
        help="Canonical candidate id to withdraw; name several to withdraw them together.",
    )
    import_reject.add_argument(
        "--json",
        action="store_true",
        help="Print the refreshed review JSON document for the whole batch.",
    )

    import_edit = import_subcommands.add_parser(
        "edit",
        help="Edit a staged batch's review document in $VISUAL or $EDITOR, then apply it.",
    )
    import_edit.add_argument("batch_id", help="Batch id reported by `pctx import stage`.")
    edit_mode = import_edit.add_mutually_exclusive_group()
    edit_mode.add_argument(
        "--from",
        dest="from_file",
        metavar="FILE",
        default=None,
        help="Apply an already-edited review document from FILE, or `-` for stdin, without opening an editor.",
    )
    edit_mode.add_argument(
        "--no-commit",
        action="store_true",
        help="Apply the edits without asking whether to commit the pending candidates.",
    )

    import_commit = import_subcommands.add_parser("commit", help="Commit accepted candidates from one batch.")
    import_commit.add_argument("batch_id", help="Batch id reported by `pctx import stage`.")
    selection = import_commit.add_mutually_exclusive_group(required=True)
    selection.add_argument("--all", action="store_true", help="Accept every candidate in the batch.")
    selection.add_argument(
        "--accept-strong",
        action="store_true",
        help="Merge batches: accept every strong identity match and every new record, nothing else.",
    )
    selection.add_argument(
        "--accept",
        action="extend",
        nargs="+",
        default=[],
        metavar="SELECTION",
        help="Candidates to accept: `#n` ordinals, ranges such as 3-5, or canonical ids, comma- or space-separated.",
    )
    import_commit.add_argument(
        "--json",
        action="store_true",
        help="Print the versioned commit JSON document instead of the human summary.",
    )

    sources = subparsers.add_parser(
        "sources",
        help="List local import receipts, newest first, one bounded page at a time.",
    )
    _add_page_arguments(sources, "sources")
    sources.add_argument(
        "--json",
        action="store_true",
        help="Print the versioned source listing JSON document instead of the human table.",
    )

    source_cmd = subparsers.add_parser(
        "source",
        help="Inspect one import receipt and what its candidates produced.",
    )
    source_subcommands = source_cmd.add_subparsers(dest="source_command", required=True)
    source_show = source_subcommands.add_parser(
        "show",
        help="Show one receipt with a bounded page of its committed candidate outcomes.",
    )
    source_show.add_argument("source_session_id", help="Source session id reported by `pctx sources`.")
    _add_page_arguments(source_show, "candidate outcomes")
    source_show.add_argument(
        "--json",
        action="store_true",
        help="Print the versioned source detail JSON document instead of the human summary.",
    )

    _add_group_parser(subparsers)

    subparsers.add_parser("init", help="Interactively seed self identity and optional contact data.")

    setup = subparsers.add_parser("setup", help="Write the stdio server into an MCP client's configuration.")
    setup.add_argument("client", choices=CLIENTS, help="Client to configure; `json` prints a generic snippet.")
    setup.add_argument(
        "--scope",
        choices=SCOPES,
        default=None,
        help=(
            "Where the entry lives: the user's own configuration or the current project's. "
            "Defaults to user, except VS Code, which only exposes a workspace file to write."
        ),
    )
    setup.add_argument(
        "--tools",
        choices=TOOL_SETS,
        default=TOOL_SETS[0],
        help=(
            "Tool set the configured server advertises: 'all' (default) or 'core', which leaves out "
            "specialised tools to cut the schema tokens sent with every model request."
        ),
    )
    setup.add_argument("--dry-run", action="store_true", help="Print what would be written or run; change nothing.")

    demo = subparsers.add_parser("demo", help="Seed a dedicated fictional demonstration database.")
    demo.add_argument("--reset", action="store_true", help="Replace only the dedicated demo database.")

    return parser
