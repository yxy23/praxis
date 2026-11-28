---
name: council
description: Use to have a panel of up to five independent critics, each with an explicit lens, review a substantial target (a paper, plan, decision or grant) and then integrate their reviews in a separate synthesis pass.
scope: public
needs:
  tools: []
  capabilities: [parallel-agents]
  memory: [ledgers]
---

## Purpose

Surface what one general critic would miss by giving each critic an explicit lens, keeping every critic blind to
the others, and weighing their raw outputs in a separate synthesis. Single round; at most five critics.

## When not to use

- A final go/no-go on the principal's own manuscript: use the submission-audit skill (it may take a council as one
  input).
- Synthesizing read literature into a project: use the synthesize skill.
- Only the paper panel exists. Plan, decision and grant panels have no critics yet; they need an explicit panel.

## Inputs

- **Target**: a file, or inline content. A short target (under about 500 characters) is still reviewed when the
  council is asked for explicitly; note the limited evidence and proceed.
- **Type**: paper, plan, decision or grant. Inferred from the request ("paper", "manuscript", "submission",
  "referee", "R&R", "revision" mean paper); ask one line only if the choice would materially change the review.
- **Panel**: explicit names, or the type's default. Paper default: academic-editor, harsh-referee, methodologist
  (personas in `references/critics/`).
- **N**: default from the panel, maximum five.
- Options: `quiet` (synthesis only); `yes` (omit the selection display).

## Procedure

Read `references/synthesis.md` before step 6 and `references/rules.md` for the rules kept word for word.

1. **Resolve.** Settle target, type, panel and N. If N is above five, refuse: "Hard cap is 5; pick a tighter
   panel." Never truncate silently. Make a run identifier from a short target slug and today's date. If the target
   is inline, write it verbatim to a scratch file so every critic reads the target from a path.
2. **Check every persona exists.** If any critic persona is missing, abort and name the missing file(s). No
   silent fallback to a general-purpose critic: the panel asked for cannot be honoured and the synthesis would be
   miscalibrated.
3. **Show the selection** (target, panel, N, output form) unless `yes`. An explicit council request already
   authorizes the resolved panel within the cap; do not ask again.
4. **Run the critics.** Have N independent critics review the target, each with its own persona; none may see
   another's identity, intent or output, and none may know it is part of a panel. Each reads the target on its own
   terms (its rhetorical moves and its methodological moves) and returns raw output in its persona's shape.
   Exactly one critic seat runs on a different model family from the rest; for the paper panel that seat is
   harsh-referee, and for an explicit panel the last-named critic unless the principal names another. Where
   parallel independent agents are not available, run the critics in turn, each in a fresh context that holds only
   its persona and the target, and record in the output that independence was by fresh context only.
5. **Collect raw outputs.** Do not edit, smooth or summarize them, and do not synthesize while collecting. One
   attempt per critic: if any critic fails, times out or returns an unusable review, do not run the synthesis on a
   partial set. Report "Council partial: K of N critics returned", name the failures, and show every critic that
   did succeed. A full panel needs a new run, and that is the principal's call.
6. **Synthesize in a separate, fresh pass.** The synthesis reads each critic's raw output as data to weigh, plus
   the original target in full; it never continues the critics' conversations. Use the paper template in
   `references/synthesis.md`: never majority-vote or average; findings two or more critics reached independently
   are the strongest signals; apply the real-threat filter, demoting hypothetical concerns to optional with the
   basis stated. If the synthesis fails, emit the raw critic outputs without it and flag that.
7. **Emit.** Show the synthesis, then (unless `quiet`) the raw critic outputs in a collapsed block so any synthesis
   claim can be checked against its source critic.
8. **Persist.** When the target was a file, write `<target folder>/<date> — Council review (synthesis).md`: a header
   (target, date, panel, and the model family each seat actually ran on), the synthesis, a rule, then
   `## Raw critic outputs` with each critic as `### <name>`. If the name exists, add a time suffix; never overwrite
   `[edit]`. If the folder is read-only or the write fails, save to scratch and say so in one line. Inline targets
   are not saved.
9. **Log.** Append one row to the council ledger in `{memory:ledgers}`: timestamp, run identifier, target source,
   panel, N, critic model families in panel order, synthesis model family, verdict, wall time.

## Output

The synthesis (referee recommendation, contribution strength, required and optional revisions, per-critic
verdicts, disagreements) in the conversation, the raw critics beneath it, the saved review file beside a file
target, and one ledger row.

## Done means

- Every critic ran blind to the others; the synthesis ran in its own pass on the full, unedited outputs.
- The saved file exists beside the target (or the fallback path was stated), and nothing was overwritten.
- A partial panel is reported as partial, with no synthesis.
- The ledger has the row.

## Stop and ask

- No target given: "What should the panel review? Pass a file or paste content."
- A panel type with no default critics and no explicit panel.
- Whether to rerun after a partial panel.
- Routing more than one critic seat to the second model family, or none, departs from a standing rule: ask first.
