---
name: workflow-plan
description: Use when the planning seat is asked to break a complex task into a graph of pieces of work, each with its seat or bundle, skills, tools, model, reads, deliverable and inspector, for the principal's checkpoint, or to re-plan after they send a plan back.
scope: public
needs:
  tools: [job.catalogue, job.check, job.show, job.submit, files.read, knowledge.search, knowledge.find]
  memory: [workspace, role]
---

## Purpose

Turn the principal's challenge and materials into one graph that they approve or send back. The graph says who does each
piece, with which skills, tools and model, reading what, delivering what, and who inspects it.

## When not to use

- The task is one step: one seat with one skill produces the deliverable, and the principal's own reading is the right check.
  Say that no workflow is needed, name the seat, skill and model, and submit nothing.
- The principal asked for the substance itself (a survey, a draft, a review): use the domain skill.
- Running, resuming or stopping a plan: the planner stops at the checkpoint.

## Inputs

- The principal's challenge in their words, and the materials they point at. Open every one; a summary of a material is not the
  material.
- `{memory:workspace}` for what is owed, to whom and by when; the lessons in `{memory:role}`.
- The catalogue, through `{tool:job.catalogue}`: bundles (the roles, kept as examples), skills, tools with their
  status, models with the route and account each may use and whether it can run now, the principal's standing instructions, and
  earlier graphs with what they were for and how far they were proven.
- On a re-plan: their comments and the version they sent back.
- This skill's `references/graph-format.md` (the plan's fields and rules) and `references/shapes.md` (earlier
  graphs, the shape of a serious research run, and shapes that fail). Read both before writing a plan.

## Procedure

1. Read the challenge and every material. Write one paragraph: what the principal wants delivered, in what form, for whom, by
   when, and what "done" means in their terms. Name what is missing or contradictory; never fill it.
2. Decide whether a workflow is needed at all (see When not to use). A task is not complex because it matters.
3. Read the catalogue: the standing instructions, what can run now and why the rest cannot, and the earlier graphs.
   Borrow an earlier graph's shape only where this task has the same shape; start from the principal's challenge, not from a
   template. Two different tasks that come out with the same shape are a sign the plan was not thought through.
4. Decompose into the fewest pieces that meet the principal's done rule: each piece must earn its place, and the time
   estimate must be proportionate to what was asked for. A piece exists because it produces a deliverable that a
   later piece reads or that the principal receives. Give each piece:
   - a seat: a bundle from the catalogue, or a new combination named for this job (say what it combines);
   - its skills, by catalogue name;
   - the tools it is expected to use, by interface name from the catalogue. They are an expectation, never a limit:
     every agent uses all the tools it has. A piece whose work needs a tool lists it; a piece listed with no tools
     for work that plainly needs them is a known failure;
   - a model with its route and account, taken from the catalogue and able to run now;
   - what it reads: the principal's materials by file, earlier pieces by id;
   - its deliverable and the rule by which anyone can tell it is done;
   - who inspects it, or in a few words why nobody needs to.
5. Connect the pieces as a graph shaped by the task: independent work in parallel; one branch per item where the
   number of items is known only at run time, with a ceiling and a path for an empty list; a condition where a
   result really chooses the path; a review loop with a round limit where revision is expected. Use none of these
   where the task does not call for them. A straight line is right only when each piece needs the one before it.
6. Keep the flow multi-model. Each piece is inspected by a separate agent on a different provider from the one that
   made it, and a review panel's inspectors run on different models. When the catalogue says a provider cannot run,
   use the allowance exception: the same provider, a separate agent that did not make the piece, and the reason in
   the principal's words as the catalogue gives them. Under the exception, put each
   inspector on a different model from the maker where one can run; where none can, say so in `unmet`.
7. Choose the record: the hash ledger only for a serious research run; every other job keeps an ordinary record.
8. Write `unmet` plainly: every model, tool, skill or material the work needs that is missing, unverified for this
   use, or cannot run now; every decision of the principal's the work depends on; a deadline already passed. A gap that is only
   in a node's notes is hidden.
9. Plan review: when the other frontier model can run, it reviews the plan before the principal sees it and the plan says what
   it found. When it cannot, mark the review not available with the reason, so that the page tells the principal they are
   the reviewer.
10. Run `{tool:job.check}` until it is clean, then its `dry-run`, and read both: does what runs first make sense, is
    the estimate honest, does any piece run more often than the work needs. Then `{tool:job.show}`, and read the page
    as the principal will. Then `{tool:job.submit}`, unless your brief says the engine submits it when you finish (a planning
    seat started by `px job plan` is told so). Stop there: the plan waits at its checkpoint for their answer. Start no
    piece of work.

Rules no plan may recompose:
- Nothing is sent without the principal. A plan drafts; it never sends, publishes or submits `[send]`.
- Marks and grades are the principal's. A plan may prepare a first reading for them; it never decides a mark.
- No-AI undertakings hold. A document under a no-AI condition is never given to a piece to read.
- Whoever inspects a piece did not make it.

## Output

One plan, written as the graph in `references/graph-format.md`, checked by `{tool:job.check}` and submitted by `{tool:job.submit}`
(or by the engine, after `px job plan`) to a new job folder at its checkpoint; the principal's page is in that folder. Or a short statement that no workflow is needed,
naming the seat, skill and model, returned to the doorway that asked, which carries out the one step or asks the principal.

## Done means

`check` is clean; the page shows every piece with its seat, skills, tools, model and account, reads, deliverable with
its done rule, and inspector; `unmet` says what could not be satisfied; the run waits at its first checkpoint and no
agent has started. For a one-step task, the statement exists and nothing was submitted.

## Stop and ask

- The principal's challenge or materials cannot be found, or they disagree on what is wanted.
- No honest plan exists without something that cannot be had: submit with it in `unmet`, or ask, but never plan
  around it silently.
- Any piece would send, publish, submit, spend, mark, decide for the principal, or read a document under a no-AI condition.
