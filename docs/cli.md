# CLI

`pctx` is the human-operated companion to the MCP server. It uses the same application use cases for
curation, so validation, audit, HLC, and changelog capture match MCP writes.

## Global options

`--version` prints the installed version and exits; it is the value to quote in a bug report.

`--db PATH` explicitly selects the SQLite database and overrides every other location source.

`--encrypted` opens that database through SQLCipher instead of plain SQLite, reading the key only from the
`PEOPLE_CONTEXT_DB_KEY` environment variable. Without the flag nothing changes; with the flag and no non-empty
key the command exits `2` without opening or creating anything, and never falls back to plaintext. See
[privacy-and-safety.md](privacy-and-safety.md#optional-at-rest-encryption) for the platform support matrix and
what encryption does and does not protect.

## Commands

Commands below describe delivered behavior, including M28.1 `group`, M28.2
`group shared`, M28.3's `group` and `group_membership` candidate types accepted by `import stage-candidates`, M29.1
`import amend` and `import reject`, M29.2 `import review --interactive`, M29.3 `import edit`, M30.1 `browse`, M30.2
browser batch review, and M30.3 browser inline edit.

| Command | Purpose |
|---|---|
| `db-path [-v]` | Print the resolved DB path; verbose mode prints the complete resolution trace. |
| `init` | Safely seed or add to the self identity, optionally review a vCard import, and set a philosophy. |
| `demo [--reset]` | Seed the isolated packaged fictional demo; refuse replacement unless `--reset` is supplied. |
| `setup CLIENT [--scope user\|project] [--dry-run]` | Write the stdio server into one MCP client's configuration (`claude-desktop`, `claude-code`, `codex`, `cursor`, `windsurf`, `workbuddy`, `vscode`) or print the generic `json` snippet. |
| `list [--all] [--limit N] [--json]` | List people; `--all` includes soft-deleted rows, `--json` emits the person index. |
| `search QUERY [--limit N]` | Ranked lexical person search. |
| `stale [--category C] [--threshold-days N] [--limit N] [--interacted-only]` | Report people with no recent ordinary interaction. |
| `upcoming [--window-days N] [--person PERSON]` | Report ordinary birthdays and dated reminders coming up. |
| `timeline PERSON [--limit N] [--include-sensitive] [--json]` | Print one bounded page of a person's durable history, newest first; a read-only projection, not an audit dump. |
| `remember PERSON [NOTE] [--kind K] [--org ORG] [--role ROLE] [--relationship TYPE] [--subject PERSON] [--predicate P] [--trait-category C] [--sensitivity S] [--occurred-at WHEN] [--json]` | Record one statement about one person: PERSON and `--subject` take an active person id or a name; an id naming nobody active is refused rather than created, and a name is resolved and creates them only if nobody matches, records the note/affiliation/relationship in one audited transaction; `--subject` records the relationship from that existing person instead of you; `--occurred-at` dates an interaction, and is required when the note says it happened earlier; exits 2 with candidates when the name is ambiguous or only loosely matched, and 1 on any other refusal. `--json` reports the same exit codes. |
| `show PERSON` | Resolve an id/name and print identity plus context; relationships use perspective `display_type`. |
| `brief PERSON [--include-sensitive] [--include-history] [--history-limit N] [--json] [--output FILE]` | Compose one person's deterministic brief. |
| `browse [--open] [--port N] [--lang en\|zh-CN]` | Serve a local page, in English or Simplified Chinese, of what needs attention today, people, one person's brief with alias editing (add, correct, or remove) and in-place correction of its affiliations, facts, traits, and reminders, import sources, and staged-batch review (amend, withdraw, and commit) on `127.0.0.1` until Ctrl-C or Close, with a ⌘K / Ctrl+K command palette and keyboard shortcuts; the printed URL carries a per-launch token. |
| `doctor [--json] [--only CODES]` | Report data-quality findings; repairs nothing and exits `0` even with findings. |
| `health` | Check `uv`, runtime dependencies, your database (read-only, never created or migrated), and an MCP handshake on a temporary database; exits `1` when a check fails. It cannot see whether a client has connected. |
| `stats [--json] [--include-path]` | Report aggregate-only counts and storage bytes; the path is redacted by default, and a target it would have to create or migrate is refused. |
| `export [--output FILE]` | Full portable JSON envelope, unchanged by M7. |
| `edit PERSON [--name NAME] [--summary TEXT] [--preferred-name NAME] [--given-name NAME] [--family-name NAME] [--family-name-first | --no-family-name-first]` | Edit canonical identity fields. A new name keeps the old one as an alias (a `handle` when it is an email address); an email address as the new name exits 1. |
| `add-alias PERSON VALUE [--kind KIND] [--lang LANG] [--script SCRIPT]` | Add an alias. An email address is accepted only with `--kind handle`. |
| `remove-alias PERSON VALUE` | Remove one alias, matched by normalized value; exits 1 when it is not an alias. |
| `update-alias PERSON VALUE [--to NEW] [--kind KIND] [--lang LANG] [--script SCRIPT]` | Correct one alias in place; exits 1 on an unknown alias or a clashing new value. |
| `set communication_philosophy VALUE` | Set the supported user preference. |
| `delete PERSON [--yes]` | Preview and permanently forget a person graph. |
| `sync push --output DIR` | Write one complete plaintext bootstrap bundle as an owner-only file. |
| `sync pull --input PATH [--yes]` | Restore one bootstrap bundle into a freshly initialized database only. |
| `merge export --output DIR` | Write this database as a plaintext merge bundle for another database to import, as an owner-only file. |
| `merge import --input PATH [--replace]` | Reconcile another database's merge bundle with this one: apply what needs no decision, stage the rest for review. |
| `sync-log [--limit N] [--entity ID] [--payloads]` | Inspect local replay entries; payloads are opt-in. |
| `watch [--interval S] [--from-start]` | Follow the local changelog as JSON lines until interrupted. |
| `reindex` | Rebuild the active-person FTS index. |
| `reindex --semantic` | Explicitly obtain the pinned model and atomically rebuild semantic vectors. |
| `relate PERSON... TYPE OTHER [--label TEXT] [--from DATE] [--to DATE]` | Record a relationship from each PERSON to OTHER, e.g. `relate Eli Pat reports_to Dana`. Every name resolves before anything is written; an inverse type such as `manages` is stored in its canonical direction, and repeating a link updates it in place. A self-link or a bad date exits 1. |
| `relationship-types` | List vocabulary and uncategorized types currently used by active edges. |
| `relationship-types add ...` | Add portable custom vocabulary (add-only in v1). |
| `normalize-relationships [--apply]` | Dry-run or apply audited canonical rewrites of legacy edges. |
| `export-vault --output DIR [--include-sensitive]` | Generate a deterministic Obsidian relationship vault. |
| `export-vcard [--output FILE] [--include-sensitive] [--version V]` | Export active people as deterministic vCards. |
| `reminders-ics --output FILE` | Export active dated reminders as an owner-only iCalendar `VTODO` file. |
| `import stage SOURCE PATH [--self-sender TEXT] [--label TEXT] [--external-source-id TEXT] [--force] [--json]` | Extract one local export into a reviewable staging batch; nothing is committed. |
| `import stage-candidates --source LABEL --input PATH\|- [--source-kind KIND] [--content-digest SHA256] [--extraction-fingerprint SHA256] [--label TEXT] [--external-source-id TEXT] [--json]` | Stage strict agent-extracted candidate JSON — not source text — into a reviewable staging batch. |
| `import review BATCH_ID [--json\|--interactive]` | Show a batch summary and every staged candidate numbered `#n`, with its status and canonical id; `--interactive` steps through the pending ones. |
| `import amend BATCH_ID CANDIDATE_ID --patch JSON\|- [--json]` | Correct one staged candidate in place; nothing is committed. |
| `import reject BATCH_ID CANDIDATE_ID... [--json]` | Withdraw staged candidates so they are listed but never committed. |
| `import edit BATCH_ID [--no-commit\|--from FILE\|-]` | Edit the batch's review document in `$VISUAL`/`$EDITOR`: a deleted row is withdrawn, a changed candidate amended. |
| `import commit BATCH_ID --all\|--accept SELECTION...\|--accept-strong [--json]` | Commit the explicitly accepted candidates of one batch. `--accept-strong` takes a merge batch's strong identity matches and new records, nothing else. |
| `sources [--limit N] [--cursor CURSOR] [--json]` | List local import receipts newest-first, one bounded keyset page at a time. |
| `source show SOURCE_SESSION_ID [--limit N] [--cursor CURSOR] [--json]` | Show one receipt, its aggregate candidate counts, and one bounded page of committed candidate outcomes. |
| `group create NAME --kind K [--organization ORG_ID] [--sensitivity S] [--json]` | Create a new identified group; an equal name never reuses one. |
| `group find [NAME] [--kind K] [--limit N] [--include-sensitive] [--json]` | List candidate groups by name. |
| `group show GROUP_ID [--limit N] [--include-sensitive] [--json]` | Show one group and a bounded page of its memberships. |
| `group add-member GROUP_ID PERSON [--role R] [--from DATE] [--to DATE] [--basis B] [--confidence C] [--sensitivity S] [--stated-by TEXT] [--json]` | Record one membership assertion. |
| `group close-member MEMBERSHIP_ID --ended-on DATE [--json]` | Record the last day a membership held. |
| `group correct {group\|membership} ID --set FIELD=VALUE... [--json]` | Correct an erroneous group or membership in place. |
| `group memberships PERSON [--limit N] [--include-sensitive] [--json]` | List one person's memberships with each group. |
| `group shared PERSON_A PERSON_B [--limit N] [--include-sensitive] [--json]` | Explain how two people share identified groups, and when. |

`show`, `brief`, `timeline`, `edit`, `add-alias`, `remove-alias`, `update-alias`, `relate`, and `delete` try an active id first and then
`ResolvePerson`. Unknown references exit 1; ambiguous names exit 2 and print candidates rather than
guessing.

## Onboarding

```bash
uv run pctx init
```

On a fresh database, `init` asks for a canonical self name and optional comma-separated email handles. On a
non-empty database it continues only when one unambiguous active self already exists and the operator confirms
additive onboarding; it keeps that person's id and canonical name. Optional vCard intake uses the existing
stage/review/commit gate and commits only the candidate ids entered at the prompt. The self identity exists before
the file is parsed, so a card matching a self handle is excluded with all its dependent candidates. The optional
one-line communication philosophy is prompted last.

## Connect a client

```bash
pctx setup claude-desktop
pctx setup cursor --scope project --dry-run
pctx setup json
pctx setup cursor --tools core
```

`setup` writes the canonical `uvx --from people-context people-context` entry into the client's own MCP
configuration so the copy-paste step disappears. File-configured clients (Claude Desktop, Cursor, Windsurf,
WorkBuddy, VS Code) are edited in place: the existing file is parsed, only the `people-context` entry is added or
replaced, every other server and key is preserved, the previous file is kept beside it as `<name>.bak`, and the
result is written atomically. A symlink or a file that is not a JSON object is refused rather than overwritten.
Clients that own their configuration through a CLI (Claude Code, Codex) are driven through `claude mcp add` /
`codex mcp add` with the same server command, or the exact command is printed when that CLI is not on `PATH`.

`--scope project` targets `.cursor/mcp.json` or `.vscode/mcp.json` in the current directory, or Claude Code's
project scope. Omitting it means user scope, except for VS Code, which keeps user-level servers in its own
settings UI and exposes only the workspace file to write, so `pctx setup vscode` defaults to the project one; Claude Desktop, Windsurf, WorkBuddy, and Codex are user-level only. `--dry-run` prints the target path, what the write does to it, and the `people-context` entry alone — never the other servers already in the file, whose `env` blocks routinely hold other tools' API keys. It prints what would be written
or run and changes nothing; on Windows that command is quoted for PowerShell, whose single quotes are literal, since no `cmd.exe` rendering is safe for a path containing `&` or `%…%`. The global `--db` is carried into the entry as `PEOPLE_CONTEXT_DB`; without it the
server resolves the path exactly as the CLI does. A relative `--db` is stored absolute, anchored to the directory setup ran in. A database selected through `PEOPLE_CONTEXT_DB` is written into the entry too, because a client launched from the desktop inherits none of the shell's environment and would otherwise open the default database instead; a config-file location or the shared `~/.pctx/people.db` default is left unpinned, since the server resolves those itself. `--encrypted` also decides which command the client should run, because `uvx` builds a fresh isolated
environment on every launch. On glibc Linux x86-64 the entry selects `people-context[encrypted]`, whose wheel
exists. Elsewhere the extra installs nothing, so the entry points at the interpreter running setup when that
interpreter can already import `sqlcipher3`, and setup refuses rather than writing an entry that cannot start
when it cannot. The key is never written: the client must launch the server with `PEOPLE_CONTEXT_DB_KEY` in its environment, and that reminder
goes to stderr so `setup json` stays one JSON document on stdout.

`--tools core` writes an entry that starts the server with `--tools core`, which advertises only the everyday tools
and cuts the schema tokens sent with every model request; see [mcp-interface.md](mcp-interface.md#tool-sets). The
default `--tools all` writes the same entry as before. A narrowed `uvx` entry asks for the first release that
accepts the flag (`--from 'people-context>=1.5.0'`), because `uvx` may otherwise reuse a cached older release, and
that server would refuse the flag at launch. Run from a checkout that predates that release, setup points the
client at the interpreter running it instead (`python -m people_context --tools core`), whose server does accept
the flag.

At a terminal, `init` ends by offering the same step, so a fresh install finishes with a client that can already
call the server.

## Import

```bash
uv run pctx import stage linkedin ~/exports/Connections.csv
uv run pctx import review 01J...BATCH
uv run pctx import amend 01J...BATCH 01J...CANDIDATE --patch '{"role": "Staff Engineer"}'
uv run pctx import reject 01J...BATCH 01J...CANDIDATE 01J...OTHER
uv run pctx import commit 01J...BATCH --accept 01J...CANDIDATE --accept 01J...OTHER
uv run pctx import commit 01J...BATCH --accept 1,3-5 01J...CANDIDATE
uv run pctx import review 01J...BATCH --interactive
uv run pctx import edit 01J...BATCH
uv run pctx import review 01J...BATCH --json > batch.json && $EDITOR batch.json && uv run pctx import edit 01J...BATCH --from batch.json
uv run pctx import commit 01J...BATCH --all
```

`import` exposes the same stage → review → commit lifecycle as the MCP import tools (see
[import.md](import.md)). `SOURCE` is one of `email`, `mbox`, `vcard`, `ics`, `linkedin`, `outlook`, or
`whatsapp`. `--self-sender` is passed through for sources that identify you by display label rather than by
address; sources that do not use it ignore it.

Staging never commits. `commit` requires exactly one of `--all` or `--accept`, and supplying either *is* the
approval — there is no second prompt and no `--yes`. `import review` prints a batch summary (people new, matched,
and ambiguous; counts per candidate type; the number withdrawn) and numbers every row `#n` in staging order, with
the canonical id in the last column. `--accept` takes those ordinals, ranges such as `3-5`, and canonical ids,
mixed, comma-separated or as separate arguments, and repeatable. An ordinal is stable: amending or withdrawing a
candidate never renumbers the rest. A value that exactly equals a candidate id always means that id, and one
unknown or out-of-range member refuses the whole selection. `pctx init` accepts the same selection for its vCard
step. Accepting a dependent candidate whose person was not accepted leaves it unresolved rather than guessing, and
it can be committed later.

`import review BATCH_ID --interactive` steps through the pending candidates one at a time with
`[a]ccept [s]kip [w]ithdraw [e]dit [q]uit`, where `e` asks for a patch JSON object exactly as `amend --patch`
takes one. Withdrawals and edits are written as you make them; accepted candidates are committed together when the
last pending row is decided, and `q` commits nothing. If another client changes the batch mid-loop, the next action
refuses, every acceptance collected so far is discarded, and the loop starts over on the current batch, so nothing
is committed that you did not see as it now stands. `--interactive` and `--json` refuse together.

`import edit BATCH_ID` writes the batch's review JSON document to an owner-only (`0600`) temporary file, opens it
with `$VISUAL`, then `$EDITOR` (split like a shell word list, run without a shell), and applies what you saved: a
deleted row is withdrawn, a row whose `candidate` changed is amended, and an untouched row is left alone. Only a
row's `candidate` is editable; changing `status`, `source`, `ordinal`, `id`, `match_candidates`, or any document
field refuses the whole apply with `review_field_changed`, and adding a row refuses too. The apply is
all-or-nothing: one invalid row refuses every edit, naming the row index and field without echoing the value. If
another client changed the batch after the document was rendered, the apply refuses with `batch_changed`. An
editor that exits non-zero applies nothing, and with neither variable set the command exits 2. The temporary file
is removed in every case. After a successful apply, the batch summary is printed and `Commit N pending candidates?
[y/N]` is asked on the controlling terminal; `--no-commit` skips the question. `--from FILE` (or `-` for stdin)
applies an already-edited document without an editor and never asks, leaving commit to `import commit`; it refuses
together with `--no-commit`. Because such a document was rendered by an earlier command, its read-time `match_candidates`
may differ from the current ones after a person merge or rename without refusing; the rows themselves are still
held to its `batch_digest`. The edited document is read under a bound derived from the batch — its current
rendered size plus the remaining staged-payload headroom at the renderer's worst-case expansion — so an unchanged
document always applies back, however large.

`import review` and `import commit` also read a batch an agent staged over MCP, so they render the full
candidate vocabulary — including the `observation`, `trait`, and `relationship` types M17 added. A person
candidate in such a batch reports its match state in words: an ambiguous identity says how many existing people
it could be, rather than looking like a new one because no id was attached, and `--json` lists those people in
`match_candidates` so one can be chosen.

`amend` and `reject` are review's other two verbs, and neither commits anything. `--patch` takes a JSON object of
candidate fields, or `-` to read it from stdin; the fields it names are replaced and the rest are left alone. A
rejected candidate stays in the listing so you can see what you dropped; `--all` then skips it, and naming it in
`--accept` refuses the whole commit. Choosing between people who share a name is an amendment too:
`--patch '{"matched_person_id": "01J..."}'`, accepted only when that person is one the candidate's name and
handles actually resolve to.

All six commands support `--json`, which writes exactly one versioned document to stdout and keeps every
diagnostic on stderr — `people-context-import-batch`, `people-context-import-review`, and
`people-context-import-commit`, all documented in [compatibility.md](compatibility.md#machine-readable-json).
`amend` and `reject` print the review document for the whole batch, exactly what `import review --json` would
print next.
Review output and those documents carry distilled personal data from your export; inspect them before
redirecting or sharing them.

Exit statuses: `2` for an unsupported source or a malformed selection, `0` for a successful stage, review, or
commit, and non-zero for an unreadable path, an extraction failure, malformed or invalid candidate JSON, a source
with no candidates, an unknown batch, a candidate outside the batch, a previously forgotten source, or a source,
request, or batch outside the size ceilings below. Diagnostics never echo
message bodies, chat text, or other discarded source content.

### Repeat imports

```bash
uv run pctx import stage linkedin ~/exports/Connections.csv --label "Work connections"
uv run pctx import stage linkedin ~/exports/Connections.csv            # reports the existing batch
uv run pctx import stage linkedin ~/exports/Connections.csv --force    # stages it again on purpose
```

`import stage` records a durable receipt for the source it read — its machine kind, a SHA-256 of the exact bytes
parsed, a fingerprint of the extraction configuration, and the optional `--label` and `--external-source-id` you
supply — and reports the receipt's id alongside the batch. Staging the same source again does not create a second
copy of everything in it: the command reports the batch that already exists and stages nothing, and the `--json`
document says so through additive `source_session_id`, `duplicate`, and `reviewable` fields. When that batch is
already fully committed — its reviewable rows cleaned up, or restored from a bundle that carries only its durable
outcomes — the report counts the committed candidates and says there is nothing left to review, rather than
pointing at a batch `import review` can no longer find.

`--force` is the explicit way to say a repeat is intentional. It creates a separate staging batch for the same
content and never weakens the duplicate rule for later invocations. What counts as the same source is content
plus extraction configuration, so a copy of one file at another path is a duplicate, while the same chat export
staged under a different `--self-sender` is not. See [import.md](import.md#source-receipts-and-repeat-imports-m181).

If a source's records were all hard-forgotten, its receipt is reduced to a non-restageable claim and staging it
again by default refuses with `source_previously_redacted`: exit status non-zero, stdout empty even under
`--json` because there is no batch to describe, and a bounded diagnostic on stderr pointing at `--force`. Nothing
is created or changed by that refusal, and it names none of the forgotten source's former metadata.

`--label` and `--external-source-id` are opaque caller metadata for your own inspection. Any later hard forget
that touches this source clears both, because wording like `Interview with Alice` cannot safely be attributed to
one of the people a source mentioned.

This CLI boundary is bounded: `import stage` refuses a source file over 64 MiB, more than 100,000 staged
candidates, or more than 64 MiB of persisted reviewable staging payload, and it stops before staging rather than
after. `import review` and both `commit` forms measure an existing batch in SQLite against the same
100,000-row/64 MiB envelope before reading it, so a batch staged through the older uncapped MCP path is refused
safely instead of being materialized. Those ceilings are limits of this command only — the MCP
`import_content`, `review_import`, and `commit_import` tools and `pctx init` keep their released behaviour. An
export larger than a ceiling can be split and staged in parts. `import stage-candidates` carries its own, much
smaller envelope, described below.

### Agent-extracted candidates

```bash
uv run pctx import stage-candidates --source "2026-08-27 planning sync" --input candidates.json
cat candidates.json | uv run pctx import stage-candidates --source "2026-08-27 planning sync" --input -
```

`stage-candidates` is the entry point for knowledge that has no structured export behind it — a meeting
transcript, a call note, an interview, a conversation log. An agent reads that material in its own
environment, distils it into the strict candidate vocabulary, and hands over the result; `--input` takes
**candidate JSON, never the source text**, and `-` reads it from stdin. This is what lets a transcript's
relationships, observations, and inferred traits reach the graph without People Context parsing prose,
running a model, or storing a word of the source.

`--source` is a free-form label naming what the candidates were distilled from, not one of the seven
`import stage` source formats. It is stored on every staged row and every later provenance record, which is
why it is bounded as tightly as it is.

`--source-kind` optionally records an import receipt for the batch, exactly as `import stage` does for a file. It
is a machine category such as `meeting_transcript` — at most 128 characters of letters, digits, `.`, `_`, `-`, or
`/` — and never a person or a title; human wording belongs in `--label`. It is required whenever any other
receipt flag is given: a digest supplied without it is refused rather than silently ignored. If you can compute a SHA-256 over the
source artifact yourself, `--content-digest` gives that receipt a duplicate claim so a repeat of the same material
is reported rather than staged twice. Without one the workflow is still valid but makes no idempotency promise:
People Context never hashes text it was not given. `--extraction-fingerprint` is optional and should be omitted
unless you have explicit, bounded semantics for it.

This command has no `--force`: that flag belongs to `import stage`, which owns the file it reads. Here the claim
exists only because you supplied `--content-digest`, so omitting that digest is how you say a repeat is
intentional — and that, rather than a flag this command does not accept, is what its duplicate report and its
`source_previously_redacted` refusal point you at.

The command stages only. `import review` and `import commit` are the same gate they are for a file import.

Person matching here is **always** the ambiguity-preserving kind described above, whichever candidate types a
batch happens to use. Over MCP that matcher is selected by the presence of an `observation`, `trait`, or
`relationship`, so that a batch predating M17 keeps the matching it shipped with. This command has no released
history to preserve, and everything reaching it is agent-extracted regardless of vocabulary: a person plus a
fact, distilled from a transcript, can name someone two existing people could equally be, and resolving that to
one of them would attach the fact to a guess.

This surface is bounded from its first release, and unconditionally: at most **1 MiB** of candidate JSON is
read at all, spent on the read itself rather than on a parsed result, and the request may then carry at most
**500 candidates**, a **128-character** `--source`, and **8 KiB** for any single string. The equivalent MCP
caps apply only to a request that opts into an `observation`, `trait`, or `relationship` candidate, because
that contract shipped before them and narrowing it would break working imports. This command has no such
history: a path or a pipe typed at a terminal is a much weaker promise about size than an array an in-process
caller already built. A refusal names the limit and never any part of the rejected payload.

A batch that fails validation reports the candidate index and field that failed — the locations an agent needs
to correct its own JSON — reconstructed from the schema rather than forwarded. A validation error is not
automatically safe to print: a rejected extra field carries its own untrusted key in the error's location, and
an error raised by the staging rules carries the offending person reference in its message. So a location part
is shown only when the candidate models declare it and is otherwise `(redacted)`, and a message is shown only
when Pydantic derived it from the schema, degrading otherwise to the error's fixed type slug. An unsupported
candidate `type` is reported as `union_tag_invalid` for exactly this reason: the message Pydantic writes for it
quotes the rejected discriminator back. The refusal line itself is always payload-independent.

Input is refused for being unparseable in the ways bytes do not catch, too. A few tens of kilobytes of nested
arrays exhaust the decoder's stack while sitting far below the 1 MiB ceiling, and a JSON escape can decode to an
unpaired surrogate — a string with no UTF-8 encoding, and so nothing that could be stored. Both end in the same
bounded refusal rather than a traceback.

## Import sources

```bash
uv run pctx sources
uv run pctx sources --limit 10 --json
uv run pctx source show 01J8... --limit 25
```

`sources` and `source show` answer *where did this come from?* over the durable receipts and candidate mappings
described in [import.md](import.md#source-inspection-m182). They are not a document browser: there is no raw
source, no file path, no extraction configuration, and no way to retrieve the material a receipt describes,
because none of it was ever stored. A non-redacted source shows its id and machine kind, its duplicate-claim
state, timestamps and status, the batch it staged, aggregate candidate counts, and one page of committed
candidate outcomes with the durable record each produced.

Both commands are pages, not dumps. `--limit` defaults to **50** and accepts **1..200**; sources are ordered
newest-first by `(created_at DESC, id DESC)` and a source's mappings by `candidate_id ASC`; and `--cursor` takes
the opaque `next_cursor` a previous page reported. The cursor is a position in the ordering, not an offset, and
the underlying query is a range seek rather than a scan, so paging cost does not grow with how far in you are and
a concurrent import cannot renumber rows underneath you.
Repeated calls traverse a source with a hundred thousand mappings without one unbounded response. The aggregate
counts are computed in SQL and describe the whole source, so they stay the same on every page.

```text
More candidates; re-run this command with --cursor eyJ... to continue.
```

The hint names the argument that changes rather than a whole command line, because `--db` and `--encrypted` are
global options that come *before* the subcommand: a printed `pctx sources --cursor ...` would silently continue
against a different database — creating and migrating the default one, or failing to open an encrypted store.

A cursor encodes the identifier of the last row a page returned, and nothing else. The store resolves that
identifier to its own sort position, so a redacted source's withheld timestamp never travels in a value you hold.
It also names the listing that issued it: a cursor from `sources`, or from another source's `source show`, is
refused rather than silently used as a boundary that would omit part of this source's provenance. Identifiers are
format-opaque and unbounded — no length or alphabet rule, because a bootstrap restore preserves them verbatim and
any ceiling would eventually refuse a cursor this surface itself issued, so a restored source keeps its
provenance traversable. A cursor this surface did not issue, one from a different listing, or
one naming a source that has since been forgotten is refused rather than guessed at (`invalid_source_cursor`,
exit 2), as is a `--limit` outside its range (`invalid_source_page_limit`, exit 2). An id that names no receipt exits 1 with
`unknown_source_session`. Under `--json` a refusal leaves stdout empty and puts a bounded diagnostic on stderr,
naming the rule rather than repeating what was supplied.

A source that a hard forget merely touched keeps its surviving mappings visible while its `--label` and
`--external-source-id` stay permanently absent. A fully forgotten claim-backed source shows only its internal id,
non-personal kind, digest/fingerprint claim state, and `redacted` status — no label, batch, timestamps, counts, or
mappings, and pagination arguments do not widen that. A fully forgotten digestless source has no row at all. A
`merged_away` outcome names no record id, because the relationship it produced was removed during a person merge.

Both commands print a short reminder to stderr whenever a result actually carries receipt metadata: your labels
are your own wording, and a digest identifies a file rather than anonymizing it. It is printed under `--json`
too, because that mode discloses the same fields; stderr is not the document, so stdout still holds exactly one
JSON object. An empty listing discloses nothing and warns about nothing.

## Packaged demo

```bash
uv run pctx demo --reset
```

The demo always uses the absolute `{XDG_DATA_HOME or ~/.local/share}/people-context/demo.db` path. It ignores the
global `--db` option, `PEOPLE_CONTEXT_DB`, config files, and workspace discovery, and `--reset` removes only that
database plus its explicit `-wal` and `-shm` companions. The command seeds fictional audited people, handles,
affiliations, facts, interactions, and a connected relationship graph, then prints the path-targeted server command
and concrete `resolve_person`, `get_relationship_graph`, and `find_connection` calls using the created ids.

## Stale relationships

```bash
uv run pctx stale --category professional --threshold-days 120 --limit 25
```

Prints one row per active person you have not interacted with for at least `--threshold-days` days, plus everyone
with no ordinary interaction at all (shown as `never`). `--category` keeps only people whose relationship to you
is in that category today; the value uses the same normalization as relationship vocabulary, so `Professional`
and `professional` behave identically. `--threshold-days` accepts `0..36500` (default 90) and `--limit` accepts
`1..100` (default 20); an out-of-range value exits `2` without printing a partial report. `--interacted-only`
leaves out everyone shown as `never`, before the limit applies, so a store of imported contacts cannot crowd out
the people you have actually lost touch with.

The report is a recency signal, not a health score: it shows ids, names, categories, the last interaction date,
the signed day count, and an interaction count, and never interaction summaries. Only `public`/`personal`
interactions are counted, so a person you only have `sensitive`/`restricted` interactions with appears as
`never` — the CLI report deliberately does not widen the disclosure level here. Your own self identity is not
reported, and a future-dated interaction is never treated as stale. The day count is measured from the last
interaction date the report prints, so the two always agree; ordering instead compares instants, so a timestamp
recorded with a different offset is placed by when it actually happened, and a naive stored timestamp is read as
UTC rather than in the host timezone. Rows are ordered never-contacted first, then oldest interaction, name, and
id; when more people qualify than `--limit`, the command says so.

## Groups and memberships

```bash
uv run pctx group create "Class 1, Grade 6" --kind class
uv run pctx group add-member 01K... "Alice Zhang" --role student --from 2015-09-01 --to 2016-07-15
uv run pctx group memberships "Alice Zhang" --json
uv run pctx group close-member 01K... --ended-on 2024-06-30
uv run pctx group correct membership 01K... --set valid_to=
uv run pctx group shared "Alice Zhang" "Bob Li" --json
```

A group is a context people take part in, not proof that they know each other; see
[data-model.md](data-model.md#groups-and-memberships). `create` always mints a new group, so use `find` first
and reuse the id you mean. Record only known dates: `--basis` is `unknown`, `period`, or `ongoing`, inferred
from `--from`/`--to` when omitted except for `ongoing`, and a missing bound means unknown rather than
open-ended. `close-member` refuses a membership that already has an end or an end before its start; use
`correct` for data that was wrong, where an empty `--set` value clears an optional field.

Reads show only `public`/`personal` groups and memberships unless `--include-sensitive` is given, which prints a
warning on stderr so a redirected `--json` document stays pure. `--json` prints the versioned
`people-context-group-search`, `people-context-group`, or `people-context-person-memberships` document. Unknown
ids and people exit 1; ambiguous names and invalid input exit 2 with a diagnostic that never echoes submitted
values. Reads write nothing.

`shared` explains how two people share identified groups, and when, deriving the answer at read time from their
memberships in the same group. `classmates` and `teammates` labels need two `student` roles in a `class` or two
`participant` roles in a `team` plus recorded dates that prove a common day; everything else is shared context
only, with `temporal` `disjoint` or `unknown` when the dates cannot prove overlap. Direct relationships between the
two are listed separately. `--json` prints the versioned `people-context-shared-connections` document described
in [mcp-interface.md](mcp-interface.md#explain_shared_connections); naming the same person twice exits 2.

## Person timeline

```bash
uv run pctx timeline "Alice Zhang" --limit 25
uv run pctx timeline 01J... --json
uv run pctx timeline "Alice Zhang" --include-sensitive
```

Prints one bounded page of what happened around one person, newest first. `PERSON` takes an id or a resolvable
name and behaves like every other person argument: an unknown name exits `1` and an ambiguous one exits `2` with
candidates. `--limit` accepts `1..200` (default 50); an out-of-range value exits `2` without printing a partial
report. When more entries exist than the page carries, the command says so.

Entries project durable records that already exist — interactions the person attended, observations about them,
facts, affiliations, relationships, and traits. It is a read: the timeline stores nothing, rewrites nothing, and
is not an audit dump. `pctx sync-log` remains the lower-level operational history.

Each row leads with the durable record's own id — the id a later `correct_record`, `forget`, or MCP read takes,
because the timeline is a projection and mints no ids of its own — then the instant the entry is placed at, the
stored field that instant came from, the record type, the record's own display text, its disclosure level, and
the import receipt it came from when one exists. The `BASIS` column is the point of the report's honesty:

- `occurred_at`, `observed_at`, and `updated_at` are the times an interaction happened, an observation was made,
  and a trait was last written;
- `valid_from` is the date a fact, affiliation, or relationship began to hold. A date has no time of day, so it
  is placed at `00:00:00Z` — the same convention the calendar importer uses for an all-day value — and the row
  still carries the date itself in `--json`;
- `recorded_at` and `created_at` mean the record asserts no start date, so it is placed at the time it was
  written down. Nothing is dropped for lacking a date and no timestamp is invented for it.

Rows are ordered newest first, then by record type and id, so two records at the same instant always print in
the same order. Ordering compares instants at the stored precision: a timestamp stored at another UTC offset is
placed by when it actually happened, a naive stored timestamp is read as UTC rather than in the machine's
timezone, and two records in the same second are separated by their microseconds.

A relationship is shown from this person's side — a stored `parent_of` reads as `child_of` on the other
person's timeline — and an edge to a deleted person is omitted. Affiliations and relationships carry no stored
disclosure level, so their `SENSITIVITY` column shows `-` rather than a level this report invented for them.

The `SOURCE` column names the earliest import whose committed candidate resolved to that record. It answers
"which import wrote this down" rather than "which import created it": an import that matches an existing
relationship updates it in place and still earns a receipt, so an edge you entered by hand can name an import
that later touched it. A record no import ever committed onto shows `-`.

`--include-sensitive` widens the report to `sensitive` and `restricted` records, which the MCP timeline never
discloses. It prints a warning to stderr; the default stays ordinary. `--json` prints the versioned
`people-context-person-timeline` document — the whole of stdout, so a redirected run and the printed document
are byte-identical — with every value in full rather than the truncated display text. A trait entry additionally
carries the durable evidence records it rests on as `evidence_type`/`evidence_id` pairs, filtered by *that
evidence's* own level, so an ordinary run never names a restricted observation beside a visible trait.

## Upcoming dates

```bash
uv run pctx upcoming --window-days 60 --person "Alice"
```

Prints one row per upcoming birthday or dated reminder inside the inclusive window `[today, today + N]`.
`--window-days` accepts `0..366` (default 30); `0` reports today only, and an out-of-range value exits `2`
without printing a partial report. `--person` takes an id or a resolvable name and behaves like every other
person argument: an unknown name exits `1` and an ambiguous one exits `2` with candidates.

Birthdays come from `public`/`personal` facts whose predicate is exactly `birthday` and whose value is
`YYYY-MM-DD` or `--MM-DD`; both are treated as annual recurrences and projected to the next real occurrence.
29 February is never moved to the 28th or to 1 March, so it only appears when the window actually reaches the
next leap day. Reminders come from active reminders with a `due_at`, reported on the calendar day they were
stored with — the command never reinterprets a naive stored datetime in the host timezone, and never converts
an aware one.

A birthday row is labelled `Birthday` rather than the stored value, so the report shows when the date falls
without printing the birth year. Ordinary birthday facts whose value is neither accepted form — including
impossible dates such as `1985-02-29` — are counted in a trailing skipped line rather than guessed at.
`sensitive`/`restricted` facts are invisible here: they produce no row and are not counted, so the skipped
count cannot reveal that an elevated birthday exists.

## Person brief

```bash
uv run pctx brief "Alice Zhang"
uv run pctx brief 01J... --json --output ~/alice.json
uv run pctx brief "Alice Zhang" --include-sensitive
uv run pctx brief "Alice Zhang" --include-history --history-limit 20
```

Composes one person's context, communication guidance, and reminders into a single document. It is a read path:
it records nothing, mints no audit or changelog rows, and adds no MCP tool. Reminders come from the same
`ListReminders` read the `reminders` workflow uses, which is why a brief shows `follow_up` and `occasion` rows
that person context alone never returns.

Disclosure is asymmetric and labelled rather than implied. `--include-sensitive` widens only the context-backed
records — facts, interactions, and traits — because that is the one read that accepts the flag. Communication
guidance keeps its own `public`/`personal` contract in both modes, so a brief taken with the flag still shows
guidance built from ordinary records only. Both levels are printed in the Markdown header and carried in the JSON
`disclosure` object, next to a notice saying the document is outside the server's disclosure controls entirely.

`--include-history` adds a bounded, newest-first History section composed from the same person timeline
`pctx timeline` prints — the same default limit of 50, the same accepted range of **1–200** through
`--history-limit`, and the same deterministic ordering. History is **off by default**, and an ordinary brief runs
no timeline read at all. `--history-limit` on its own is refused with exit code 2 rather than silently enabling
history or silently ignoring the number, and a limit outside 1–200 is refused the same way, exactly as
`pctx timeline --limit` refuses it.

`--include-sensitive` widens the history page the same way it widens context, through the timeline's own
disclosure rule. A trait's evidence is filtered by the *evidence's* own level, so a visible trait resting on a
restricted observation cites nothing and signals nothing about it.

The section states its own limits rather than implying completeness. Its heading names the bound that was applied
and the level it was read at; a page with older entries beyond the bound says so in words. Each entry prints the
instant it was placed at *and* the stored field that supplied it, so a `recorded_at` fallback never reads as an
event date, alongside any validity period, source-session reference, and readable evidence citations. It is a
bounded, disclosure-filtered page of durable records — not a complete personal history, and not a durable
biography.

Facts and interactions share a budget of 10 items. When it cut the ranked list, the Markdown says so in words
before the Facts section and the JSON carries `truncated: true` (an additive M30.1 field, with the same meaning as
`get_person_context`'s flag), so a bounded section is never read as complete.

In JSON, `history` is `null` when it was not requested, which is a different fact from a requested page whose
`entries` are empty; `disclosure.history` is `null` in the same case and otherwise names the level.

Markdown is the default and goes to stdout. `--json` emits the versioned `people-context-brief` document instead;
it is the stable machine form and is listed in
[compatibility.md](compatibility.md#machine-readable-json). The Markdown layout is deterministic but not frozen —
build integrations on the JSON.

Ordering does not depend on the order rows come back from storage: relationships, affiliations, traits, and
reminders each sort by a key ending in a record id, and facts and interactions keep the relevance ranking person
context already imposes. Nor does it depend on the machine: wherever a stored timestamp is compared as an
instant — the shared fact/interaction budget and the guidance friction-note limit both truncate an ordered list —
a naive value is read as UTC rather than in the host timezone, matching `stale`. Dated reminders precede undated
ones and are ordered by their stored timestamp spelling instead, because a naive and an aware value cannot be
compared as instants at all.

`--output` publishes through the same atomic private-file writer as `export` and `sync push`: the result is
`0600`, an existing permissive destination is replaced rather than left with its old mode, a destination symlink
is replaced instead of followed, and a failed write leaves any previous file untouched. The command refuses,
without writing anything, when `--output` names the database it is reading or one of that database's `-wal`,
`-shm`, or `-journal` sidecars.

## Local browser viewer

**Constellation** draws the people around one person — you, when your own record is set, or whoever's page
**Show constellation** was pressed on — from the same bounded traversal as the `get_relationship_graph` MCP tool,
1 to 4 steps out (2 by default). Lines are coloured and dashed by relationship category, with a solid line of its own for two people related in
more than one; hovering or tabbing to a
person highlights their relationships and names them, clicking or Enter re-centres on them, and the side panel
opens their page. Your own lines are hidden, since you are related to nearly everyone, until you hover or tab to
you or the person at their other end; **Show my lines** draws them all. The same picture is always drawn for the same data, a list of every person and relationship
sits under it for anyone who cannot use the drawing, and a graph over the traversal's 100-person or 300-edge cap
says it was cut. It carries names and relationship types only, as that tool does.

The page opens on **Today**: reminders whose date has passed, each with **Done** (the same use case as the
`complete_reminder` MCP tool); the birthdays and dated reminders of the next 30 days, as `pctx upcoming` reports
them; the people you last spoke to 90 days ago or more, longest first, as `pctx stale --interacted-only` reports
them, each with **Add interaction** to log the catch-up on the spot; and the people edited most recently. Each
list holds at most 12 rows and says when there are more. It reads only what those reports read — ordinary
birthdays and interactions, never a summary of one — so Today shows nothing a sensitive record would add, with
or without the operator's elevation.

The person view shows active relationships, including reporting lines, with links to the other person.
Relationship direction comes from the existing brief (for example, reports to versus manages).

Browser Back and Forward restore the viewer page, list position, and filter choices. Saving a field or
switching languages refreshes the current page without adding a history step. History keeps view ids,
cursors, and filter choices in the tab; the launch token and full records are not added to it. Close stops
the local viewer; history navigation after closing does not restart it.

```bash
uv run pctx browse
uv run pctx browse --open --port 8766
uv run pctx browse --open --lang zh-CN
```

Serves one page on `127.0.0.1` for whoever finds a table easier than a terminal: the people list, one person's
brief, the import sources with each receipt's staged counts, and review and editing of one staged batch. It is a
fourth client of the use cases `pctx list --json`, `pctx brief`, `pctx sources`, `pctx source show`, `pctx import
review`, `pctx import amend`, `pctx import reject`, `pctx import commit`, `pctx add-alias`, `pctx update-alias`,
`pctx remove-alias`, `pctx edit`, and the `set_affiliation`, `record_fact`, `record_interaction`, `correct_record`,
and `forget` MCP tools already call, plus `set_relationship`; all writes use those existing mutation use cases.
The person's **Preferred name** and **Summary** each have Edit, through the same use case as `pctx edit`: Full name
is read-only and generated from the components in Name details, which also holds the name-order checkbox. Emptying an optional name clears it, email-shaped names are refused, and emptying the summary clears it.
The CLI canonical-name editor still preserves a replaced name as an alias. The people list shows each person's name, organizations (any affiliation, ended ones included), aliases, and
summary; email addresses appear only under Contact on the person view. It has a search box that keeps the people whose name, an alias, or the summary contains the text
(compared case- and accent-insensitively; press Enter), an order (name, recently added, or recently edited), and,
once there is something to choose, an organization and a group filter. A group counts only memberships of
ordinary sensitivity in an ordinary group unless sensitive records are enabled for the process, so a filter never
reveals what the view hides; changing any of these starts again from the first page. Each alias on the person view has Edit and
Remove, and Remove asks for confirmation. **Add alias** adds a name with its kind (default `nickname`), language,
and script; **Add email** under Contact adds an address as a `handle`, the only kind an email address may have. A
value the person already carries is reported as already stored and changes nothing. **Add affiliation** under Affiliations records a role at an organization, with optional start and end dates,
through the same use case as the `set_affiliation` MCP tool: the organization is matched by name case- and
accent-insensitively and created if none matches, an exact repeat records nothing new, and an end date before the
start is refused as `invalid_period` before anything is written. **Add fact** under Facts records a predicate and a
value, with optional start and end dates, through the same use case as the `record_fact` MCP tool; **Add
interaction** under Interactions records a summary with an optional channel and day (now, if none is given),
through the same use case as `record_interaction`, with the displayed person as its one participant. Both are
recorded with `personal` sensitivity, and an end date before the start is `invalid_period`. Each affiliation, fact,
interaction, trait, reminder, and relationship has **Edit**, a form of exactly the fields `CorrectRecord` accepts
for that type (an affiliation's organization is not one of them), which corrects the record in place, sending only the fields that
changed; an emptied field is sent as `null`, which clears an optional value such as an end date and is refused for
a required one. A correction fixes what was recorded wrongly: the audit log keeps the before and after, but the
brief shows only the corrected value, so a change over time belongs in `supersede_fact` instead. An interaction's
summary, time, channel, and sensitivity can be corrected; its participants cannot. Each affiliation, fact, interaction, and
relationship also has **Remove**, which asks for confirmation and then forgets the record through the same use case
as the `forget` MCP tool: it is deleted and its audit and replay history redacted, not kept as a before-and-after,
and a shared interaction is removed for every participant. A record the view's disclosure hides is refused as
`record_not_found` for both Edit and Remove, exactly as a missing one is. A refusal names a fixed reason, never the value. It is not a service: it runs until Ctrl-C or the page's Close button, leaves no daemon, PID file, or
configuration, and two launches are two unrelated processes.

Relationships link to the other person's page. **Add relationship** searches for a known person and requires an
explicit selection; its type is from the displayed person's perspective (for example, `reports_to`). Existing
relationships offer the same correction fields as `correct_record`, with the stored direction shown explicitly;
setting an end date preserves the record and removes it from the active list. **Remove** asks for confirmation,
then permanently deletes the relationship from both people and redacts its stored history through `Forget`.
All changes are audited.
**Communication** appears collapsed when recorded traits or a communication philosophy exist, with ordinary
disclosure even in an elevated session. **History** is a collapsed, bounded newest-first timeline of stored records,
including ended relationships, with each entry's date basis and a notice when older entries were omitted. It is
not the mutation audit log.

The page can be driven from the keyboard. **⌘K** (Ctrl+K off macOS), or the hint button beside the title, opens a
command palette over any view: typing searches people through the same people-list search, a fraction of a second
after typing stops, showing at most six with their preferred name, full name, and organizations, and it also matches
six fixed commands — go to Today, go to People, go to Constellation, go to Import sources, switch language, and close the viewer — by their name in
either language. Up and Down move, Enter opens (waiting for a search still in flight), and Esc closes it and returns
focus to where it was; a person opened from it is the ordinary person view, whose Back returns to the people list.
Outside a text box, and with no Ctrl, ⌘, or Alt held, `/` focuses the people search (opening People first), `g` then
`t`, `p`, `c`, or `s` opens Today, People, Constellation, or Import sources, `?` lists these shortcuts, and Esc closes the palette or that
list. The palette and shortcuts write nothing and add no endpoint. The header marks the current view; each person
has an initials avatar coloured by a hash of their id; the person view groups its records into cards, with
interactions as a timeline; and the view being replaced is dimmed while the next one loads.

The page is in English or Simplified Chinese. It opens in the first of `--lang`, the `PEOPLE_CONTEXT_BROWSE_LANG`
environment variable, and `browse_lang` in `config.toml` (the same file as `db_path`, below) that is set, and in
English when none is. Each takes `en` or `zh-CN`, with `zh` and `zh-Hans` accepted for `zh-CN` in any case; any
other value exits 2 naming where it came from, rather than opening in English. The **中文 / EN** button in the
header switches language while the page is open, with no request: it redraws the view on screen from what it
already holds, so a batch's acceptances and an open edit form survive it. The page stores no choice; the next
launch opens in the configured language again. Only interface text is translated. Recorded values — names, facts,
summaries, a source's kind — are shown as stored, an enum option is still sent as its stored value whatever its
label, and the per-field message an import amendment is refused with is the use case's own English text, under a
translated prefix.

The bind is loopback only. There is no `--host`; `--port` picks the port (default: an ephemeral one) and a busy
port exits 1. The command prints one URL on stdout carrying a per-launch `secrets.token_urlsafe` token, and the
review disclosure warning on stderr; `--open` hands that URL to the default browser. The token is printed there
and nowhere else — not in a log line, an error, a file, or the database — because uvicorn's access log is off and
its logging never formats a request path.

Every request is checked before routing: `Host` must be the bound `127.0.0.1:PORT`, a present `Origin` must be
that same origin, a present `Sec-Fetch-Site` must be `same-origin` or `none`, and the token must match — as the
`token` query parameter on the first page load, and as the `X-Pctx-Token` header the page sends on every request
after it. Any failure gets the same generic `403 Forbidden`, naming no check and carrying no data. The page reads
the token and replaces its history entry with a token-free `/` before its first request, so the token does not stay
in the address bar or history; reloading that address is refused, and the printed URL opens the page again.

Every response carries `Content-Security-Policy: default-src 'self'; script-src 'nonce-N'; style-src 'nonce-N'`
with a fresh nonce, `Cache-Control: no-store`, and `Referrer-Policy: no-referrer`. The page is one inline document
with no external script, stylesheet, or font; it renders every recorded value as text, so a name containing
markup is displayed, not run. The one exception is on the batch page: an absolute `http:` or `https:` URL in a
value, or after a source's label such as `import/agent:`, is shown as a link opening in a new tab with
`rel="noopener noreferrer"`; any other scheme, `javascript:` included, stays text.

Disclosure follows the MCP server's ordinary reads. The person view shows no `sensitive` or `restricted` record
unless `PEOPLE_CONTEXT_MCP_ENABLE_SENSITIVE` is set in the environment of the `pctx browse` process itself, and no
control on the page can change that. The people list pages the person index 50 at a time (1–200 through the
endpoint's `limit`), following its `next_cursor`; a cursor whose last person was renamed since it was issued is
refused rather than resumed from the wrong place, and the list starts again from the first page. Like every
keyset listing here, paging reaches each person exactly once while the store is unchanged; a concurrent rename
of some other person can move that one person across a page boundary. The person view says when the brief's facts and interactions
were cut at their bound. A source opens to its receipt and its `staged_total` and `staged_by_status` counts only:
committed mappings name and count durable records without a disclosure filter, so they never leave the process
and remain with the operator-only `pctx source show`. A forgotten (redacted) source's counts are withheld, sent as `null` and
shown as withheld, never as zero.

The batch page (M30.2) opens from a source's receipt, or by typing a batch id on the sources view, which is how a
batch staged without a receipt is reached. It groups rows by person: each staged person heads a section, and
every other row joins the first staged person its person reference names; rows about no staged person come last.
A section's heading shows the person's identity state — new, existing, or needs a decision (ambiguous with its
count, or a name that is an email address) — and any possible existing matches by name. Within a section, rows
keep `pctx import review` order — the same `#n` ordinals and one-line description, withdrawn and committed rows
included with a status badge — with each candidate's fields shown as labelled values (aliases, values, `stated
by`, references by `#n`) and the staged candidate verbatim behind a disclosure, under the review disclosure
warning. The batch's source is shown once in the header, or per row when rows come from different sources. As in `pctx import review`, staged candidates are shown unfiltered,
including a `sensitive` fact, because the reviewer must see what they would commit. The header carries the batch
id and counts by status only.

Pending rows have a checkbox and their own **Accept** and **Reject** buttons, and each section offers **Accept N
for <person>**, which marks that person's pending rows only. **Accept selected** and every Accept button write
nothing; they mark rows for the commit, as `pctx import review --interactive` does. Saving an edit is not
acceptance: the page says so, and the amended row must still be accepted. **Withdraw selected** and **Reject**
call the same use case as `pctx import reject`, and **Commit accepted** the same as `pctx import commit`, after one
confirmation that lists exactly the accepted rows and says every other row stays pending. The
result reports the committed, unresolved, and already-committed counts: an accepted ambiguous person, and a fact
that resolves through it, are reported unresolved rather than committed. There is no auto-commit and no control
that selects every row of the batch. Both writes send the `batch_digest` of the review on screen, so if another tab, a CLI
command, or an MCP client amended, withdrew, or committed anything in the batch since, the whole action is refused
with `batch_changed` and nothing is written. A refusal is shown by its use-case code alone — `batch_changed`,
`candidate_withdrawn`, `candidate_not_pending`, and the rest — never the refused payload. After every action the
page reads the batch again; acceptances made against a batch that has since changed elsewhere are discarded. The
same ceilings that bound `pctx import review` bound the batch page.

**Edit** on a pending row (M30.3) opens a form for that candidate, built from its type's declared field list rather
than from the keys it happens to carry, so a field left unset at staging still has an input. Strings, dates, the
sensitivity and category vocabularies, and confidence each get their native control; `aliases` is a list of rows to
add to and remove from, with `value`, `kind`, `lang`, and `script` on each; `participant_candidate_ids` and
`evidence_candidate_ids` are multi-selects, and the single-candidate references are selects, offering only rows of
this batch whose type the amendment would accept — so no control can express a reference the use case refuses. A
`datetime` field keeps a text box carrying the stored string, because a `datetime-local` picker has no timezone and
would rewrite an offset nobody touched, and a value containing line breaks gets a text area, because a single-line
input silently drops them. `evidence_ids` names durable records outside the batch, so it is shown read-only beside
the equivalent `pctx import amend` command, shell-quoted so it can be copied and run as printed.

**Save** calls the same use case as `pctx import amend`, sending only the fields whose control moved: the amendment
merge is shallow, so an untouched field keeps its stored value and a collection that is sent replaces the stored one
outright — which is why an untouched alias row is sent back exactly as staged, `lang` and `script` included. The
request carries the `batch_digest` of the review on screen, so an edit made from a view another client has moved is
refused with `batch_changed` and writes nothing; because that digest is then obsolete, the page reloads the batch
rather than leaving the form to repeat it. A validation refusal is different: nothing was written and the digest is
still current, so the form stays open with what was typed, each message shown against the field it names — one per
field and never the value submitted, with a refusal the use case located at the whole candidate shown for the row.
A successful save reads the batch again, as every other action does, and discards any acceptances: an acceptance is
a decision about content the amendment has just changed, and for a person row that includes the identity an
accepted dependent would resolve through. An open form survives the page re-rendering around it — accepting rows
writes nothing and must not cost the reviewer what they have typed — and is rebuilt only when its basis moved: a
different row, a batch whose content changed under it, or the reviewer closing it with **Cancel**. Committed and withdrawn rows have no Edit button, and the use case
refuses them with `candidate_not_pending` in any case.

An ambiguous person row also gets a picker listing the people its name resolves to — the `match_candidates` review
projects — with the option of leaving it unresolved. When more people share the name than are listed, the picker
says so and takes a person id found with `pctx search` or the `resolve_person` tool, used exactly as entered
because a person id is format-opaque and the matcher compares it verbatim. A row that has already been resolved
keeps the control, listing its current match: review stops projecting `match_candidates` once a row is matched, and
without it a mistaken click could only be undone from the terminal. Leaving it unresolved clears the choice and
re-runs the matcher, which puts an ambiguous row back to ambiguous with its full list. Every one of these is an
ordinary `matched_person_id` patch, which the use case accepts only when the matcher itself produced that person,
so it is visible to `pctx import review` like any other amendment. The picker is part of the form rather than an
action beside it: one **Save** sends the match and the field edits together, and a picker nobody moved stays out of
the patch, because naming `matched_person_id` at all reopens the identity question and would undo a choice already
made. There is no form for authoring a candidate the importer
did not produce, and nothing on the page edits a durable record.

## Person index

Browse displays and sorts its first column by preferred name, falling back to given name and then canonical
name. The full name remains in a separate column for disambiguation. Preferred name appears first on the person view, followed by a read-only Full name. Given/family editors and
the Family name first checkbox live under expandable Name details in both languages. Its open/closed state
is preserved after saves and language changes; a manual collapse during a save is respected. Open preferred,
given/family name and summary editors also retain their unsaved text when another field is saved or the
language changes. Save submits only that field; Cancel discards only that field's draft. For example:

```bash
pctx edit PERSON_ID --preferred-name 小明 --given-name 小明 --family-name 王 --family-name-first
pctx edit PERSON_ID --preferred-name ""
```

An empty component clears it; omitted components stay unchanged. Existing canonical names are never split.
The full name is generated when both components are known, using the explicit name order (given first by
default). Han-only components join without a space; other components use one space. Incomplete components
retain the original full name as fallback. `--no-family-name-first` explicitly restores given-first order.
Person index and brief JSON add `preferred_name`, `given_name`, `family_name`, `family_name_first`, derived
`full_name`, and resolved `display_name` fields
without changing their version-1 envelopes. Unpaged person indexes retain their canonical-name ordering;
the paginated browser list uses display-name ordering.

```bash
uv run pctx list --json
uv run pctx list --all --json
```

Prints the versioned `people-context-person-index` document instead of the table: one entry per person carrying
the stable id, canonical name, alias values, summary, `is_self`, and an explicit `deleted` flag. It exists so an
integration can address a person by id rather than by display name, and it carries no facts, interactions,
traits, or reminders at any sensitivity level.

Soft-deleted people are excluded unless `--all` is supplied, and then they are marked by the `deleted` field
rather than by a suffix on the name. `--limit` bounds how many people are read, exactly as it does for the table;
the entries that survive it are ordered by normalized name and then id, so the document does not depend on the
database's own collation. An empty store still produces a complete, parseable document.

`next_cursor` is an additive M30.1 field, and it is `null` here: `pctx list --json` is never paged, so
`--limit` keeps its meaning and no limit still lists everyone. Only the `pctx browse` people list asks for
bounded pages, ordered by normalized name then id and continued from the cursor, which names the last person
returned. People with equal names are always listed in id order.

## Data-quality findings

```bash
uv run pctx doctor
uv run pctx doctor --only duplicate_handle,duplicate_alias
uv run pctx doctor --json > findings.json
```

Reports stored data-quality problems and repairs nothing. Findings are a report, not a failure: the command
exits `0` whether or not it found anything, and non-zero is reserved for an error such as an unknown code, which
exits `2` before printing a partial report.

| Code | What it means |
|---|---|
| `duplicate_handle` | Two active people share one normalized handle alias. |
| `duplicate_alias` | Two active people share other normalized name material — a canonical name or a non-handle alias. |
| `contradictory_fact` | One person holds two facts with the same predicate, different values, and overlapping validity periods. |
| `dangling_reference` | Relationships, affiliations, or interactions still point at a soft-deleted person. |
| `email_alias_not_handle` | An email address is stored as an alias whose kind is not `handle`. Suggests `update_alias` with `kind: handle`, or `remove_alias`; both name the alias by its value. |
| `email_canonical_name` | A person's canonical name is an email address. Suggests `rename_person`, with `name` left for the operator; the address is kept as a handle. |
| `email_fact` | A fact's value is an email address that is not a handle alias of the same person, so matching and vCard export miss it. Suggests `add_alias` with `kind: handle`. |

Handle collisions take precedence: a pair reported as `duplicate_handle` is not reported again as
`duplicate_alias`, and that suppression applies even when `--only duplicate_alias` hides the handle finding
itself. A third person who shares only the name is still reported. Values are compared using the same
normalization the identity index is built on, so a collision the doctor reports is one resolution would also see;
fact values are compared exactly as stored, with no case or whitespace folding invented here. Overlap uses the
domain `ValidityPeriod` semantics, so periods that merely touch on one day do overlap and a missing bound is
unbounded on that side.

Every finding carries stable ids and a **structured** suggested action — an argv list, or an MCP tool name with
an id-only argument mapping — never an interpolated shell string and never a display name. The human report
renders a copyable form of each action; `--json` preserves the structure. Nothing is executed for you, and
`pctx doctor` itself writes no rows, audit entries, or changelog entries. A `dangling_reference` suggests the
operator-gated `forget` tool rather than a command, because `pctx show` and `pctx delete` resolve active people
only.

An MCP action carries a `requires` list naming arguments the report cannot fill in, rendered as
`(you supply: ...)` in the human report. It is empty for `merge_people` and `forget`, whose mappings are complete
as written. It is `["fields"]` for `correct_record`, because that tool refuses an empty `fields` payload and
deciding which of two contradictory values should survive is adjudication — the doctor points at the record to
correct and leaves the choice to you.

`--only CODE[,CODE...]` filters to the listed codes after validating them. `--json` prints the versioned
`people-context-doctor` document as the whole of stdout and sends the disclosure notice to stderr, so a
redirected report stays byte-identical to the document. Re-running over unchanged data produces identical
findings.

The report deliberately juxtaposes stored personal values, including `sensitive` and `restricted` fact values,
because a contradiction you cannot see is one you cannot judge. It carries no interaction summaries,
relationship labels, or affiliation roles. Like every other file this CLI writes, the output is outside the
server's disclosure controls, and the disclosure notice is printed *before* the findings — a warning that
arrives after the values are already on screen cannot inform the decision it exists to inform. A clean report
prints no notice, because it exposes nothing.

## Aggregate inventory

```bash
uv run pctx stats
uv run pctx stats --include-path
uv run pctx stats --json > inventory.json
```

Reports how much is in this database without reporting what is in it. Every figure is a count, a byte total, or
a bucket name that is either schema vocabulary — an alias kind, a sensitivity level, a seeded relationship
category, a known audit operation — or a documented sentinel. No canonical name, fact value, observation,
interaction summary, or device display name crosses the read port, so there is nothing in the report to redact
after the fact.

Three bucket kinds are not vocabulary this project chooses, and none is reported verbatim. A relationship
category you invented with `relationship-types add --category` is free text, so its relationships are counted
under `custom` rather than under the words you typed. An audit operation restored from a bundle comes from
whichever installation wrote it, so anything outside this release's known operations is counted under `other`.
Both preserve the distribution's total without naming what the operator or the origin wrote.

Device ids are the third, and they are pseudonymized rather than collapsed, because telling devices apart is
what the per-device distribution is for. Only this installation's own device id is reported as itself: it was
minted here, so it is opaque and names nobody. Every imported device — `sync pull` writes them all retired, and
a bundle carries whatever its origin wrote, hostname included — keeps its own bucket under `imported-device-N`,
numbered in sorted id order so the same store reports the same pseudonyms on every run. The test is where the
id came from, not what it looks like: a well-formed identifier can still spell something its author chose.

The sections are people by lifecycle state, row counts for every documented table, the alias-kind,
fact-sensitivity, observation-sensitivity, relationship-category, audit-operation and per-device changelog
distributions, storage bytes, and the elevation gates in force. People are split into active, soft-deleted, and
self because a soft-deleted person still occupies a `persons` row, so a single table total would misstate how
many people the store knows about. Every documented table is listed even when it holds nothing: a table missing
from the list would be indistinguishable from a table with no rows. Distributions are ordered largest bucket
first and then by key, so the same data always renders in the same order, and an empty one says `(none)` rather
than vanishing. A relationship whose stored type has no vocabulary row at all is counted under `uncategorized` —
the drift `pctx normalize-relationships` exists to resolve — which stays distinct from `custom`, where the type
has a category that simply is not one this release seeds.

Every count comes from one committed snapshot, read in a single transaction, so the figures cannot contradict
each other even when the MCP server is writing to the same database while the report runs.

Storage is the main database file plus its `-wal` and `-shm` companions, reported both as components and as
their sum. WAL mode keeps recently written pages outside the main file, so the main file alone can understate
the real footprint by an arbitrary amount. A companion that has been checkpointed away contributes zero bytes.
The path is resolved before the companions are located: SQLite derives their names from the file it actually
opened, so when `--db` names a symlink they live beside the target rather than beside the link.
An in-memory database, or a path that cannot be measured, reports an explicit `storage_kind` of `memory` or
`unavailable` with `database_bytes: null`, because an unmeasurable database is not an empty one.

`Elevated MCP capabilities in this environment` reports whether `PEOPLE_CONTEXT_MCP_ENABLE_SENSITIVE` and
`PEOPLE_CONTEXT_MCP_ENABLE_EXPORT` are set in the environment of *this* CLI process, using exactly the same
truthiness rule the MCP server applies. It is not a statement about a running server: a server started from a
different environment has different gates. Nothing here starts, contacts, or probes a server, and `pctx stats`
makes no network call.

The resolved database path is a real disclosure — it usually carries an account name and says where the file
lives — so it is omitted unless you pass `--include-path`. `--json` prints the versioned `people-context-stats`
document as the whole of stdout and sends the disclosure notice to stderr. The report reads only; it writes no
rows, audit entries, or changelog entries, and exits `0`.

Reading only is why `stats` is the one command that refuses a `--db` target it would have to write to before it
could measure it, exiting `1` instead. Every other command opens whatever it is given, and answering
`No people found` from a database it just created or upgraded is still a true answer. A measurement is not:
opening a store creates the file when absent, applies any pending migrations, switches the journal mode, and
registers this installation's device row — so a mistyped path was reported back as a device and a few hundred
kilobytes the report itself had just brought into existence, and a database written by an older release was
silently upgraded and then measured in its upgraded state.

Four targets are therefore refused: one with no database, one holding something that is not a readable
database, one whose schema predates this release, and one that is a valid SQLite database belonging to some
other application — `user_version` is any program's to set, so a current-looking number cannot admit a file on
its own, and opening someone else's database would rewrite its journal mode before failing on a table it never
had. The check runs over a read-only connection that creates and migrates nothing, so a refused database is
left exactly as it was — not even a parent directory is created, and a path containing `?` or `#` names the
file it means rather than being read as URI syntax.
An up-to-date store is opened exactly as every other command opens it, where migration and device registration
really are no-ops. Run `uv run pctx init` to create a database deliberately, or run any other command once
against an older one to bring it up to date, and then measure it.

Counts are not personal values, but how much you record about whom is itself revealing — inspect the output
before sharing it.

## Relationship vocabulary

List seeded/custom rows and uncategorized stored types:

```bash
uv run pctx relationship-types
```

Add a symmetric custom type with repeatable synonyms:

```bash
uv run pctx relationship-types add co_founder_of \
  --category professional --symmetric --synonym cofounder
```

Add an inverse pair:

```bash
uv run pctx relationship-types add advises \
  --category professional --inverse advised_by
```

`--inverse` and `--symmetric` are mutually exclusive. Type, inverse, category, and synonyms are normalized to
snake case. Existing rows/synonyms are rejected because v1 vocabulary is add-only. Custom vocabulary is written
through the M6 audit/changelog seam; migration seeds are reference data and are not logged.

## Normalize legacy relationships

Migration 003 does not rewrite stored edges. Preview changes:

```bash
uv run pctx normalize-relationships
```

Apply them:

```bash
uv run pctx normalize-relationships --apply
```

Dry-run is the default and performs no writes. Apply uses the same canonical policy as `set_relationship` and
captures every update/removal atomically in audit and changelog. Only duplicates with overlapping validity
periods are merged; an edge active today is preferred, otherwise the older row is retained.

## Bootstrap sync bundle

```bash
uv run pctx sync push --output ~/transfer
```

`push` writes `DIR/people-context-sync-bundle.json`, creating `DIR` when it does not exist, and prints the path,
per-collection counts, device and changelog counts, and the origin device with its HLC watermark. The bundle is
one point-in-time snapshot read inside a single transaction: the portable domain rows, both relationship
vocabulary tables including custom rows, every changelog entry in ascending comparison-key order, the devices
those entries reference plus the active origin device, and the current watermark. The same database and clock
always produce byte-identical canonical JSON.

The file is written through the shared atomic private-file helper: content goes to a `0600` temporary file in the
destination directory and is then moved into place, so an interrupted export never leaves a truncated bundle, an
existing readable file is replaced rather than widened, and a symlink at the destination is replaced instead of
followed.

The bundle is **plaintext** and carries high-fidelity personal data, audit history, and full replay payloads.
Keep and transport it only on encrypted storage or through an encrypted channel. Push and pull are both
human-operated CLI actions; no MCP tool writes or restores a bundle.

```bash
uv run pctx sync pull --input ~/transfer [--yes]
```

`pull` accepts the bundle file itself or a directory containing `people-context-sync-bundle.json`. It parses and
validates the **complete** document — format, version, unknown fields, malformed rows, duplicate ids, the origin
device, changelog device references, the watermark, and every internal reference — before printing a preview,
asking for confirmation, or reserving the database. An invalid bundle therefore never reaches the prompt.

After confirmation (or `--yes`), restore takes a single `BEGIN IMMEDIATE` reservation and only then verifies that
the destination is baseline-empty: exactly one active local device, no rows in any mutable domain, preference,
staging, audit, sync, or derived-search table, no optional semantic vector storage, and only the canonical seeded
relationship vocabulary. Anything else is reported as `target_not_empty` with table names and counts — never
record contents — and nothing is written. Restore never deletes, clears, or merges existing data to make room.

Inside that same transaction it reconciles vocabulary, writes every bundled device as **retired** history, inserts
the domain rows, audit rows, and changelog entries verbatim, rebuilds the search index, and advances the local
hybrid logical clock past the bundle watermark. This device keeps its own active identity, so later local writes
carry its device id and sort after everything imported. Restore is the one path that does not mint new audit or
changelog rows: it reinstates the origin's history rather than recording a fresh mutation. Any failure rolls the
whole transaction back to the freshly initialized state. An invalid bundle or non-baseline target exits 1.

Optional semantic vectors are rebuildable cache data and are not carried in a bundle; run
`uv run pctx reindex --semantic` on the new device if you use semantic search.

A bootstrapped device can bootstrap the next one. Pushing from the restored device produces a bundle carrying its
own new entries alongside everything it imported, and every device already recorded as retired history is passed
on with its original retirement instant rather than a fresh one. Each hop still adds exactly one active identity:
the destination's own. Bootstrap remains a one-way hand-off to an empty database — it is not a way to re-sync two
devices that have both been written to.

## Merging databases

Two databases built separately — a work laptop and a personal machine, say — can be merged repeatedly and in
either direction. Unlike `sync pull`, the target is not empty: the same people already live there under their own
ids, so a merge is identity reconciliation with review, not a copy.

```bash
uv run pctx --db ~/personal.db merge export --output ~/transfer
uv run pctx --db ~/work.db merge import --input ~/transfer
uv run pctx --db ~/work.db import review 01J...BATCH
uv run pctx --db ~/work.db import commit 01J...BATCH --accept-strong
```

`export` writes `DIR/people-context-merge-bundle.json`: every live person, organization, group, affiliation,
education row, fact, observation, interaction, trait with its evidence, relationship (with the vocabulary it uses),
reminder and membership, each with its id, a content hash, and — when this database received it through an earlier
merge — the id it has in the database that first recorded it. Forget markers and person-merge redirects travel
beside the rows, never any content of what was forgotten. Soft-deleted people and their records, preferences,
audit history, the changelog and import staging are not exported. The bundle is plaintext personal data at every
sensitivity, so keep and move it only on encrypted storage or through an encrypted channel.

An event time stored without a UTC offset — an observation, interaction, or reminder recorded with a bare date —
travels exactly as stored and arrives the same way; neither side invents a timezone for it.

Every database has a merge identity of its own (a bootstrapped copy gets a new one), and `import` remembers what
each record of the other database became here. That memory is what makes a second merge cheap: settled people are
not asked about again, and records already merged are not duplicated.

`import` applies these without review:

- **forgets** — a person or record forgotten on the other side is forgotten here too, including records this
  database recorded about that person itself, and a later bundle cannot bring it back;
- **one-sided edits** — a record changed only on the other side since the last merge is updated here;
- **shared records** — a record with the same id on both sides (a `sync pull` copy keeps its origin's ids) is
  linked, and a person reached that way gains the other side's names as aliases;
- **round trips** — a record that came from this database comes back to the record it came from;
- **organizations** — matched by name, as everywhere else.

Everything else becomes one review batch, reviewed with `import review`, `import amend`, `import reject` and
`import commit`:

| Row | Accept | Reject |
|---|---|---|
| a person seen for the first time | link to `matched_person_id`, or create a new person when it is empty | remember the suggested people as different people |
| a new record | create it (after its people are settled), or link it to the one already here: an identical education row, or an affiliation or relationship with the same role or type whose period overlaps (an undated one overlaps any) | do not propose it again unless it changes |
| a record changed on both sides | take the other side's version | keep this side's version |
| a record gone from the other side | remove it here | keep it and stop proposing the removal |
| two people the other side merged | merge them here | keep them apart |

Identity suggestions are graded. **Strong**: a shared handle (an email address) with compatible names; pre-filled,
and `--accept-strong` confirms them all. **Medium**: the same full name; accept it with
`import amend BATCH ROW --patch '{"matched_person_id": "01J...PERSON"}'`.
**Weak**: a shared first name. **Conflict**: one handle on several people, a handle with clearly different names, or
several people with the same name; never pre-filled. A merge never renames anyone: the other side's names become
aliases. Only one merge batch per source database can be pending; `--replace` withdraws it and stages the new bundle.
Review merge batches through the CLI or MCP; the browse page shows their rows without edit forms.

## Vault export

```bash
uv run pctx export-vault --output ~/PeopleVault
```

The destination must be nonexistent, empty, or already contain `.people-context-vault`. A non-empty unmarked
directory is refused without changes. Re-export replaces only the marker plus `People/` and `Organizations/`;
`.obsidian/` and every other user-created path are preserved. Use `--include-sensitive` only with explicit intent;
exported Markdown is outside the server's disclosure controls. See [vault-export.md](vault-export.md).

## vCard export

```bash
uv run pctx export-vcard
uv run pctx export-vcard --output ~/people-context.vcf
uv run pctx export-vcard --version 4.0 --output ~/people-context.vcf
```

Writes one card per active person, in a fixed property order, with RFC-conformant escaping, 75-octet folding,
and CRLF line endings, so re-exporting unchanged data on the same date produces byte-identical output. People
are ordered by normalized canonical name and then by id. `--version` selects the dialect and accepts `3.0` or
`4.0`; `3.0` is the default, because it is the dialect whose standard date spelling is also the one this project
stores (see the birthday note below).

The mapping is deliberately non-heuristic, and everything it emits reads back through the bundled vCard importer
unchanged:

- `FN` is the generated full name, or the preserved canonical name when components are incomplete. When explicit given/family components exist, `N` uses them;
  otherwise `N` repeats that whole name in the family-name component
  (`N:<canonical name>;;;;`). Without explicit components, splitting the name on whitespace would invent a boundary.
- `NICKNAME` comes from nickname aliases and `EMAIL` from handle aliases that actually parse as mail addresses.
  A handle that is not an address — `@alice`, say — is not exported as one.
- One `ORG`/`TITLE` pair is emitted, chosen by normalized organization name, then normalized role, then
  affiliation id, because the importer reads only the first pair back. Affiliations are evaluated as of today,
  so an expired one is not exported at all; additional *active* ones are counted as omitted.
- One full-date `BDAY` is emitted, chosen by highest confidence, then newest `recorded_at`, then fact id.
  Birthday facts are evaluated as of today too: a fact whose validity period has closed, or has not opened yet,
  is neither exported nor counted, so a birthday corrected by closing its period cannot come back through the
  export.

Only complete calendar dates are portable. The project's recurring `--MM-DD` values are counted as skipped
rather than written, because that spelling is not what a conforming vCard 4 partial date looks like and has no
vCard 3 form at all; a birthday value that is not a real calendar date is counted separately.

Each dialect gets the date spelling its own standard defines. RFC 6350 builds a complete vCard 4.0 date from the
ISO 8601 *basic* format, so `--version 4.0` writes `BDAY:19850412`. vCard 3.0 takes its date from RFC 2425,
where the hyphens are optional, so the default writes `BDAY:1985-04-12` — the same text the store holds. That is
why 3.0 is the default: the importer keeps `BDAY` text verbatim, so only there does an exported birthday come
back byte for byte. Reimporting a 4.0 export stores the basic spelling instead, which the birthday reports do
not read as a full date.

Sensitive and restricted birthday facts are invisible without `--include-sensitive`. They supply no `BDAY` and
contribute to no count, so the report never signals that an elevated record exists.

Stdout is the default, and the document goes there alone: the counts and the disclosure notice are printed on
stderr, so `pctx export-vcard > people.vcf` is a valid vCard file. The document is written as encoded bytes
rather than through the text layer, so a redirected stream keeps the format's CRLF endings instead of having
them rewritten to the platform separator. With `--output` the file is published through
the same atomic private-file writer as `export`, `brief`, and `sync push` — the result is `0600`, an existing
permissive destination is replaced rather than left with its old mode, and a failed write leaves any previous
file untouched. As with the other file exports, the command refuses, without writing anything, when `--output`
names the database it is reading or one of that database's `-wal`, `-shm`, or `-journal` sidecars.

The file is plaintext personal data outside the server's disclosure controls; handing it to a contacts
application is your own disclosure decision.

## Reminder calendar export

```bash
uv run pctx reminders-ics --output ~/people-context-reminders.ics
```

Serializes one `VTODO` per active reminder into a single `VCALENDAR` file, written through the same atomic
private-file writer as `export` and `sync push`: the result is `0600`, an existing permissive destination is
replaced rather than left with its old mode, and a failed write leaves any previous file untouched.

The output is deterministic. `DTSTAMP` comes from the reminder's stored `created_at` rather than wall-clock
time, entries are ordered by `(due_at, id)`, and text is escaped and folded per RFC 5545, so re-exporting
unchanged data produces byte-identical output.

Reminder timestamps are not yet required to be timezone-aware, and this read path never guesses one. A reminder
is reported and omitted when it has no `due_at` (`Skipped N reminder(s) without a due date.`) or when either
`due_at` or `created_at` is naive (`Skipped N reminder(s) whose stored timestamps have no timezone.`).

Recurrence maps only for the exact stored values `yearly`, `monthly`, and `weekly`. A mapped rule is anchored by
a `DTSTART` at the stored instant and carries no `DUE`: RFC 5545 builds the recurrence set from `DTSTART`, an
unqualified `FREQ` takes its month and day-of-month from that anchor, and `DUE` would have to be strictly later
than it. Anchoring on the deadline's own calendar fields is what makes a monthly first-of-month reminder repeat
on the first rather than on the last day of the preceding month. A non-recurring reminder is unchanged and
carries `DUE` only. Any other non-empty recurrence value still exports one dated occurrence with its `RRULE`
omitted and counted.

The command refuses, without writing anything, when `--output` names the database it is reading or one of that
database's `-wal`, `-shm`, or `-journal` sidecars: publication replaces the destination's directory entry while
SQLite still holds the old file open, so such a write would destroy the store. The file it does write is
plaintext personal data outside the server's disclosure controls — keep it on encrypted storage and hand it to a
calendar application deliberately.

## Changelog watch

```bash
uv run pctx watch
uv run pctx watch --interval 0.5 --from-start
```

Follows the local replayable changelog and prints one canonical JSON object per entry, in replication order,
until you interrupt it with `Ctrl-C`. Each line is a complete changelog entry — the same fields `sync-log`
shows, plus the full replay payload — with sorted keys and no interior spacing, so the stream pipes directly
into `jq` or a line-oriented reader. Each line mirrors one stored changelog row, including the row's own
`schema_version`; the stream is not one of the frozen JSON documents in
[compatibility.md](compatibility.md#machine-readable-json).

By default the tail reports only what happens from now on: it reads the current newest entry once, adopts it as
its starting cursor, and emits no history. `--from-start` begins before the first entry instead and replays
everything already recorded before following new writes.

Polling is deterministic and bounded. `--interval` is the pause between polls, in seconds, accepted between
`0.1` and `3600`; one poll reads at most 200 entries, and a poll that fills its batch is followed immediately by
the next one, so a long replay drains at full speed and only an idle tail waits. The cursor advances only to an
entry that has actually been printed, so an empty poll changes nothing and no entry is skipped. The cursor is
the entry's complete `(hlc_physical_ms, hlc_logical, device_id, op_id)` key, which keeps the tail exact when two
devices mint the same HLC pair. Nothing is persisted between invocations: every run establishes its own cursor.

`watch` records nothing and makes no network call, but the payloads it prints carry personal data at every
sensitivity level. They go to local stdout only; a notice on stderr says so before the first entry, and
redirecting the stream elsewhere is your own disclosure decision.

## Database location resolution

The CLI and server use the same first-match order, independent of working directory or agent:

1. explicit `--db`/server argument;
2. `PEOPLE_CONTEXT_DB`;
3. `db_path` in `{XDG_CONFIG_HOME or ~/.config}/people-context/config.toml`;
4. the shared per-user default `~/.pctx/people.db` in the user's home directory.

The same file may also set the language `pctx browse` opens in, as `browse_lang = "zh-CN"`; see
[Local browser viewer](#local-browser-viewer).

Paths are expanded and parent directories are created only when SQLite opens the selected database, with the
existing private-file protections. Resolution and `pctx db-path` never create directories, open SQLite, or apply
migrations; printing a path does not promise that opening it will succeed. Agents share one store only when
they run as the same user with the same home, filesystem access, and compatible overrides; this is not a sync
layer, a service, or a new cross-agent transaction guarantee.

The dedicated `demo` path is the documented exception: it is deliberately isolated from this resolution chain,
and from `--encrypted` — the fictional demo database is always plain SQLite. Docker's
`PEOPLE_CONTEXT_DB=/data/people.db` is an ordinary environment override.

## Direct SQLite access

The file is plain SQLite by default (an `--encrypted` database is not readable by these tools without the
SQLCipher key) and may be inspected with DB Browser, Datasette, or `sqlite3`. Prefer CLI/MCP writes:
direct SQL bypasses audit/changelog capture and can stale FTS/semantic derived indexes. Repair person FTS with
`reindex`; repair semantic vectors with `reindex --semantic`. Directly inserted legacy relationship types may be
made canonical and replayable with `normalize-relationships --apply`.

## Server transport flags

`people-context-mcp` is stdio by default. `--http --host 127.0.0.1 --port 8765` selects unauthenticated loopback
Streamable HTTP at `/mcp`; no other bind host is accepted. `--encrypted` applies the same opt-in SQLCipher
connection as the CLI flag, refusing to start without `PEOPLE_CONTEXT_DB_KEY`. `--tools core` advertises only
the everyday tools instead of all of them (`--tools all`, the default), cutting the schema tokens re-sent with
every model request; see [mcp-interface.md](mcp-interface.md#tool-sets).
