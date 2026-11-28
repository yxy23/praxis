---
name: reading-resurface
description: Use when the principal has re-read an already-processed paper without adding new annotations and wants the home's reading stream to surface it again; a home without a reading stream gets no signal and is told so.
scope: public
needs:
  tools: [library.search, library.read]
  memory: []
---

## Purpose

Write the signal that puts an already-processed paper back into the home's reading stream. A producer only, and only
where a reader exists: a reading stream of the home's own that reads the library-stream inbox. Without one, write
nothing and say so.

## When not to use

| Situation | Right skill |
|---|---|
| First read of a paper new to the knowledge store | reading |
| Re-read with new annotations in the library | none here (a home's reading stream, if it has one, polls for them) |
| Re-read, no new annotations, want it surfaced | **this skill** |
| No paper note exists yet | reading first; this skill refuses |

## Inputs

- A citekey or a description of the paper ("resurface this paper for me — <citekey>").
- Optionally, the principal's reason for resurfacing it.

## Procedure

1. **Check for the reader.** The home must have a reading stream that reads a library-stream inbox, and this skill's
   private overlay (`{skill:data}` or its private rules) must name that inbox folder. If either is missing, stop
   here and reply that nothing in this home would surface the paper, so no signal was written; give the paper
   note's link if it exists.
2. **Verify the paper note exists** in the paper-notes folder of `{knowledge}` (filename match or `citekey:` in its
   frontmatter). If not, stop and reply: "No paper note found for `<citekey>`. Process it with the reading skill
   first; then this skill keeps it surfaced."
3. **Pull current annotations** with `{tool:library.search}` and `{tool:library.read}`, PDF extraction always on.
   Count the principal's authored annotations (highlights with comments, margin notes, sticky notes); bare
   highlights without a comment do not count. If the item cannot be found, search the supplied title, DOI and author
   in the library and the paper note; if identity still cannot be established, hold the signal and ask for the
   missing identifier. If the library is unreachable, stop and ask the principal to start it.
4. **Write the signal** `[edit]` to that inbox folder in `{knowledge}` as `<slug>.md`, using the template in
   `references/signal.md`: frontmatter with the item key, the paper-note path, today's date, total and
   principal-authored annotation counts, and `resurface_reason`; then title, authors, year and citekey; a one- or
   two-sentence thesis taken from the paper note's argument section; the top three quotes (margin notes with the
   principal's commentary first); and one or two sentences on why it matters now (the principal's reason if given,
   otherwise from the note's Connections). If the note has no principal-authored annotations and no reason was given,
   still write the signal with `force: true`: the explicit request is the signal. A signal for the same paper
   written earlier today is overwritten; last request wins, and the reading stream's idempotency handles routing.
5. **Stop.** Do not regenerate the paper note, do not update the Reading Log, do not touch hubs, projects or
   concepts, and do not write into the reading stream's triage folder.

## Output

One signal file in the inbox the home's reading stream reads, for that stream to route; or, where the home has no
reading stream, no file and a reply saying why.

## Done means

- The home's reading stream and its inbox were confirmed first; without them nothing was written and the reply said
  so.
- The paper note was verified to exist.
- Annotations were pulled fresh with PDF extraction on.
- The signal exists with `resurface_reason` in its frontmatter.
- The paper note and the Reading Log are unchanged.

## Stop and ask

- The home has no reading stream, or no inbox folder is named for it: say so; write nothing.
- No paper note exists (route to the reading skill).
- The library item's identity cannot be established.
- The library is unreachable.
