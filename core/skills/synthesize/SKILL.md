---
name: synthesize
description: Use to connect already-read papers to one specific target of the principal's work (a research project or hub, a course, a public piece of writing or a briefing), gated so that no connection is forced.
scope: public
needs:
  tools: [knowledge.search, knowledge.suggest-links, knowledge.check-note]
  memory: []
---

## Purpose

Layer 2 of reading: build the connection between read papers and one target, only where it earns its place. "No
current connection — not forced" is a first-class result and should be the common one. Widening the target set is
not lowering the bar.

## When not to use

- A paper with no reading note: run the reading skill first; never synthesize from a blank.
- Critique of a draft: the council skill. Breadth search: research-survey.

## Inputs

- A target, and either one citekey, a list, or "all relevant read papers".
- The target registry (target types, where each lives, where memos go) in `{skill:data}`. If the home keeps none, ask
  the principal for the target's type, where it lives and where the memo goes.
- The shared frame `{ref:paper-analysis-frames}`; for research targets also the principal's constructs
  `{ref:theory-concepts}`, the only legitimate connection targets for research synthesis.
- Context already loaded by the paper loader, or by a home's own loaders (a course, a programme, a piece of writing), is
  reused, not re-read.

## Procedure

`references/moves.md` holds the gate questions, the moves per target type and the memo rules; `references/rules.md`
keeps the rules word for word.

1. **Resolve the target** across the registry, in registry order, with the same fuzzy matcher as the paper loader.
   No match: ask; never default to a project. A name in two places (a programme with both a teaching note and an
   engagement note): resolve across both and ask which lens if they would produce different work. Read
   the frame (and the constructs for research targets).
2. **Load the target's context first**; it defines what a connection must be load-bearing for. Research: the project
   note (Knowledge, target journal, open decisions, constructs in use) and its hubs (Overview, Core Papers, Debates).
   Course or programme: the course or programme note and any course instructions: cohort, session arc, assessment,
   what is already assigned. Without the arc you cannot say where a paper sits. Column: the outlet's index or series
   arc and the two or three most recent pieces. Book chapter: the chapter file. Briefing: the note's audience,
   decision and date.
3. **Resolve and read the Layer-1 notes.** Build on their on-its-own-terms analysis; do not re-derive it or re-read
   papers unless asked. A paper with no note: say so and offer to run reading.
4. **Gate each paper** with the one question for the target type. A no ends the paper: record "No current connection
   — not forced". No hedged half-connection. Interesting, adjacent or by a known author is not a connection; expect
   most papers to fail most targets.
5. **Build only the moves that apply to the target type**: research moves for research targets (structural
   comparison on relevant rows only, borrow, invert, adversarial sketch only for a genuine foil, positioning);
   teaching moves for courses and programmes (what it lets students do, where in the arc, the case or exercise, what
   is too hard); public-writing moves for articles, chapters and briefings (the one idea, the concrete thing, where it
   lands). Never run a structural comparison against a course or a piece of public writing. Cite the paper's own claims and the
   principal's annotations; never attribute a point a paper does not make to make it teachable or quotable.
6. **Cross-paper synthesis** if several papers passed: themes, agreements, tensions. For research targets also the
   collective gap, a comparison table against the three to five closest papers, and a positioning paragraph; for
   other targets only the themes and which papers to use in which order.
7. **Write the memo** `[edit]` from the synthesis-memo template in `{knowledge}`, its links from {tool:knowledge.suggest-links} and checked
   after with {tool:knowledge.check-note}, carrying only the sections the target
   type produced (no empty headings), saved beside the target's working materials as
   `<date> — Synthesis for <target> (<N> papers).md`. Offer to append a one-line pointer to the target note's
   Knowledge section, append-only. Never write into a reading note.
8. **Hub promotion only on explicit instruction**: propose the specific hub edits (Core Papers row, Connections
   entry, Overview synthesis) and apply them only when the principal says so `[edit]`.

## Output

One synthesis memo beside the target's materials; optionally a pointer line in the target note; hub edits only
when instructed.

## Done means

- Every paper has a gate verdict; each "no" is recorded as "No current connection — not forced".
- Only the target type's moves appear; no empty sections.
- No reading note, hub, project or concept note changed without instruction.

## Stop and ask

- The target matches nothing, or matches two places that would produce different work.
- A named paper has no reading note.
- Any hub edit.
- The principal corrects a forced connection: record the pattern so the gate tightens.
