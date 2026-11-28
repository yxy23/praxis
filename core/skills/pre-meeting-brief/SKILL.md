---
name: pre-meeting-brief
description: Use before a single high-stakes or first-time meeting (online or in person; an external partner, new contact, board, client, author call, supervision, donor), or when asked "prep for", "brief me on", "who is", to write an ephemeral prep brief from mail, prior meeting records and connected active work.
scope: public
needs:
  tools: [calendar.read, mail.read, contacts.read, recordings.read, meetings.read, knowledge.search, artifact.link]
  capabilities: [knowledge-graph]
  memory: [workspace, people]
---

## Purpose

Prepare the principal for one meeting: who is in the room, how the meeting got here, what is on the table, and what to
seek. The brief is working memory for one meeting; this skill moves no fact into durable memory. If the home has a
meeting follow-up, that skill distils the brief after the meeting; if not, nothing distils it: the brief stays where
it was written and its session stays recorded as undistilled, until the principal records that it is closed or asks
for it to be deleted.

## When not to use

- Routine recurring meetings: not this skill (a home's own check-in, if it has one).
- After the meeting: not this skill (a home's own meeting follow-up, if it has one).
- Writing facts into the people register or the project index: never from here.

## Inputs

- **Depth.** `light` (identity, the last two threads, one talking point; no file) or `full`. Default light when the
  meeting is 30 minutes or less, the attendee is in `{memory:people}`, and `full` was not asked; otherwise full
  (first-time contacts, external, board, consulting, editorial, longer meetings).
- **Lookback**: 14 days for a known contact, 30 for a first-time contact; `lookback:<days>` overrides.
- `display` writes no file; an attendee name or a title keyword narrows the meeting.
- `{memory:workspace}`, `{context:north-star}`, the project index and `{memory:people}`, read in full.
- Shared rules: `{ref:owning-note}`, `{ref:meeting-sources}`, `{ref:calendar-evidence}`.

## Procedure

`references/template.md` holds the brief's structure and state record; `references/rules.md` the hard-won rules word
for word.

1. **Identify the meeting** with `{tool:calendar.read}`: today and tomorrow by default, three days with a keyword; the
   next event whose title names a counterpart; ask if several fit. No match but a named attendee: proceed from the
   attendee. Date, time and timezone come from the calendar; duration, format and material deadlines from the
   organizer's invitation or latest logistics message. Surface conflicts between them.
2. **Identify attendees** from the title and invitation; the calendar omits attendees and RSVP, so missing means
   unknown. If the title is opaque, read the invitation before asking.
3. **Find and read the owning note in full** (`{ref:owning-note}`); never skippable. Found: the brief points to it and
   summarizes what it establishes. Not found but a project is touched: say "no owning note located; consider
   creating one" and continue. Several: ask.
4. **Gather.**
   - **Mail**, across every configured account including historical archives, not only the primary one: search the
     attendee's name and the topic, plus sender and recipient filters on the current accounts (`{tool:mail.read}`).
     Long-time collaborators often have richer history on an older account; a recent contact needs only the
     primary one. Read substantive messages (over 200 characters) in full; skip auto-replies and calendar
     acknowledgements.
   - **Prior meetings**: matching meeting records and owning-note history first; then transcripts under
     `{ref:meeting-sources}`, fetching complete raw dialogue. Archived briefs may supplement, but an intention in a
     brief is not evidence of what a meeting decided.
   - **Connected active work**, three passes: the loaded shared memory for the attendee and topic (open threads,
     reminders, rosters, the people entry); a structural search for notes linking the attendee and their
     collaboration cluster, surfacing a people entry no active project links to; and a semantic search on name,
     affiliation and topic for adjacent briefs and paraphrased mentions (`{tool:knowledge.search}`).
   - **People**: the attendee's entry (role, institution, register, history, threads). None: mark a first-time
     contact and infer from signatures; confirm spelling and address with `{tool:contacts.read}`.
5. **Synthesize** in the template's structure, calibrated against what the owning note already says. Never expose
   phase names, category letters or tool calls.
6. **Write** the brief to `{out:briefings}/meetings/<YYYY-MM-DD> — <Attendee Last Name>.html` [edit] as
   self-contained HTML unless the principal asks for another format (readable in light and dark mode, not a
   tables-only layout), with `ephemeral: true` and a `purge_after` date seven days after the meeting as `<meta>` tags,
   since HTML has no front matter, whatever the working directory. If one exists for the same attendee and date,
   append an `Update <time>` section; briefs are append-only until distilled. Extraction notes stay out of the
   principal's folder.
7. **Record** the session in this skill's state record in `{state}` (`template.md`); keep undistilled sessions
   indefinitely, prune distilled ones after 60 days. A home without a meeting follow-up does not change this: its
   sessions stay undistilled and are kept, and each run reports how many are waiting and that no follow-up exists to
   distil them. An undistilled session is pruned only after the principal records it closed or decides its retention.

## Output

The brief at `{out:briefings}/meetings/`, displayed inline, followed by its link from `{tool:artifact.link}` and its
purge date; then, if the home has a meeting follow-up, the instruction to run it afterwards, and if not, the note that
nothing will distil the brief. `light` and `display` show it inline only.

## Done means

The meeting and attendees are established or the gap stated; the owning note was located and read, or its absence
noted; mail across accounts, prior meetings and connected work were searched with any provider gap named; the brief
exists in the meetings folder with its ephemeral fields (or inline for light and display), and the state record holds
the session.

## Stop and ask

- No calendar match and no attendee named; several meetings or several owning notes fit.
- The mail client is unavailable: ask the principal to open it before falling back.
- Sensitive or unclear attendee identity.
