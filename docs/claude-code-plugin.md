# Claude Code plugin

The repository is also a self-hosted Claude Code plugin marketplace. The plugin launches `people-context-mcp` locally over MCP stdio; no hosted application server, public endpoint, domain, OAuth service, or shared database is required.

## Requirements

- Claude Code 2.1.196 or newer
- [`uv`](https://docs.astral.sh/uv/) available on `PATH`

## Install from GitHub

Add the marketplace:

```bash
claude plugin marketplace add JinyangWang27/people-context
```

Install the plugin:

```bash
claude plugin install people-context@people-context-plugins
```

Restart Claude Code or run `/reload-plugins`. Use `/mcp` to confirm that the `people-context` server is connected.

Inside an interactive Claude Code session, the equivalent commands are:

```text
/plugin marketplace add JinyangWang27/people-context
/plugin install people-context@people-context-plugins
/reload-plugins
```

## Local runtime

When the plugin is enabled, Claude Code starts this command automatically:

```bash
uv run --no-dev --project "${CLAUDE_PLUGIN_ROOT}" people-context-mcp --tools core
```

The plugin adds `--tools core`, so the server advertises the everyday tools only and every request carries
fewer tool-schema tokens. Graph, group, consolidation, semantic-search, `import_content`, `merge_people`, and the
per-record `record_*`, `set_affiliation`, and `set_relationship` tools are left out; the bundled skills say so
when a workflow needs one. To use the full set, register the server yourself without `--tools core` (for example
from `pctx setup`) instead of through the plugin. See [mcp-interface.md](mcp-interface.md#tool-sets).

`CLAUDE_PLUGIN_ROOT` points to Claude Code's installed copy of this repository. The command comes from
[`.claude-plugin/mcp.json`](../.claude-plugin/mcp.json), and it has to use exactly that variable: the plugin loader
does not substitute a form with a default such as `${CLAUDE_PLUGIN_ROOT:-.}`.

The separate root [`.mcp.json`](../.mcp.json) is for working in a checkout, where the plugin variable is unset. It
runs the server from that checkout with `--project .`, once you approve it, and uses your normal database unless
`PEOPLE_CONTEXT_DB` says otherwise.

`--no-dev` installs only the runtime dependencies: on an empty uv cache that is 31 packages and about 7 seconds,
against 59 packages and about 25 seconds with development tools. Semantic search is not installed by the plugin;
without it the server warns and ordinary lexical search keeps working.

The server resolves its database path with the standard chain documented in [cli.md](cli.md#database-location-resolution):
the `--db` flag, then `PEOPLE_CONTEXT_DB`, then a config file, and finally the shared per-user default
`~/.pctx/people.db`. The plugin deliberately passes no `--db` flag, so the database lands at that shared default. This location
lives in the user's home directory — entirely outside the plugin's installed copy — so it survives
marketplace updates, reinstalls, and uninstalls, and it is the same file the `pctx` CLI reads
by default, so `pctx show` and `pctx export` work against the plugin's data with no
extra configuration. To isolate or relocate the store, set `PEOPLE_CONTEXT_DB` in the environment that
launches Claude Code.

The MCP server uses stdio. It does not listen on a TCP port and is available only to the local Claude Code process that launched it.

## Troubleshooting

Three things can be true separately, so check them in order:

| State | What proves it |
|---|---|
| Skill installed | The `/people-context:*` skills appear. This says nothing about the server. |
| Server starts | `pctx health` passes (command below). It uses a temporary database for the handshake and only reads yours. |
| Tools connected | `/mcp` shows `people-context` connected. Run `/reload-plugins` or start a new session after any change. |

Run the health check from the installed copy, replacing `<version>`:

```bash
uv run --no-dev --project ~/.claude/plugins/cache/people-context-plugins/people-context/<version> pctx health
```

| Symptom | Next action |
|---|---|
| `Project directory ${CLAUDE_PLUGIN_ROOT} does not exist` | You have a release from before this was fixed: update the plugin. |
| `Failed to download` or `Network connectivity is disabled` | The first launch needs network access to install dependencies. Connect, then run `/reload-plugins`. |
| `uv` not found | Install [`uv`](https://docs.astral.sh/uv/), then restart Claude Code so it sees the new `PATH`. |
| The server reports a database error | Run `pctx db-path -v` to see which path was selected and why. |
| `/mcp` shows nothing, or a failure, under a custom `CLAUDE_CONFIG_DIR` | Plugins install per configuration directory: install it under that directory too. |

If the tools still do not connect, every operation has a CLI equivalent: run the same `uv run` command with
`pctx --help` in place of `pctx health`. See [cli.md](cli.md).

## Bundled usage skills

The plugin ships model-discoverable skills at the plugin root, where Claude Code discovers
them rather than inside `.claude-plugin/`. `skills/people-context-usage/SKILL.md` is the
general one; it keeps the rules every session needs and moves each specialised workflow (meetings and
coaching, staged capture, documents and shared contexts, maintenance) to a file under its `references/` folder
that is read only when the task needs it. `skills/communication-coach/SKILL.md` covers help with one specific
conversation, `skills/person-perspective/SKILL.md` covers understanding how someone tends to
think or decide from the available evidence, and `skills/transcript-review/SKILL.md` covers
reviewing who said what in a transcript before anything is staged. None adds a tool or a
capability; they teach agents to compose the existing tools correctly:

- resolve identity with `resolve_person` first and preserve the `ambiguous` candidate-list
  contract instead of guessing;
- read `get_person_context` for what is known, and `get_communication_guidance` for the
  stored signals about communicating with someone — traits, roles, recent interaction
  summaries, notes, and the user's own philosophy text, from which the client composes the
  advice the server never generates;
- capture extracted knowledge only through the strict `person`/`interaction`/`affiliation`/
  `fact` staged-candidate vocabulary, never as raw conversation text;
- treat `stage_candidates` as a proposal, `review_import` as inspection, and `commit_import`
  as an explicit, user-approved later write — never an automatic commit;
- treat the absence of `get_sensitive_person_context` and `export_data` from ordinary
  discovery as an intended privacy gate, not something to work around.

All four are behavioural guidance only. They never enable elevated tools, never commit a
staged batch automatically, and never copy raw transcript text into candidates. Coaching in
particular writes nothing at all unless the user asks for a record afterwards, at which point
the ordinary review-before-commit gate applies. Perspective work is read-only in the same
way: it keeps what the person stated, what others reported, and what the agent inferred apart,
and never saves the synthesized account itself. Transcript review does stage, but only the
subset whose attribution the user confirmed, and only through that same gate; speaker labels
and unresolved ownership stay in the conversation.

All four can be reached either way, because a skill is invocable by you and by Claude unless
its frontmatter says otherwise. None of them sets `user-invocable: false`, so each also has a
namespaced command — `/people-context:communication-coach`,
`/people-context:person-perspective`, `/people-context:transcript-review`, and
`/people-context:people-context-usage` — and none sets `disable-model-invocation`, so Claude
also loads one on its own when its description matches what you are asking for. Describing the
conversation you need help with in plain language is enough to pull in the coaching skill,
asking how someone tends to think or decide is enough to pull in the perspective one, and
handing over a transcript to extract from is enough to pull in the review one; typing the
command is the deterministic way to get any of them when you would rather not rely on the match.

That is the one difference from the three workflows in the next section. Those set
`disable-model-invocation`, which removes the automatic path and leaves only the typed one. It does
not affect slash availability, which every skill here has.

Eight worked scenarios showing what the coaching skill produces — across work, friends, and family,
in Chinese and English — are in
[communication-coaching-examples.md](communication-coaching-examples.md).

Eight worked reviews showing what the transcript skill stages and what it declines to stage — a
diarization split, a shared room microphone, a partial read, an ambiguous name, an undated
recording, an unaccepted task, a sensitive aside, and a later recording in the same series — are
in [transcript-review-examples.md](transcript-review-examples.md).

## User-invocable workflows

The plugin also ships three user-invoked workflow skills under `skills/`, each
invocable as a slash command in the `people-context` namespace. They are thin
compositions of the existing tools — they add no new tool, port, response field, or
write path — and model invocation is disabled so they run only when the user asks:

- `/people-context:who <query>` calls `resolve_person` and branches on its
  `ambiguous` flag (not candidate count): when `ambiguous` is false it reads the
  ranked top candidate with `get_person_context`; when `ambiguous` is true, or no
  candidate is returned, it surfaces the candidate list without guessing and performs
  no second read.
- `/people-context:remember <description>` records durable knowledge down one of
  these existing paths, resolving every referenced person first (so an existing
  contact is updated, not duplicated): an explicit person assertion uses
  `remember_person` with the resolved canonical name, while facts, affiliations, and
  interactions are staged with `stage_candidates` under a fixed non-content `source`
  label and left pending `review_import`. It acts on prior conversation only when the
  invocation explicitly asks for it, reports requests that fit neither path — notably
  relationships, which have no staging candidate type — as unsupported, never calls
  `commit_import`, and never copies raw text into candidate fields or the `source`.
- `/people-context:reminders [person]` lists active reminders; when a person is named
  it resolves the identity first and filters by the resolved id, surfacing ambiguity
  rather than silently dropping the filter.

None of the workflows call or suggest enabling the gated
`get_sensitive_person_context` or `export_data` tools.

## Security model

Installing this plugin executes the repository's Python code locally through `uv` with the permissions of your operating-system user. It is not a sandboxed, data-only extension. Install only revisions you trust.

The durable store is an unencrypted SQLite file at the resolved database path (by default
`~/.pctx/people.db`). Normal filesystem permissions and full-disk encryption are the at-rest security boundary. Anyone who can read that file can inspect its contents directly.

The default plugin configuration deliberately does not set either high-disclosure process capability:

- `get_person_context` returns only public and personal records; sensitive and restricted records are unavailable.
- `get_sensitive_person_context` is not registered unless the operator starts a different server process with `PEOPLE_CONTEXT_MCP_ENABLE_SENSITIVE=1`.
- `export_data` is not registered unless the operator starts a different server process with `PEOPLE_CONTEXT_MCP_ENABLE_EXPORT=1`. Use the human-operated `pctx export` CLI for routine portability.

MCP annotations are advisory client metadata, not authorization. The process-level capability gates above are what prevent prompt content from widening the disclosure boundary. Email and mbox Subject values are treated as attacker-controlled input and replaced with the neutral summary `Email correspondence` before staging or persistence.

See [Privacy and Safety](privacy-and-safety.md) for the complete threat model.

## Update and release

Refresh the marketplace and plugin after a new release is merged:

```bash
claude plugin marketplace update people-context-plugins
claude plugin update people-context@people-context-plugins
```

The plugin and marketplace entry carry the primary `people-context` release version: Release Please rewrites both fields with every release, so each release becomes available to installed users through `claude plugin update`. Ordinary commits between releases do not change the version and are not treated as plugin updates.

## Local validation

From the repository root:

```bash
claude plugin validate . --strict
uv run people-context-mcp --help
uv run pytest -q tests/adapters/mcp/test_server.py tests/adapters/importers/test_email.py
```

For an end-to-end local installation test:

```bash
claude plugin marketplace add ./ --scope local
claude plugin install people-context@people-context-plugins --scope local
```

Then restart Claude Code or run `/reload-plugins`, inspect `/mcp`, and exercise `resolve_person`, `get_person_context`, and `remember_person` against a temporary database. Confirm that `get_sensitive_person_context` and `export_data` are absent from ordinary tool discovery.

## Public Anthropic distribution

The self-hosted GitHub marketplace works without Anthropic review. Once it has been tested publicly, the same repository can be submitted for the Anthropic community plugin directory through the Claude Console plugin submission form.

Anthropic's `claude-plugins-official` marketplace is curated separately and currently has no public application process. A community-directory submission does not automatically add the plugin to the official marketplace.

Before submitting:

1. Run `claude plugin validate . --strict` on the intended release commit.
2. Confirm installation from a clean machine using the GitHub marketplace commands above.
3. Verify that all durable data remains at the resolved database path (by default `~/.pctx/people.db`).
4. Confirm that the default tool surface excludes high-disclosure reads.
5. Document the local execution model, required `uv` dependency, tool behavior, and privacy properties.
