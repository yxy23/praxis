# The plan: one graph, written as JSON

The engine reads exactly this. `{tool:job.check}` checks it (`px job check`) and works out what runs when
(`px job dry-run`), `{tool:job.show}` renders the principal's page (`px job show`) and `{tool:job.submit}` places it at the
checkpoint (`px job submit`). Every value marked "from the catalogue" is looked up with `{tool:job.catalogue}`
(`px job catalogue`), never written from memory.

## Top level

- `job`: a short lower-case name. `objective`: one sentence the principal would recognise as their task. `doorway`: the seat
  that receives the checkpoint (the one they asked through).
- `planner`: `{"seat": "<the planning seat>", "model": <from the catalogue>, "planned_at": <ISO time>}`, the model this plan was
  made on and when it was finished. The page says both near its top. `submit` adds the time of submission when
  `planned_at` is left out.
- `plan_review`: `{"status": "reviewed", "model": <the other frontier model>, "note": what it found}` or
  `{"status": "not_available", "note": why}`. A reviewer runs on a different provider from the planner. The page
  prints the note inside "Not reviewed by the other frontier model (…), so you are its reviewer", so the note gives
  only the reason, for example "no run on its provider is permitted at present".
- `settings`: `ledger` (`"on"` only for a serious research run, else `"off"`); `deadline_seconds` per piece
  (default 1800, at most a day); `failure_policy`: for every group, `"continue"` (the others go on without a lost
  branch) or `"stop"`; `allowance_exception`: `null`, or `{"provider": <the provider that does both work and
  inspection>, "reason": the principal's reason in words}`.
- `start`: the first node or group. `delivers`: the node ids whose deliverables the principal receives at the end.
- `unmet`: a list of plain sentences, one per thing the plan could not satisfy. Empty only when nothing is unmet.
- `materials`: `{"materials/<file>": "<the file's full path>"}` for each of the principal's files a piece reads. `submit`
  copies each into the run, so the run works from a copy and the original is never changed. Only single files that
  exist now can be materials. Items that arrive after the plan is submitted (submissions still coming in) are
  listed at run time by the piece a for-each reads, from the folder named in its purpose, with each file's hash;
  say in `unmet` that the run reads that folder live.

## A node: one piece of work

`id` (lower_snake_case, unique), `purpose` (one line), `seat` (a bundle's seat name, or a new combination's plain
name), `model`, `route`, `account` (all three from the catalogue: the route and account must be one of the model's
`runs_on` entries that can run now), `skills` (catalogue names), `tools` (catalogue interface names; expected, never
a limit), `reads` (material names and earlier node or group ids), `deliverable` `{"name": a plain file name,
"done": the rule}`, `inspected_by` (a node id, a review panel's id, or `null`), `not_inspected_because` (words,
when nobody inspects it and it inspects nothing), `estimate_minutes`, and optionally `deadline_seconds`,
`choices` (two or more outcome names, when its result picks a path) and `advisory` (below).

A piece is one agent that works by itself and writes only in its work folder. A skill whose frontmatter declares
`needs.capabilities: [parallel-agents]` has other agents do its work, so it is refused as a piece's skill: put those
agents in the plan as pieces of their own, or give the piece a bounded instruction in its purpose and no such skill.

Names. A seat is 1 to 100 characters: the first a letter or digit of any script, then letters, digits and combining
marks of any script, spaces and `,:&+'()._-`. A deliverable's name is the same with only spaces and `._-` as marks.
Neither may hold `..`, a folder, a wildcard or a control character, so names in any script are fine and one holding a folder (`a/b`) is not.
Skills keep their catalogue names (Latin letters, digits, `._-`).

## Inspections and verdicts

- An inspection is a node that another node names in `inspected_by`, or a review panel. A node that inspects
  another must read it, and a node whose verdict a condition or a panel reads must give one (accept, revise or
  reject); its done rule should say so.
