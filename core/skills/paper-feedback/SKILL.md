---
name: paper-feedback
description: Use to prepare a pre-read briefing (reading guide) for a manuscript the principal has been asked to review, comment on or possibly co-author, before deciding whether to engage.
scope: public
needs:
  tools: [artifact.link]
  memory: [workspace]
---

## Purpose

Give the principal, before engagement is decided, a structured guide to someone else's manuscript: what it argues,
whether to engage, what to say, what to read, and whether co-authorship makes sense.

## When not to use

- Papers for the research library: use the reading skill. Manuscripts here never enter the reference library or
  the paper notes.
- The principal's own manuscripts: their home is the papers folder and the paper loader.
- Editorial decisions or referee reports: not this skill (a home's own editorial skills, if it has them).

## Inputs

- The review folder `{out:reviews}` (paper-feedback area). Every manuscript not yet in its own subfolder is
  processed; several may be queued and handled in one run.
- The paper-feedback hub in `{knowledge}` (its current load matters for the engage call).
- The shared on-its-own-terms analysis frame `{ref:paper-analysis-frames}`.
- The general voice rules (the home's writing skill, if it has one).

## Procedure

Read `references/guide-template.md` before step 4 and `references/rules.md` for the rules kept word for word.

1. **Scan** the review folder and classify each entry: a manuscript with no subfolder is new; a working note
   paired with a manuscript stem and no subfolder is legacy to migrate with it; a subfolder with a manuscript but
   no guide is processed; a subfolder with a guide is skipped unless a second version is asked for.
2. **File** `[edit]`. The stem is the manuscript filename without its `_v<N>` suffix. Create `<stem>/`, move the
   manuscript in, and move any legacy working note in intact. Never delete or modify a pre-existing working note.
3. **Read the paper, then read it on its own terms.**
   - If the principal has already annotated the manuscript, recover those notes first with the pdf-annotations
     skill and build the guide around them.
   - Read the manuscript directly, in page ranges for long files (the first twenty pages first: abstract,
     introduction, framework, early results; then targeted later pages).
   - Apply the frame: the rhetorical layer (terministic screen; representative anecdote; pentad and driving ratio;
     contribution moves, and whether the gap is real or manufactured; identification) and the matching
     methodological branch (quantitative: identification and threats; qualitative: logical construction, evidence
     chain, discourse; conceptual: argument architecture, theoretical move, boundary conditions). This read fills
     the summary and sharpens the comments before any judgement about engaging.
4. **Write `reading-guide.md`** in the subfolder, following the template exactly: summary; engage or decline with
   cost, benefit and calibration against the hub's current load; possible comments, each concrete and cited to a
   page or section; a reading road map with a total-hours estimate; the co-author section, defaulting to no. Never
   overwrite an existing guide: write `reading-guide-v2.md`. Never recommend engaging without explicit cost and
   benefit reasoning. Leave unknown frontmatter (affiliations, received date) blank rather than guessing.
5. **Voice.** Apply the home's general voice rules if it has them, and in every case the rules for the guide in
   `references/rules.md`: no em-dash between
   independent clauses, no padded openers, not sycophantic, concrete, cool on contested topics, no mirror negation
   as two sentences.
6. **Update the hub** `[edit]`. Check for an existing row first. If one exists, point its working-file column at the
   subfolder; if not, add a row with status "Pre-read drafted — awaiting the principal's call". Touch no other note.
7. **Report** one line per paper: `<stem> — recommend engage | decline | depends`, flagging anything that needs the
   principal before the hub row makes sense (missing author information, an unclear request).

## Output

Per paper: `<stem>/` in the review folder holding the manuscript, `reading-guide.md` and any migrated working
note; an updated hub row; a one-line report.

## Done means

- Subfolder named by stem; manuscript and any legacy note moved in.
- The guide has all five sections; the recommendation is explicit, not hedged; the road map has an hours
  estimate; the co-author section defaults to no unless its conditions are met.
- The hub row is updated or added, with no duplicate; no other knowledge note touched.
- Promised feedback stays active until delivered or explicitly withdrawn; a completed intake or tracker check is
  not delivery.

## Stop and ask

- Author or request is unclear enough that the hub row would be misleading.
- The paper is formal-model heavy and extraction garbles tables or equations: flag it and propose adding it to the
  reference library so the reading skill can run instead.
- The principal overrides the recommendation: record the override as signal for this skill.
