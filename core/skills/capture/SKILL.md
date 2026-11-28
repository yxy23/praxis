---
name: capture
description: Use to turn a non-meeting recording into a capture file in the knowledge store, handed to the home's reading stream for triage where the home has one — someone else's lecture, keynote or talk, the principal's own lecture or talk, or a spot idea recorded as a voice memo ("capture this lecture", "capture my idea", "process the keynote recording").
scope: public
needs:
  tools: [recordings.read, calendar.read, artifact.link, knowledge.suggest-links, knowledge.check-note]
  memory: [ledgers]
---

## Purpose

A lecture carries ideas to route into concepts, hubs and projects; it has no interlocutors, decisions or follow-up.
This skill decides what kind of recording it is, gets a faithful and complete source text, establishes who speaks,
writes the capture file, and, if the home has a reading stream, hands it to that stream's triage, which owns scoring
and routing; without one the capture stays filed, untriaged.

## When not to use

- A meeting (interlocutors exchanging views, decisions or commitments): stop and say it is a meeting, which this
  skill does not process (name the home's meeting follow-up if it has one). Write no capture for it.
- Triage, scoring, tagging or routing: not this skill (a home's reading stream, if it has one).
- Anything under a binding no-AI undertaking (a doctoral examination, an external evaluation): not processed at all;
  say why.

## Inputs

- **Selector:** none (the most recent unprocessed non-meeting recording), a keyword (titles within seven days:
  speaker, event, topic), `recording:<id>`, or `transcript:<path>`.
- `kind:lecture | own-lecture | spot-idea` overrides detection; `notriage` writes the capture and runs no triage now.
- This skill's capture record in `{state}`; the binding no-AI conditions in `{context:rules}`; the engagements ledger in
  `{memory:ledgers}`, talk preparation folders and published event programmes, where they exist, for detection and
  speaker identity.
- Shared rules: `{ref:meeting-sources}`.

## Procedure

`references/capture-file.md` holds the file format; `references/rules.md` the hard-won rules word for word.

1. **Find the recording** through `{tool:recordings.read}` (`{ref:meeting-sources}`): honor an explicit ID or
   transcript; otherwise list recent recordings, starting with one day, and match the keyword against titles. Convert
   the provider's UTC start to the principal's local time before comparing it with any calendar entry or programme
   slot. Check the capture record and the `source_id` fields in both capture folders: already captured, report the
   existing file and stop. Several plausible matches: list them with local start, duration and title, and ask.
2. **Check the no-AI conditions.** A recording under one is not processed.
3. **Decide the kind**, naming the signal that decided it:

   | Kind | Who speaks | Filed to |
   |---|---|---|
   | `spot-idea` | the principal alone, no audience or event | `{knowledge}` `inbox/quick/` |
   | `own-lecture` | the principal delivering a talk, lecture or keynote | `{knowledge}` `inbox/quick/` |
   | `lecture` | someone else giving a lecture, keynote, talk or seminar | `{knowledge}` `inbox/lectures/` |
   | `meeting` | interlocutors, decisions, commitments | not captured: a meeting |

   Signals: the principal's enrolled voice as the only or dominant speaker (spot idea or own lecture); a different
   dominant speaker (lecture); several speakers exchanging substantive turns (meeting). Titles with "Lecture", "keynote",
   "Talk", "Seminar", "Presentation" point to a lecture; "Meeting", "Consultation", "Interview",
   "Supervision" to a meeting. A programme slot or an engagements entry means a lecture or own lecture; a short
   recording of the principal alone with no event is a spot idea. Audience questions do not make a meeting; a panel
   where the principal is one voice among several is a lecture unless the principal is the main speaker. When the
   evidence conflicts, ask; never guess between a meeting and a capture.
4. **Get the complete source text**: the raw speaker-attributed block with timestamps, every page, totals verified.
   An empty block, "not available", or a summary alone is not a source text: report that transcription is not
   finished and stop. Provider notes are secondary. Record coverage: `full`, `joined-late`, `left-early` or
   `fragment`, with the estimated missing portion. A genuine verbatim fragment is still a capture; a source with no
   verbatim speech is not.
5. **Speaker, event and corrections.** For a lecture, identify the speaker from the programme slot, the local
   timestamp and the content together, and record `speaker_basis` in plain words; otherwise `speaker: unidentified`.
   For an own lecture, find and link the talk's owning note. Correct garbled names, institutions and terms against
   authoritative evidence and list every correction with its timestamp; an unverifiable name stays as transcribed and
   is flagged.
6. **Write the capture file** [edit] in the folder for its kind, in the format of `capture-file.md`, linking the
   notes {tool:knowledge.suggest-links} returns and then running {tool:knowledge.check-note} on it. For a lecture, a
   faithful account of the argument as delivered, in the speaker's order and attributed, not an evaluation. For a spot
   idea or own lecture, the principal's words lightly cleaned, in order: correct garbles and strip fillers, never
   rewrite, polish, summarize away or reorder the argument. Then every study, dataset, report or person cited, marked
   unverified; then the cleaned transcript with timestamps.
7. **Hand off.** If the home has a reading stream and `notriage` was not given, run that stream's triage on the
   capture. If it has none, run nothing: the report says the capture is filed untriaged. Write no triage entry here.
8. **Record** the capture in this skill's record in `{state}` [record], then report.

## Output

The capture file in `{knowledge}` and a record entry. The report, briefly: kind and how it was decided; speaker and
basis; coverage, stated plainly when partial; links (`{tool:artifact.link}`) to the capture and, when triage ran, its
triage entry and where it routed it, or else that the capture is untriaged and why; for a spot idea, any sentence that
reads like a task or promise, quoted, with no action taken.

## Done means

One capture per recording ID, never a second; the source text is complete or the capture is labelled a fragment
everywhere it appears; the speaker and every correction carry their basis; the record entry exists; triage ran, or
`notriage` was given, or the home has no reading stream. No meeting record, follow-up draft, workspace commitment or
people entry was written.

## Stop and ask

- Meeting or capture is genuinely unclear; several recordings match.
- A task or promise inside a spot idea: quote it back; filing it is the principal's call.
- The speaker cannot be identified from the evidence: write `unidentified` and say so.