- Every inspection's verdict must be read by a condition on an edge from it (`accepted`, `not_accepted`, or
  `verdict` with `is`), or the inspection must be marked `"advisory": true` (on the node, or on the panel's group):
  its verdict is then reported to the principal and not acted on. Without either, the plan is refused, because a rejection
  would change nothing. `advisory` on a place whose verdict a condition reads, or on anything that is not an
  inspection, is refused; its only value is `true`.
- Only a declared inspection's verdict may be read. A condition that reads the verdict of a node nobody names in
  `inspected_by` (and that is not a panel member) is refused. Fix: name it in `inspected_by` on the piece it
  judges, or, if it judges no piece of the plan, give it `choices` and read its `choice`.
- A piece has one `inspected_by`. A second check of the same piece (a trace check before a panel, say) is declared
  by making the check the piece's `inspected_by`; a review panel is an inspection by being a panel.
- Whatever the plan does with a verdict, a run in which an inspection on the path taken did not accept ends "ended
  without acceptance", naming each one, its verdict and its report, first in the ending and first in the delivery
  report. A node that is no inspection but answers with a verdict other than accept is named the same way, and so
  is an earlier rejection when an empty list ends the run with nothing to do.

## Groups

- Parallel work: `{"id", "purpose", "branches": [node, node, ...]}`. A branch may be a short sequence, written as a
  list of node ids, with its own edges inside it. Everything in the group finishes before anything after it starts.
- A review panel: the same with `"accept_rule": "all" | "majority" | "any" | n`. Two or more inspectors, one node
  each, each on a different model. A lost inspector is not a rejection: the panel halts for the principal.
- One branch per item found at run time: `{"id", "purpose", "for_each": {"from": a node outside any group whose
  result lists the items, "item": "submission", "max_items": n (at most 500), "at_once": n, "if_none": a place or
  "deliver"}, "branch": node or [nodes]}`. Give `if_none` so that an empty list has a path.

## Edges, conditions and loops

- `{"from", "to"}` means then. `{"from", "to", "when": <condition>}` holds only if the condition does; edges from
  one place are tried in order, and the one without `when` (otherwise) comes last. Written out:
  `{"from": "assess", "to": "second_read", "when": "choice", "is": "unclear"}`, then `{"from": "assess", "to": "synthesize"}`.
- Conditions are named, never written as expressions: `accepted`, `not_accepted` (a node's verdict, or a panel by
  its rule), `verdict` with `"is": "accept" | "revise" | "reject"`, `choice` with `"is"`: one of the node's
  `choices`, `more_needed` (the node or a branch asked for more).
- A loop is a back edge with a condition plus an entry in `loops`: `{"id", "from", "to", "max_rounds": n}`; above
  10 rounds it needs `"reason"` in words. `max_rounds` counts rounds of the target, not returns: 3 means the work
  can be sent back at most twice. A loop must go back along a path the plan runs forward: its `from` lies on a
  forward path from its `to`, or is its `to`. Two pieces that each loop to the other are refused. Two loops with
  different targets either nest or stay apart; loops that cross are refused.
- When a loop runs out: the run goes on along the next edge from that place (the otherwise edge), if there is one.
  With none, a loop between places ends the run there, and the principal receives the work as it stands, named as not
  accepted. A loop inside a branch (or a for-each item's branch) ends only that branch; the other branches and the
  run go on after the group. The page quotes the driver's own words for each loop. If the work should not go on
  unaccepted, make the place after it a review that reads the verdict, or say in `unmet` that the principal decides.
- One inspector may inspect several pieces, provided it reads each. A piece inside a loop may read a piece that
  comes after it (its inspector), to answer the previous round's defects; the page marks that read "from the
  previous round, if any".
- A place where the run can stop must have delivered something by then.

## The principal's answer

The page gives the exact commands that answer it, with the engine that will run it: approve, send back with
their words, or stop; after an approval, go starts the work, and the stop command stops it at any time (once they
have approved, answering stop does the same). The plan never answers for them.

## Before submitting

`check` must be clean. Read its notes: an unverified skill or tool goes onto the page as a warning, which is right;
anything the work needs that cannot be had belongs in `unmet` in your own words as well. `dry-run` shows stage by
stage what runs first, what runs at the same time and what follows, how often each piece can run at most, and the
time estimate. `show` renders the page the principal will read. `submit` places the plan at its checkpoint, on the engine itself with the
real launchers in place, and starts nothing: only the principal's approval and a go start agents.
