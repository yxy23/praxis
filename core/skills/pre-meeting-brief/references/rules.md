# Hard-won rules, word for word

Product names are given as tool interfaces and folders as handles; a home's own accounts, machines and
providers are in its private overlay, and a home without them follows `{ref:meeting-sources}` as written.

**Lifecycle of a meeting brief:**
1. pre-meeting-brief writes a brief to `{out:briefings}/meetings/<file>.html`. The file is **working memory**, but its audience is the principal, so it lives in `{out:briefings}`.
2. Meeting happens.
3. Where the home has a meeting follow-up, it reads the brief + the recording service transcript and follows its canonical capture and follow-up contract: substantive vault record, owning-note/workspace updates and an unsent mail draft. It archives the brief to `{out:briefings}/meetings/_archive/` after successful capture unless `keep-brief`; deletion requires an explicit request.
4. Until the meeting follow-up runs, the brief lives; on a home without one it lives until the principal records it closed or explicitly asks for its deletion, as in step 3. Afterward, the durable meeting record carries the verified facts and the archived brief preserves the prep history.

This separation matters: briefs accumulate context for one meeting; durable memory accumulates facts that affect future meetings. Mixing them rots both.

### Phase 0.5 — Locate canonical project file (non-skippable)

Mirror of the project-file step of a home's meeting follow-up, where it has one. Most meetings worth pre-briefing touch an active project (paper, workshop, grant, talk, partnership, course, institutional initiative). The canonical artifact for that project lives in a project file. Find and read it before composing the brief, or the brief will miss substance already worked out (theoretical scaffolding, prior client constraints, co-author drafts, integrated programmes, design decisions in flight).

**Search order (in this priority):**

**Match criteria** (any of):
- File title or H1 contains a primary attendee's name or organization
- Frontmatter `tags` or `related_hubs` match meeting topic or attendee affiliations
- Recent `date_updated` (within 30 days) AND topic alignment
- North-Star or the workspace references the file with an `[[wikilink]]` whose target matches the meeting

**Decision tree:**

- **Project file found** → read in full. The brief's "Active vault items connected" section names the project file; the brief includes a "Project file context" section summarizing what the file already establishes (programme structure, theoretical anchors, open design decisions, prior constraints). Talking points / Questions to ask are calibrated against what the project file already says.
- **Project file not found, but meeting clearly touches a project** → mark in the brief: "no canonical project file located — consider creating one." Proceed without; brief assembles substance from email + workspace alone.
- **Meeting is genuinely standalone** → no project file needed; brief assembles from email + workspace + people-context as currently.

**Pre-meeting reads what the meeting follow-up writes**, where the home has one. The two skills share the same project file as their fulcrum: pre-meeting-brief reads it to compose context; meeting happens; the meeting follow-up writes new substance into it. Across many meetings on one project, the file accumulates the integrated history.

### Phase 1 — Gather data

Fire in parallel:

**1a. Email thread for the primary attendee — search ALL archives, not just the primary account.**

Pre-meeting prep often needs deep history that predates the current account (older archives can hold years of richer correspondence) or uses personal channels (personal-account, the sync service). Default to cross-account search; narrow only when noise is excessive.

When the attendee is a long-time collaborator with documented history (multi-year correspondence on a previous account), the older archive is often the richer source. When the attendee is recent (correspondence began on the current account), the primary account is sufficient; skip the older ones.

**1c. Active vault item match** — three passes:

*Pass 1 (shared-memory scan):* search the loaded shared memory for the attendee name and topic keywords. Surface every match:
- Workspace.md Open Threads / New Threads / Watching / Persistent reminders / Closed today
- North-Star Open Threads / Persistent reminders / current project rosters
- Project-context active papers / grants / institutional projects
- People-context entry for the attendee (if present)
- Auto-memory feedback/project files

*Pass 2 (graph-aware expansion, `{tool:knowledge.links}`):* search for `"<AttendeeFirstName> <AttendeeLastName>"` to find every vault note that backlinks the attendee or shares graph neighborhood with them. This surfaces:
- Papers / projects / briefings that name the attendee as collaborator, co-author, or stakeholder
- Concepts the attendee has contributed to (via paper notes citing their work)
- Other people in the attendee's collaboration cluster (bridge nodes) — useful when prepping a meeting that intersects multiple ongoing relationships
- Graph gaps: people-context entries for the attendee that exist but have no incoming wikilinks from any active project (orphan signal — surface as "people-context entry exists but isn't wired into active work")

*Pass 3 (semantic similarity, `{tool:knowledge.semantic}`):* search for `"<AttendeeName> <attendee's affiliation> <topic if known>"` to find vault notes whose content is semantically similar to the attendee + topic even when not wikilinked. This catches:
- Prior meeting briefs or meeting notes with adjacent attendees (similar institution / role / project)
- Concepts the attendee is likely to discuss based on their published work, even when the vault doesn't yet wikilink them
- Notes that mention the attendee or topic by paraphrase rather than name

The three passes are complementary — shared-memory catches active work; graph catches curated connections; semantic catches content-similar material the user may not have wikilinked or named directly.

**1d. People-context lookup** — if attendee has an entry, extract: role, institution, communication register, prior interactions, active threads, things known about them. If no entry, mark as **first-time contact** and surface highest-confidence inferences from email signature blocks.
