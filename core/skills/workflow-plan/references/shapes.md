# Shapes: what has worked, what fails

Examples to reason from, never templates to copy. The catalogue's `graphs` entries give the files and how far each
was proven.

## A research run, the bar

A serious research run, by about ten seats on two providers under the principal's decisions, has this shape:

- The principal sets the question, the theoretical claim, the design choices, the budget and the stop rules. Each of
  those instructions is a dated record. The agents do the rest.
- Stages, each with its own reviews: problem formulation; planning; design versions, each tested adversarially by a
  critic before the next; the principal's review of the model; qualification runs; the experiment; analysis
  specifications, each read at the same time by methods, theory and claims reviewers and an independent verifier;
  drafting; final assembly; the principal's submission.
- Verification that matters: an independent seat rebuilds every reported outcome from the raw records without the
  producer's code, and every step is in a hash ledger that two verifiers check.
- What goes wrong, and what a plan must do about it:
  - Drift. Each operationalisation can be reviewed and defensible, yet move away from the question. A plan for
    research states the principal's question in the done rule of the analysis and of its inspection, so that an
    inspector checks the work against the question, not only against itself.
  - Errors of claim are caught by a seat other than the one that made them, reading the saved rows or the algebra.
    Inspection is by another seat, on another provider, from the evidence.
  - Pieces meant to follow a draft, started at the same time, check inputs that do not exist yet. A piece reads the
    deliverables it needs, so the graph makes it wait for them.
  - A summary can be wrong in ways that matter. The source governs over any summary.

## Earlier graphs in the catalogue

- `workshop-panel`: written feedback on every submission to a workshop. One assessment per submission found at run time
  (for-each, with a ceiling and a path for none), a second independent reader only when an assessment says unclear,
  one synthesis, a trace check that sends it back while judgements are untraced, and a two-model review panel. It
  ran end to end with stand-in agents only.
- `research-small` and `research-allowance`: a short briefing from two independent searches, one writer and an
  inspection loop; the second shows the allowance exception (one provider doing both, a separate agent inspecting).

## Shapes by kind of task (reason from the task, not from this list)

- A short research-and-writing job: searches that do not depend on each other run in parallel; one writer reads all
  of them; an inspector on another provider checks every claim against the searches; a revise loop of two or three
  rounds.
- A review of an unknown number of submissions: one piece lists them; a for-each assesses each, with a ceiling the
  principal would accept and a path for none; a synthesis; a panel of inspectors on different models.
- A column or op-ed in the principal's voice: verify the facts the argument rests on before any prose; one writer in that voice
  with the verified facts and the outlet's rules; an inspector of facts, citations and length on another provider;
  the principal's own reading is the last check, and the plan never sends it.
- One step: no graph. Say so.

## Shapes that fail

- A line of steps that each name a role and a model and nothing else: no tools, no reads, no done rule.
- The same shape for every task. If a plan for a column looks like a plan for a submission panel, it was copied.
- A plan that names retired seats or a provider that is no longer used. Take the seats from the catalogue.
- An inspector that made what it inspects, or runs on the same provider without the stated exception.
- Drafting before the material that the argument rests on has been read and checked.
- A gap buried in a node's purpose instead of stated in `unmet`.
