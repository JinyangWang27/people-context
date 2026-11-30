# Compatibility promise

This document states the compatibility discipline the project already follows and commits to keeping. It covers
the four surfaces integrations depend on — MCP tools and responses, the SQLite database, the `pctx` CLI, and the
machine-readable JSON documents — and it states plainly which surfaces are deliberately *not* frozen.

## Scope and versioning

The project uses [Semantic Versioning](https://semver.org). The guarantees below hold **within a major version**:
a change that violates one of them requires a new major version.

This promise covers the primary `people-context` distribution: the `people-context` and `people-context-mcp`
server commands and the `pctx` CLI.

Integration packages are not covered here, and they do not share one versioning rule:

- the OpenClaw package carries its own version, released on its own policy and independent of the server version;
- the Codex (`.codex-plugin/plugin.json`) and Claude Code (`.claude-plugin`) packages are currently **coupled** to
  the primary release version: the release automation rewrites them with every primary release and packaging tests
  assert they match. Treat their version as a restatement of the server version, not as an independent signal
  about the plugin.

## MCP tools and responses

Within a major version:

- an existing tool is not removed or renamed;
- an existing required parameter is not removed, renamed, or given a narrower accepted type;
- a new parameter is optional and has a default that preserves the previous behavior;
- an existing response field is not removed and its meaning is not repurposed;
- a new response field is additive, and a client that ignores unknown fields keeps working.

The default `--tools all` surface is the one these guarantees cover. `--tools core` is an opt-in narrowing: it
removes whole tools from discovery and never changes the parameters, responses, or annotations of the tools it
keeps. Which tools are in `core` may change in a minor release, so an integration that depends on a specialised
tool runs the default set.

Tool annotations describe behavior rather than disclosure. `readOnlyHint=true` tools stay read-only, and a tool
does not gain `destructiveHint=true` behavior without a major version. Operator-elevated tools
(`get_sensitive_person_context`, `export_data`) stay gated behind their process environment flags and stay absent
from ordinary discovery; a model cannot enable them through arguments.

Sensitivity gating is part of the contract, not an implementation detail: a response that is ordinary-disclosure
today does not start including sensitive or restricted material in a later minor version.

See [mcp-interface.md](mcp-interface.md) for the tool surface itself.

## Database and migrations

Migrations are **forward-only and additive**. Each migration is a numbered SQL file applied in ascending order
and recorded in SQLite's `PRAGMA user_version`; a released migration file is never edited or renumbered after
publication, and there is no down-migration path.

Within a major version, no migration drops or narrows a column, table, or index that shipped application code
reads. Adding tables, adding nullable or defaulted columns, adding indexes, and seeding reference vocabulary are
all in scope for a minor or patch release. So is widening a `CHECK` constraint to admit a new value of a column
that already exists — migration 010 rebuilds `import_source_sessions` for M29.1's `withdrawn` receipt status,
copying every row and every referencing mapping unchanged, because SQLite cannot alter a `CHECK` in place.

A newer release opens an older database and migrates it in place. The reverse is not promised: after a newer
release has migrated a database, an older release may refuse it or read it incompletely. Take a copy or a
`pctx sync push` bundle before downgrading.

## CLI

Within a major version:

- an existing command or subcommand is not removed or renamed;
- an existing flag is not removed, and its accepted values are not narrowed;
- a new flag is additive and defaults to the previous behavior, so an existing invocation keeps its meaning;
- a command that does not write today does not begin writing;
- the database-location resolution order documented in [cli.md](cli.md) is stable.

Exit statuses keep their meaning: zero for success and non-zero for refusal or failure. Confirmation prompts on
destructive commands are not removed, and a flag that skips a prompt (`--yes`) never becomes the default.

Human-facing output is not covered — see [Human-readable formats](#human-readable-formats).

## Machine-readable JSON

A JSON document that this repository documents as a stable interface carries an explicit `format` string and an
integer `version`, and follows the same additive rule as MCP responses: existing fields are not removed or
repurposed, and new fields are additive.

M29.1 added `match_candidates` (with a per-entry `name_truncated`), `match_candidates_truncated`, and
`batch_digest` to the import review document and the `review_import` response, `source_status` to the import
staging batch document, and the `rejected` status value to a staged candidate — all additive, with no format
string or version change. It also added the `withdrawn` import receipt status that `pctx sources` and
`pctx source show` may report, and advanced the sync bundle to version 7 so a staging row may be `rejected` and
a receipt `withdrawn`.

M29.2 added `ordinal`, a row's stable 1-based position in staging order, to the import review document and the
`review_import` response — additive, with no format string or version change.

M29.3 added the `pctx import edit` command with `--from` and `--no-commit`, and the additive import error codes
`review_field_changed` and `invalid_review_document`. It changes no document format or version: the edited
document is the existing version-1 import review document.

M30.1 added a top-level `truncated` to the version-1 person brief, which is `true` when the facts/interactions
budget cut the ranked list, and `next_cursor` to the version-1 person index. `next_cursor` is `null` on every
`pctx list --json` document and is set only by the paged read behind `pctx browse`. Both are additive, with no
format string or version change. It also added the `pctx browse` command.

M30.2 and M30.3 add no document format, version, or field. The browser's batch review and edit form are HTTP
projections of `ReviewImport`, `AmendStagedCandidate`, `WithdrawStagedCandidates`, and `CommitImport`; the
`batch_digest` they carry and the `batch_changed` refusal they can receive are M29.1's, and the CLI and MCP paths
that omit `expected_batch_digest` behave exactly as before.

Alias correction (#221) adds the MCP tools `remove_alias` and `update_alias`, the CLI commands `remove-alias` and
`update-alias`, and the doctor code `email_alias_not_handle`; all are additive under the doctor's code contract
above. The version-1 person brief is unchanged: the browser's person endpoint carries `alias_details` and
`alias_kinds` beside it for its own editor, and, since browser record correction, `record_fields` for its record
edit forms. One input rule tightens: an email-shaped alias is accepted only with
kind `handle`, on staging, `remember_person`, `add_alias`, and `update_alias`. Aliases already stored load
unchanged and are reported by `pctx doctor`.

Email as contact information (#225) adds the MCP tool `rename_person` (core set), the doctor codes
`email_canonical_name` and `email_fact`, the review row field `name_is_email`, and an `emails` list on the person
brief identity and the person index; all are additive. `pctx edit --name` now keeps the replaced name as an alias.
One input rule tightens: a new person may not be named by an email address, on staging, `remember_person`,
`remember`, and `pctx init`, nor renamed to one. People already stored under an address load unchanged and are
reported by `pctx doctor`. The vault export lists a person's addresses under an `emails` frontmatter key instead of
`aliases`.

Possible existing people (#222) adds `possible_matches` and `possible_matches_truncated` to `review_import` rows only;
the version-1 import review document is unchanged. One input rule widens: an amended `matched_person_id`, on every
amendment surface, also accepts a person the possible-match rule lists.

| Document | `format` | `version` | Produced by |
|---|---|---:|---|
| Portable dataset export | `people-context-export` | `1` | `pctx export`, `export_data` |
| Person brief | `people-context-brief` | `1` | `pctx brief --json` |
| Person index | `people-context-person-index` | `1` | `pctx list --json` |
| Data-quality findings | `people-context-doctor` | `1` | `pctx doctor --json` |
| Aggregate inventory | `people-context-stats` | `1` | `pctx stats --json` |
| Person timeline | `people-context-person-timeline` | `1` | `pctx timeline --json` |
| Import staging batch | `people-context-import-batch` | `1` | `pctx import stage --json`, `pctx import stage-candidates --json` |
| Import review | `people-context-import-review` | `1` | `pctx import review --json` |
| Import commit | `people-context-import-commit` | `1` | `pctx import commit --json` |
| Import source listing | `people-context-import-sources` | `1` | `pctx sources --json` |
| Import source detail | `people-context-import-source` | `1` | `pctx source show --json` |
| Group search | `people-context-group-search` | `1` | `pctx group find --json`, `find_groups` |
| Group detail | `people-context-group` | `1` | `pctx group show --json`, `get_group` |
| Person memberships | `people-context-person-memberships` | `1` | `pctx group memberships --json`, `list_group_memberships` |
| Shared connections | `people-context-shared-connections` | `1` | `pctx group shared --json`, `explain_shared_connections` |
| Bootstrap sync bundle | `people-context-sync-bundle` | `12` | `pctx sync push` |

The documents differ in how a field addition is classified, because only one of them is read back by this
project:

- **Portable dataset export**, **person brief**, **person index**, **data-quality findings**, **aggregate
  inventory**, **person timeline**, and the **import lifecycle** and **import source inspection** documents are
  producer-only: nothing in this repository consumes them, and external readers are expected to ignore unknown
  fields. A new field is additive and does not advance `version`; a removal or a repurposing does.

  The source-inspection documents add one contract of their own: `next_cursor` is opaque. It encodes a position
  in an ordering this project is free to extend, so a caller passes it back verbatim and never composes or
  parses one. A cursor is accepted only by the listing that issued it — the source listing, or one specific
  source's mapping page — and is refused anywhere else rather than reinterpreted as a boundary there. A `null`
  `next_cursor` is the only documented way to know a traversal has ended: neither document carries a total,
  because counting the table would be the unbounded read the paging exists to avoid.

  The import documents address candidates by their canonical staged id, and that id is the contract: it is what
  `pctx import commit --accept` takes, and it stays stable for a batch's lifetime. The review document's
  `candidate` object is the staged candidate as persisted, so it grows exactly when the staged candidate
  vocabulary grows and a reader must tolerate a candidate `type` it does not recognize. Batch size limits belong
  to the CLI adapter rather than to the format: a document produced today remains readable if those ceilings
  change. These documents carry distilled personal data — a machine format, not a sanitized one.

  The doctor document's finding `code` values and the `surface` discriminator on a suggested action are part of
  its contract: an existing code is not removed or given a new meaning, and a later release may add codes and
  evidence collections additively. Consumers should ignore a `code` they do not recognize rather than fail.

  The timeline document is a projection over durable records, never a second event store: its entries are
  assembled per call and an `entry_id` is the id of the record itself, so it stays resolvable through the
  ordinary reads. Its contract is `entry_type` and `basis`: existing values keep their meaning, a later release
  may add either additively, and a consumer should ignore a value it does not recognize rather than fail.
  `effective_at` is what the entries are ordered by and `basis` names the stored field it came from, so a
  consumer never has to guess whether a timestamp means "this happened then" or "this was written down then".
  A `null` `sensitivity` means the record type carries no stored disclosure level and is always ordinary; it is
  not an unknown level. A trait's `evidence` entries are `evidence_type`/`evidence_id` pairs, and the type is
  part of the contract: ids are unique only within their own table, so the pair is what makes a citation
  resolvable. `source_session_id` names the earliest import whose committed candidate resolved to the record,
  which is not a claim that the import created it. The default document is ordinary-disclosure, and `include_sensitive` says whether the
  local operator explicitly widened it.

  The stats document's aggregate-only guarantee is part of its contract: a later release may add sections,
  documented tables, and distribution buckets, but no addition turns a count into a stored personal value.
  Distribution `key` values are schema vocabulary — an alias kind, a sensitivity level, a seeded relationship
  category, a known audit operation — a documented sentinel such as `uncategorized`, `custom`, `other`, or
  `imported-device-N`, or this installation's own device id. Operator-authored and restored strings are folded
  or pseudonymized rather than reported verbatim, and a reader should tolerate a key it does not
  recognize. A `storage_kind` other than `file` always
  carries `null` byte counts rather than zeros, so a reader must not treat a missing measurement as an empty
  database.

  The brief's disclosure labelling is part of its contract, not decoration: `disclosure.guidance` stays
  `ordinary` in every mode, and `disclosure.context` is `sensitive` only when the operator passed
  `--include-sensitive`. A later release does not start putting elevated records in a document whose labels say
  ordinary. `disclosure.history` joins that labelling on the same terms: `null` when no history was requested,
  and otherwise the level the history page itself was read at.

  The brief's opt-in `history` (M23.1) is an additive field on the **version-1** document, not a new version.
  `history: null` means history was not requested — distinct from a requested page whose `entries` are empty —
  and `history.limit` reports the bound that was actually applied, with `history.truncated` saying older entries
  exist beyond it. Its entries reuse the person-timeline entry shape verbatim, so a reader that already parses
  `people-context-person-timeline` needs no second parser.
- **Bootstrap sync bundle** is read back by `pctx sync pull`, which validates the whole document — including every
  nested object — against an exact format and version with unknown fields forbidden. A reader from an older
  release therefore cannot tolerate *any* added field, so for this document a field addition is an incompatible
  change and advances `version`. The bundle is deliberately not additively extensible within a version.

  `pctx sync push` emits **version 12** and `pctx sync pull` accepts **only version 12**. Earlier bundle versions
  are refused; re-export from a current release to move data. A new field, collection, candidate type, or status
  value all advance the version, because a strict reader cannot fail closed on any of them.

  Clock-written timestamps in a bundle must carry a UTC offset. The three user-supplied event times
  (`observed_at`, `occurred_at`, `due_at`) are normalized to UTC when they carry one and are carried exactly as
  stored when they do not, so a database holding a bare-date event time can still push, export, and merge. This
  widened an accepted value without advancing `version`: a bundle without such a value is unchanged, and an older
  release refuses one that has it rather than misreading it.

That strictness is the point: a bundle a release does not fully understand fails closed before preview or writes
rather than restoring partial state. A bundle is restorable by releases that implement its declared version.

JSON emitted by a command that is not listed above, or not explicitly documented as a stable interface, is
human-facing output and may change.

## Human-readable formats

The following are deterministic but **not frozen**, including at `1.0`:

- CLI tables, prose, prompts, and log lines;
- the Obsidian vault export Markdown layout, file naming, and front-matter shape
  ([vault-export.md](vault-export.md));
- which fields `pctx export-vcard` selects, and the counts it prints. The dialects themselves are RFC 6350 and
  RFC 2426, and the standing guarantee is narrower than a frozen layout: every property the export emits reads
  back through the bundled vCard importer. A later release may map additional fields.

Vault export re-runs are byte-deterministic over unchanged data, which makes diffs meaningful, but the layout may
change in a minor release. Build integrations on the MCP tools or the versioned JSON documents above, not on
scraped Markdown or table output.

## What this promise does not include

- **A deprecation window.** The project has not historically operated one, and this document does not invent one.
  Removals and renames are major-version events; there is no promised number of releases during which a removed
  surface keeps working first.
- **Optional extras.** Behavior that depends on an optional dependency extra (for example semantic retrieval)
  is available only when that extra is installed, and its models and pins may change.
- **Third-party surfaces.** MCP client behavior, editor configuration formats, registry metadata schemas, and
  container base images follow their own upstream compatibility policies.
- **Integration packages.** The OpenClaw plugin manifest versions independently; the Codex and Claude Code plugin
  manifests track the primary release version, as described under [Scope and versioning](#scope-and-versioning).

## Reporting a compatibility regression

A change that breaks one of the guarantees above without a major version is a bug. Report it through the issue
process in [CONTRIBUTING.md](../CONTRIBUTING.md), including the release that worked, the release that did not,
and the tool, command, or document involved.

### Explicit name components

Migration 011 adds nullable preferred/given/family names without splitting or rewriting existing names.
Identity/context, person-index, and brief JSON gain additive optional name fields and a resolved `display_name`.
Sync bundles advance from version 7 to **9** because person snapshots now carry the three components
explicitly, including nulls, and the `family_name_first` flag. Version-8 and older bundles are refused; export a fresh bundle with the updated
source installation before restoring onto another installation. Ordinary mutations retain full audit/replay
snapshots. Existing database backups remain usable through the forward migration.

Migration 012 adds the explicit order flag, default false. Full name is derived from complete given/family
components with the selected order and spacing, otherwise the original canonical name is used. Index/context
and brief documents add `full_name` and `family_name_first` without changing their version-1 envelopes.

### Education records and organization industry

Migration 013 adds an `education` table and a nullable `organizations.industry` column; no existing row is
rewritten. Education is a separate record, not an affiliation kind, so every existing affiliation reader —
including the vCard `ORG`/`TITLE` export — keeps meaning employment. Sync bundles advance from version 9 to
**10** because organizations now carry `industry` and the bundle carries an `education` collection beside its
snapshot. Version-9 and older bundles are refused; export a fresh bundle from the updated source installation.
The plain JSON export adds an `education` collection and an `industry` field on organizations.

### Affiliation and education date precision

Migration 014 adds `valid_from_precision` and `valid_to_precision` (`day`, `month`, or `year`, default `day`) to
`affiliations` and `education`. Existing rows keep their exact dates and read back as `day`. A bound stated only to
a month or a year is stored as the edge of that span — "2015" starts on 2015-01-01 and ends on 2015-12-31 — so
range reads such as active-as-of stay correct without knowing about precision. `set_affiliation`,
`record_education`, their staged candidates, and `correct_record` now accept `YYYY`, `YYYY-MM`, or `YYYY-MM-DD`;
an exact date is accepted as before. Person context, consolidation context, and timeline entries add the two
precision fields beside the dates they qualify. Sync bundles advance from version 10 to **11** because affiliation
and education periods carry the precisions. Version-10 and older bundles are refused; export a fresh bundle from
the updated source installation.

### Merging databases

Migration 015 adds `dataset_identity` (one row: this database's merge identity, minted on open), `merge_links`,
`merge_forget_markers`, and `merge_redirects`; no existing row is rewritten. `pctx merge export` writes a new
`people-context-merge-bundle` document (version 1), read only by `pctx merge import`. Sync bundles advance from
version 11 to **12** because a still-reviewable merge batch travels as staging rows of five new candidate types
(`merge_person`, `merge_record`, `merge_conflict`, `merge_removal`, `merge_local_merge`). Version-11 and older
bundles are refused; export a fresh bundle from the updated source installation.
