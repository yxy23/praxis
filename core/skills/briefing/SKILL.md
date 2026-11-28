---
name: briefing
description: Use when several source documents, emails or files must be read together and turned into one brief the principal can act on without returning to the raw material (an evaluation, meeting, task force or talk).
scope: public
aliases: [brief]
needs:
  tools: [mail.read, knowledge.search, artifact.link]
  capabilities: [knowledge-graph]
  memory: [workspace]
---

## Purpose

Turn every source on one subject into a single brief that supports a named decision or action. Synthesize; do not
transcribe.

## When not to use

- One short email or a simple status question: answer it directly.
- A promotion or tenure letter itself: not this skill; brief here, then hand to the home's own letter skill if it has
  one.
- Reviewing a manuscript in depth: not this skill (paper-feedback, or a home's own editorial skill if it has one).

## Inputs

- **Subject**: who or what the brief is about.
- **Task**: the decision or action it supports.
- **Type**: evaluation, meeting, task force or talk.
- **Deadline** and **audience** (who receives the output).
- The source materials, kept in the subject's existing owning folder.

Ask for any of the first four that the request and context do not settle.

## Procedure

1. **Locate the owning folder.** Source materials stay with the subject's existing project, meeting or programme
   folder. Only when no owner exists, use a subject folder under `{out:briefings}`. Never copy source PDFs into
   `{knowledge}`. Move stray downloads into the owning folder before starting.
2. **Inventory everything.** List every provided and referenced item: files, emails, links. A web-link wrapper is
   not the paper it points to; fetch and verify the actual file.
3. **Read every accessible source in full.** Read the files directly and the emails through `{tool:mail.read}`.
   Never brief from memory or prior knowledge alone. For each source note what it is, the three to five facts or
   claims that matter for the task, and what is ambiguous, missing or contradicted elsewhere. If a required source
   cannot be read, the brief is explicitly partial and names the gap; never invent its contents.
4. **Pull what is already known.** Run two searches on the subject: a structural search over linked notes
   and a semantic search on the subject plus a one-line statement of the task (`{tool:knowledge.search}`). From the
   union, surface prior briefs on the same subject, person or institution; concepts the subject touches; context
   entries for everyone named in the sources; and active projects that intersect it.
   - Items both searches return carry most confidence; lead with them.
   - Items only the semantic search returns may hold the principal's own thinking under other words; check them.
   - A named person with no context entry is a finding: say "no prior context on this person".
   - Read each match and work its substance into the brief. Listing connections is not the point.
   - If both searches return nothing, say the subject is new. A first encounter is a fact worth stating.
5. **Choose the structure by type.**
   - Evaluation: the structure the home's letter skill expects, if it has one; otherwise the record against the
     standard, the evidence, the open questions and the recommended position.
   - Meeting: background, key parties, open questions, the principal's position, desired outcome.
   - Task force: context, what is being decided, the principal's stake, evidence base, recommended position.
   - Talk: audience, what they know, what they need to leave with, key ideas, what to avoid.
6. **Write the brief.**
   - Every section has a clear heading, and its conclusion comes first, with the evidence after it. This is a
     decision tool, not a report.
   - Conflicts and ambiguity across sources get their own section, **Unresolved**. Never resolve one silently.
   - Quantify where possible: citation counts, dates, rankings, amounts.
   - When assessing a publication record, check it against the journal list the home names, if it keeps one.
   - Keep direct links to every source and state material uncertainty.
   - End with **Recommended action**: one or two specific sentences.
   - Record the provenance: type, subtype, subject, task, deadline, status, submit-to, source folder, created date.
7. **Save it** [draft]. One brief per subject, as self-contained HTML unless the principal asks for another format, beside
   the owning work or under the matching type folder in `{out:briefings}`. If a canonical brief already exists,
   keep its prior version before replacing it. Extraction notes and intermediate evidence stay out of the
   principal's folder.
8. **Index it** [record]. Add the brief to the active-briefs index in `{state}/briefing/active-briefs.md`. The brief
   itself never goes into `{knowledge}`; only what lasts (a person, an event, a decision or commitment, a precedent)
   goes there, as one dated line in the owning note, by the home's own tests for what lasts if it keeps them; otherwise only those four kinds, each stated in a source.

## Output

One brief per subject at `{out:briefings}/<type>/<subject>` or beside the owning work, linked with
`{tool:artifact.link}`; one new row in the active-briefs index in `{state}`; nothing else in `{knowledge}` except the
lasting lines.

## Done means

- Every source in the inventory was read, or is named as unreadable in a partial brief.
- Each section leads with its conclusion; the Unresolved section exists when sources disagree or are silent.
- Provenance fields are complete: type, deadline, submit-to, source folder.
- The source materials are in the owning folder and the brief is in its folder, both verified on disk.
- The index lists the brief.

## Stop and ask

- The subject, task, type or deadline cannot be settled from the request and context.
- Two plausible owning folders exist and the choice matters.
- A required source is behind access the agent does not have, and the brief would be misleading without it.
