# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.6.3](https://github.com/JinyangWang27/people-context/compare/v1.6.2...v1.6.3) (2026-12-22)


### Documentation

* describe the unclear MCP tool parameters ([#302](https://github.com/JinyangWang27/people-context/issues/302)) ([3211678](https://github.com/JinyangWang27/people-context/commit/32116783165a4babf55c8cde1a4017d193beb3ab))

## [1.6.2](https://github.com/JinyangWang27/people-context/compare/v1.6.1...v1.6.2) (2026-12-17)


### Bug Fixes

* link an overlapping affiliation in merge instead of duplicating it ([#287](https://github.com/JinyangWang27/people-context/issues/287)) ([fee32b4](https://github.com/JinyangWang27/people-context/commit/fee32b4cf856f4ba037ffed87b56a5114ad8a4da))
* resolve a person id in remember instead of creating a person named after it ([#285](https://github.com/JinyangWang27/people-context/issues/285)) ([6889e47](https://github.com/JinyangWang27/people-context/commit/6889e47b90aab2fe0ef9daf710f7ad0ebe68f770))

## [1.6.1](https://github.com/JinyangWang27/people-context/compare/v1.6.0...v1.6.1) (2026-11-30)


### Features

* couple the Claude Code plugin version to the primary release ([#283](https://github.com/JinyangWang27/people-context/issues/283)) ([cc356f5](https://github.com/JinyangWang27/people-context/commit/cc356f56ca9b6ea4d4045494b312acd596cbfb91))
* merge independently built databases (pctx merge) ([#281](https://github.com/JinyangWang27/people-context/issues/281)) ([3709306](https://github.com/JinyangWang27/people-context/commit/370930680e656b09805390ec625070d81e97eddd))


### Bug Fixes

* carry event times stored without a UTC offset through bundles ([#284](https://github.com/JinyangWang27/people-context/issues/284)) ([0469209](https://github.com/JinyangWang27/people-context/commit/0469209e883790dc1eefebec1b96cb9bdad0c65e))


### Miscellaneous Chores

* request the 1.6.1 release ([8dc0b50](https://github.com/JinyangWang27/people-context/commit/8dc0b50d0da8f6afde6430e1ca6145b5d5420ee8))

## [1.6.0](https://github.com/JinyangWang27/people-context/compare/v1.5.0...v1.6.0) (2026-11-30)


### Features

* add a command palette, keyboard shortcuts, and a visual refresh to pctx browse ([caea3c0](https://github.com/JinyangWang27/people-context/commit/caea3c0e7c2756efc0a53dcc571e69b3b7f772f2))
* add a command palette, keyboard shortcuts, and a visual refresh to pctx browse ([176b1c5](https://github.com/JinyangWang27/people-context/commit/176b1c56d2c5f78ae4439b74b4111881495d572f))
* add an affiliation from the browser person view ([#253](https://github.com/JinyangWang27/people-context/issues/253)) ([d18898e](https://github.com/JinyangWang27/people-context/commit/d18898e6f326b281935e132e0e4ced519057fa85))
* add pctx setup workbuddy ([#276](https://github.com/JinyangWang27/people-context/issues/276)) ([8b431aa](https://github.com/JinyangWang27/people-context/commit/8b431aa5fd18873918dc5c41aca33c4493862d11))
* add, edit, and remove facts, affiliations, and interactions from the browser ([#255](https://github.com/JinyangWang27/people-context/issues/255)) ([145c5cf](https://github.com/JinyangWang27/people-context/commit/145c5cfe3032190b899581de139869aa1c5f7190))
* current organizations in the people list; education on the person page ([2a7e514](https://github.com/JinyangWang27/people-context/commit/2a7e514ff86a5a1c523ba1242a2b4a42eec1dd99))
* draw the people around one person as a constellation in pctx browse ([1da14f2](https://github.com/JinyangWang27/people-context/commit/1da14f272d4ea1e6159f92a36262a0e9aac5d046))
* draw the people around one person as a constellation in pctx browse ([0809a57](https://github.com/JinyangWang27/people-context/commit/0809a57d216564eb8837cc8ab5b8a0a2642ee26f))
* hide your own lines in the constellation; merge Dependabot updates ([#277](https://github.com/JinyangWang27/people-context/issues/277)) ([de27ab5](https://github.com/JinyangWang27/people-context/commit/de27ab51a607c3f17c654d33ce6ea07d9893db58))
* improve person names and browser profiles ([#257](https://github.com/JinyangWang27/people-context/issues/257)) ([559b201](https://github.com/JinyangWang27/people-context/commit/559b201e500b147daa631dae21ec97b2eed514d1))
* keep affiliation and education dates at the precision stated ([743280f](https://github.com/JinyangWang27/people-context/commit/743280f0d496ad5c738de2411f295f8428803393))
* offer the browser page in Simplified Chinese with a 中文 / EN toggle ([#256](https://github.com/JinyangWang27/people-context/issues/256)) ([11dd2d5](https://github.com/JinyangWang27/people-context/commit/11dd2d534c416792d800e9ab5061cd3c5c944add))
* open the browser page on a Today view of what needs attention ([dae92ec](https://github.com/JinyangWang27/people-context/commit/dae92ece27fe3f81feeae00521d610fe24ef2132))
* open the browser page on a Today view of what needs attention ([eaad386](https://github.com/JinyangWang27/people-context/commit/eaad38650d22e0a3197e186614dc06ddc611dd0d))
* record relationships between two other people (pctx relate, remember subject) ([#243](https://github.com/JinyangWang27/people-context/issues/243)) ([ede3542](https://github.com/JinyangWang27/people-context/commit/ede35426e2fd8856394bc67912ef885494e748a2))
* rename a person and edit their summary from the browser ([#251](https://github.com/JinyangWang27/people-context/issues/251)) ([22fbe2a](https://github.com/JinyangWang27/people-context/commit/22fbe2a470bc40be21572b6cce0974dd03e8c5a2))
* search, sort, and filter the browser's people list ([#252](https://github.com/JinyangWang27/people-context/issues/252)) ([d2ea8fd](https://github.com/JinyangWang27/people-context/commit/d2ea8fd40ccfdc5b643abcac3bfad5c6b572e20b))
* show education in person context and the timeline ([ef143d4](https://github.com/JinyangWang27/people-context/commit/ef143d4ed36fe0252122d92bcd35f8c5b3637287))
* show organizations and drop the contact column in the browser people list ([#254](https://github.com/JinyangWang27/people-context/issues/254)) ([715b537](https://github.com/JinyangWang27/people-context/commit/715b53740bf6f347bc34f76c888f57408f2284d8))
* stage education candidates and teach agents to use them ([c63ff7a](https://github.com/JinyangWang27/people-context/commit/c63ff7a75a08f0539a8ccf9614fec2cc51eb6bde))
* store education as its own record beside affiliations ([06a745f](https://github.com/JinyangWang27/people-context/commit/06a745f7074fac3c0fec1eb0628c7604a95eb0e7))
* store education as its own record beside affiliations ([7379aa4](https://github.com/JinyangWang27/people-context/commit/7379aa4f13acd0fca2cb34d8ad3e7cdec85ecbee))


### Bug Fixes

* draw two people related in several categories as a mixed line ([0dcbbc6](https://github.com/JinyangWang27/people-context/commit/0dcbbc6eae11c0378f5eca2b50da75f8a57f772c))
* drop stale palette results and return focus past a replaced overlay ([1bd5758](https://github.com/JinyangWang27/people-context/commit/1bd575835882ff3af3d1ba8fd8218c6d5811a172))
* hold education batches to the extraction budget ([b7b19c5](https://github.com/JinyangWang27/people-context/commit/b7b19c595bb892503a4ca253f3598ca40471500c))
* return the stored affiliation on an exact repeat capture ([#246](https://github.com/JinyangWang27/people-context/issues/246)) ([1af7055](https://github.com/JinyangWang27/people-context/commit/1af70554578a6c8e0a9663ce73fdd10ad6279900)), closes [#242](https://github.com/JinyangWang27/people-context/issues/242)
* show and edit the canonical name in browse ([#273](https://github.com/JinyangWang27/people-context/issues/273)) ([eb4df16](https://github.com/JinyangWang27/people-context/commit/eb4df16c1f83b39fcb10572392c3ee27d8f32d77))
* show partial-date starts as stated in pctx timeline; bump deps ([103f0b4](https://github.com/JinyangWang27/people-context/commit/103f0b4e9b38f97e405d3a1812f1f7b9312ad342))
* timeline precision; bundle open dependabot updates ([#266](https://github.com/JinyangWang27/people-context/issues/266)) ([103f0b4](https://github.com/JinyangWang27/people-context/commit/103f0b4e9b38f97e405d3a1812f1f7b9312ad342))


### Performance Improvements

* cut the tokens agents spend on tool lists, results, and the usage skill ([#245](https://github.com/JinyangWang27/people-context/issues/245)) ([9a872af](https://github.com/JinyangWang27/people-context/commit/9a872af8965c532111fe320cb9fb3eb71a7e67e6))

## [1.5.0](https://github.com/JinyangWang27/people-context/compare/v1.4.0...v1.5.0) (2026-11-05)


### Features

* add aliases from the browser person view ([105a22c](https://github.com/JinyangWang27/people-context/commit/105a22cd5ddac56ff71ad200d897f6b6fe9b48a7))
* add aliases from the browser person view ([bf606e0](https://github.com/JinyangWang27/people-context/commit/bf606e09cab17ed365147e59d3e79aa293456ad1))
* add opt-in core tool set to cut per-request schema tokens ([282d1f8](https://github.com/JinyangWang27/people-context/commit/282d1f80e9222dde26ae31831697f3b0cd79c43f))
* add opt-in core tool set to cut per-request schema tokens ([6e9334f](https://github.com/JinyangWang27/people-context/commit/6e9334f75f6e56c6b99de603f815ccac864a2642)), closes [#223](https://github.com/JinyangWang27/people-context/issues/223)
* add remove_alias and update_alias through MCP and CLI ([#231](https://github.com/JinyangWang27/people-context/issues/231)) ([5fb6ed5](https://github.com/JinyangWang27/people-context/commit/5fb6ed524b069237f3082f122532d0c19facc404)), closes [#221](https://github.com/JinyangWang27/people-context/issues/221)
* correct affiliations, facts, traits, and reminders from the browser ([996223b](https://github.com/JinyangWang27/people-context/commit/996223be52773f4d62e6c6dcd5d4220469a40f10))
* correct affiliations, facts, traits, and reminders from the browser ([b90b77d](https://github.com/JinyangWang27/people-context/commit/b90b77d5c1866946bfbfbe02e332a1e71482411a))
* edit aliases in the browser and keep email aliases as handles ([1cbc898](https://github.com/JinyangWang27/people-context/commit/1cbc898df5e0cb2b0e95c76fd2c7ae12e4dc27a8)), closes [#221](https://github.com/JinyangWang27/people-context/issues/221)
* edit aliases in the browser and keep email aliases as handles ([#232](https://github.com/JinyangWang27/people-context/issues/232)) ([ff8ff1c](https://github.com/JinyangWang27/people-context/commit/ff8ff1c543146310beca5b70174ba0f345374926))
* **evals:** measure workflow tool-call and token cost ([#229](https://github.com/JinyangWang27/people-context/issues/229)) ([7e35507](https://github.com/JinyangWang27/people-context/commit/7e3550753843ca42f975ba04927e36feb2876d36))
* keep core instructions and prompts to core tools; bump plugin ([0f1ccb1](https://github.com/JinyangWang27/people-context/commit/0f1ccb1d1d4482c232ba2bb6e2c5d9adb00ead5d))
* let pctx setup write a core tool-set entry ([fe94d38](https://github.com/JinyangWang27/people-context/commit/fe94d38dc9cd7c8b833032afc9cc3d9585b0e9eb)), closes [#223](https://github.com/JinyangWang27/people-context/issues/223)
* review import batches person by person in the browser ([593ae15](https://github.com/JinyangWang27/people-context/commit/593ae152b07121bca38bc22707b63136b9f74d3e))
* review import batches person by person in the browser ([1c3e978](https://github.com/JinyangWang27/people-context/commit/1c3e97833ee4a844bb8134cff94584220bdf3052)), closes [#224](https://github.com/JinyangWang27/people-context/issues/224)
* suggest possible existing people during import review ([a9b7809](https://github.com/JinyangWang27/people-context/commit/a9b7809ae6e72e80a1844b6262fb4f52bb049de0))
* suggest possible existing people during import review ([2492a0b](https://github.com/JinyangWang27/people-context/commit/2492a0be4a26360fc07c44bb7f3d0ec3ba73f634)), closes [#222](https://github.com/JinyangWang27/people-context/issues/222)


### Bug Fixes

* cut retries and read-backs from the staged capture path ([#230](https://github.com/JinyangWang27/people-context/issues/230)) ([bc4ff2e](https://github.com/JinyangWang27/people-context/commit/bc4ff2e73698a92e237d1f2d9002f75037322ced))
* floor narrowed setup entries at the release that accepts --tools ([f0a1a6a](https://github.com/JinyangWang27/people-context/commit/f0a1a6a4f4de37b288c755f80bd23fbbe0599c8a))
* guard alias writes against navigation and commit legacy email aliases ([7630b6a](https://github.com/JinyangWang27/people-context/commit/7630b6a7cf897767d38ea1f163483c35e49d0bf4))
* keep email-shaped vCard N and NICKNAME values as handles ([6eb5cf0](https://github.com/JinyangWang27/people-context/commit/6eb5cf0742af7fcab2d99a094ab5689fa1028d7d))
* start the plugin server under Codex and add pctx health ([#227](https://github.com/JinyangWang27/people-context/issues/227)) ([50f4bca](https://github.com/JinyangWang27/people-context/commit/50f4bcaf70cf73976aec7eb0cf27c310eb1e4ecd)), closes [#226](https://github.com/JinyangWang27/people-context/issues/226)
* treat email addresses as contact information, never names ([df90e79](https://github.com/JinyangWang27/people-context/commit/df90e79c5dab23c78b3b476158ebab448d44fc8c))
* treat email addresses as contact information, never names ([00c5a4c](https://github.com/JinyangWang27/people-context/commit/00c5a4cc14b5f4fcb86fec77eb75ba1d435f78a9)), closes [#225](https://github.com/JinyangWang27/people-context/issues/225)


### Documentation

* describe browser alias and record editing everywhere it is summarized ([9ee87f6](https://github.com/JinyangWang27/people-context/commit/9ee87f647d90f3629691113eeacf777f165691b8))
* describe browser editing; chore: roll up Dependabot updates ([51f99b1](https://github.com/JinyangWang27/people-context/commit/51f99b1f874f083c2e7d13528dcc2dc5ef478183))
* record workflow cost with the core tool set ([4b05978](https://github.com/JinyangWang27/people-context/commit/4b059787c73e8a1b7a26738466d81691404ac2a1))
* record workflow cost with the core tool set ([04155e8](https://github.com/JinyangWang27/people-context/commit/04155e8ba70b337dffc5d4f61b8c9cf53c33d598))

## [1.4.0](https://github.com/JinyangWang27/people-context/compare/v1.3.0...v1.4.0) (2026-10-31)


### ⚠ BREAKING CHANGES

* remove legacy compatibility code and refresh stale docs ([#169](https://github.com/JinyangWang27/people-context/issues/169))

### Features

* **evals:** add M31.2 perspective evaluation fixtures and baseline ([#171](https://github.com/JinyangWang27/people-context/issues/171)) ([41f2978](https://github.com/JinyangWang27/people-context/commit/41f2978fd355bca13bf11905d508c24ea4e5d0b7))
* **skills:** add grounded person-perspective workflow (M31.1) ([#170](https://github.com/JinyangWang27/people-context/issues/170)) ([915855a](https://github.com/JinyangWang27/people-context/commit/915855a7c43ad7f05d750640ed693759d89ebea1))


### Bug Fixes

* **reminders:** compare due_at by UTC instant in list_reminders ([4d32c79](https://github.com/JinyangWang27/people-context/commit/4d32c7990208589826fb4a480ef1a8d70be7902c)), closes [#192](https://github.com/JinyangWang27/people-context/issues/192)


### Documentation

* plan M31 grounded perspectives and skill refinement ([#167](https://github.com/JinyangWang27/people-context/issues/167)) ([4eeb967](https://github.com/JinyangWang27/people-context/commit/4eeb967c78368533058b726e606763e6ce08914e))
* record human review of the M31.2 perspective baseline ([#172](https://github.com/JinyangWang27/people-context/issues/172)) ([fb5cba6](https://github.com/JinyangWang27/people-context/commit/fb5cba60a2c288f177ad985840daaa9d108f00f4))


### Miscellaneous Chores

* request the 1.4.0 release ([f95b3ed](https://github.com/JinyangWang27/people-context/commit/f95b3edce8b9b160fa4db2b7428edde58d556411))


### Code Refactoring

* remove legacy compatibility code and refresh stale docs ([#169](https://github.com/JinyangWang27/people-context/issues/169)) ([1b0a195](https://github.com/JinyangWang27/people-context/commit/1b0a195cd75cbe39893df9ad1ce2c9223e5ee8af))

## [1.3.0](https://github.com/JinyangWang27/people-context/compare/v1.2.1...v1.3.0) (2026-09-22)


### Features

* add browser batch review to pctx browse (M30.2) ([38f1b83](https://github.com/JinyangWang27/people-context/commit/38f1b83a5bac574f24b7758b83fd691f2b3d77bf))
* add browser batch review to pctx browse (M30.2) ([#161](https://github.com/JinyangWang27/people-context/issues/161)) ([f16c758](https://github.com/JinyangWang27/people-context/commit/f16c758e69ad6d02d82376573af765dde6fbda83))
* add browser inline edit to pctx browse (M30.3) ([#162](https://github.com/JinyangWang27/people-context/issues/162)) ([49c88be](https://github.com/JinyangWang27/people-context/commit/49c88beab09acf04737e0c27bd5639da8cbcf310))
* add pctx browse, a loopback read-only local viewer (M30.1) ([#160](https://github.com/JinyangWang27/people-context/issues/160)) ([f2bfd5c](https://github.com/JinyangWang27/people-context/commit/f2bfd5caeb8abb2a8c507636122a093f1dbf1051))
* amend and withdraw staged candidates (M29.1) ([#157](https://github.com/JinyangWang27/people-context/issues/157)) ([7ad81bf](https://github.com/JinyangWang27/people-context/commit/7ad81bfa8598c93814737f11fcc1f151f7c338d3))
* amend and withdraw staged candidates (M29.1) ([#157](https://github.com/JinyangWang27/people-context/issues/157)) ([7ad81bf](https://github.com/JinyangWang27/people-context/commit/7ad81bfa8598c93814737f11fcc1f151f7c338d3))
* capture and use shared context through agents (M28.3) ([16c753d](https://github.com/JinyangWang27/people-context/commit/16c753dae89531060ed83c560a634ce89d057f59))
* capture and use shared context through agents (M28.3) ([#156](https://github.com/JinyangWang27/people-context/issues/156)) ([16c753d](https://github.com/JinyangWang27/people-context/commit/16c753dae89531060ed83c560a634ce89d057f59))
* edit a staged batch in $EDITOR (M29.3) ([#159](https://github.com/JinyangWang27/people-context/issues/159)) ([0132750](https://github.com/JinyangWang27/people-context/commit/0132750807d83dc3dbc3dad5f3f9d206e544080a))
* number staged candidates and review them interactively (M29.2) ([#158](https://github.com/JinyangWang27/people-context/issues/158)) ([c018b41](https://github.com/JinyangWang27/people-context/commit/c018b41a09970d868d67c57245f94fe84ab5e3d0))


### Bug Fixes

* drop browse responses that arrive after the user navigated away (M30.2) ([882c8d8](https://github.com/JinyangWang27/people-context/commit/882c8d82f2c1aec4918a72ffff7b499e26d16ed1))
* keep the stopped browse page from being repainted (M30.2) ([6dc72e7](https://github.com/JinyangWang27/people-context/commit/6dc72e797e91c2c9cfab8a6a9c80731905e64540))
* send one browse withdrawal or commit per click (M30.2) ([2bd5684](https://github.com/JinyangWang27/people-context/commit/2bd5684744715db1c926d789135189f812545ebc))


### Documentation

* document browser batch review and mark M30.2 done ([2e46294](https://github.com/JinyangWang27/people-context/commit/2e4629496e1f8ee223b7019a87979bc9d130dc8f))
* plan editable staging review and local web review (M29, M30) ([#154](https://github.com/JinyangWang27/people-context/issues/154)) ([a0f34ed](https://github.com/JinyangWang27/people-context/commit/a0f34ed8ef36066e312d95f5db5ad752a9525adc))

## [1.2.1](https://github.com/JinyangWang27/people-context/compare/v1.2.0...v1.2.1) (2026-09-14)


### ⚠ BREAKING CHANGES

* the default database location moves from an OpenClaw workspace or {XDG_DATA_HOME or ~/.local/share}/people-context/people.db to ~/.pctx/people.db. Before upgrading, inventory each client's old path with `pctx db-path -v` in its real launch environment and pin it with --db, PEOPLE_CONTEXT_DB, or config.toml db_path.

### Features

* default to the shared ~/.pctx/people.db database (M27.1) ([#151](https://github.com/JinyangWang27/people-context/issues/151)) ([779e745](https://github.com/JinyangWang27/people-context/commit/779e745bf9bfd00c673100b4f764c250238c2f4e))
* explain shared connections (M28.2) ([#153](https://github.com/JinyangWang27/people-context/issues/153)) ([3ba4741](https://github.com/JinyangWang27/people-context/commit/3ba47411c7302c6b5d78df8501cbaaa18882bc05))
* store protected groups and memberships (M28.1) ([#152](https://github.com/JinyangWang27/people-context/issues/152)) ([15ec576](https://github.com/JinyangWang27/people-context/commit/15ec5768eb8be2a509bd7d19f62926a19f5a1886))


### Documentation

* plan shared database and richer relationships ([#149](https://github.com/JinyangWang27/people-context/issues/149)) ([094128a](https://github.com/JinyangWang27/people-context/commit/094128a1a15f5b66bf981dfcc169261fcf209d4d))


### Build System

* **deps:** bump the github-actions group with 4 updates ([#148](https://github.com/JinyangWang27/people-context/issues/148)) ([e3ea819](https://github.com/JinyangWang27/people-context/commit/e3ea819eda420a62705350517aa63dae60208d48))

## [1.2.0](https://github.com/JinyangWang27/people-context/compare/v1.1.1...v1.2.0) (2026-09-12)


### Features

* **exports:** add opt-in history to person briefs (M23.1) ([#135](https://github.com/JinyangWang27/people-context/issues/135)) ([1e95b1b](https://github.com/JinyangWang27/people-context/commit/1e95b1b7f2a686c88504ebd1391c51825d1783f8))
* **imports:** preserve assertion attribution in extracted claims (M22.1) ([#133](https://github.com/JinyangWang27/people-context/issues/133)) ([f02371c](https://github.com/JinyangWang27/people-context/commit/f02371cba0786501bcef637c9769553f924cc346))
* **insights:** include affiliations in bounded consolidation context (M24.1) ([#136](https://github.com/JinyangWang27/people-context/issues/136)) ([eb5e453](https://github.com/JinyangWang27/people-context/commit/eb5e453337e66b4bc8494841d889e7d6f3fd42ba))


### Bug Fixes

* **coaching:** address Codex review on the M25.2 examples ([a2452c3](https://github.com/JinyangWang27/people-context/commit/a2452c38cc625ad14eef8ccd634184986b18680a))
* **coaching:** audit every scenario against the contracts they demonstrate ([9610585](https://github.com/JinyangWang27/people-context/commit/96105855027903a6a6c9981eb694c078bb807f9c))
* **coaching:** bound the provenance rule and stop narrating a review payload ([ff7fdb1](https://github.com/JinyangWang27/people-context/commit/ff7fdb18107b35f704d3e2ca393379ff412adf9d))
* **coaching:** keep scenario drafts inside what the user supplied ([1fa2cf5](https://github.com/JinyangWang27/people-context/commit/1fa2cf5e9b0f6bd3f00d7a906b1f4539c51b210d))
* **coaching:** keep the negotiation draft at the user's stated minimum ([f2b2661](https://github.com/JinyangWang27/people-context/commit/f2b26611767e7fc42b0fa4fc217c33b19a8524e2))
* **coaching:** source every draft detail and correct the capture lifecycle ([071f818](https://github.com/JinyangWang27/people-context/commit/071f8189ddc60c875e9e83442600282709525d7e))
* **imports:** keep a month-only start out of a date field and bound the raw-text claim ([dcc29d0](https://github.com/JinyangWang27/people-context/commit/dcc29d08127b1b749c6ba8569a0b44663ad8461b))


### Documentation

* add Chinese README ([#143](https://github.com/JinyangWang27/people-context/issues/143)) ([5ad3ccc](https://github.com/JinyangWang27/people-context/commit/5ad3ccc1367fc61cc873009abe4dc8684e593bc7))
* **coaching:** add the communication coaching workflow (M25.1) ([#139](https://github.com/JinyangWang27/people-context/issues/139)) ([4c9d83e](https://github.com/JinyangWang27/people-context/commit/4c9d83e06f9099bad730ccdbcf74ef880bd48b93))
* **coaching:** demonstrate and evaluate communication coaching (M25.2) ([3806da7](https://github.com/JinyangWang27/people-context/commit/3806da7f1b148a521a0f2625efb69797e814428a))
* **imports:** add the transcript attribution review workflow (M26.1) ([#141](https://github.com/JinyangWang27/people-context/issues/141)) ([bb3e907](https://github.com/JinyangWang27/people-context/commit/bb3e907b1f160246a95add21e60ffd4c5f04df01))
* **imports:** document and exercise agent CV capture (M22.2) ([#134](https://github.com/JinyangWang27/people-context/issues/134)) ([fa06c70](https://github.com/JinyangWang27/people-context/commit/fa06c7019087828a0d99422d5aff6403b1967d8f))
* **imports:** prove safe partial transcript capture (M26.2) ([6edea48](https://github.com/JinyangWang27/people-context/commit/6edea48eeede8c8f72b415652a3aeb526f1330fd))
* **maintenance:** add the reviewed CV-update workflow (M24.2) ([#137](https://github.com/JinyangWang27/people-context/issues/137)) ([0b204b8](https://github.com/JinyangWang27/people-context/commit/0b204b808e4b1aed218a775e9e45f245b3a6f26d))
* plan communication coaching and transcript review ([#138](https://github.com/JinyangWang27/people-context/issues/138)) ([1193ca5](https://github.com/JinyangWang27/people-context/commit/1193ca528e90e94a629df4e138c3701495e1618a))
* plan grounded person capture and reviewed updates ([#131](https://github.com/JinyangWang27/people-context/issues/131)) ([a435f76](https://github.com/JinyangWang27/people-context/commit/a435f76e8dfff0319ba8350a9e693b6dd0261ccf))

## [1.1.1](https://github.com/JinyangWang27/people-context/compare/v1.1.0...v1.1.1) (2026-09-03)


### Bug Fixes

* **mcp:** flag refusals as tool errors and publish the alias kind enum ([#124](https://github.com/JinyangWang27/people-context/issues/124)) ([a9d891f](https://github.com/JinyangWang27/people-context/commit/a9d891feac3a92bb9d7c4dac78fff50e32893932)), closes [#117](https://github.com/JinyangWang27/people-context/issues/117)
* **registry:** match GitHub login casing and add package version ([#122](https://github.com/JinyangWang27/people-context/issues/122)) ([66dab47](https://github.com/JinyangWang27/people-context/commit/66dab47bf510fd8dc43e4882e0a42da176c2c1b8))

## [1.1.0](https://github.com/JinyangWang27/people-context/compare/v1.0.0...v1.1.0) (2026-09-03)


### Features

* adoption and onboarding — README pitch, pctx setup, one-call remember, prompts ([#116](https://github.com/JinyangWang27/people-context/issues/116)) ([ad9f3d9](https://github.com/JinyangWang27/people-context/commit/ad9f3d948fbe8ab98ebf65fa2e09eef1a8a8fb6d))
* **cli:** expose the import lifecycle through bounded pctx commands (M16.1) ([#95](https://github.com/JinyangWang27/people-context/issues/95)) ([5c243fa](https://github.com/JinyangWang27/people-context/commit/5c243fa6cda00ebdddd6c96486e0cca6e43127cf))
* **imports:** add durable source claims, commit mappings, and bootstrap v2 (M18.1) ([#99](https://github.com/JinyangWang27/people-context/issues/99)) ([7188878](https://github.com/JinyangWang27/people-context/commit/71888784c10edd7355ecd2c853644777850bd416))
* **imports:** add the streaming source reader and parser-work budget (M20.1) ([#105](https://github.com/JinyangWang27/people-context/issues/105)) ([b43e075](https://github.com/JinyangWang27/people-context/commit/b43e07515dfa687b8d03e8551491720313dbea4b))
* **imports:** expand and bound strict candidates to observation, trait, and relationship (M17.1) ([#97](https://github.com/JinyangWang27/people-context/issues/97)) ([f4515e7](https://github.com/JinyangWang27/people-context/commit/f4515e736f71c872c37313bcd12715b637d54f56))
* **imports:** expose bounded source provenance and inspection (M18.2) ([dad64c9](https://github.com/JinyangWang27/people-context/commit/dad64c9cd7e0e20a50f0e08fc4b6ca5aec96e3a8))
* **imports:** expose bounded source provenance and inspection (M18.2) ([#100](https://github.com/JinyangWang27/people-context/issues/100)) ([8bc2b3f](https://github.com/JinyangWang27/people-context/commit/8bc2b3f7491a90ca488fd165b4cb4075ceb4b16f))
* **imports:** resolve WhatsApp exports in two bounded passes (M20.3) ([#111](https://github.com/JinyangWang27/people-context/issues/111)) ([6d7145c](https://github.com/JinyangWang27/people-context/commit/6d7145c78df5d36fec77898965b20ae512c8a77b))
* **imports:** stage agent-extracted candidates from the CLI (M17.2) ([#98](https://github.com/JinyangWang27/people-context/issues/98)) ([7607473](https://github.com/JinyangWang27/people-context/commit/76074736251549acd129753ca6d211af0379ce4a))
* **imports:** stream mbox messages and meter address expansion (M20.2) ([0f42d2d](https://github.com/JinyangWang27/people-context/commit/0f42d2dbae131240724f667143bf9aef393831ed))
* **imports:** stream mbox messages and meter address expansion (M20.2) ([#108](https://github.com/JinyangWang27/people-context/issues/108)) ([7951dba](https://github.com/JinyangWang27/people-context/commit/7951dbaa4c45426f1cdedf3bd4d2b63a66bd4018))
* **insights:** add bounded person timeline reads (M19.1) ([d421e4a](https://github.com/JinyangWang27/people-context/commit/d421e4a4d0e9eccfeec86cabfdaa373b17aecc2d))
* **insights:** add bounded person timeline reads (M19.1) ([#102](https://github.com/JinyangWang27/people-context/issues/102)) ([c079ee6](https://github.com/JinyangWang27/people-context/commit/c079ee6c410cf898aaa8cd54030d0126e863beb3))
* **insights:** add consolidation context and atomic fact supersession (M19.2) ([151074a](https://github.com/JinyangWang27/people-context/commit/151074a5905cf71c6359266390b151810764289c))
* **insights:** add consolidation context and atomic fact supersession (M19.2) ([319f15e](https://github.com/JinyangWang27/people-context/commit/319f15ed02676cc2a9556681d7fd27470fd279f6))
* **traits:** ground traits in durable evidence records and bootstrap v3 (M18.3) ([04aee5f](https://github.com/JinyangWang27/people-context/commit/04aee5f074f537be2e197326a160dbc9a63e9275))


### Bug Fixes

* advertise the server version and create databases owner-only ([#112](https://github.com/JinyangWang27/people-context/issues/112)) ([b5316c6](https://github.com/JinyangWang27/people-context/commit/b5316c672c2bd10106a150d3da34b32d7e21c512))
* **imports:** bound the address parser's intermediate and free the source buffer ([fc3df13](https://github.com/JinyangWang27/people-context/commit/fc3df13a8a667087b91dc0e74c999edf244ef764))
* **imports:** charge the unparsed header before the policy expands it ([ef8ab96](https://github.com/JinyangWang27/people-context/commit/ef8ab96cecf9e2ffd1eb0fb4122842fb0c3889f0))
* **imports:** keep sort keys and identifier shape out of the cursor contract ([8ae178b](https://github.com/JinyangWang27/people-context/commit/8ae178b54c12e5fe7e91b7fea107efec4bcc836e))
* **imports:** meter one header's address expansion before it is parsed ([bfcff65](https://github.com/JinyangWang27/people-context/commit/bfcff65bb6147c21a424f4938a2fe5d51bd6c416))
* **imports:** scope inspection cursors and warn in both output modes ([c708bc7](https://github.com/JinyangWang27/people-context/commit/c708bc7c65130fd80bfa668a169a82a2ace10b05))
* **imports:** seek the listing index and stop bounding identifiers ([a7c9b93](https://github.com/JinyangWang27/people-context/commit/a7c9b934a8fbc0dcda5b5ad377a896ed810cebde))
* **insights:** keep timeline evidence resolvable and non-disclosing ([4a3e918](https://github.com/JinyangWang27/people-context/commit/4a3e9189dfe01ea01043913d0d846d89f323d232))
* **insights:** order the timeline exactly and bound every branch ([eaa0e0d](https://github.com/JinyangWang27/people-context/commit/eaa0e0da978d583f97ece10ca045c1fe38bd675e))
* **insights:** report stored provenance for every consolidation record ([b951fd3](https://github.com/JinyangWang27/people-context/commit/b951fd3a59f665cd20e173e4a6860114d6a263be))
* refuse a symlink raced into the resolved database path ([#113](https://github.com/JinyangWang27/people-context/issues/113)) ([fe6cd56](https://github.com/JinyangWang27/people-context/commit/fe6cd5661d8a765ff37d44f34def873277a19a0a))


### Documentation

* **import:** describe both header expansions the budget charges ([4db7b07](https://github.com/JinyangWang27/people-context/commit/4db7b0757e7995511cfb834e95eeb1e14df86d77))

## [1.0.0](https://github.com/JinyangWang27/people-context/compare/v0.4.0...v1.0.0) (2026-08-25)


### Bug Fixes

* **ci:** refresh uv.lock on release pull requests ([b0acf5f](https://github.com/JinyangWang27/people-context/commit/b0acf5ff200f0776dc6cbc2a61fe718e05a16de0))
* resolve five review findings across tests, typing, CI, and graph traversal ([#86](https://github.com/JinyangWang27/people-context/issues/86)) ([8daf955](https://github.com/JinyangWang27/people-context/commit/8daf9552632f0664e1619520a464eb26a544f205))


### Documentation

* plan M16-M19 roadmap ([bb7db50](https://github.com/JinyangWang27/people-context/commit/bb7db504516b6dcb9c8ccc3c79943dc2d5c845cc))


### Miscellaneous Chores

* request the 1.0.0 milestone ([c9dde93](https://github.com/JinyangWang27/people-context/commit/c9dde93695ad42de8d2cc3e26adcd5b9105423cc))

## [0.4.0](https://github.com/JinyangWang27/people-context/compare/v0.3.0...v0.4.0) (2026-08-21)


### Features

* add a read-only Obsidian plugin and mirrored release (M14.4) ([#78](https://github.com/JinyangWang27/people-context/issues/78)) ([a3ae888](https://github.com/JinyangWang27/people-context/commit/a3ae8881df4703593f27913c740cd2e1b0cb0f2c))
* add a reproducible eval harness and use-case gallery (M15.4) ([#83](https://github.com/JinyangWang27/people-context/issues/83)) ([012aa7a](https://github.com/JinyangWang27/people-context/commit/012aa7ab6f1d56284ea5e6499e7fc9833b13d997))
* add meeting-prep skill flow and private reminder ICS export (M13.3) ([#71](https://github.com/JinyangWang27/people-context/issues/71)) ([f3c5b33](https://github.com/JinyangWang27/people-context/commit/f3c5b33b8b7adf8d055fea8488427b12292608d5))
* add opt-in SQLCipher at-rest encryption (M12.4) ([#68](https://github.com/JinyangWang27/people-context/issues/68)) ([653a385](https://github.com/JinyangWang27/people-context/commit/653a3850bce043df6879226cf97e85b36bf3dbb3))
* add Outlook contacts and WhatsApp chat import extractors (M14.3) ([#77](https://github.com/JinyangWang27/people-context/issues/77)) ([e332dc2](https://github.com/JinyangWang27/people-context/commit/e332dc21c09149a01dc816550db7e51445e84dab))
* add stable person brief and person-index JSON (M14.1) ([f4e14d1](https://github.com/JinyangWang27/people-context/commit/f4e14d14c00b8caa9a6806654f45765ca7ccd201))
* **cli:** deterministic vCard export (M14.2) ([#74](https://github.com/JinyangWang27/people-context/issues/74)) ([5c79375](https://github.com/JinyangWang27/people-context/commit/5c7937573b956baca387f21a41dfeb58380faf8d))
* **cli:** export active reminders as a private iCalendar file (M13.3) ([2f25b91](https://github.com/JinyangWang27/people-context/commit/2f25b91abb24621958a0c5ae6ebf9a8c0e4c9bd4))
* **cli:** follow the local changelog as deterministic JSON lines (M13.4) ([a146028](https://github.com/JinyangWang27/people-context/commit/a1460282a811378efea2fc95fa9373c484ee8f7b))
* explain which stored name produced an exact match (M15.3) ([#82](https://github.com/JinyangWang27/people-context/issues/82)) ([ed83f24](https://github.com/JinyangWang27/people-context/commit/ed83f2490c7bac077885977b3ee90481450430ed))
* export strict bootstrap sync bundles (M11.2) ([#52](https://github.com/JinyangWang27/people-context/issues/52)) ([a82ec97](https://github.com/JinyangWang27/people-context/commit/a82ec979c88ad11a68250cc85f4bd5c5b3ad80d5))
* follow the local changelog with a deterministic tail (M13.4) ([6d6fe9e](https://github.com/JinyangWang27/people-context/commit/6d6fe9eebbe47c5bbbe97297a43f8abb00fb8db3))
* report an aggregate-only local inventory (M15.2) ([866b208](https://github.com/JinyangWang27/people-context/commit/866b2080958647393758ac25031267519efdd7f4))
* report deterministic data-quality findings (M15.1) ([5c591ed](https://github.com/JinyangWang27/people-context/commit/5c591ed27c18d1f6a3a9cd35937a8c2f28e185ee))
* report stale relationships over ordinary interactions (M13.1) ([71be5d7](https://github.com/JinyangWang27/people-context/commit/71be5d7ccf7c2e32335635764e81280277688f56))
* report upcoming birthdays and reminders (M13.2) ([7abd6b3](https://github.com/JinyangWang27/people-context/commit/7abd6b355a6c6fd2b5ee4c67d222a739e8c419e0))
* restore bootstrap sync bundles into fresh databases (M11.3) ([#53](https://github.com/JinyangWang27/people-context/issues/53)) ([b17254b](https://github.com/JinyangWang27/people-context/commit/b17254b7243ad7a07fee2286b0fade3cbc9919fc))
* support unbounded changelog reads (M11.1) ([#47](https://github.com/JinyangWang27/people-context/issues/47)) ([910cb0d](https://github.com/JinyangWang27/people-context/commit/910cb0d18c075bab0ccf4cb437d47543df6b0747))


### Bug Fixes

* break same-millisecond recency ties by stored timestamp ([fe6b7c7](https://github.com/JinyangWang27/people-context/commit/fe6b7c7c1b3572e6270ca7d041c9aae83721c5fb))
* **cli:** compare database entries by filesystem identity too ([14fedc7](https://github.com/JinyangWang27/people-context/commit/14fedc7049d7b1f9d166467363ea028a973c75ae))
* **cli:** guard the active database and order recurring VTODO times ([c85d439](https://github.com/JinyangWang27/people-context/commit/c85d439612d8acf1a91b4da88eb2cc8ebe8f0fa8))
* **cli:** name the probed file exactly and check the store's identity ([71cfbff](https://github.com/JinyangWang27/people-context/commit/71cfbff38051342693dbf2856ab409561be715f6))
* **cli:** refuse a stats target that opening would migrate ([91be8d5](https://github.com/JinyangWang27/people-context/commit/91be8d5df49039b0fd6cccbf1da41be0b0dbfc74))
* **cli:** refuse to measure a database stats would have to create ([a4bc9ce](https://github.com/JinyangWang27/people-context/commit/a4bc9ce29f1b9be3cb3869812391b2b675fedb29))
* **cli:** reserve the resolved target of a symlinked database ([4ef693a](https://github.com/JinyangWang27/people-context/commit/4ef693a679ad7f0f64f1255f9eca7a0f21f6453f))
* **cli:** warn before doctor evidence and declare incomplete actions ([9775cd0](https://github.com/JinyangWang27/people-context/commit/9775cd00a24707e57affe4d696da42043afd1c78))
* compare interaction timestamps by instant in the staleness report ([d4cf959](https://github.com/JinyangWang27/people-context/commit/d4cf959bbe03c458a0bfb39f23a993f68e9a26ad))
* **exports:** anchor recurrence on the deadline's own calendar fields ([8acf012](https://github.com/JinyangWang27/people-context/commit/8acf012b3b46905635a422ba51745c412d0ddf7f))
* **exports:** anchor recurring VTODOs and reject invalid TEXT controls ([417d260](https://github.com/JinyangWang27/people-context/commit/417d2601cf1474f87d1e147d158092e89efc56fb))
* fold authored bucket keys and read one stats snapshot ([7fa5566](https://github.com/JinyangWang27/people-context/commit/7fa556600f42afeb9fd1037aa2504344ba27b639))
* **mcp:** complete SDK v2 migration ([#65](https://github.com/JinyangWang27/people-context/issues/65)) ([27c60e5](https://github.com/JinyangWang27/people-context/commit/27c60e5ea0b66fd6fc24f2176c003501a4b7476a))
* pseudonymize device ids by provenance rather than by shape ([f32fbc1](https://github.com/JinyangWang27/people-context/commit/f32fbc1a99d6ba13dfb2f0744d7695a35200261f))
* pseudonymize restored device ids and resolve the measured path ([1604767](https://github.com/JinyangWang27/people-context/commit/1604767112a183b8b2aa1b7fc5fdff282b7cb9fe))
* **release:** handle unchanged release PR ([#66](https://github.com/JinyangWang27/people-context/issues/66)) ([bcf3257](https://github.com/JinyangWang27/people-context/commit/bcf32576d2c76bcedef7049ebe1a2371228d57e7))
* select the latest interaction by exact parsed instant ([55c28d7](https://github.com/JinyangWang27/people-context/commit/55c28d7361469a85b54b950d8970cc4c4e63e181))


### Documentation

* add dated threat comparison and README demo (M12.3) ([8c420a9](https://github.com/JinyangWang27/people-context/commit/8c420a9cd9ca91312f381ac21460ba7c592ef7dd))
* add meeting preparation to the usage skill (M13.3) ([cbe1f2d](https://github.com/JinyangWang27/people-context/commit/cbe1f2d70ab3e1cd54e0910cf3e241550be469a7))
* mark the changelog watch checklist item delivered (M13.4) ([8ff5fd3](https://github.com/JinyangWang27/people-context/commit/8ff5fd32311fbe8ab9d333f8aea2689d4ff12407))
* publish compatibility promise (M12.1) ([#55](https://github.com/JinyangWang27/people-context/issues/55)) ([f8ef68b](https://github.com/JinyangWang27/people-context/commit/f8ef68b79c57903db21b74535647e9b174eb885d))
* source every threat-comparison axis per vendor ([6ffc291](https://github.com/JinyangWang27/people-context/commit/6ffc291064dd5f3967c6eb3b2091004115cf3773))

## [0.3.0] - 2026-07-23

### Changed

- Made the package-aligned `people-context` command launch the MCP server and retained `people-context-mcp` as an
  equivalent server alias.
- Renamed the human-operated CLI to the concise `pctx` command.
- Pointed MCP Registry metadata at the primary `people-context` PyPI distribution.
- Bumped the repository-coupled Codex plugin manifest to `0.3.0`.

### Removed

- Removed the legacy `people-context-mcp` PyPI compatibility distribution and its release job.

## [0.2.0] - 2026-07-23

### Added

- Codex plugin packaging with local marketplace metadata and validation.
- MCP Registry and community-directory metadata with reproducible `uvx` launch configuration.
- Native-UV MCPB bundle and setup guides for supported desktop clients and editors.
- Optional non-root Docker image and tag-triggered GitHub Container Registry publishing.
- ICS calendar attendee imports through the staged review and commit workflow.
- LinkedIn Connections CSV imports with preamble-aware, offline parsing.
- `people-context init` for safely importing supported contact files into a reviewed staged batch.
- `people-context demo [--reset]` for exploring an isolated database with deterministic sample data.
- A packaged usage skill that teaches agents privacy-aware People Context tool composition.
- User-invocable Claude Code workflows for `/people-context:who`, `/people-context:remember`, and
  `/people-context:reminders`.

### Changed

- Made the zero-clone `uvx` installation path the primary quick-start flow.
- Moved import extractor routing into its own adapter boundary without changing import behavior.
- Reorganized application, adapter, CLI, and persistence code by capability around a shared runtime composition root,
  with automated architecture-boundary enforcement.
- Bumped the Claude Code and OpenClaw plugins to `0.2.0` and the Registry compatibility package to `0.1.0.post2`.
- Updated development, runtime, and GitHub Actions dependencies.

### Security

- Added CodeQL analysis and strengthened dependency and workflow pinning.
- Patched vulnerable OpenClaw dependencies and replaced trailing-slash regex processing with a linear scan.

## [0.1.1] - 2026-07-19

### Changed

- Published the first release under the renamed `people-context` distribution.

## [0.1.0] - 2026-07-18

### Added

- Initial local-first People Context MCP server release.

[0.3.0]: https://github.com/JinyangWang27/people-context/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/JinyangWang27/people-context/compare/v0.1.1...v0.2.0
[0.1.1]: https://github.com/JinyangWang27/people-context/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/JinyangWang27/people-context/releases/tag/v0.1.0
