# Manifest

Built from source commit `7c098f5ec9dba12f05ce9caf83830d1ec7b5992a` (03 December 2026) on 03 December 2026, as a separate copy without git history. Every file in the copy is listed below with its size in bytes, its SHA-256 and what it is. This file itself is the only one not listed.

## Checks run in this copy

- Manual, built into this copy (core/tools/manual.py build, then check --export): passed (guide/manual/MANUAL.md d23be08dbea6, manual.html 326406744c02; check: manual check this copy: 0 problems).
- Contract check, tree: passed (checked; files with problems: 0).
- Contract check, template home: passed (checked; files with problems: 0).
- Release check over every folder of this copy but the carried paths (below), with the private home's terms (read where they are; not in this copy): 0 failures; 0 matches of terms marked for the principal to decide; 0 allowed after review; the author line of LICENSE names the copyright holder.
- Tests `core/engine/tests/run_tests.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `core/engine/tests/test_endings_and_gate.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `core/engine/tests/test_failure_paths.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `core/engine/tests/test_hermes_custody.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `core/engine/tests/test_job_cli.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `core/engine/tests/test_planning_stop.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `core/engine/tests/test_routes.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `core/tools/knowledge/tests/test_connector.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `tests/test_build_rule.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `tests/test_bundles.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `tests/test_bundles_safety.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `tests/test_connect.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `tests/test_connections.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `tests/test_contract_check.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `tests/test_doorways_atomic.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `tests/test_entry_files.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `tests/test_hermes_build.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `tests/test_install.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `tests/test_knowledge_core.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `tests/test_manual.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `tests/test_manual_sweeps.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `tests/test_orca_extension.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `tests/test_plainfile.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `tests/test_plumbing.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `tests/test_plumbing_sweeps.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `tests/test_project_rooms.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `tests/test_release_check.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `tests/test_release_strict.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `tests/test_round2.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `tests/test_series2_children.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `tests/test_session_tie.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `tests/test_setup.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `tests/test_setup_after_a_stop.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `tests/test_setup_orca_sweeps.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `tests/test_sweeps.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `tests/test_sync_notices.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `tests/test_versions.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `tests/test_versions_rules.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `tests/test_workflow_command.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Tests `tests/test_workflow_room.py`: not run; run separately, on an export of the same commit (the release report names the log).
- Every file: no link, none larger than 1 MB, all text or a known asset type; no test changed the copy.
- Paths outside the copy: none, apart from the 522 conventional mentions listed at the end.

## Carried unchanged (24 files)

Added byte for byte from commit `18636af7025a23fd29af7edbac2489a23cd60214` of the public repository, after the checks above, which ran on the copy without them: `experiments/ingolstadt/`, `papers/icis-2026/`. They are the files of an earlier release, kept as it published them, and are listed below with the rest.

## Skills (27)

Held skills are source only: a `RELEASE-HOLD` file keeps them out of the generated doorways.

- `animation` (core/skills/animation): Use to make motion from a brief (an animated chart, a data-driven sequence, or a storyboard for explanatory motion), storyboarded first, then rendered, inspected and repaired.
- `briefing` (core/skills/briefing): Use when several source documents, emails or files must be read together and turned into one brief the principal can act on without returning to the raw material (an evaluation, meeting, task force or talk).
- `capture` (core/skills/capture): Use to turn a non-meeting recording into a capture file in the knowledge store, handed to the home's reading stream for triage where the home has one — someone else's lecture, keynote or talk, the principal's own lecture or talk, or a spot idea recorded as a voice memo ("capture this lecture", "capture my idea", "process the keynote recording").
- `convert` (core/skills/convert): Use to convert a document between Word, LaTeX and Markdown, to stage a collaborator's tracked-changes edits for review without merging them, to merge approved edits, or to check that every citation key resolves.
- `council` (core/skills/council): Use to have a panel of up to five independent critics, each with an explicit lens, review a substantial target (a paper, plan, decision or grant) and then integrate their reviews in a separate synthesis pass.
- `draft-latex` (core/skills/draft-latex): Use to draft, revise or split LaTeX section files in a version-controlled paper repository, or to check that every citation resolves, with voice, citation and version-control discipline.
- `handoff` (core/skills/handoff): Use when a task in hand needs another role's craft (design, verification, literature, writing, analysis), to brief that role, have it do the piece once, check what it returns against the brief, and report it as that role's work.
- `images` (core/skills/images): Use to make exploratory or finished raster images from a brief (visual directions, illustrations, cover or session images), each returned with its provenance record.
- `paper-feedback` (core/skills/paper-feedback): Use to prepare a pre-read briefing (reading guide) for a manuscript the principal has been asked to review, comment on or possibly co-author, before deciding whether to engage.
- `paper-fetch` (core/skills/paper-fetch): Use to find and download the PDF of an academic paper (by identifier, library key, author-year-title, or every item missing a PDF in a library collection) and deliver it to the reference library.
- `paper-iteration` (core/skills/paper-iteration): Use to set up a paper's working folder and repository, to snapshot a submission, to move a rejected paper to its next journal, or to decide between tags, a branch or a new repository when a paper diverges or splits.
- `pdf-annotations` (core/skills/pdf-annotations): Use before working from a PDF the principal may have annotated (marking, manuscript or editorial review, paper feedback, reading, supervision) or when asked to read their comments, notes or handwriting on a PDF.
- `pre-meeting-brief` (core/skills/pre-meeting-brief): Use before a single high-stakes or first-time meeting (online or in person; an external partner, new contact, board, client, author call, supervision, donor), or when asked "prep for", "brief me on", "who is", to write an ephemeral prep brief from mail, prior meeting records and connected active work.
- `proposal-write` (core/skills/proposal-write): Use to draft, revise or structure a research-funding proposal (national science funders, European research councils, foundations) in the principal's proposal voice, from abstract and narrative to research questions, work plan, broader impacts, resubmission and statement of vision.
- `quick-capture` (core/skills/quick-capture): Use when the principal states an idea, an observation or a connection in conversation and wants it kept ("new idea", "capture this", "add this to my notes"), to file it word for word as one new linked note in the knowledge store's quick-capture folder.
- `reading` (core/skills/reading): Use to process an academic paper from the reference library (or an uploaded PDF) into a structured paper note that reads it on its own terms, annotations first, and to promote or demote a processed paper between tiers.
- `reading-resurface` (core/skills/reading-resurface): Use when the principal has re-read an already-processed paper without adding new annotations and wants the home's reading stream to surface it again; a home without a reading stream gets no signal and is told so.
- `research-survey` (core/skills/research-survey): Use for a systematic literature survey on a topic or anchor papers - what the library and knowledge store already hold, backward reference mining and forward citation tracking - producing an append-only reading list of papers worth adding.
- `skill-creation` (core/skills/meta/skill-creation): Use when a new skill must be created, or an existing one extended, so that it is authored once in its source tree, passes the contract check, reaches every doorway when installed, and appears in the skills catalog.
- `submission-audit` (core/skills/submission-audit): Use for a final, convergent go/no-go check of the principal's own manuscript (or R&R resubmission) against a fixed standard and the target journal's bar, returning one verdict with the blockers that drive it.
- `synthesize` (core/skills/synthesize): Use to connect already-read papers to one specific target of the principal's work (a research project or hub, a course, a public piece of writing or a briefing), gated so that no connection is forced.
- `vault-graph` (extensions/obsidian/skills/vault-graph): Use to find notes connected to a query through the knowledge store's links (seeded from concepts, hubs and projects, expanded through backlinks and outlinks, ranked by how many seeds reach them), to map one note's neighbourhood, or to audit the link graph for orphans, dead ends and broken links.
- `vault-semantic` (extensions/obsidian/skills/vault-semantic): Use to find notes in the knowledge store whose content is semantically similar to a query through the connector's own embedding index or the Smart Connections index, including notes that match neither links nor keywords, alone or as the semantic leg beside vault-graph and keyword search.
- `visuals` (core/skills/visuals): Use before making any graph, diagram, animation, image or deck, to choose the tool for it and to know what is not available yet.
- `workflow` (core/skills/workflow): Use when the principal calls the adaptive workflow with /workflow (or "workflow:") in a chat, a group or a session, to plan a job (/workflow plan: ...), answer its checkpoint (/workflow approve, /workflow send back <words>, /workflow stop) or ask where it stands (/workflow status). It runs one command and posts what that command prints.
- `workflow-inspect` (core/skills/workflow-inspect) [held]: Use when the inspection role is assigned /workflow-inspect, is an inspection piece of a workflow job ("inspect this deliverable or plan"), or is asked to "extract evidence-linked lessons from this completed run" as one independent inspector.
- `workflow-plan` (core/skills/workflow-plan) [held]: Use when the planning seat is asked to break a complex task into a graph of pieces of work, each with its seat or bundle, skills, tools, model, reads, deliverable and inspector, for the principal's checkpoint, or to re-plan after they send a plan back.

## Files by folder (325)

### top level

- `.gitignore` · 194 · `ac39e992f9c9a5878f810ca9885043c0046e47b4ba5a30bfb05b60bc7bd5cef3` · Files git leaves out of the repository.
- `CHANGELOG.md` · 5299 · `d7cba4153ea143cfbc7ce550bbfb6cda21e92d7052e3996ba6da659968e0ac4d` · Change list
- `LICENSE` · 1069 · `afe20043543c98afe41d9182b163c7e087e978800db6d79300bb8ce613a5f73a` · The license (MIT).
- `README.md` · 11613 · `98319ac28f8c5cf01b85c6187a7136e69c2a42201cbe5af02859eb26993f9da2` · The front page: what Praxis is, the quick start and the status.
- `RELEASING.md` · 6170 · `135026050c21f33d524f9b58ffb726dad55efb4258af5c859e5b2bd26764d031` · Releasing
- `VERSION` · 6 · `c0eacacd7e27bbf341d21e7e0e2997a363840a210d8e358d4babaebd765b5bfd` · 5.1.0
- `WORKFLOWS.md` · 7841 · `0a1821207f8f848b87aec2b6d6c823c22f6909e15e6a1a312af048e1891c8904` · Workflows

### adapters/

- `ENTRY.tmpl.md` · 1741 · `4b73fc5dde4f0cdb2b97eab1e8d613cf18950f183c2451b18aa670d9b03ddc11` · Praxis 5 entry
- `ENTRY.user.tmpl.md` · 2179 · `0ceca1da29e04f3c72094a3e0c5f9f3a2e46dc9e32474cf1597cb1394b67912d` · Praxis entry
- `SATELLITE.tmpl.md` · 188 · `0b7ef7c4239ef27bd769f4c075781baa2e688a1c28c959e4aa54c9a04c3e3939` · **This machine is a satellite.** Routines, the tracker, scheduled jobs and chat bots run on the {{machine}}, n
- `build_entry.py` · 10399 · `619b3afb8e4e92f06d31336db37b90db33dc1598089a536218a5ba0fb699cbfe` · Generate the Claude and Codex entry points of a Praxis home: links to skills, generated stubs for loaders and
- `build_launchers.py` · 8836 · `8c76570e9bb267d76c5f37014c93fffa1d175b5c49f017df91b6ee8dd301073f` · Generate one terminal command per role, so a role can be started by name from any terminal: a role named Alex is
- `build_user_level.py` · 20285 · `ad290052926ef01644e44d89745d152dc0604a4205f5ebd1953acb04c70b06bb` · Re-point this user's Claude and Codex at a Praxis 5 home: skills, role doorways and the two entry files
- `bundle.py` · 67709 · `5a726192284b1584bea8472697821e854ebf60dd4b64bbc0e71bd4bd477324e2` · Bundles: one body of work added to a home as one piece (core/contracts/bundle.md).
- `compose.py` · 12033 · `9d7c907495971b365ca8740d40ef671cb75adc5018f32b153e3457111ca2177e` · The effective skill: a skill's procedure together with the home's private rules for it, as one generated text.
- `connect.py` · 7141 · `8358ea1624d800895b484e258ef7838b9723af478c22129677481bf2f0c3eccb` · px connect NAME [ARGS] --by WHO and px disconnect NAME --by WHO: switch one optional extension (obsidian, hermes or
- `extension.py` · 6365 · `b7ddc12acdb6c4488b26d8e3e41245d6c0ecd0ad586e7a64b8f18e4cde239b66` · What every extensions/<name>/connect.py shares: one shape, and writing or removing only the extension's own text.
- `install.py` · 139783 · `fcd48a0968e81f7059dc78cbeaf506faee76f6c836c2308ab3c2da22765d820b` · The pinned installation: what the agents run is one installed copy, built from one commit of the code tree and one
- `owned.py` · 1703 · `e7550fd5635685e09e0871cf58557eca44fc8d28a3a855ec91e378ed7c7466b7` · Whether a generated file is still the builder's own, decided by its whole bytes, never by a marker inside it.
- `plainfile.py` · 20317 · `5edc96eae43f1628e64cea06cdf5c80ec8d27b600e032ee1cea34a34db6f3850` · One file or folder looked at, and one file replaced, strictly: what the installer (install.py), the doorway builders,
- `praxis_cli.py` · 17622 · `96bb0fa302e17917493a694ec7a2581976885dd918d7caadc787629f357c4226` · praxis: the one command for keeping a Praxis home in step with its skills and roles.
- `principal.py` · 2998 · `ce781dc1755af72b788958518de29be5bf75c652d337804de0879db05a125a66` · How the generated doorways name the principal: the `principal:` entry of <home>/praxis.yaml.
- `publish.py` · 7469 · `b329269a1987ab8c9628f8112b4dbbe0ad89dd26d095220af2411d2dc27ec435` · Put a generated doorway at its published path in one step, so that the path always holds a complete entry: the one
- `setup.py` · 32507 · `9f2607ae017367cda7eab184d8ecf06c9b54f5c5b75706a0bcde7da1828a719b` · px setup: Praxis on this computer in one command. The core first, assuming none of Obsidian, Hermes or Orca; then
- `skill_discovery.py` · 607 · `3aeca831adb7e7680f62122a26184c40684b9c734b90161b3f2a6f90a77a40ee` · Source release holds shared by the existing doorway generators. Both questions are answered strictly
- `skill_plan.py` · 10615 · `83b06384b4e8782fcca8146ba293ad9a389ebaaa0339fd2e6a59a544933905c0` · Which skills, loader stubs, short names and home names a home's doorways carry, and whether that map is sound.

### adapters/legacy/

- `ENTRY.user.5.0.tmpl.md` · 2162 · `709207c2281ffb7237f7b0d5dec20f23320f081ba17637a412376a6a7fc1af2c` · Praxis entry
- `SATELLITE.5.0.tmpl.md` · 180 · `a66f6b422d4725e1087e598359b8a5c50e60d4bd5c749fd5d8b14dbd6ec98b6f` · **This machine is a satellite.** Routines, the tracker and the Hermes agents run on the {{machine}}, not here.

### changes/

- `README.md` · 736 · `b0a7bf8115f6cda90f18f49e350d68dbd899ce4cf2a6a01127aa5c72e07eee96` · Change notes

### core/context/loaders/paper/

- `LOADER.md` · 1758 · `00ad91e652d56827eb6df56d8c52fdb11f4f34104196544a36b0b29a03ffcb99` · The public context loader `paper`.

### core/context/loaders/paper/references/

- `brief.md` · 1761 · `fa298d49850bb7c35b3c113c9b011c33f1c3565ae501f7ae2dc5cad0bb19f0be` · Paper brief (load mode)
- `modes.md` · 2917 · `a93c3c0f12346b568bc252fae055aba81e175a450d5f8fabbdc41730e4049648` · Paper loader: other modes
- `rules.md` · 1307 · `bb85454dc42c1ea84afd05597216c7bae5c8d74b85891bfd39207a81d44d14eb` · Hard-won rules, word for word (paths replaced by handles)

### core/context/loaders/project/

- `LOADER.md` · 1963 · `3d3ff861651fd2c8473661629d5b2bab91fbc1318b99c5482da1d917c7a10335` · The public context loader `project`.

### core/context/loaders/project/references/

- `cockpit.md` · 2775 · `483b682d1d49e05597ca3686ccf48a8870ed297716820f34517c52a7c8d55fa8` · Project cockpit and modes
- `rules.md` · 5271 · `8e8a1fdee1ba4ccc78146a98e5edaa5f5842bba3880155f4a3510e5b39a69178` · Hard rules and edge cases, word for word (names and apps replaced)

### core/contracts/

- `bots.md` · 2435 · `ca332a3fcf585bf3b267c31536c3b06802338e053c1d52ae0d5e9753271ca4c4` · Contract: Bot contract
- `bundle.md` · 11459 · `323ddb347b8df2c2d1011e2e02a373c4fd1463ed76c10482dbb0a9e4f0e1bd66` · Contract: Bundle contract
- `context.md` · 1773 · `7ad4d4108c0d19e313dec5b709975858319feea671e5724b4a3a369fbaf6c9ad` · Contract: Context contract
- `engine.md` · 14008 · `703f8c5a2c8720ddb62e3f97dba68c414f30b3889ab556f621ca7d55ee2a645c` · Contract: Engine contract
- `install.md` · 10989 · `d5e48269f0f0511e74bebafc5b73c75a217d020c45bca315ed505e8360c57b0e` · Contract: Installation contract
- `memory.md` · 2328 · `423cab4b697407b2bcabf55c85c011f8005a25f2acbb0c423127f287e712210d` · Contract: Memory contract
- `role.md` · 1783 · `a3cb9deac26c408cf6e9c58baf264ff3a3c86f7759a6f4b985db4d64e5eef606` · Contract: Role contract
- `routine.md` · 2254 · `43774f01a76a49f19ee0c2103302cde6592a5ac0cc6b2a371233ea4dea77c17e` · Contract: Routine contract
- `skill.md` · 6618 · `0ff1a9c3ffa0e4e5f8605fe4ec13cf2300af072cc43cc235369a81f34f594f86` · Contract: Skill contract
- `tool.md` · 2318 · `1da1bd419a0972a513dcc022c42f8961e1cc9cdb203bff8b5f431bcb61588dad` · Contract: Tool contract

### core/engine/

- `catalogue.py` · 30628 · `7ac078a9918887d4098c749e7573d9a3b6a9c8ce14ec5e703053b5874aaa7f59` · The planner's catalogue, generated from the home at run time, never hand-written and never kept in the tree.
- `check.py` · 1503 · `45bcf5bcf43a66fc04165b5a54a12b64abac8277cc0d3f3cc9e75a630f1a26db` · Verify a trace with the engine and an explicitly supplied independent reference.
- `driver.py` · 100423 · `21e30bcc0f7d60ee09a3675b906cd4bb93f5eecb27ad89b0f66bd44805a7d369` · Compile a checked graph into Burr applications and drive it.
- `graph.py` · 52044 · `d5cdcb68b230bc13d33c7600c883a96c0dfebf7cca52b0eb8865dd3007cc14ca` · The plan format (a graph), the named conditions a graph may choose from, and the checker.
- `home.py` · 16507 · `350516d0cd6fbe62645bcc9e8de9d588807d4d918e2052f3ce61d60f418f3908` · Where the engine finds the home, and what the home says about this machine. The one module that reads the home.
- `job.py` · 56831 · `6ef9b2c52ddaf02cbf36384503e4e5369c09003ae311f4815e5df0a3616c8d99` · The workflow engine's public lifecycle: `px job VERB ...` hands its arguments here unchanged.
- `launch.py` · 16404 · `d113269b9164665f82a9824a3d1b8892545e7ad4477a49c27c95a02303db385c` · The seam for running one node. The three real routes (routes.py) plug in here; the driver does not change.
- `ledger.py` · 17470 · `2a6b46e1c75a8a20bff40f78c257a47aadb2b3f59e8396b75f648dca2dd79065` · Hash-chained, append-only ledger in the on-disk format of the research trace of Praxis 4.
- `notice.py` · 3592 · `75292e52d136f77e75db69c71dbe51d9638c1d70d3307b68d19462947d55e7b6` · The engine's notices: a checkpoint shown, a run ended, a plan not made. Only when the home's engine.json names a
- `picture.py` · 25786 · `edd65ee86f6e5004fe18d2871a134df3da448bec02aeb1c0f1412bd03668a9a3` · What the principal sees at the checkpoint: the graph as a D2 picture (rendered with d2 --layout dagre) and one
- `plan.py` · 38197 · `b381d7d7948c02be1003f6af69c2b935312fa246f76441f1fd7ed73b72baaa45` · The planner's tools: five verbs, each answering in plain words (or JSON with --json, which carries the same words
- `routes.py` · 147340 · `b1a9c3bd764fc2134eac4baff3163cab28665360ddf4a9e86ea275b7032a0371` · The three real launch routes. launchers() returns {"hermes-opus", "orca-openai", "claude-fable"}, each with

### core/engine/examples/

- `catalogue.json` · 2410 · `59a1bc8867cc9ff488fe43076c0bde55ca3291dea8b94619744d92c91ecfd917` · {
- `research-allowance.json` · 3715 · `d2327d7ad6c79d43f355270d50e84ba69f55a1d965fde1ad7528717091bfdc54` · {
- `research-small.json` · 4259 · `67d68636ca9d9e8c168d0e3b84ef1f4c285ade7e5fd7bb0e3d0032c0ffd4318c` · {
- `workshop-panel.json` · 6228 · `bbfdb66366c0bdd34a86acc34c398135e920a721f9676e23da54f1b9a078bde7` · {

### core/engine/tests/

- `inject.py` · 5506 · `a1533d9e692cf5c304d17c99e265e1b69644a5ed48d4a1d1d7e34def5d9aca43` · Fault injection for the tests: runs a core's driver.py with one fault. Works on an earlier copy given with --core and on
- `run_tests.py` · 162752 · `f0028369be7c0c3cb3047048d6ccde53d0794c1aeb14abbfb4d60a1c2522b247` · The engine's test suite, with stand-in agents. One command, with the engine's interpreter (one that has Burr):
- `test_endings_and_gate.py` · 28432 · `1ac7f179b6a471b16048e69ea63c0c3b24bd587e7118a4591aa59bf777722cf5` · Failure paths of a planning seat's ending, the read-only gate and the OpenAI identity, reproduced with the engine's actual
- `test_failure_paths.py` · 45732 · `e8ef86773805493391367321e1dafc9a6f3ed655f47cd2719355d4e1eaeca51f` · Eight failure paths of the engine (stops, exceptions, materials, identity), and the read-only gate the apply
- `test_hermes_custody.py` · 27957 · `2633dce8571f7120f031bf285b4b51a1e8772bf77c2665f88ce14fcf338ad98d` · Custody on the Hermes route. A process started by a Hermes agent's tool does not carry the execution's custody mark: Hermes runs tools in its
- `test_job_cli.py` · 47749 · `6bf8d674bba5fe80ca96a97651242d78f0ebc045b3ce2057766189f15519057a` · `px job` end to end, through the adapter, against a made-up home (testhome.py) and the fake programs (fakes/bin first
- `test_planning_stop.py` · 23957 · `63eecf5cfede454e543e76ec708bbe48b89af1d55c84b547db979792e12dd572` · The principal's stop of the planning seat, at every moment: the engine's actual functions
- `test_routes.py` · 81754 · `b2ab049b3274a81de1f347fa8d7682ece03b290f502f469edce6abcd075f7e12` · The three real launch routes against fake programs (tests/fakes/bin first on PATH, for the test only). Costs nothing.
- `testhome.py` · 4772 · `7ac297cb003c0814c7f68c1bd0759f2b1ae9440b801e8b435e9c5c0260bebbd2` · A made-up home for the engine's tests. Nothing in it is anyone's: the principal is "Alex Example", the accounts are

### core/engine/tests/fakes/

- `fakelib.py` · 8879 · `1a6f3d2c8f17828910e23ffe6cca84f52a5ae8cb6009b488d0c81684407a320f` · Shared behaviour of the fake hermes, claude, orca and codex (tests only; nothing here reaches a model).
- `no_send.py` · 537 · `f584dd9881f89fa9b1b8c8d6c838303f195ef53d01c37de4ccaa0d06a00925d3` · A stand-in send guard for the engine's tests (a home's own guard is named in its engine.json, "send_guard"). It reads a

### core/engine/tests/fakes/bin/

- `claude` · 4225 · `65cb2c2f565c29c71c3124d73fd0ccc858cf8780203e8247d1d708c74664d59d` · !/usr/bin/env -S python3 -IB
- `codex` · 1466 · `dc7147320bec41b8507078fddc1835f25337286394aa92a314a2052d6afadc83` · !/usr/bin/env -S python3 -IB
- `hermes` · 15159 · `d9b296d107523cafce0f2e49d89c6364977e70c926ba8a2622ccca6bdaa57585` · !/usr/bin/env -S python3 -IB
- `orca` · 3521 · `751c458d70171cb290b1841e3e26add737fdf17018031b7834f88b1533d5bd29` · !/usr/bin/env -S python3 -IB

### core/engine/tests/fakes/hermes_cli/

- `__init__.py` · 0 · `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` · Python module.
- `gateway_client.py` · 2904 · `d0054ba97124629c90cd56c74ae30755b0af340b1c3c8aca867a92f00bf62f37` · A fake of Hermes's gateway client for tests. session.interrupt ends the fake gateway turn of that session (SIGUSR1,

### core/references/

- `calendar-evidence.md` · 2920 · `990990f305388b883da033d3067f3ea87daf3dc839e79866af1ad180981cab49` · Shared reference: Calendar evidence
- `loader-doctrine.md` · 2018 · `9cbe449c327377d1c4fe3baf1635272f64bc968fbea08ed4b34f0fc7e5957d9a` · Shared reference: Loader doctrine
- `meeting-sources.md` · 3661 · `726ef2d3d09e38545b2b4e05fc2eea6403e7552c3357afbe8f78d56977eb700c` · Shared reference: Meeting and recording sources
- `owning-note.md` · 3005 · `6531c6ae70597c6cc6819879106863254fba4512e522aeb5712ffb64f729da18` · Shared reference: The owning note comes first
- `paper-analysis-frames.md` · 10448 · `ae66e469f7b73a945876dfc9f94882e5b271f4beb55938458a98a142191aa21b` · Shared reference: Paper analysis frames
- `retrieval-merge.md` · 1559 · `729eed3b3e72d588dfde6b79b296edcf9125b01973308ce1c9e1e6565f5d9fc8` · Shared reference: The three-leg retrieval merge
- `theory-concepts.md` · 1466 · `e238aef3b8e80f644f46db4165683dc994aab8f1dd4c7f18cf4e1520ab9cda67` · Shared reference: Theory and concepts

### core/skills/animation/

- `SKILL.md` · 3728 · `0a47628dda44a7a6fd61e977e2cf1f73384d77988e092c58dbf48824480f8637` · The `animation` skill: its frontmatter and procedure.

### core/skills/briefing/

- `SKILL.md` · 6008 · `12b9a1aeec92c4557ab7a7ae5b960f39de3dbd620a1268dc80ba399011f08abf` · The `briefing` skill: its frontmatter and procedure.

### core/skills/capture/

- `SKILL.md` · 7022 · `2fffa3d6f9b2fb14ae59ee11e13ab47010eb2089c635e84240da9b95b8f4fc5e` · The `capture` skill: its frontmatter and procedure.

### core/skills/capture/references/

- `capture-file.md` · 1872 · `0d3b09bc57ac9d673dec00f83ac446a3b50377d9594fa3500fb575d780c00b47` · Reference of the `capture` skill: The capture file
- `rules.md` · 2372 · `b8a47ee0ce98b4ee92b38862c98a218b09bd83dc7aafd4bd992fd36e75c88eb2` · Reference of the `capture` skill: Hard-won rules, word for word

### core/skills/convert/

- `SKILL.md` · 5607 · `59503e48d52df2b0adf54fe5d1095de8e370475f9463e57be034957955d09759` · The `convert` skill: its frontmatter and procedure.

### core/skills/convert/references/

- `formats.md` · 3139 · `252fb5e4625c1ac4c439ef8fe24c28f6ac7e970af265c109bbc0ea44e1fd0040` · Reference of the `convert` skill: Format matrix and conventions
- `rules.md` · 1378 · `4e5eb626ef7bc582a4398a75c51d20f4fbd3a9d76477a22ae4838501142c09ed` · Reference of the `convert` skill: Hard-won rules, word for word (app names replaced by interface)

### core/skills/council/

- `SKILL.md` · 5894 · `7e4fedd4c173cb52f3e2c5d31bb729e4b7587be6d3919cd6a41446755b906504` · The `council` skill: its frontmatter and procedure.

### core/skills/council/references/

- `rules.md` · 1793 · `4969c82a0397a439ae80459df856497bcb44715ebf7773b7ee46f7ff36a39b63` · Reference of the `council` skill: Hard-won rules, word for word (runner material removed)
- `synthesis.md` · 3112 · `4fffe21a840327548774fcdb2d4b2db44f0c7583258787349c80c98d88a9f58d` · Reference of the `council` skill: Synthesis template (paper branch)

### core/skills/council/references/critics/

- `academic-editor.md` · 4461 · `12446c00923efe203c93644d0d4d5b60d59cfaf2b7ec455aa52e831416568dfa` · Reference of the `council` skill: Critic persona: academic-editor
- `harsh-referee.md` · 5040 · `a71f24bc30d268894bd3d26363d6c4bbafa667add95efabb66aa6d792f1f7645` · Reference of the `council` skill: Critic persona: harsh-referee
- `methodologist.md` · 5882 · `db8a9fa8da09d3e4ed5cd693d89ab7dab27ff1786632899d6e362def6f08bb75` · Reference of the `council` skill: Critic persona: methodologist

### core/skills/draft-latex/

- `SKILL.md` · 6069 · `457089dca4a123327a455d62da8f9ed4d54b67ddaf78ac1e163498fb4cb74ed6` · The `draft-latex` skill: its frontmatter and procedure.

### core/skills/draft-latex/references/

- `conventions.md` · 1407 · `43dd6dbbe9d4c93144aec3193005983e76dce0836fbd69d8e170e040ec7425ae` · Reference of the `draft-latex` skill: Repository conventions
- `rules.md` · 1681 · `8b155ae986ecf2fa8ed0bb19da561cccf8b88bad71ec7d2f97bb2c12db320591` · Reference of the `draft-latex` skill: Hard-won rules, word for word (app names replaced by interface)

### core/skills/handoff/

- `SKILL.md` · 3539 · `a5e01982f4b39bb8b087731b35f25cb3195862bd17ccef2f98e3b2b2e5e907e8` · The `handoff` skill: its frontmatter and procedure.

### core/skills/images/

- `SKILL.md` · 3375 · `dc0abefde22fabf7e86260d01164015dae70781648a886e1e6869e69ed114abd` · The `images` skill: its frontmatter and procedure.

### core/skills/meta/skill-creation/

- `SKILL.md` · 6799 · `56f3ab71e36cdb894d5434cba3b6c2fb35daca8c5d12b47aa15e9df08320b25d` · The `skill-creation` skill: its frontmatter and procedure.

### core/skills/meta/skill-creation/references/

- `rules.md` · 1707 · `fc70624bdf44768afd2cbc4d9a78def3ebbf061c2186d9d73b4cf808c46aa08c` · Reference of the `skill-creation` skill: Skill creation: hard-won rules

### core/skills/paper-feedback/

- `SKILL.md` · 5163 · `b1060b7d2a8f95fc1f7f5db87bf000119e9daad336a68c193b08f135763554b2` · The `paper-feedback` skill: its frontmatter and procedure.

### core/skills/paper-feedback/references/

- `guide-template.md` · 3106 · `f48819477bf7ac95ea4e391d4c44d317498de922b0e317bf08921ed60d9b3866` · Reference of the `paper-feedback` skill: reading-guide.md template
- `rules.md` · 2694 · `539566113a66fb0cb866fd662fa4e74234f0ac49465926144f350de932ef8d6f` · Reference of the `paper-feedback` skill: Hard-won rules, word for word (names and paths replaced)

### core/skills/paper-fetch/

- `SKILL.md` · 4204 · `27d36913d7d8fef2288e0656ce54116934870b166c70192c2ecb1721c5743516` · The `paper-fetch` skill: its frontmatter and procedure.

### core/skills/paper-fetch/references/

- `cascade.md` · 3022 · `bdb12d31e2c7b74a6b820ba740570642304ddad18c8b848ce1ef9f6306108cdc` · Reference of the `paper-fetch` skill: Acquisition cascade
- `rules.md` · 1124 · `078faac06030c6f7ce1bd929c51bd463de5282866d138c90393b60f8f7a29c81` · Reference of the `paper-fetch` skill: Hard-won rules, word for word (app names replaced by interface)

### core/skills/paper-iteration/

- `SKILL.md` · 5036 · `b8f7194c4552c4106d29915889fa6ecd6cf71c9be7da50599c4fc444c03ee494` · The `paper-iteration` skill: its frontmatter and procedure.

### core/skills/paper-iteration/references/

- `layout.md` · 3220 · `504ebff491e44ca38addcbff77dc371b68ce65693b1c79361353243373ca286a` · Reference of the `paper-iteration` skill: Folder pattern, ignore list and writing pipeline
- `rules.md` · 1383 · `554b56ed9672c8108c46200c011b29b500dcdf28a2c2c1108e6c347ad30a7f65` · Reference of the `paper-iteration` skill: Hard-won rules, word for word (app names replaced)

### core/skills/pdf-annotations/

- `SKILL.md` · 4800 · `599a4f8369befc9b405a9bb9c997302c54cee8c2f2c67a234ba4626e5d5f6a26` · The `pdf-annotations` skill: its frontmatter and procedure.

### core/skills/pdf-annotations/references/

- `rules.md` · 1352 · `0a44685c85f488a63c4626c79960930eb1d6a3d3d36e74e89c0f6dc921d642f6` · Reference of the `pdf-annotations` skill: Hard-won rules, word for word (names replaced)

### core/skills/pdf-annotations/tools/

- `pdf_annotations.py` · 14469 · `faedef65518e8b3496f83dceffa9983df5085067794a5a5683b7b8204e4a4080` · Tool of the `pdf-annotations` skill: Recover the principal's PDF annotations, including handwriting, for reading.

### core/skills/pre-meeting-brief/

- `SKILL.md` · 6586 · `182de7c6b4e1bd3bce68149153e251cbaf35cf5bd33b24f4c4d950cd715d65f8` · The `pre-meeting-brief` skill: its frontmatter and procedure.

### core/skills/pre-meeting-brief/references/

- `rules.md` · 6412 · `ffa582f282b4e914451f2459d2d4f0f34e10ebca3e5dfbf4c752c08794f71f3e` · Reference of the `pre-meeting-brief` skill: Hard-won rules, word for word
- `template.md` · 4660 · `25dcd8820fd4b6acca17fb26ddc749ffeef09d0807d0b896c4b8651962de4448` · Reference of the `pre-meeting-brief` skill: The brief and its state record

### core/skills/proposal-write/

- `SKILL.md` · 6375 · `047cbe14c6b49a736bfbd5eb7dfcd4b4c27ac22855af6865250671ee53d122a2` · The `proposal-write` skill: its frontmatter and procedure.

### core/skills/proposal-write/references/

- `rules.md` · 2039 · `8e585eb16371b8516f62d202ce13e6fdaf3680fb0204326f33cab6377dfb3f2d` · Reference of the `proposal-write` skill: Constraints and decision rules, word for word (names replaced)

### core/skills/quick-capture/

- `SKILL.md` · 3357 · `60da9f73aa1a0018d290f3361be6a670bf815aac3165bbb75a918ce7ecf62327` · The `quick-capture` skill: its frontmatter and procedure.

### core/skills/quick-capture/references/

- `note-format.md` · 852 · `27184b5158571b6424f7ec615379056517320a8e9782539c1e710cf3756f89ad` · Reference of the `quick-capture` skill: The quick-capture note

### core/skills/reading/

- `SKILL.md` · 6306 · `246291f11c6a5fd85486b66441b392100c29babb50cd1b461500be5884fcc556` · The `reading` skill: its frontmatter and procedure.

### core/skills/reading-resurface/

- `SKILL.md` · 4174 · `30eef99183cf072fa9dbb34a057dfe7ecd1caddaeaecbefa3f67661edb9b26e0` · The `reading-resurface` skill: its frontmatter and procedure.

### core/skills/reading-resurface/references/

- `rules.md` · 780 · `a1c4eb1b95bd613a7d6a3b7e45753fa7e562e94ed538c4c2f1a50cce4d4a6018` · Reference of the `reading-resurface` skill: Hard-won rules, word for word (app names replaced)
- `signal.md` · 1278 · `dd72c9aed16624e04ba188fa0751e8cb134c4ed54ad95e0d7c34e5e68100e719` · Reference of the `reading-resurface` skill: Signal template

### core/skills/reading/references/

- `processing.md` · 7688 · `1052b4d19d06acd500179e21a43ad21e651e59481b0f24f86195eb0486af5b9e` · Reference of the `reading` skill: Processing reference
- `rules.md` · 2506 · `a82c32efa8a9ad78f3cc9dc49a54386065307a7b0fc23ee496de0d2083336e9c` · Reference of the `reading` skill: Hard-won rules, word for word (app names replaced by interface)

### core/skills/research-survey/

- `SKILL.md` · 4584 · `7ee65f91bb28912327df68cdb1f961f49dbba852a1449faf8215b701facecd98` · The `research-survey` skill: its frontmatter and procedure.

### core/skills/research-survey/references/

- `queries.md` · 2984 · `8c4236713b4f1ff65752d51d845dff4d0ba8b0da6f5c53580af9edd2acb8692f` · Reference of the `research-survey` skill: Query forms, reading-list format and session brief
- `rules.md` · 1508 · `e102349f2179bd5135a712135d089fcf6175132e6ce825f692192bd99d4913f0` · Reference of the `research-survey` skill: Hard-won rules, word for word (app names replaced)

### core/skills/submission-audit/

- `SKILL.md` · 4914 · `dbdd045ef35e17866540336f6e3cb3ccb31a546136b48dca53d7276694964b4e` · The `submission-audit` skill: its frontmatter and procedure.

### core/skills/submission-audit/references/

- `rules.md` · 1636 · `a55b1a72e29fa5af2002de8fb215a1c5076e76848af7d44b22fb827f9ef1cbe4` · Reference of the `submission-audit` skill: Hard-won rules, word for word

### core/skills/synthesize/

- `SKILL.md` · 5348 · `885747e03b188575d010f5e12cb250a52b33d5c5cba43f939135514bd170871a` · The `synthesize` skill: its frontmatter and procedure.

### core/skills/synthesize/references/

- `moves.md` · 5725 · `e5b97072e2d1f98a04cb73fe1f5cf000e5b3fe67a8340dd80b3b96490b61babd` · Reference of the `synthesize` skill: Gate, moves and memo rules
- `rules.md` · 1469 · `630b7661d87d06a13a4916cb132cc920edab85c08bfe60c70a7f1ec888f93e23` · Reference of the `synthesize` skill: Hard-won rules, word for word

### core/skills/visuals/

- `SKILL.md` · 3617 · `87e6012582ced656bd57c37dd47142e397d78d48a784296542dfc4f55bc94801` · The `visuals` skill: its frontmatter and procedure.

### core/skills/workflow/

- `SKILL.md` · 2319 · `634c3b07dc680538db9510c23056213c49a967c3a9c52db51d74d1866eece502` · The `workflow` skill: its frontmatter and procedure.

### core/skills/workflow-inspect/

- `RELEASE-HOLD` · 299 · `f928d9f9b2f1a97bd730a55069656d7c5418ac9b1956123b07a9226c84312f78` · Marker that keeps the `workflow-inspect` skill out of generated doorways until it is released.
- `SKILL.md` · 7536 · `c002abb6da03a53912d5811ee08f47312591d2476486e0d84f9c6b1ec9d4afc5` · The `workflow-inspect` skill: its frontmatter and procedure.

### core/skills/workflow-plan/

- `RELEASE-HOLD` · 881 · `7d78b0d5a64924a7343de94db15098ae544404ba0da54d39e0519d7f92a32dbc` · Marker that keeps the `workflow-plan` skill out of generated doorways until it is released.
- `SKILL.md` · 7320 · `63eac30714a66039a30bc24b7af82ad73c5dc31903b81c662fb9acba1705d446` · The `workflow-plan` skill: its frontmatter and procedure.

### core/skills/workflow-plan/references/

- `graph-format.md` · 9578 · `15f671e8c3a885915c79ebc70a3738ff08f5f27497877f777004fc50b9086f08` · Reference of the `workflow-plan` skill: The plan: one graph, written as JSON
- `shapes.md` · 4018 · `b022a6744138e809a47a1b24db629adc44891887baefafc6da1a6763a4df1168` · Reference of the `workflow-plan` skill: Shapes: what has worked, what fails

### core/template-home/

- `.gitignore` · 50 · `979414539848e7f005b992d277d7cc71dae719f420eeb602d8206396111100cc` · Template home, `.gitignore`: state/
- `README.md` · 1668 · `988419f4d498f61c312e0b489e18db9533d5457deb4e6f6a86b98a6ddd501319` · Template home, `README.md`: A Praxis home
- `engine.json` · 904 · `51272eb27cad39eb3ea704e06607ab651e69fde654ac83d191c878ec096fc2a2` · Template home, `engine.json`: {
- `models.yaml` · 380 · `b85d1502a89fdacb9af7c1d626e28f2b830c84e8b406481cee9185e6a27554ef` · Template home, `models.yaml`: What each routing class means on this machine. Roles, skills and bot maps name a class, never a model;
- `praxis.yaml` · 1845 · `673031faab436d982721b18ca09d78cc7f95b1c001d72681b0eeb6dc028ffa0b` · Template home, `praxis.yaml`: Where handles point on this machine. Skills, roles and loaders use handles only.
- `tools.yaml` · 1831 · `a685bbcfbb1310c2e7d52b173f86b2dc3d3f099f0dd948e83a03a588ad27fbe2` · Template home, `tools.yaml`: Which command performs each shared tool interface on this machine (core/contracts/tool.md).

### core/template-home/bots/

- `terminal.yaml` · 379 · `eb73f919bf539bbff8dd6ffe6c9ce3454fe27788eede130a1db5ef4a6b1a6c49` · Template home, `bots/terminal.yaml`: Terminal commands, core: `px sync` turns each entry into a command named after it, in any terminal: `alex` starts

### core/template-home/context/

- `ENTRY.md` · 1376 · `627c399e78f3f363a231e882a9e174ff14e16d69e6cec73fddffcfa505e51021` · Template home, `context/ENTRY.md`: Entry
- `north-star.md` · 116 · `002adced897c1e165ef3ca33efc3ac4ee452a4ea741c0f4d52f5e5f5fe718e49` · Template home, `context/north-star.md`: North star
- `principal.md` · 105 · `4cc3746b42cdebfaa9a94796a7d678ef72b7a313782f8b2d7d477c6d2794c61a` · Template home, `context/principal.md`: The principal
- `private-terms.txt` · 1205 · `a26a518a8dd544d4e84174e0fe29d27e3ccd00bf59a6bf604456739b5f771a09` · Template home, `context/private-terms.txt`: Terms the release check (core/tools/check_release.py) looks for in the public tree. These are invented examples;
- `rules.md` · 226 · `6bf7ed65123e2f063ba65bd1b73711c3ee3de230c08ab9d2a0fb34a722718f28` · Template home, `context/rules.md`: Standing rules

### core/template-home/context/voice/

- `README.md` · 196 · `d68124bf4ccd96803aafa3883c428457abadf53dd4ccc3c7d3855e5772a8cb71` · Template home, `context/voice/README.md`: Voice packs

### core/template-home/memory/

- `workspace.md` · 182 · `9d1c53152efbc728e6e1b70d2c4c8f7008bada00610d80e61305d1ccba9879a7` · Template home, `memory/workspace.md`: Workspace

### core/template-home/memory/archive/

- `README.md` · 76 · `694a9c837817687899139852997ea1fc93272d3840e55f92e9b83a68322e6bd8` · Template home, `memory/archive/README.md`: Archive

### core/template-home/memory/decisions/

- `README.md` · 98 · `1a284832208a423c9b7a9560afd860792f0fa67f903205054c9c49453064a801` · Template home, `memory/decisions/README.md`: Decisions

### core/template-home/memory/domains/

- `README.md` · 84 · `b3e13da2ca754d18af148380186bde87dfcbcb1993bfc1a456c4ce7e00f6e638` · Template home, `memory/domains/README.md`: Domains

### core/template-home/memory/ledgers/

- `README.md` · 77 · `77ed522547cd713bbee90cd588df6695bac64f9041f873ac820dcbbe6df19e50` · Template home, `memory/ledgers/README.md`: Ledgers

### core/template-home/memory/people/

- `README.md` · 118 · `fb25e1455f7379bbd1b5d7463e7ae7281a8164497e773b8619ab340554f4f3fa` · Template home, `memory/people/README.md`: People

### core/template-home/memory/roles/

- `README.md` · 113 · `85afd934a505c58b58cec169eee37d439bef588d068917f7eaaa45efc3839758` · Template home, `memory/roles/README.md`: Role memory

### core/template-home/memory/shared/

- `README.md` · 51 · `3080c4be81042e7aee998514f531300257c6f46e87443f7f8e133714ada48840` · Template home, `memory/shared/README.md`: Shared

### core/template-home/memory/skills/

- `README.md` · 115 · `59f720a28d3360a474e0066cf1495256575e64c016e3ad66f6e497c4c4a982d7` · Template home, `memory/skills/README.md`: Skill lessons

### core/template-home/roles/

- `registry.yaml` · 244 · `84566fbb7f268c6fcc7fefe5458b0ecae38aae5100ac17442588019f623d10f3` · Template home, `roles/registry.yaml`: The only list of which role may use which skill. ROLE.md is the source; keep the two in step.

### core/template-home/roles/coordinator/

- `ROLE.md` · 871 · `bddb84c06207410598aa2179c790c615d39dc48f4977468c2fc5491f2494ef9a` · Template home, `roles/coordinator/ROLE.md`: Responsibility

### core/template-home/skills/briefing/

- `rules.private.md` · 430 · `d2d9c3e360fc7d102b155d71079e33f110d70a32efe507436e0bf722180928f9` · Template home, `skills/briefing/rules.private.md`: Private overlay: briefing

### core/template-home/skills/briefing/data/

- `README.md` · 195 · `022c456d1db7eb76e7819fbe7c6b788bda37d8c8e43e77e03410105d23372dcc` · Template home, `skills/briefing/data/README.md`: Data for the briefing overlay

### core/template-home/skills/workflow-plan/data/

- `settings.json` · 420 · `80c9c54e3bf24c87a2751ab6334bee2602d5be591084029a7bbacdf3b3216a61` · Template home, `skills/workflow-plan/data/settings.json`: {

### core/template-home/state/

- `README.md` · 237 · `23f68f9c078a4fe747c1e3b4c9af47e803d65d14b121070170a33bf478bc0116` · Template home, `state/README.md`: State

### core/template-home/state/closed/

- `README.md` · 52 · `72a5c5b155b2a9d8fbb302a7ac5d5fec12ddcb65c76205c7009e91a62ea0d86d` · Template home, `state/closed/README.md`: Closed

### core/template-home/state/open/

- `README.md` · 71 · `7f9d7eb5868aabe2b16e71e4b7df6e64830378cfcbb96293ed8d551d4a3845e8` · Template home, `state/open/README.md`: Open

### core/tools/

- `check.py` · 7417 · `3ca8b859f90b6d75109f9f789ff05e9bed35d9aea0d9812ebd56a8ce107984a5` · Check Praxis 5 files against the contracts. check.py PATH [PATH ...] (a skill folder, a role folder, or a tree)
- `check_bundle.py` · 24977 · `6ff7eb20ffd7e29ab3c584a0e1f78b96d404b1f0d8d1b285322a85c8069c76bd` · Check one bundle folder against the bundle contract (core/contracts/bundle.md).
- `check_release.py` · 17801 · `140f629745d51f7d512181d2a7e612b5f8fbe087925db1308cc490bb4e4f8058` · Release check: scan the folders a public release is built from for personal information.
- `connections.py` · 5588 · `2f98427eec6f840e440a288d4ae87c35ef2587ae77349ee42ee307e1a3a57159` · Which of the three optional connections a home has switched on: one rule, in one place, for px setup, px status,
- `manual.py` · 38927 · `a2e15ab0fb34f01dc756299ad58b7b495bb74b7fe813d0a35c90b147a633b4a5` · The manual: written chapters and reference sections the tool writes itself from the tree it is run on.
- `praxis_home.py` · 10387 · `4a470611ed5ae93ec8bda5e3245d67f274bdc9b71bd47df38ffb1221d2740172` · Resolve Praxis 5 handles from ~/Praxis/praxis.yaml.
- `versions.py` · 20067 · `dd790f58b0855bb4cf20438ff7ecf5561ca07423f399a4fd0e9da258cc37feb9` · The version of this code, in one place, and the words every command uses to name it.

### core/tools/animation/

- `TOOL.md` · 666 · `5cfbddbb5e78ccf5ce646f5a92e02c001be953786dcd365f3a26e369c8c02437` · Shared tool interfaces (animation.render): Animation tools.

### core/tools/artifact/

- `TOOL.md` · 491 · `5075fff7937f83364cecbbfa3f306531f536cbf2f8ec1c823b1f1aeeaefd7121` · Shared tool interfaces (artifact.link): Artifact tools.

### core/tools/bib/

- `TOOL.md` · 409 · `8160c5089f73500346d1fe8e74817a793184c67bdcda8e7008d77b24b79c854e` · Shared tool interfaces (bib.check): Bib tools.

### core/tools/calendar/

- `TOOL.md` · 1247 · `dc92325c377facf4fc32daccd0734fe4b8d2672b5d75422b44f628c64f53ab4a` · Shared tool interfaces (calendar.read, calendar.write): Calendar tools.

### core/tools/citations/

- `TOOL.md` · 737 · `472aa1c00a685d62bafd5afde7cfb8e98de6a497687f1fe964fd881fae841ace` · Shared tool interfaces (citations.lookup, citations.stance): Citations tools.

### core/tools/contacts/

- `TOOL.md` · 387 · `ac02afbefe298b17e7c06d5a07502bd61212c0941c30246923ff9e263e742e39` · Shared tool interfaces (contacts.read): Contacts tools.

### core/tools/deck/

- `TOOL.md` · 2223 · `4eabe00581167a3bcc74f9b8f5a61df546988a69f47d16c83d1011f1c8b22193` · Shared tool interfaces (deck.new, deck.outline, deck.write, deck.render, deck.check): Deck tools.

### core/tools/design/

- `TOOL.md` · 831 · `e1817735c32d694830496823205ea309d4e200c4437180f2b095d85818f6100d` · Shared tool interfaces (design.canvas): Design tools.

### core/tools/diagram/

- `TOOL.md` · 651 · `ae0b57eb3f52a820bbd8d5a305fd591186d531c04492027faf3887a42184018b` · Shared tool interfaces (diagram.render): Diagram tools.

### core/tools/document/

- `TOOL.md` · 457 · `f2d39a926e00312baf1e7451a5ec633b54ebeb0aac7dd2a208b331e3e8c574fe` · Shared tool interfaces (document.convert): Document tools.

### core/tools/files/

- `TOOL.md` · 397 · `6a7139c6ac156d92cc0932dca35694f6663459db406b0e9f5851e7ee9f092fa4` · Shared tool interfaces (files.read): Files tools.

### core/tools/graph/

- `TOOL.md` · 595 · `faf610edc87dd2c16de1ccd68090386c616009bc969fbb2e5349732688c6b4c5` · Shared tool interfaces (graph.render): Graph tools.

### core/tools/image/

- `TOOL.md` · 616 · `e432e8b3a3a5a1b8394cb6edba976f4e6d120eca1f0cb8192ed22047f31af70d` · Shared tool interfaces (image.generate): Image tools.

### core/tools/job/

- `TOOL.md` · 3674 · `6e8c8766e8145496fbd0c9df49306fd1146e52db99a934b676f85c23959b8a78` · Shared tool interfaces (none listed): Workflow job interfaces.

### core/tools/knowledge/

- `README.md` · 8622 · `90d8844185dc3747456a4c83a5f1cfb89da8dfc4dcb73cfbd296b2821955c585` · Knowledge connector
- `TOOL.md` · 4325 · `d51d8dac477317ca164b68e59266dc4fb1d883e5afd2e6c827e30c883d6b3653` · Shared tool interfaces (knowledge.search, knowledge.semantic, knowledge.related, knowledge.find, knowledge.links, knowledge.audit, knowledge.status, knowledge.suggest-links, knowledge.check-note, knowledge.app): Knowledge tools.
- `connector.py` · 75565 · `173502498745b722a14b488594a5c6359074b869077c641e6b8a93c558eb11eb` · Knowledge connector: a folder of Markdown notes (any folder; an Obsidian vault is one) as a knowledge graph for every

### core/tools/knowledge/tests/

- `test_connector.py` · 61098 · `f2eae35919e463d58810e298bdbda17b749c45ab124af6a7b741f12ea484b8cb` · Tests for the knowledge connector on a small made-up notes folder, with the Obsidian extension's app leg mapped.

### core/tools/knowledge/tests/fixtures/

- `connector-d6b93ad.py` · 71196 · `19214fb43bd7565129f6b1e50bdd046d51025b1ec710bb64ebae754b0ff3475c` · Knowledge connector: a folder of Markdown notes (any folder; an Obsidian vault is one) as a knowledge graph for every

### core/tools/library/

- `TOOL.md` · 1006 · `afaabf87c09ae3364cbf7f0dafcf9723a627e3aa12fc76997c5ea38526f35ab1` · Shared tool interfaces (library.search, library.read, library.add): Library tools.

### core/tools/mail/

- `TOOL.md` · 1732 · `ad4fa41eb84022623fa0bc55a4889d3a33315a9ccab89e7d7a0c7086c25a1e87` · Shared tool interfaces (mail.read, mail.draft, mail.send): Mail tools.

### core/tools/meetings/

- `TOOL.md` · 705 · `206045095cc5f30e397d0f59d55ec66b372b50d6fb238a8b505f225f5626ac5b` · Shared tool interfaces (meetings.read): Meetings tools.

### core/tools/pdf/

- `TOOL.md` · 931 · `5c9f613dd1f7a208909ba76661e3ce2bac0f3745cfc643673f4c7e9610bd22b0` · Shared tool interfaces (pdf.annotations, pdf.read, pdf.render): Pdf tools.

### core/tools/recordings/

- `TOOL.md` · 468 · `00cd64a8eb71753fc0f9bcd0ca62fdde86b91526093d43d7755a003599c481b3` · Shared tool interfaces (recordings.read): Recordings tools.

### core/tools/repo/

- `TOOL.md` · 1417 · `8d598d5903e663d6d091394805dc1c72c0e279a17e87b5681ff7a5e052c7b57b` · Shared tool interfaces (repo.status, repo.sync, repo.commit, repo.tag, repo.push): Repo tools.

### core/tools/research/

- `TOOL.md` · 1056 · `ca4d256244db9b6cffcba1695eec60e1b963f390dfb109e7f02c06342f04e660` · Shared tool interfaces (research.deep, research.factcheck, research.openalex): Research tools.

### core/tools/role/

- `TOOL.md` · 635 · `a336df6623c5ca7a32f8331d9d9244e6f0667b2389ba38a6168d42a9673acff0` · Shared tool interfaces (role.ask): Role tools.

### core/tools/skill/

- `TOOL.md` · 342 · `a0bb9eb9d3ab1bf0688682361a61c3fd3fe1a6a79b00e1544cef3bcfc352dbd2` · Shared tool interfaces (skill.check): Skill tools.

### core/tools/sources/

- `TOOL.md` · 701 · `2e657780b8884ab841b5e7527b22055a7268335b7fe2014093a4ed8d0a393a9a` · Shared tool interfaces (sources.search, sources.read): Sources tools.

### core/tools/text/

- `TOOL.md` · 443 · `27389c19bbda220c1d2b9f1b0e32e51901eba2bfdae3256c966c6b9655145b01` · Shared tool interfaces (text.similarity): Text tools.

### core/tools/web/

- `TOOL.md` · 555 · `0de6df64c886be37f10428f72af72b457fb451491c1446481db41cff35f90077` · Shared tool interfaces (web.search, web.read): Web tools.

### experiments/ingolstadt/

- `ASSET-ARCHIVE-MANIFEST.json` · 810 · `254eb58a2e0724fa450db1a041fb5546c5df3333f59cf9ce7a93ac03d47995e8` · Carried unchanged from the earlier release.
- `DOCUMENT-PROJECTION.json` · 75402 · `c6c91ba576d5bd573a3b617c9c99e8b8e6448b7b514bb8da1e728c900ef3d886` · Carried unchanged from the earlier release.
- `PARTS-MANIFEST.json` · 1201 · `3daa1c7fc5d02270b3df32e8a3b311d4ec377d8cba03d26f233a95cee2e79bc4` · Carried unchanged from the earlier release.
- `PUBLICATION.json` · 2089 · `8c95867bd36ca889c149c7ba2a88495142a984dd54d49d6cc382fbaf61561205` · Carried unchanged from the earlier release.
- `README.md` · 4440 · `321530d806e2c86c8dddcc8950dcfc74197cad30b0ae873d21802083ba0c422c` · Carried unchanged from the earlier release.
- `field-inventory.json` · 71596 · `c1b68dd7790a545d58d34616bc42d7b2707b5325b1b4722bf5c83e757c33dfe6` · Carried unchanged from the earlier release.
- `independent-archive-review.json` · 5672 · `789b547c93551f0793c92eb64f330603ee8be60e8d17466c777e09832d8ee870` · Carried unchanged from the earlier release.
- `independent-technical-review.json` · 6718 · `803544cc9c8dc9fe6a9af7a802708d1aa551d4eea7da02ac92cc835da3492437` · Carried unchanged from the earlier release.
- `journal.md` · 4002 · `fed8442c075a2f011adad347d7a6328957d697a1e734db66b344b364d554155c` · Carried unchanged from the earlier release.
- `original-journal-audit.json` · 1928 · `5cf78fb91f73bf45ca626777ddb143252e76d0e6e50f12979dfba86866bfe9f8` · Carried unchanged from the earlier release.
- `privacy-review-summary.json` · 5343 · `ba539f99eebabdd3bb02baf56614cdfcf8ac290408a719d445d9f2c11c1915cb` · Carried unchanged from the earlier release.
- `projection-manifest.json` · 1364 · `036613bb79b512ffb83cbcd5461e8463524fd556ae805ea275fd3412b70ccf3f` · Carried unchanged from the earlier release.
- `public-journal-verification.json` · 616 · `d1a8f7919b07024aa91d7a19f67412cdedf3cc9c4ad16fec3c7c572565b10242` · Carried unchanged from the earlier release.
- `python-syntax-verification.json` · 62609 · `598dc85364091e5230c5cef43a1cbedbc07dda1b6691a15e6c7a837dc9ae8e12` · Carried unchanged from the earlier release.
- `redactions.jsonl` · 85734 · `4ecea9c9e81aa5e65445a38ecbd9483dcce89b7dccf5cc272513c6f141330949` · Carried unchanged from the earlier release.
- `release-assets-verification.json` · 944 · `6f1c492b02bf70147a2e3b1567a5361da8ec8fdf42736b8f82e0efb2fa0d228f` · Carried unchanged from the earlier release.
- `scientific-archive-verification.json` · 607 · `8193221dce60619651e54e7e141bc33b49ac88f18221b106e8232cae86aec525` · Carried unchanged from the earlier release.
- `scientific-assets-scope.json` · 7007 · `e1baaf69bc3f3c1b879a2adc8b8481e41c56b4bb08d0c898fddcc6c91378f089` · Carried unchanged from the earlier release.
- `verify_assets.py` · 4949 · `09b16ac1e775f629f4d9df734a56c3923628188c3744d0ce03463b8d0c2cc6c1` · Carried unchanged from the earlier release.
- `verify_parts.py` · 3652 · `0714045259c38b3ab3a8a70c8ca07b9b2858b1d8e4add5a445c0fe10f76884bf` · Carried unchanged from the earlier release.
- `verify_public_journal.py` · 5231 · `5c153dc42d8e7ad651b00f133f1745392411de89c3371267f2de6e0a01005f44` · Carried unchanged from the earlier release.

### extensions/hermes/

- `build.py` · 18041 · `3484cbaed3d029989c65f01218e51827b01ac5b9e126e1aae5aada3f7c414f9a` · Connect a Praxis home to Hermes: one Hermes profile per bot in <home>/bots/hermes.yaml.
- `connect.py` · 5838 · `16e88030006d92a8528c5131c7bab52a0a5a43ad11ccdacee777a8743636651f` · px connect hermes / px disconnect hermes (adapters/extension.py gives the shape: plan | apply | off | status).

### extensions/obsidian/

- `README.md` · 1083 · `1ff077f2efbfe9a98e6cbd81779e42f43503daddeaa1a183cb1cede365b0ffca` · Obsidian extension
- `app.py` · 9679 · `ff068933fd094770fde66130a006b24a4964a426e1a918689ae3bc5c6c3677d9` · The Obsidian extension's one leg in the knowledge connector (core/tools/knowledge/connector.py): search by meaning
- `connect.py` · 5557 · `5164e530b51a410cbad801a28edddfe7b63172a3332d2210a2b89e99e978be3f` · px connect obsidian / px disconnect obsidian: the Obsidian extension's one switch, `knowledge.app` in tools.yaml
- `connector.py` · 748 · `45b950757d479822b5c1d3c515e4b83005d325ff0af15225d02dc4a65fe1b47d` · The knowledge connector's earlier place, kept so that every tools.yaml mapping written for it still answers: it runs

### extensions/obsidian/skills/vault-graph/

- `SKILL.md` · 5791 · `6c227d4cfe8aeaae0f48583e8ce6c1de9c3476c0a1ad5ee2f599ba4f296d911b` · The `vault-graph` skill: its frontmatter and procedure.

### extensions/obsidian/skills/vault-graph/references/

- `output.md` · 1095 · `b3c3769d7fe4a0e592c144a3b185fc6a268352622292c410f9d2f0f272f156ae` · Reference of the `vault-graph` skill: vault-graph output form
- `wire-in.md` · 1588 · `af79523168ce4b5a76bdd14e70dfcde9b7e07ace8c19a6b971f4825805f19792` · Reference of the `vault-graph` skill: The three-leg retrieval merge

### extensions/obsidian/skills/vault-semantic/

- `SKILL.md` · 5233 · `1cc8e1cea580e22f7ec248ffcd1dc7b06f7bd798d0a1459ce396d195fa4743cc` · The `vault-semantic` skill: its frontmatter and procedure.

### extensions/obsidian/skills/vault-semantic/references/

- `failure-modes.md` · 1546 · `82e7aa1f6542ce7233bc153ef394e0ef4aeeb943ec367d11b1e8356e08d754b4` · Reference of the `vault-semantic` skill: vault-semantic failure modes
- `wire-in.md` · 1331 · `a9fe2b9f1150ac9af0e9ff54b4d21867bb3a4d2c58c92fde55aece264b766d0f` · Reference of the `vault-semantic` skill: The three-leg retrieval merge (semantic leg)

### extensions/orca/

- `README.md` · 6599 · `738ab551467e7185856750d7b33ec6bf2a806bdc49b4588af4e1e21e1897fc39` · Orca extension
- `build.py` · 26118 · `09de467ea211ceceaafce0f176eee352ed8cd8637c04fbb14a57a748d7dc737d` · Keep a home's Orca bots' pages in step with their roles, and list the clicks only the owner can make. The smallest
- `connect.py` · 11961 · `955889997e874fefe294862912f0b727e7f9ea3d359ef2e6745c96b4fafd7d77` · px connect orca / px disconnect orca (adapters/extension.py gives the shape: plan | apply | off | status).
- `room.py` · 34688 · `bcca90676d331a72928d02eaf1f38b4e38831869274cfa91abb93121804e08a0` · The workflow command (the skill `workflow`, `px job take`) and the room doorway (`px room take`, the same program):

### guide/

- `concepts.md` · 4320 · `fd8e8a2e08a1235981deae4dc59d102e1fe92b395c84de970e38b1ba6514d864` · Documentation: Concepts.
- `connections.md` · 5453 · `5659dbc831b17075b93d3234f0d4e659862803741804789b4981ac83c5ca3582` · Documentation: Connections.
- `from-4-to-5.md` · 4633 · `1ffd7066a92bc2fce2251c16673d332a106bf2f3f3a26e4bfa2b47e1c7be8a8d` · Documentation: From Praxis 4 to 5.
- `getting-started.md` · 13966 · `70e0dab5c69768475a96450d7335096f484753af7bb93a6e31ac149ee6401ff4` · Documentation: Getting started.
- `roles-and-bots.md` · 3156 · `74022296253ca602486a4c2e53fc34749ba6dd46c6624b962f830cf6a23023e9` · Documentation: Roles and bots.
- `safety.md` · 4430 · `aa3a577fae8844573ff54153c128c7e68259d1096e91794d159ffef7b25cbc04` · Documentation: Safety.
- `skills.md` · 5554 · `041e2fe840b58775e1a5d6ab42236032f0cbe6c65feb6563e96848994e2ab456` · Documentation: Skills.
- `structure.md` · 6436 · `1f8b573efdb64ffed22aa6626f63b7a3e05220a6dcf720b8a9d9e250878eb31c` · Documentation: Structure.
- `workflows.md` · 12545 · `be40ab04a55c7b4b7f776bf843069e2a42a27157b06d6d5ef08eed6dc9a20252` · Documentation: Workflows.

### guide/manual/

- `MANUAL.md` · 124578 · `d23be08dbea68b2d13bca417190619e234e4e86b26ab701aeb3cc3df3e11cee2` · Documentation: Praxis 5 manual.
- `manual.html` · 142949 · `326406744c0262f63ddf1d44e4250d7805132671d7e3dc4c3bb8b4076b0bf0b2` · Documentation: <!doctype html>.
- `outline.txt` · 543 · `1a8a71490e2c78deefd2ce244634af4a09036e53e224edbc4dc34f62a6b42d58` · Documentation: The manual's chapters, in order: one line each, `NN-name: Title` (core/tools/manual.py)..

### guide/manual/chapters/

- `01-what-praxis-is.md` · 4115 · `a6b1162f5fb79ea137b43301435ff02537584c02e086d9d44b9e05725102aacb` · Documentation: What Praxis is.
- `02-installing-and-updating.md` · 8176 · `99c273a12d77e862b82a57634b15dee6f8ad3fddd41cc80ad27eaefe9d35a072` · Documentation: Installing and updating.
- `03-the-home.md` · 5951 · `5b727b74606c56612a7edf3d63d294089c76db7aee2460d426a07c512dd8eb11` · Documentation: The home.
- `04-using-a-skill.md` · 6006 · `74a628ce5a88007f51642668770467000db6fce442309c91610e6098eb02652d` · Documentation: Using a skill.
- `05-roles-and-handing-work-on.md` · 4888 · `fe90068bcd6b7334231035f031f2ca95f20e6eee82cf7abf00e283ccac16fa55` · Documentation: Roles and handing work on.
- `06-the-workflow.md` · 9913 · `763e3cffbff5190dab9abd0e691ff6a9850b0a1a0de3c4d13025095f39e86e4d` · Documentation: The workflow.
- `07-routines.md` · 4037 · `51fc02e8b74c016e5f94ca0a9ec35ebbad6578ba6732d41349863d78ee616ceb` · Documentation: Routines.
- `08-bundles.md` · 5185 · `1334ba0e174d732c5c534355fc9b8752ccfb0d586ec4192e2405e6631ee09e6f` · Documentation: Bundles.
- `09-notes.md` · 5017 · `c946e28aadd2eea9d1d3132cd3a04a5fcebf19e857924f27e87760b10992904c` · Documentation: Notes.
- `10-when-something-goes-wrong.md` · 6112 · `a252bc2ead2284aae5c8dc33ced47f38d8af82b4b901fb175aac1917cb4b0485` · Documentation: When something goes wrong.

### papers/icis-2026/

- `ICIS-Supplementary-Materials-2026-10-28.pdf` · 1318075 · `6e22ea6066d2e400dc9ce18507f8ce4581899e226c05094e1f1073aa56a147ae` · Carried unchanged from the earlier release.
- `README.md` · 769 · `bfbd346d36fec5f87b45d4cde48cd80c17149ee5ee161a761ab251504dc4d0e5` · Carried unchanged from the earlier release.
- `publication-review.json` · 656 · `ce624d78d149dd00084e10f0e62b554e4b60f1e28be5f706ca3d8a9949f61744` · Carried unchanged from the earlier release.

### tests/

- `BARE-TEST.md` · 1105 · `748362dd7823e212c33d0a82013806d053427b49d45e5d3959a6e2e14967014c` · The bare test
- `fake_orca.py` · 5582 · `51244a92b94552d872fed280611a42b1b6d96b974b51079f787e87d8a468b23c` · A stand-in for the `orca` program, answering only the read-only commands the Orca extension uses, in the shapes
- `madeup.py` · 8589 · `a596c2491ac01fe73554f00e85f9bffc1a7cb91e12da91311cb66555703baf66` · A made-up world for the plumbing, connect and setup tests: a made-up HOME in a temporary folder, a PATH that holds
- `manual_place.py` · 485 · `eecdfea3052d48b9fe638c55240b652f28b2e0cee4a8ce17ae8690c3cc174467` · Run px sync's manual step alone: place_manual of adapters/install.py for a home and an installation root. Prints its
- `test_build_rule.py` · 22445 · `50f6660267c436f88b1783ab35c90d99bff97537ff1082702cd6fb2b24e604ed` · The rule of the build phase, swept by moment, name and value through px install and px install --check.
- `test_bundles.py` · 37270 · `ca6b7d6c7ba87edf4a6956ef2e0da0adad4781839fd403a222eb81becd04924f` · Bundles (core/contracts/bundle.md): the checker (core/tools/check_bundle.py) and px bundle add, update, remove and
- `test_bundles_safety.py` · 85013 · `26ec14564cc4548042567ccc436a8fd405a6da010f0e50520c96d685aac050d0` · px bundle against what a person, a bundle or a source can put in its way: a stopped run and a hand edit of the
- `test_connect.py` · 7463 · `c05993284d03e543a88821df10bdb420c120b6731c7062533e6e618abc27c317` · px connect and px disconnect (adapters/connect.py, extensions/<name>/connect.py) in a made-up HOME with an installed
- `test_connections.py` · 5336 · `8b3b8e3ae4b8caa8674f56d26058dbb0795869d3d68783ca59fa95fb89e2c8d1` · Which optional connections a home has on (core/tools/connections.py): one rule, read strictly. A made-up home in a
- `test_contract_check.py` · 1880 · `c8315d982da04ea61d1679d15e2d71f373074c2368b3c36931beea5589e02cfc` · The contract check's app list (core/tools/check.py): a short generic list, and the home's own from praxis.yaml.
- `test_doorways_atomic.py` · 28163 · `d1c1de6f7393f7f082bb537024adfc21979c73d6219342371e3ec61e3a684134` · Tests for the doorway builders (adapters/build_entry.py and adapters/build_user_level.py), on a made-up tree, home
- `test_entry_files.py` · 6561 · `1bf5902eda703e327238942104d911e875e2b643fc79f6b7d5322d7c965ebda3` · The user-level entry files (~/.claude/CLAUDE.md, ~/.codex/AGENTS.md) under `entry: import | replace | skip` in
- `test_hermes_build.py` · 22956 · `50bf87a74e3f0668bb317fb538025efd7905a848c62a1de642290c06a7c01a12` · The Hermes builder (extensions/hermes/build.py) against a stand-in `hermes`, in a made-up home in a temporary folder:
- `test_install.py` · 132644 · `533b919ecafe0d345da48cedfe098b2a06bd21beadf10e32254b1412e4da443d` · The pinned installation (adapters/install.py) and the effective skill (adapters/compose.py), on a made-up tree and
- `test_knowledge_core.py` · 6164 · `71e2e914d35ac72d995ea3a2e515e0d43c027a20c67b93e0ff19c4829c91d815` · The notes folder is core: the plain-folder knowledge connector lives in core/tools/knowledge/, its setup sets the
- `test_manual.py` · 29011 · `f4cc1f3bfbdc51d60f7483b19a98d4f6fb1967b3e3070ee784f33fb7e85c6699` · The manual (core/tools/manual.py): built from written chapters and from the tree; refused when it cannot be built
- `test_manual_sweeps.py` · 5229 · `8d06c2377d5dee4d6c6d6b69c7e9949e5c476c9c5bda4285dad1f3acb8bf59f1` · px sync's manual step (install.place_manual), a writer into a live folder (the home's handle out.manual): the
- `test_orca_extension.py` · 26874 · `fd1911ebb73aaf5eeb3db01afd6ac16b17c61c90b240d91dd840415b07ecd22d` · The Orca extension (extensions/orca/) against a stand-in `orca` (tests/fake_orca.py), in a made-up HOME with an
- `test_plainfile.py` · 15029 · `c33773246194c11f96887d0ddb088b70803e292505ff84b9b19f1108ec40fd7d` · The strict look and the checked replacement (adapters/plainfile.py), in a temporary folder: a failed look is
- `test_plumbing.py` · 6156 · `cd6d7758196a39a30c61d2d346a9ce20bc5c000e8ffcbbf8b276297206349b8d` · The core plumbing under px sync and px status, in a made-up HOME with stand-in programs (tests/madeup.py): the
- `test_plumbing_sweeps.py` · 8967 · `366a171f13ec2d961d0b2054a08831234769201ad42b8d7e38f2dfa89d5c4a94` · The read-fault sweep, the stop-after-write sweep and the invariant (tests/writer_sweep.py) for each new writer of live
- `test_project_rooms.py` · 10810 · `5c43724a3cc5b0cdc40dea5a4a0b30e4fa124d512ecc306e94e9df10036a9546` · Project rooms: one doorway bot in several rooms, each room seeing and answering only its own jobs; and the three
- `test_release_check.py` · 5212 · `4b83155b55b2437a5beca07a7d09dca6e200893148745e765ea3b7b47e7d41be` · Tests for the release check (core/tools/check_release.py) and for how doorways name the principal
- `test_release_strict.py` · 5053 · `5119e3e50d16a53a01bf75ecbde2aa1037a9e423111ea28392e6718c17ad659f` · The strict release check (core/tools/check_release.py --strict), the publication gate run on an export.
- `test_round2.py` · 11201 · `151e96bc2d456d284ca6a0248209318580ba9cfd6abebb0f12d5461a268598f1` · The three defects of the first review of the plumbing, each as a class, through the real commands in a made-up HOME
- `test_series2_children.py` · 3213 · `c17136ba268793bcc8eaf452d245589ca8e4567e54ab90a8c2f0c4eb48f6a477` · Every child program's status is obeyed in the Orca extension and px setup, as in the plumbing (test_round2): a
- `test_session_tie.py` · 13601 · `bb1b27d47d21f080ae02cf08e7c08fd14fa4b0609b34d3967c27c3b7eb7a4982` · The calling turn, session and chat: the reviewer's five probes of e2e94f5 (now refusals), with their controls, and the
- `test_setup.py` · 20837 · `ba4e2eee81a6fa929074b45389a9a4872692cebb450db3721e6ef4c64a4b4460` · px setup (adapters/setup.py): Track 1's twelve acceptance cases and the bare walk (tests/BARE-TEST.md, step 0), each
- `test_setup_after_a_stop.py` · 5045 · `486df57c087987ac0d82e95559c4ce088de57643d55e245e9c9f4f555e1ceec5` · px setup stopped where the notes connector writes, then run again: three cases the setup sweep found, one for each
- `test_setup_orca_sweeps.py` · 7403 · `1863eac9ea354e0fb82e73e752e5905ad4a9a3cad775288c4a3601c0b64edb61` · The read-fault sweep, the stop-after-write sweep and the invariant (tests/writer_sweep.py) for the writers of the
- `test_sweeps.py` · 54291 · `a641af1daf77c64e04359ba1a1f7acb6b6df67bf44879ea3d63d4744b59a48ad` · A bounded read-fault sweep, stop sweep, foreign-state sweep, build-folder sweep and special-object sweep of px
- `test_sync_notices.py` · 1242 · `25e0236a25a4d691a2153a85f42e0ea401aa6f14659316fd425e125802146ca7` · px sync passes through every notice a builder gives about a file it kept and left for the owner, so that an exit 0
- `test_versions.py` · 16559 · `d9d42a2d360add93882af873674e7c36d198205cfdba2573746cd0c270557402` · Version numbers (RELEASING.md, core/tools/versions.py): the words every command uses, px --version and px status,
- `test_versions_rules.py` · 9250 · `4253fc548cd2bd5fb12e0dddda6631337792b6a7bfa4f45fb549423b4d1685ab` · The release check's version rules, round 2 (RELEASING.md, core/tools/versions.py): every check the everyday mode makes
- `test_workflow_command.py` · 14572 · `d478f4ae660caa690d7945056f07cff7ffe7db37560a966a3640be61812b9e29` · The workflow as a command any bot can take, in any chat (`px job take`, the skill `workflow`): a group that no map
- `test_workflow_room.py` · 25167 · `2ea8846953b1ddfcb18aab260627c5beec5e7f1ca4c671412674f549395a2e64` · The room doorway (extensions/orca/room.py) and the engine's notices, against a stand-in `orca` (tests/fake_orca.py),
- `writer_sweep.py` · 10582 · `262e578f8987e180ab46ddc37fb313f5eda0ec97a0eb82146d3438416110b429` · A read-fault sweep, a stop-after-write sweep and one invariant, for a command that writes live files, run with the

### tests/fixtures/

- `orca-bot-list-not-set-up.json` · 903 · `817f129e74843d9c2769d25795b53019f3150fc9179eebc747c086640ea0bad0` · {"observed": "orca bot list --json, Orca 1.4.284, read only on 2 December 2026; names, ids, text and computer

### tests/fixtures/bundles/reading-group/

- `LICENSE` · 1075 · `f87c017fda6e1c303cc162a41314c9279368f7f7e2199a02144bbed8f01113a3` · The license (MIT).
- `README.md` · 575 · `e68a38f0f7cb63343012faf2ec7d2882b3b8d7f678e8a961cd3413261fcb17af` · reading-group
- `bundle.md` · 1013 · `50492ff3a1e8eea60ead4f55c65aea40cefb6a18b5d044428c7378d30aab0256` · You are helping one host run a reading group. Each meeting discusses one text the host chooses.

### tests/fixtures/bundles/reading-group/references/

- `reading-group-rules.md` · 560 · `d2eb4f26c3c918d46a07ae7607aafd0b09fb8aa70f24e67cd9131f5754037507` · Reading group rules

### tests/fixtures/bundles/reading-group/seats/

- `discussion-host.md` · 722 · `d5c4834ef4d49583f13cc6656f0a9c091a30f8b1b38dd2042d425c5cfa6c4da3` · Responsibility

### tests/fixtures/bundles/reading-group/skills/reading-group-brief/

- `SKILL.md` · 2304 · `6e0e5b25267b404217790a11d4ae94108ce94a80258039830ceac2cf32a6cd97` · The `reading-group-brief` skill: its frontmatter and procedure.

### tests/fixtures/bundles/reading-group/skills/reading-group-log/

- `SKILL.md` · 1775 · `c170aa56be7ce8b4cb7516433dbb8558da27a224e39629e9fe1ddbc242f424dc` · The `reading-group-log` skill: its frontmatter and procedure.

### tests/fixtures/entry-5.0/

- `ENTRY.user.tmpl.md` · 2162 · `709207c2281ffb7237f7b0d5dec20f23320f081ba17637a412376a6a7fc1af2c` · Praxis entry
- `SATELLITE.tmpl.md` · 180 · `a66f6b422d4725e1087e598359b8a5c50e60d4bd5c749fd5d8b14dbd6ec98b6f` · **This machine is a satellite.** Routines, the tracker and the Hermes agents run on the {{machine}}, not here.

## Paths outside the copy that the copy mentions

Each is the same on every machine: a system program, Praxis's documented default home or per-user folder, or an agent program's standard folder.

- Orca's standard folder (5.1.0) (9): `extensions/orca/README.md`:12 `~/.orca/bots`; `extensions/orca/build.py`:3 `~/.orca/bots`; `extensions/orca/build.py`:19 `~/.orca/bots`; `extensions/orca/build.py`:216 `~/.orca/bots`; `extensions/orca/connect.py`:51 `~/.orca/bots`; `extensions/orca/connect.py`:141 `~/.orca/bots`; `extensions/orca/room.py`:289 `~/Library/Application Support/orca`; `tests/fake_orca.py`:7 `~/.orca/bots`; `tests/fake_orca.py`:37 `~/.orca/bots`
- Praxis's default home (214): `README.md`:29 `~/Praxis`; `README.md`:89 `~/Praxis`; `README.md`:95 `~/Praxis/praxis.yaml`; `README.md`:95 `~/Praxis/context/`; `README.md`:102 `~/Praxis`; `README.md`:102 `~/Praxis`; `README.md`:102 `~/Praxis`; `adapters/build_entry.py`:21 `~/Praxis`; `adapters/build_launchers.py`:46 `~/Praxis`; `adapters/build_launchers.py`:65 `$HOME/Praxis`; `adapters/build_user_level.py`:26 `~/Praxis`; `adapters/extension.py`:37 `~/Praxis`; `adapters/install.py`:2032 `~/Praxis`; `adapters/legacy/ENTRY.user.5.0.tmpl.md`:5 `~/Praxis`; `adapters/legacy/ENTRY.user.5.0.tmpl.md`:5 `~/Praxis/context/ENTRY.md`; `adapters/legacy/ENTRY.user.5.0.tmpl.md`:5 `~/Praxis/context/rules.md`; `adapters/legacy/ENTRY.user.5.0.tmpl.md`:6 `~/Praxis`; `adapters/legacy/ENTRY.user.5.0.tmpl.md`:9 `~/Praxis/praxis.yaml`; `adapters/legacy/ENTRY.user.5.0.tmpl.md`:11 `~/Praxis/tools.yaml`; `adapters/legacy/ENTRY.user.5.0.tmpl.md`:16 `~/Praxis/roles/`; `adapters/legacy/ENTRY.user.5.0.tmpl.md`:16 `~/Praxis/roles/registry.yaml`; `adapters/legacy/ENTRY.user.5.0.tmpl.md`:22 `~/Praxis/skills/`; `adapters/legacy/ENTRY.user.5.0.tmpl.md`:25 `~/Praxis/memory/skills/`; `adapters/praxis_cli.py`:37 `~/Praxis`; `adapters/setup.py`:124 `~/Praxis`; `adapters/setup.py`:193 `~/Praxis`; `adapters/setup.py`:193 `~/Praxis`; `adapters/setup.py`:194 `~/Praxis`; `core/engine/home.py`:3 `~/Praxis`; `core/engine/routes.py`:615 `~/Praxis/roles/`; `core/template-home/README.md`:4 `~/Praxis`; `core/template-home/praxis.yaml`:3 `~/Praxis`; `core/template-home/praxis.yaml`:25 `~/Praxis/state`; `core/template-home/praxis.yaml`:27 `~/Praxis/memory`; `core/template-home/praxis.yaml`:28 `~/Praxis/memory/workspace.md`; `core/template-home/praxis.yaml`:29 `~/Praxis/memory/roles/`; `core/template-home/praxis.yaml`:30 `~/Praxis/memory/skills`; `core/template-home/praxis.yaml`:31 `~/Praxis/memory/people`; `core/template-home/praxis.yaml`:32 `~/Praxis/memory/decisions`; `core/template-home/praxis.yaml`:33 `~/Praxis/memory/domains`; `core/template-home/praxis.yaml`:34 `~/Praxis/memory/shared`; `core/template-home/praxis.yaml`:35 `~/Praxis/memory/ledgers`; `core/template-home/praxis.yaml`:36 `~/Praxis/memory/archive`; `core/template-home/praxis.yaml`:38 `~/Praxis/context`; `core/template-home/praxis.yaml`:39 `~/Praxis/context/principal.md`; `core/template-home/praxis.yaml`:40 `~/Praxis/context/north-star.md`; `core/template-home/praxis.yaml`:41 `~/Praxis/context/rules.md`; `core/template-home/praxis.yaml`:42 `~/Praxis/context/voice`; `core/template-home/praxis.yaml`:43 `~/Praxis/context/private-terms.txt`; `core/template-home/praxis.yaml`:47 `~/Praxis/skills`; `core/template-home/praxis.yaml`:48 `~/Praxis/skills/`; `core/tools/check.py`:8 `~/Praxis`; `core/tools/check.py`:15 `~/Praxis`; `core/tools/check.py`:24 `~/Praxis`; `core/tools/check_release.py`:101 `~/Praxis`; `core/tools/check_release.py`:238 `~/Praxis`; `core/tools/connections.py`:101 `~/Praxis`; `core/tools/praxis_home.py`:2 `~/Praxis/praxis.yaml`; `core/tools/praxis_home.py`:4 `~/Praxis/praxis.yaml`; `core/tools/praxis_home.py`:170 `~/Praxis`; `extensions/hermes/build.py`:31 `~/Praxis`; `extensions/orca/build.py`:215 `~/Praxis`; `extensions/orca/room.py`:533 `~/Praxis`; `guide/concepts.md`:9 `~/Praxis`; `guide/connections.md`:67 `~/Praxis/state/knowledge-index/`; `guide/getting-started.md`:18 `~/Praxis`; `guide/getting-started.md`:23 `~/Praxis/state/primary`; `guide/getting-started.md`:26 `~/Praxis`; `guide/getting-started.md`:38 `~/Praxis/context/private-terms.txt`; `guide/getting-started.md`:46 `~/Praxis/praxis.yaml`; `guide/getting-started.md`:48 `~/Praxis/context/ENTRY.md`; `guide/getting-started.md`:50 `~/Praxis/context/private-terms.txt`; `guide/getting-started.md`:53 `~/Praxis/models.yaml`; `guide/getting-started.md`:55 `~/Praxis/roles/coordinator/`; `guide/getting-started.md`:55 `~/Praxis/bots/terminal.yaml`; `guide/getting-started.md`:69 `~/Praxis`; `guide/getting-started.md`:69 `~/Praxis`; `guide/getting-started.md`:69 `~/Praxis`; `guide/getting-started.md`:78 `~/Praxis/bin/px`; `guide/getting-started.md`:84 `~/Praxis/.claude/skills/`; `guide/getting-started.md`:84 `~/Praxis/.agents/skills/`; `guide/getting-started.md`:86 `~/Praxis/CLAUDE.md`; `guide/getting-started.md`:86 `~/Praxis/AGENTS.md`; `guide/getting-started.md`:86 `~/Praxis/.claude/agents/`; `guide/getting-started.md`:90 `~/Praxis/bin/`; `guide/getting-started.md`:167 `~/Praxis`; `guide/getting-started.md`:196 `~/Praxis/state/knowledge-index/`; `guide/getting-started.md`:206 `~/Praxis/skills/my-first-skill/SKILL.md`; `guide/getting-started.md`:213 `~/Praxis/engine.json`; `guide/getting-started.md`:213 `~/Praxis/skills/workflow-plan/data/settings.json`; `guide/manual/MANUAL.md`:41 `~/Praxis`; `guide/manual/MANUAL.md`:82 `~/Praxis`; `guide/manual/MANUAL.md`:83 `~/Praxis`; `guide/manual/MANUAL.md`:104 `~/Praxis`; `guide/manual/MANUAL.md`:105 `~/Praxis`; `guide/manual/MANUAL.md`:106 `~/Praxis`; `guide/manual/MANUAL.md`:140 `~/Praxis`; `guide/manual/MANUAL.md`:142 `~/Praxis`; `guide/manual/MANUAL.md`:147 `~/Praxis/`; `guide/manual/MANUAL.md`:205 `~/Praxis/praxis.yaml`; `guide/manual/MANUAL.md`:209 `~/Praxis`; `guide/manual/MANUAL.md`:254 `~/Praxis/memory/skills/`; `guide/manual/MANUAL.md`:278 `~/Praxis/skills/`; `guide/manual/MANUAL.md`:286 `~/Praxis/praxis.yaml`; `guide/manual/MANUAL.md`:301 `~/Praxis/roles/registry.yaml`; `guide/manual/MANUAL.md`:310 `~/Praxis/roles/`; `guide/manual/MANUAL.md`:317 `~/Praxis/roles/registry.yaml`; `guide/manual/MANUAL.md`:323 `~/Praxis/bots/terminal.yaml`; `guide/manual/MANUAL.md`:323 `~/Praxis/bin/`; `guide/manual/MANUAL.md`:527 `~/Praxis/routines/`; `guide/manual/MANUAL.md`:545 `~/Praxis/routines/OWNERS.yaml`; `guide/manual/MANUAL.md`:644 `~/Praxis/bundles/`; `guide/manual/MANUAL.md`:644 `~/Praxis/bundles.yaml`; `guide/manual/MANUAL.md`:646 `~/Praxis/skills/`; `guide/manual/MANUAL.md`:646 `~/Praxis/memory/skills/`; `guide/manual/MANUAL.md`:688 `~/Praxis/state/knowledge-index/`; `guide/manual/MANUAL.md`:690 `~/Praxis/praxis.yaml`; `guide/manual/MANUAL.md`:731 `~/Praxis/praxis.yaml`; `guide/manual/MANUAL.md`:743 `~/Praxis/state/knowledge-index/`; `guide/manual/MANUAL.md`:779 `~/Praxis`; `guide/manual/MANUAL.md`:821 `~/Praxis`; `guide/manual/MANUAL.md`:823 `~/Praxis`; `guide/manual/chapters/01-what-praxis-is.md`:11 `~/Praxis`; `guide/manual/chapters/02-installing-and-updating.md`:21 `~/Praxis`; `guide/manual/chapters/02-installing-and-updating.md`:22 `~/Praxis`; `guide/manual/chapters/02-installing-and-updating.md`:43 `~/Praxis`; `guide/manual/chapters/02-installing-and-updating.md`:44 `~/Praxis`; `guide/manual/chapters/02-installing-and-updating.md`:45 `~/Praxis`; `guide/manual/chapters/03-the-home.md`:3 `~/Praxis`; `guide/manual/chapters/03-the-home.md`:5 `~/Praxis`; `guide/manual/chapters/03-the-home.md`:10 `~/Praxis/`; `guide/manual/chapters/03-the-home.md`:68 `~/Praxis/praxis.yaml`; `guide/manual/chapters/03-the-home.md`:72 `~/Praxis`; `guide/manual/chapters/04-using-a-skill.md`:33 `~/Praxis/memory/skills/`; `guide/manual/chapters/04-using-a-skill.md`:57 `~/Praxis/skills/`; `guide/manual/chapters/04-using-a-skill.md`:65 `~/Praxis/praxis.yaml`; `guide/manual/chapters/04-using-a-skill.md`:80 `~/Praxis/roles/registry.yaml`; `guide/manual/chapters/05-roles-and-handing-work-on.md`:7 `~/Praxis/roles/`; `guide/manual/chapters/05-roles-and-handing-work-on.md`:14 `~/Praxis/roles/registry.yaml`; `guide/manual/chapters/05-roles-and-handing-work-on.md`:20 `~/Praxis/bots/terminal.yaml`; `guide/manual/chapters/05-roles-and-handing-work-on.md`:20 `~/Praxis/bin/`; `guide/manual/chapters/07-routines.md`:7 `~/Praxis/routines/`; `guide/manual/chapters/07-routines.md`:25 `~/Praxis/routines/OWNERS.yaml`; `guide/manual/chapters/08-bundles.md`:50 `~/Praxis/bundles/`; `guide/manual/chapters/08-bundles.md`:50 `~/Praxis/bundles.yaml`; `guide/manual/chapters/08-bundles.md`:52 `~/Praxis/skills/`; `guide/manual/chapters/08-bundles.md`:52 `~/Praxis/memory/skills/`; `guide/manual/chapters/09-notes.md`:13 `~/Praxis/state/knowledge-index/`; `guide/manual/chapters/09-notes.md`:15 `~/Praxis/praxis.yaml`; `guide/manual/chapters/09-notes.md`:56 `~/Praxis/praxis.yaml`; `guide/manual/chapters/09-notes.md`:68 `~/Praxis/state/knowledge-index/`; `guide/manual/chapters/10-when-something-goes-wrong.md`:18 `~/Praxis`; `guide/manual/chapters/10-when-something-goes-wrong.md`:60 `~/Praxis`; `guide/manual/chapters/10-when-something-goes-wrong.md`:62 `~/Praxis`; `guide/manual/manual.html`:73 `~/Praxis`; `guide/manual/manual.html`:92 `~/Praxis`; `guide/manual/manual.html`:94 `~/Praxis`; `guide/manual/manual.html`:108 `~/Praxis`; `guide/manual/manual.html`:110 `~/Praxis`; `guide/manual/manual.html`:112 `~/Praxis`; `guide/manual/manual.html`:137 `~/Praxis`; `guide/manual/manual.html`:138 `~/Praxis`; `guide/manual/manual.html`:140 `~/Praxis/`; `guide/manual/manual.html`:201 `~/Praxis/praxis.yaml`; `guide/manual/manual.html`:202 `~/Praxis`; `guide/manual/manual.html`:219 `~/Praxis/memory/skills/`; `guide/manual/manual.html`:230 `~/Praxis/skills/`; `guide/manual/manual.html`:235 `~/Praxis/praxis.yaml`; `guide/manual/manual.html`:241 `~/Praxis/roles/registry.yaml`; `guide/manual/manual.html`:245 `~/Praxis/roles/`; `guide/manual/manual.html`:255 `~/Praxis/roles/registry.yaml`; `guide/manual/manual.html`:258 `~/Praxis/bots/terminal.yaml`; `guide/manual/manual.html`:258 `~/Praxis/bin/`; `guide/manual/manual.html`:390 `~/Praxis/routines/`; `guide/manual/manual.html`:402 `~/Praxis/routines/OWNERS.yaml`; `guide/manual/manual.html`:463 `~/Praxis/bundles/`; `guide/manual/manual.html`:463 `~/Praxis/bundles.yaml`; `guide/manual/manual.html`:464 `~/Praxis/skills/`; `guide/manual/manual.html`:464 `~/Praxis/memory/skills/`; `guide/manual/manual.html`:481 `~/Praxis/state/knowledge-index/`; `guide/manual/manual.html`:482 `~/Praxis/praxis.yaml`; `guide/manual/manual.html`:510 `~/Praxis/praxis.yaml`; `guide/manual/manual.html`:515 `~/Praxis/state/knowledge-index/`; `guide/manual/manual.html`:534 `~/Praxis`; `guide/manual/manual.html`:561 `~/Praxis`; `guide/manual/manual.html`:565 `~/Praxis`; `guide/roles-and-bots.md`:8 `~/Praxis/roles/`; `guide/skills.md`:31 `~/Praxis/skills/`; `guide/skills.md`:71 `~/Praxis`; `guide/structure.md`:29 `~/Praxis/`; `guide/structure.md`:57 `~/Praxis`; `guide/structure.md`:69 `~/Praxis/state`; `guide/structure.md`:75 `~/Praxis/skills`; `guide/structure.md`:76 `~/Praxis/skills/`; `guide/structure.md`:116 `~/Praxis`; `tests/fixtures/entry-5.0/ENTRY.user.tmpl.md`:5 `~/Praxis`; `tests/fixtures/entry-5.0/ENTRY.user.tmpl.md`:5 `~/Praxis/context/ENTRY.md`; `tests/fixtures/entry-5.0/ENTRY.user.tmpl.md`:5 `~/Praxis/context/rules.md`; `tests/fixtures/entry-5.0/ENTRY.user.tmpl.md`:6 `~/Praxis`; `tests/fixtures/entry-5.0/ENTRY.user.tmpl.md`:9 `~/Praxis/praxis.yaml`; `tests/fixtures/entry-5.0/ENTRY.user.tmpl.md`:11 `~/Praxis/tools.yaml`; `tests/fixtures/entry-5.0/ENTRY.user.tmpl.md`:16 `~/Praxis/roles/`; `tests/fixtures/entry-5.0/ENTRY.user.tmpl.md`:16 `~/Praxis/roles/registry.yaml`; `tests/fixtures/entry-5.0/ENTRY.user.tmpl.md`:22 `~/Praxis/skills/`; `tests/fixtures/entry-5.0/ENTRY.user.tmpl.md`:25 `~/Praxis/memory/skills/`; `tests/test_contract_check.py`:52 `~/Praxis`; `tests/test_entry_files.py`:39 `~/Praxis`; `tests/test_entry_files.py`:40 `~/Praxis`; `tests/test_plumbing.py`:44 `~/Praxis`; `tests/test_plumbing_sweeps.py`:11 `~/Praxis`; `tests/test_plumbing_sweeps.py`:11 `~/Praxis/state`; `tests/test_release_check.py`:78 `~/Praxis`; `tests/test_release_check.py`:88 `~/Praxis`; `tests/test_release_check.py`:90 `~/Praxis`
- Praxis's per-user folder (5): `core/engine/home.py`:48 `~/.config/praxis/`; `core/engine/routes.py`:2111 `~/.config/praxis/`; `core/template-home/praxis.yaml`:21 `~/.local/share/praxis/install`; `guide/structure.md`:66 `~/.local/share/praxis/install`; `tests/madeup.py`:92 `~/.local/share/praxis/install`
- A made-up folder in a test, an example or a message (5.1.0) (14): `adapters/setup.py`:124 `~/praxis`; `adapters/setup.py`:432 `~/Praxis-briefs`; `core/tools/knowledge/tests/test_connector.py`:1014 `~/vault`; `tests/test_bundles_safety.py`:179 `$HOME/notes`; `tests/test_bundles_safety.py`:1091 `$HOME/notes`; `tests/test_manual.py`:420 `~/somewhere/state`; `tests/test_manual.py`:421 `~/somewhere/state/manual`; `tests/test_plumbing.py`:42 `$HOME/Elsewhere/Home`; `tests/test_plumbing.py`:44 `~/Elsewhere/Home/context/ENTRY.md`; `tests/test_series2_children.py`:42 `~/Briefs`; `tests/test_setup.py`:8 `~/Briefs`; `tests/test_setup.py`:177 `~/Praxis-briefs`; `tests/test_setup_after_a_stop.py`:12 `~/Briefs`; `tests/test_setup_orca_sweeps.py`:92 `~/Briefs`
- A system file a test refuses to touch (5.1.0) (3): `tests/test_bundles.py`:29 `/etc/hosts`; `tests/test_bundles.py`:30 `/etc`; `tests/test_bundles_safety.py`:1060 `/etc/hosts`
- An agent program's standard folder (111): `CHANGELOG.md`:15 `~/.claude/CLAUDE.md`; `CHANGELOG.md`:15 `~/.codex/AGENTS.md`; `README.md`:103 `~/.claude/skills`; `README.md`:103 `~/.claude/agents`; `README.md`:103 `~/.agents/skills`; `README.md`:103 `~/.codex`; `README.md`:103 `~/.local/bin`; `README.md`:117 `~/.claude/CLAUDE.md`; `README.md`:118 `~/.claude/praxis-entry.md`; `README.md`:118 `~/.codex/AGENTS.md`; `WORKFLOWS.md`:30 `~/.local/bin/d2`; `adapters/build_launchers.py`:7 `~/.local/bin`; `adapters/build_launchers.py`:10 `~/.local/bin`; `adapters/build_launchers.py`:10 `~/.local/bin`; `adapters/build_launchers.py`:47 `~/.local/bin`; `adapters/build_launchers.py`:108 `~/.local/bin`; `adapters/build_user_level.py`:3 `~/.claude/CLAUDE.md`; `adapters/build_user_level.py`:3 `~/.codex/AGENTS.md`; `adapters/build_user_level.py`:7 `~/.claude/skills`; `adapters/build_user_level.py`:7 `~/.claude/agents`; `adapters/build_user_level.py`:7 `~/.agents/skills`; `adapters/build_user_level.py`:8 `~/.codex`; `adapters/build_user_level.py`:49 `~/.claude/praxis-entry.md`; `adapters/build_user_level.py`:165 `~/.claude/praxis-entry.md`; `adapters/build_user_level.py`:177 `~/.claude`; `adapters/install.py`:47 `~/.claude/skills`; `adapters/install.py`:47 `~/.agents/skills`; `adapters/setup.py`:6 `~/.local/bin`; `adapters/setup.py`:13 `~/.local/bin/px`; `adapters/setup.py`:135 `~/.claude/CLAUDE.md`; `adapters/setup.py`:135 `~/.codex/AGENTS.md`; `adapters/setup.py`:141 `~/.local/bin`; `adapters/setup.py`:142 `~/.local/bin`; `adapters/setup.py`:347 `~/.local/bin/px`; `adapters/setup.py`:352 `~/.local/bin/px`; `core/engine/home.py`:47 `~/.hermes/.env`; `core/engine/home.py`:47 `~/.hermes/auth.json`; `core/engine/home.py`:47 `~/.hermes/gateway-connections.json`; `core/engine/home.py`:48 `~/.hermes/gateway-connection-tokens.json`; `core/engine/routes.py`:2108 `~/.hermes/.env`; `core/engine/routes.py`:2108 `~/.hermes/auth.json`; `core/engine/routes.py`:2109 `~/.hermes/gateway-connections.json`; `core/engine/routes.py`:2110 `~/.hermes/gateway-connection-tokens.json`; `extensions/orca/room.py`:13 `~/.claude`; `extensions/orca/room.py`:14 `~/.codex`; `extensions/orca/room.py`:327 `~/.claude`; `extensions/orca/room.py`:328 `~/.codex`; `extensions/orca/room.py`:332 `~/.claude`; `extensions/orca/room.py`:334 `~/.codex`; `guide/getting-started.md`:63 `~/.local/bin`; `guide/getting-started.md`:70 `~/.claude/skills`; `guide/getting-started.md`:70 `~/.claude/agents`; `guide/getting-started.md`:70 `~/.agents/skills`; `guide/getting-started.md`:70 `~/.codex`; `guide/getting-started.md`:70 `~/.local/bin`; `guide/getting-started.md`:87 `~/.claude/skills/`; `guide/getting-started.md`:87 `~/.agents/skills/`; `guide/getting-started.md`:88 `~/.claude/agents/`; `guide/getting-started.md`:88 `~/.claude/praxis-entry.md`; `guide/getting-started.md`:89 `~/.claude/CLAUDE.md`; `guide/getting-started.md`:89 `~/.codex/AGENTS.md`; `guide/getting-started.md`:90 `~/.local/bin/`; `guide/getting-started.md`:99 `~/.claude/agents/`; `guide/getting-started.md`:100 `~/.claude/commands/`; `guide/getting-started.md`:103 `~/.claude/CLAUDE.md`; `guide/getting-started.md`:103 `~/.codex/AGENTS.md`; `guide/manual/MANUAL.md`:82 `~/.local/bin`; `guide/manual/MANUAL.md`:83 `~/.local/bin/px`; `guide/manual/MANUAL.md`:323 `~/.local/bin/`; `guide/manual/MANUAL.md`:323 `~/.local/bin/`; `guide/manual/MANUAL.md`:865 `~/.claude/CLAUDE.md`; `guide/manual/MANUAL.md`:865 `~/.codex/AGENTS.md`; `guide/manual/MANUAL.md`:1257 `~/.claude/skills`; `guide/manual/MANUAL.md`:1257 `~/.agents/skills`; `guide/manual/MANUAL.md`:1274 `~/.local/bin`; `guide/manual/MANUAL.md`:1281 `~/.local/bin/px`; `guide/manual/MANUAL.md`:1450 `~/.claude`; `guide/manual/MANUAL.md`:1451 `~/.codex`; `guide/manual/chapters/02-installing-and-updating.md`:21 `~/.local/bin`; `guide/manual/chapters/02-installing-and-updating.md`:22 `~/.local/bin/px`; `guide/manual/chapters/05-roles-and-handing-work-on.md`:20 `~/.local/bin/`; `guide/manual/chapters/05-roles-and-handing-work-on.md`:20 `~/.local/bin/`; `guide/manual/manual.html`:92 `~/.local/bin`; `guide/manual/manual.html`:94 `~/.local/bin/px`; `guide/manual/manual.html`:258 `~/.local/bin/`; `guide/manual/manual.html`:258 `~/.local/bin/`; `guide/manual/manual.html`:601 `~/.claude/CLAUDE.md`; `guide/manual/manual.html`:601 `~/.codex/AGENTS.md`; `guide/manual/manual.html`:861 `~/.claude/skills`; `guide/manual/manual.html`:861 `~/.agents/skills`; `guide/manual/manual.html`:873 `~/.local/bin`; `guide/manual/manual.html`:880 `~/.local/bin/px`; `guide/manual/manual.html`:1029 `~/.claude`; `guide/manual/manual.html`:1030 `~/.codex`; `tests/BARE-TEST.md`:7 `~/.claude/skills`; `tests/BARE-TEST.md`:7 `~/.claude/agents`; `tests/BARE-TEST.md`:8 `~/.agents/skills`; `tests/BARE-TEST.md`:8 `~/.codex`; `tests/BARE-TEST.md`:8 `~/.local/bin`; `tests/test_bundles_safety.py`:939 `~/.claude/skills/k-step`; `tests/test_entry_files.py`:1 `~/.claude/CLAUDE.md`; `tests/test_entry_files.py`:1 `~/.codex/AGENTS.md`; `tests/test_entry_files.py`:9 `~/.claude/praxis-entry.md`; `tests/test_plumbing.py`:25 `~/.claude`; `tests/test_plumbing.py`:25 `~/.agents`; `tests/test_plumbing.py`:25 `~/.codex`; `tests/test_plumbing.py`:25 `~/.local/bin`; `tests/test_round2.py`:55 `~/.claude/praxis-entry.md`; `tests/test_round2.py`:59 `~/.claude/praxis-entry.md`; `tests/test_round2.py`:63 `~/.claude/praxis-entry.md`; `tests/test_setup.py`:157 `~/.claude/CLAUDE.md`
- Bare root, naming no one (21): `adapters/build_launchers.py`:56 `$HOME/`; `adapters/build_user_level.py`:152 `~/`; `adapters/install.py`:667 `~/`; `adapters/setup.py`:75 `~/`; `adapters/setup.py`:139 `~/`; `core/contracts/skill.md`:40 `/Users/`; `core/tools/check.py`:34 `/Users/`; `core/tools/check.py`:34 `~/`; `core/tools/check_release.py`:64 `/Users`; `core/tools/check_release.py`:64 `/home`; `core/tools/check_release.py`:68 `/Users`; `core/tools/check_release.py`:68 `/home`; `core/tools/knowledge/connector.py`:1237 `~/`; `core/tools/knowledge/tests/fixtures/connector-d6b93ad.py`:1151 `~/`; `core/tools/praxis_home.py`:232 `~/`; `tests/test_install.py`:266 `/Users/`; `tests/test_project_rooms.py`:117 `/home`; `tests/test_project_rooms.py`:120 `/home`; `tests/test_release_check.py`:38 `/Users/`; `tests/test_workflow_room.py`:406 `/home`; `tests/test_workflow_room.py`:408 `/home`
- Placeholder home (3): `core/engine/tests/test_routes.py`:904 `/Users/you`; `guide/manual/MANUAL.md`:205 `/Users/you/Documents`; `guide/manual/chapters/03-the-home.md`:68 `/Users/you/Documents`
- System program, device or temporary folder (132): `adapters/build_entry.py`:1 `/usr/bin/env`; `adapters/build_launchers.py`:1 `/usr/bin/env`; `adapters/build_launchers.py`:95 `/dev/null`; `adapters/build_launchers.py`:99 `/bin/sh`; `adapters/build_user_level.py`:1 `/usr/bin/env`; `adapters/bundle.py`:1 `/usr/bin/env`; `adapters/bundle.py`:366 `/tmp`; `adapters/install.py`:1 `/usr/bin/env`; `adapters/install.py`:78 `/bin/sh`; `adapters/praxis_cli.py`:1 `/usr/bin/env`; `core/engine/routes.py`:47 `/bin/sh`; `core/engine/routes.py`:295 `/bin/sh`; `core/engine/routes.py`:296 `/bin/sh`; `core/engine/routes.py`:2318 `/bin/sh`; `core/engine/routes.py`:2319 `/bin/sh`; `core/engine/tests/fakes/bin/claude`:1 `/usr/bin/env`; `core/engine/tests/fakes/bin/codex`:1 `/usr/bin/env`; `core/engine/tests/fakes/bin/hermes`:1 `/usr/bin/env`; `core/engine/tests/fakes/bin/hermes`:116 `/bin/sh`; `core/engine/tests/fakes/bin/hermes`:117 `/dev/null`; `core/engine/tests/fakes/bin/orca`:1 `/usr/bin/env`; `core/engine/tests/fakes/bin/orca`:35 `/bin/sh`; `core/engine/tests/fakes/fakelib.py`:168 `/bin/sh`; `core/engine/tests/fakes/no_send.py`:1 `/usr/bin/env`; `core/engine/tests/run_tests.py`:193 `/bin/d2`; `core/engine/tests/run_tests.py`:1871 `/tmp/evil`; `core/engine/tests/run_tests.py`:1941 `/bin/sleep`; `core/engine/tests/test_hermes_custody.py`:220 `/usr/bin`; `core/engine/tests/test_hermes_custody.py`:222 `/usr/bin`; `core/engine/tests/test_hermes_custody.py`:263 `/usr/bin`; `core/engine/tests/test_hermes_custody.py`:333 `/usr/bin`; `core/engine/tests/test_routes.py`:803 `/tmp/evil`; `core/engine/tests/test_routes.py`:858 `/bin/sleep`; `core/engine/tests/test_routes.py`:1185 `/bin/sh`; `core/engine/tests/test_routes.py`:1185 `/bin/sleep`; `core/engine/tests/test_routes.py`:1185 `/bin/sleep`; `core/engine/tests/test_routes.py`:1235 `/bin/sh`; `core/engine/tests/test_routes.py`:1243 `/bin/sh`; `core/engine/tests/test_routes.py`:1259 `/bin/sh`; `core/engine/tests/test_routes.py`:1260 `/bin/sh`; `core/engine/tests/testhome.py`:21 `/tmp`; `core/skills/pdf-annotations/tools/pdf_annotations.py`:1 `/usr/bin/env`; `core/tools/check.py`:1 `/usr/bin/env`; `core/tools/check_bundle.py`:1 `/usr/bin/env`; `core/tools/check_release.py`:1 `/usr/bin/env`; `core/tools/connections.py`:1 `/usr/bin/env`; `core/tools/knowledge/connector.py`:1 `/usr/bin/env`; `core/tools/knowledge/tests/fixtures/connector-d6b93ad.py`:1 `/usr/bin/env`; `core/tools/manual.py`:1 `/usr/bin/env`; `core/tools/manual.py`:79 `/tmp`; `core/tools/praxis_home.py`:1 `/usr/bin/env`; `extensions/hermes/build.py`:1 `/usr/bin/env`; `extensions/hermes/connect.py`:1 `/usr/bin/env`; `extensions/obsidian/connect.py`:1 `/usr/bin/env`; `extensions/obsidian/connector.py`:1 `/usr/bin/env`; `extensions/orca/build.py`:1 `/usr/bin/env`; `extensions/orca/connect.py`:1 `/usr/bin/env`; `extensions/orca/room.py`:1 `/usr/bin/env`; `tests/madeup.py`:14 `/bin/sh`; `tests/madeup.py`:31 `/bin/sh`; `tests/madeup.py`:39 `/usr/bin`; `tests/madeup.py`:39 `/bin`; `tests/test_build_rule.py`:55 `/bin/ls`; `tests/test_build_rule.py`:188 `/bin/chmod`; `tests/test_build_rule.py`:198 `/bin/chmod`; `tests/test_bundles.py`:27 `/bin/sh`; `tests/test_bundles.py`:170 `/usr/bin`; `tests/test_bundles.py`:170 `/bin`; `tests/test_bundles.py`:170 `/usr/sbin`; `tests/test_bundles.py`:170 `/sbin`; `tests/test_bundles.py`:254 `/bin/sh`; `tests/test_bundles.py`:347 `/bin/sh`; `tests/test_bundles.py`:394 `/usr/bin`; `tests/test_bundles.py`:394 `/bin`; `tests/test_bundles.py`:394 `/usr/sbin`; `tests/test_bundles.py`:394 `/sbin`; `tests/test_bundles.py`:405 `/usr/bin`; `tests/test_bundles.py`:405 `/bin`; `tests/test_bundles.py`:405 `/usr/sbin`; `tests/test_bundles.py`:405 `/sbin`; `tests/test_bundles_safety.py`:45 `/usr/bin`; `tests/test_bundles_safety.py`:45 `/bin`; `tests/test_bundles_safety.py`:45 `/usr/sbin`; `tests/test_bundles_safety.py`:45 `/sbin`; `tests/test_bundles_safety.py`:200 `/bin/sh`; `tests/test_bundles_safety.py`:228 `/usr/bin`; `tests/test_bundles_safety.py`:228 `/bin`; `tests/test_bundles_safety.py`:228 `/usr/sbin`; `tests/test_bundles_safety.py`:228 `/sbin`; `tests/test_bundles_safety.py`:244 `/usr/bin`; `tests/test_bundles_safety.py`:244 `/bin`; `tests/test_bundles_safety.py`:244 `/usr/sbin`; `tests/test_bundles_safety.py`:244 `/sbin`; `tests/test_bundles_safety.py`:444 `/usr/bin`; `tests/test_bundles_safety.py`:444 `/bin`; `tests/test_bundles_safety.py`:493 `/bin/sh`; `tests/test_bundles_safety.py`:905 `/usr/bin`; `tests/test_bundles_safety.py`:905 `/bin`; `tests/test_bundles_safety.py`:905 `/usr/sbin`; `tests/test_bundles_safety.py`:905 `/sbin`; `tests/test_install.py`:676 `/bin/sh`; `tests/test_install.py`:869 `/bin/sh`; `tests/test_install.py`:875 `/bin/sh`; `tests/test_install.py`:877 `/bin/sh`; `tests/test_install.py`:878 `/bin/sh`; `tests/test_install.py`:885 `/bin/sh`; `tests/test_install.py`:1148 `/bin/sh`; `tests/test_install.py`:1762 `/bin/chmod`; `tests/test_install.py`:1766 `/bin/ls`; `tests/test_knowledge_core.py`:27 `/bin/sh`; `tests/test_plainfile.py`:76 `/bin/sh`; `tests/test_plainfile.py`:247 `/bin/chmod`; `tests/test_plainfile.py`:248 `/bin/chmod`; `tests/test_plumbing_sweeps.py`:40 `/bin/sh`; `tests/test_plumbing_sweeps.py`:115 `/usr/bin`; `tests/test_plumbing_sweeps.py`:115 `/bin`; `tests/test_round2.py`:147 `/usr/bin/git`; `tests/test_series2_children.py`:41 `/usr/bin/git`; `tests/test_setup_after_a_stop.py`:21 `/bin/sh`; `tests/test_setup_orca_sweeps.py`:25 `/bin/sh`; `tests/test_setup_orca_sweeps.py`:66 `/usr/bin`; `tests/test_setup_orca_sweeps.py`:66 `/bin`; `tests/test_setup_orca_sweeps.py`:81 `/bin/sh`; `tests/test_sweeps.py`:424 `/bin/sh`; `tests/test_sweeps.py`:472 `/usr/bin`; `tests/test_sweeps.py`:472 `/bin`; `tests/test_sweeps.py`:472 `/usr/sbin`; `tests/test_sweeps.py`:472 `/sbin`; `tests/test_workflow_room.py`:63 `/bin/sh`; `tests/writer_sweep.py`:75 `/bin/sh`; `tests/writer_sweep.py`:86 `/usr/bin`; `tests/writer_sweep.py`:86 `/bin`
- The quick start's example notes folder (9): `README.md`:125 `~/Notes`; `README.md`:126 `~/Notes/`; `README.md`:127 `~/Notes/`; `README.md`:128 `~/Notes`; `guide/connections.md`:62 `~/Notes`; `guide/getting-started.md`:187 `~/Notes`; `guide/getting-started.md`:188 `~/Notes/`; `guide/getting-started.md`:189 `~/Notes/`; `guide/getting-started.md`:190 `~/Notes`
- The skill contract's own example (1): `core/contracts/skill.md`:40 `~/.something`
