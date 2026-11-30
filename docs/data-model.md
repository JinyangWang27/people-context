# Data model

The primary store is one user-owned SQLite database. `adapters/sqlite/migrations/010_schema.sql` creates the
whole schema at `user_version` 10; later changes are added as forward-only numbered migrations that `open_db`
applies in order. A database at `user_version` 1–9 is refused by name; open it once with people-context
1.3.0, which still ships the step migrations, to bring it to 10. Domain and application code reach these tables only through ports and SQLite adapters.

## Conventions

Existing affiliations and relationships are never automatically converted into groups or memberships.

- Primary entity and record ids are sortable ULID strings.
- Human names also have normalized columns populated by `normalize_name()` for identity matching.
- Timestamps the system records (`created_at`, `updated_at`, `recorded_at`, `deleted_at`) are timezone-aware UTC
  datetimes. User-supplied event times (`observations.observed_at`, `interactions.occurred_at`,
  `reminders.due_at`) keep whatever UTC offset the writer supplied and may have none, as when an agent records a
  bare date; no reader ever guesses a timezone for one. Validity bounds are calendar dates.
- Assertive records carry confidence, provenance (`source`, optional `session`, optional `stated_by`), and where
  applicable sensitivity (`public`, `personal`, `sensitive`, `restricted`). `stated_by` is *assertion
  attribution* — who made the claim — not the process that recorded it. A fact or affiliation reaching the
  database through import may supply it on its candidate; see
  [docs/import.md](import.md#attributing-a-claim-to-who-made-it-m22).
- Facts, affiliations, and relationships use a bitemporal-lite shape: world validity plus recording/creation time.
- Affiliation and education periods also record how much of each bound was stated: `valid_from_precision` and
  `valid_to_precision` are `day`, `month`, or `year`. A bound known only to a year or a month is stored as the edge
  of that span — "2015–2019" is 2015-01-01 to 2019-12-31 at `year` precision — so range reads stay correct, and
  displays render the bound only to its stated precision. Every other dated record stores exact days.

## Core tables

| Table | Purpose |
|---|---|
| `persons` | Canonical identity, `is_self`, summary, timestamps, and soft-delete tombstone. |
| `aliases` | Nickname, native-script name, transliteration, handle, former name, or other alias. |
| `organizations` | Named organization, optional kind, and optional industry (a property of the organization, not of anyone's role there). |
| `affiliations` | Person-to-organization role (employment) with validity, confidence, and provenance. |
| `education` | A person's study at an institution (an organization): optional degree and field of study, validity, confidence, and provenance. A separate record, not an affiliation kind, because every affiliation reader means employment. No sensitivity field, like affiliations. |
| `relationships` | One stored typed edge between two people with validity, confidence, and provenance. |
| `facts` | Objective predicate/value statements with validity, recording time, sensitivity, and provenance. |
| `observations` | Explicitly subjective point-in-time notes. |
| `traits` | Derived structured characteristics such as communication style or values. |
| `trait_evidence` | Which observations and interactions a trait was drawn from; ids only, never text. |
| `identified_groups` | A class, cohort, team, department, club, household, or community, with its own sensitivity and optional placement under an organization. |
| `group_memberships` | A person's role in one group, with validity, explicit temporal basis, confidence, sensitivity, and provenance. |
| `interactions` / `interaction_participants` | Concise interaction summaries and participant joins; never raw transcripts. |
| `reminders` | Follow-up, occasion, and standing communication-note reminders. |
| `user_preferences` | JSON values such as communication philosophy and semantic model metadata. |
| `import_staging` | Reviewable distilled import candidates with status `pending`, `committed`, or `rejected` (withdrawn by a reviewer); raw source content is not stored. |
| `import_source_sessions` | Bounded import receipts: machine source kind, content digest, extraction fingerprint, and status (`staged`, `partially_committed`, `committed`, `redacted`, `withdrawn`) — never source content or paths. |
| `import_candidate_mappings` | What each committed candidate durably produced, and the canonical record-to-source association. |
| `audit_log` | Privacy-oriented accountability record for every mutation. |

### Persons and soft deletion

Migration `011_person_names.sql` adds optional `preferred_name`, `given_name`, and `family_name` columns
and normalized search columns. Existing names, aliases, and ids are preserved; components are never guessed.
Preferred name is how the user addresses someone. Given/family names are explicit components independent of
written order. Display falls back from preferred name to given name to canonical name. Empty input clears a
component; omission preserves it. Browse name ordering uses the displayed name and stable id, backed by an
expression index; changing the cursor anchor's display name invalidates that cursor. Canonical names and
aliases remain the automatic identity-matching keys. The three components are searchable without becoming
new exact identity keys. Merge keeps primary components, fills missing components from the duplicate, and
retains a conflicting preferred name as a nickname alias.

`persons.deleted_at` hides a person from ordinary resolution, graph, context, and vault reads while preserving
the database rows. `forget` is different: it hard-deletes the selected record/person graph, redacts covered
audit/changelog payloads, and emits an ID-only durable tombstone.

Migration `012_family_name_order.sql` adds `family_name_first` (false by default). Full name is a derived
property when both given and family names are known. The flag selects their order; Han-only components join
without a space, while other components join with one space. Incomplete components use the preserved canonical
name. The generated full name is not a stored column. Merge copies the duplicate's order when the primary had
no name components; otherwise the primary's order wins.

### Chinese names and conversational references

Keep the full name in its recorded script and order: for example, full name `王小明`, given name `小明`,
family name `王`, preferred name `小明`, and `family_name_first=true`. Add explicit `transliteration` aliases `Xiaoming` and
`Wang Xiaoming` when those are names used in conversation. Browse continues displaying `小明`, while
resolution and conversational capture accept the stored aliases. A shared `Xiaoming` alias remains
ambiguous; capture records nothing until the identity is resolved. Pinyin is never generated automatically.

### Relationships

`relationships` stores `id`, `subject_id`, `object_id`, normalized `type`, optional `label`, validity bounds,
confidence, provenance, and `created_at`. M7 stores exactly one canonical edge per active relationship:

- inverse input may swap endpoints and store the canonical type;
- symmetric input orders endpoint ids lexically;
- a repeated active canonical triple updates the existing row.

No inverse row is stored. Hydrated `RelationshipRecord` and public relationship context add `display_type`, a
read model field rather than a database column. It is the stored type from the subject perspective, the inverse
type from the object perspective, the stored type for symmetric relationships, and the stored fallback for
unknown vocabulary.

See [relationship-graph.md](relationship-graph.md) for the complete normalization contract.

## Relationship vocabulary

### `relationship_types`

| Column | Type | Meaning |
|---|---|---|
| `type` | TEXT PK | Normalized snake-case vocabulary value. |
| `inverse` | TEXT nullable | Opposite perspective type; null for symmetric types. |
| `symmetric` | INTEGER | Boolean flag. |
| `category` | TEXT | Seed categories are `professional`, `family`, and `social`; custom categories are allowed. |
| `canonical` | INTEGER | Exactly one member of each inverse pair is canonical. |

Seeded professional types: `reports_to`/`manages`, `mentor_of`/`mentee_of`, `colleague_of`.
Seeded family types: `parent_of`/`child_of`, `sibling_of`, `cousin_of`, `spouse_of`, `partner_of`.
Seeded social types: `friend_of`, `neighbor_of`, `acquaintance_of`.

### `relationship_type_synonyms`

| Column | Type | Meaning |
|---|---|---|
| `synonym` | TEXT PK | Normalized input spelling, for example `manager_of`. |
| `type` | TEXT FK | Vocabulary row that the synonym resolves to. |

Seed rows are reference data created with the schema, not user assertions, so they create no changelog entries.
Custom rows created through `relationship-types add` are portable user state and flow through audit/changelog.
A relationship type with no vocabulary row remains legal and reads as category `uncategorized`.

## Curation indexes

`organizations.name_normalized` stores the same normalization `normalize_name` applies to person names, and is
indexed (`idx_organizations_name_norm`) so organization get-or-create matches by normalized name without
scanning. `idx_changelog_entity` indexes `changelog(entity_id)` for
per-entity changelog reads such as `sync-log --entity`, and `idx_changelog_replication_order` indexes the
changelog's global replication ordering key so an ordered tail seeks to its cursor instead of rescanning history.

## Sync-foundation tables

`devices` holds one active installation id plus persisted hybrid logical clock state. `changelog` stores full
replay operations with device id, HLC components, transaction id, entity type/id, operation kind, replay
payload, changed fields, actor, schema version, and insertion time. Its deterministic order is
`(hlc_physical_ms, hlc_logical, device_id, op_id)`.

`sync_conflicts` is local staging for future conservative conflict review. There is no exchange, pairing, relay,
peer cursor, or replay engine; the only transfer is the one-shot bootstrap bundle (`pctx sync push`/`pull`).
Forget redacts covered replay payloads and retains stable-id tombstones.

**Do not copy the SQLite file between machines as a sync substitute.** The active `devices` row is the
installation's identity: two live copies of the same file (Dropbox/iCloud folder sync, restoring one backup
onto two machines) share one device id and interleave its persisted HLC state, corrupting the changelog's
per-origin ordering that future sync will rely on. Moving the file once to a new machine is fine; running two
copies concurrently is not. Use `pctx sync push` and `pctx sync pull` to move data to a new machine; see
[moving to a new laptop](use-cases/moving-to-a-new-laptop.md).

Every M7 write path—relationship create/update dedupe, custom vocabulary add, and applied legacy
normalization—uses the same transactional `audit_mutation` capture seam as M6.

## Search indexes

`person_search` is an FTS5 index over active canonical names and aliases. Repository writes maintain it;
`pctx reindex` repairs it after direct SQL changes.

With the optional semantic extra, `semantic_vectors` is a derived same-file `sqlite-vec` table containing
active-person documents and eligible public/personal interaction summaries. Sensitive/restricted interactions
are excluded. `pctx reindex --semantic` explicitly downloads the pinned model when needed and
atomically replaces vectors and model metadata.

## Facts, observations, and traits

| | Facts | Observations | Traits |
|---|---|---|---|
| Nature | Objective and verifiable in principle | Subjective impression | Derived structured pattern |
| Time shape | Validity plus recorded time | Observed time | Revisable updated time |
| Default use | Context subject to sensitivity/budget | Excluded from normal context | Communication-specific use |
| Vault export | Included subject to sensitivity | Excluded | Excluded |

Keeping these concepts separate prevents subjective material from being presented as fact and supports narrow,
purpose-specific disclosure.

### Correcting a fact versus superseding it

A fact carries an inclusive `ValidityPeriod`, so the store can hold what was true *and when*. Two different
things can happen to a stored fact, and M19 keeps them apart because collapsing them destroys history that
cannot be recovered:

- **Correction** — the value was wrong at the time. `correct_record` updates the row in place and keeps the prior
  snapshot only in the audit trail.
- **Supersession** — the value was right, and then the world changed. `supersede_fact` closes the old row at the
  day before the transition, leaving its value and provenance intact, and creates a new row for the same person
  and predicate beginning at that date.

The replacement inherits the old assertion's **original** `valid_to`, because that endpoint is part of what the
assertion meant: a claim bounded to 2026 stays bounded to 2026, and an open-ended one stays open-ended. No
migration is involved — supersession is two ordinary rows in the existing table, written in one transaction whose
two changelog effects share one `transaction_id`, with the closure recorded under its own `supersede` op kind so
replay can tell a transition from a repair.

M19 supersedes facts only. Affiliation and relationship transitions already carry validity periods and can be
given the same operation later if real usage shows the need.

### Groups and memberships

A group (`identified_groups`) is a context people take part in, not proof that its members know each other. It
has a stable id, a name, a `kind` (`class`, `cohort`, `team`, `department`, `club`, `household`, `community`,
`other`), an optional `organization_id`, sensitivity, and provenance. Names are lookup candidates only:
creating a group always mints a new row, and two groups called "Class 1" stay distinct until someone says they
are the same. Placement under an organization references an existing row and never creates one, creates an
affiliation, or copies the group's name into that unrestricted table.

A membership (`group_memberships`) asserts that one person held a `role` (`member`, `student`, `teacher`,
`participant`, `leader`, `staff`, `other`) in one group. Concurrent and historical memberships are all kept.
Because `ValidityPeriod` reads an absent bound as unbounded, each membership also states what its dates assert
in `temporal_basis`:

| Basis | Dates | Meaning |
|---|---|---|
| `unknown` | none | Nothing is known about when. |
| `period` | at least one | The known bounds; a missing bound is unknown, not open-ended. |
| `ongoing` | no `valid_to` | Asserted current when recorded. |

Confirmed cohort continuity ("we stayed together through Grade 9") is a `cohort` group with one membership per
confirmed person and the known extent — never generated yearly placements.

Group and membership sensitivity are independent and default to `personal`. A membership is visible only when its
group is too, so a withheld group is never named through one. Closing a membership (`close_group_membership`,
`pctx group close-member`) records the end of something that was true and refuses to replace an end already
recorded; `correct_record` is for erroneous data. Merge moves memberships to the survivor without combining
them. Hard forget of a person removes their memberships and keeps the group and everyone else's; forgetting a
group removes its memberships with it, and both redact the affected history.

Agents reach both through the reviewed staging lifecycle rather than a direct write, using the `group` and
`group_membership` candidate types M28.3 added. Staging rewrites a membership's batch-local `group_ref` to the group
candidate's canonical id, resolves `temporal_basis` from the dates supplied by the same rule the direct write
uses, and looks nothing up by name — a candidate records into an existing group only through an explicit
`group_id`, because no merge exists to undo a wrong reuse. Commit writes each group before the memberships that
name it, through `create_group` and `add_group_membership` in one transaction, so an imported membership carries
the same audit and changelog entries a recorded one does. A person's hard forget removes their staged membership
candidates and leaves the group candidate standing, the same asymmetry the durable rows follow. Forgetting a group
removes the commit mappings of its cascaded memberships and every pending candidate that named it, so no staged
row outlives the only group it could have committed into.

### Trait evidence

A trait is the one record type here that nobody asserted directly, so it may name what it was drawn from.
`trait_evidence` links one trait to observations and interactions — ids only, no copied text — under three
rules:

- **Only observations and interactions.** A trait citing another trait would be a belief chain in which every
  link looks like grounding while adding no observed material. The schema forbids it outright.
- **Evidence belongs to the subject.** An observation's person is the trait's person, and an interaction
  includes them. Without this an unrelated trait becomes a way to learn that a record about somebody else
  exists.
- **Evidence never rewrites the inference.** Correcting or erasing a cited record removes the link; it does not
  silently edit the trait's text or confidence, because the person who drew the conclusion is the one who
  should revise it.

The link is additive in both directions. A trait recorded before the relation existed simply has none, and
`evidence_note` remains the human-readable account of the reasoning rather than something the ids replace.
Hard-forgetting either end deletes the affected links in the same transaction, counts them in the preview, and
redacts their accountability and replay history — while a link to a *shared* interaction that remains durable
is untouched.
