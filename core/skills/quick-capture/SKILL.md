---
name: quick-capture
description: Use when the principal states an idea, an observation or a connection in conversation and wants it kept ("new idea", "capture this", "add this to my notes"), to file it word for word as one new linked note in the knowledge store's quick-capture folder.
scope: public
needs:
  tools: [knowledge.suggest-links, knowledge.check-note, artifact.link]
  memory: []
---

## Purpose

Any role can take a new idea from the principal and land it in `{knowledge}` the moment it is said, in their own
words and linked to the notes it touches, where a home's reading stream, if it has one, can triage it. This skill
routes nothing. One new note; nothing else changes.

## When not to use

- The idea was recorded as a voice memo or a lecture: use capture.
- It is a reading, an article or someone else's argument: not this skill (the reading skill for a paper; a home's
  reading stream, if it has one).
- It belongs in an existing note the principal names: that is an edit to that note, not a capture.

## Inputs

- The principal's words, exactly as they gave them in the conversation.
- Optional: a short title they give; otherwise a few of their own words.

## Procedure

1. **Is it an idea?** If it reads as a task, a promise or a commitment ("I will send...", "remind me to..."), quote
   it back and take no action; that belongs to whoever tracks their commitments.
2. **Keep their words exactly**: no paraphrase, no polishing, no reordering, no added claims. Correct only an obvious
   typing slip, and say which.
3. **Find the links.** Run `{tool:knowledge.suggest-links}` on their words, which returns the notes they name, share words
   with or are nearest in meaning. Keep the notes the idea names and the related notes whose reason fits (concepts,
   hubs, projects, people, papers); drop the rest. Use each wikilink exactly as the tool gives it. If nothing relates,
   stop and ask.
4. **Write one new note** [edit] at `{knowledge}` `inbox/quick/<YYYY-MM-DD> — <short title>.md`, in the format of
   the capture skill's capture file (`references/note-format.md`). If that name exists, add ` (2)`.
5. **Check it.** Run `{tool:knowledge.check-note}` on the new file. Every link must resolve and the frontmatter must be
   sound; fix the note until it does, using the nearest notes the tool names.
6. **Report** the note's link from `{tool:artifact.link}` and the notes it links to. This skill does not route it into
   concepts, hubs or projects: say that the note waits for the home's reading stream if the home has one, and
   otherwise stays unrouted where it was filed.

Throughout:

- **Never edit another note.** Links go out from the new note only.
- **Never invent a link.** Only notes the tool returned.

## Output

One new note in the quick-capture folder of `{knowledge}`, and a short report with its link and the notes it links to.

## Done means

- The note holds their words exactly as given, with the frontmatter in `references/note-format.md`.
- `{tool:knowledge.check-note}` reports it sound, and every link came from `{tool:knowledge.suggest-links}`.
- No other note in `{knowledge}` changed.

## Stop and ask

- The words read as a task or a promise: quote them and take no action.
- No existing note relates to the idea.
- It is unclear which words are the idea and which are conversation around it.
