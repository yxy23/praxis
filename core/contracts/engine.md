# Engine contract

The workflow engine runs a complex task as a graph of pieces of work, after the principal has seen the whole plan
once and approved it. Its code is `core/engine/`; its verbs are `px job` (`core/tools/job/TOOL.md`); the planning
procedure is the skill `workflow-plan`, and one inspection piece follows `workflow-inspect`. Setup and a quick start
are in `WORKFLOWS.md` at the top of the tree.

## The plan is a graph

A plan is one JSON document (the format is the docstring of `core/engine/graph.py`, and, for planners,
`core/skills/workflow-plan/references/graph-format.md`). Each piece of work (a node) names its purpose, its seat (a
role, a bundle from the catalogue, or a new combination named for the job), its skills, the tools it is expected to
use, its model with the route and account it runs on, what it reads, its deliverable with a done rule, and who
inspects it (or why nobody does). Groups run branches at the same time and join; a for-each makes one branch per item
a piece lists at run time; a review panel is a group of inspectors with an accept rule. Edges may carry a named
condition; loops go back with a round limit. The plan says what it could not satisfy (`unmet`).

The checker (`px job check`) refuses a plan that the engine could not run as written and says how to fix each
problem; `px job dry-run` says what runs first, in parallel and after, the time estimate, and how often each piece can
run at most. A plan is made by a planning seat (`px job plan`), by hand, or by any role following `workflow-plan`.
That skill stays held: an installed engine binds the planning seat to the installation's copy of its source, each file
checked against the installation's manifest, and refuses before the seat starts when that cannot be shown.

## One checkpoint

There is no checkpoint node: the whole graph is the one checkpoint. Before anything runs, the engine writes a page
(`checkpoints/v<N>/checkpoint.html`: the picture, every piece with its seat, skills, tools, model and account, reads,
deliverable and inspector, each piece's time limit, the estimate, the unmet list and warnings, who planned and who
revised it) and waits. The principal answers by version: `approve`, `send back` with their words (the planning seat
re-plans and they are shown the new version), or `stop`. An answer counts only for the version shown and still waiting;
any other is refused and kept. Nothing starts before their approval, and no one else may answer for them.

## Running

`px job go` runs the approved graph with Burr: one application for the graph and one per branch. Each piece is one
agent, started on its route with a brief that the engine writes: its purpose, inputs as read-only copies, the
deliverable path, the `result.json` keys that apply, and its bounds.

Agents use every tool they have. The tools a plan names are an expectation, never an allow-list. The engine limits
what a piece may change, never what it may use: it writes only in its own work folder; it sends nothing to anyone (no
mail, message, post, upload, submission or calendar change); it never opens credential files; and it keeps every
further bound the home lists. The home's send guard is in force on every route before any agent starts, and a route
refuses to start without it.

## Three kinds of route

- `hermes-opus`: a Claude model as a Hermes agent, on the Hermes profile and account the home names, with the send guard in
  the profile's hooks and failing closed. Hermes runs the agent's tools in its gateway, which does not have the
  agent's environment, so the route admits a piece only where the profile lists the engine's custody mark in
  `terminal.client_env_passthrough`: Hermes then sends it with the session's creation and puts it in the environment
  of what that session alone starts through its terminal tool, its background processes and its code-execution
  tool. Those three paths were traced in Hermes's source; what its browser tool or an MCP server starts was not
  traced, and the mark is not claimed there. Without the listing the route is not qualified and refuses every start. The
  engine reads, from Hermes's own record of the session's frozen launch policy, whether the session took this
  execution's mark; an execution whose session did not (or whose record cannot be read) has unknown custody: it is
  never closed as finished, never relaunched without the principal's word, and `px job unresolved` counts it, after a retry too.
- `claude-fable`: Claude Code in an Orca terminal the principal can see, on the account the home
  names for it, with the send guard through its settings file. Only when Orca's own status says its app is not
  running is it started directly, and the outcome says so. A status that says neither (the app runs but its runtime
  does not answer, an answer that cannot be read, a time-out, an error) is asked again and then starts nothing.
- `orca-openai`: Codex (an OpenAI model) in an Orca terminal, on the OpenAI account.

The engine reads each agent's model from the program's own record (its session or its stream), never from what the
agent says. Its account has one of three evidence classes, kept in the attestation and the result:

- observed: the program reports an identity (Claude's login, read before and after the run and the same both times;
  for a Hermes run served through its `claude_code` sign-in, the default Claude login, also read before and after;
  for Codex, the account id in its session record), and it matches exactly one account's identity in the home's
  `engine.json`. Overlapping identities there refuse every start until they are made distinct.
- configured association: the program records only a label (a Hermes sign-in, an OpenAI login whose account id the
  home does not name), and the home states which account that label is. It is not an observation. It counts as the
  run's account only where the route says `"accept_configured_association": true`, and the page and the ending say
  so for each piece it applies to.
- not attested: anything else.

Before a Hermes run starts, the sign-in that would serve it is bound to the plan's account in the same way. A piece
whose record attests another model or account than the plan's, or no account, has failed. Launches, stops and
attestations are kept in the piece's records folder, beside its work folder and never in it.

A product's chat bot or group room is not a route: the engine cannot attest its model or account or stop it, so no piece
runs there. A checkpoint is answered only by the principal: by their own `px job answer`, or by their own message
calling the workflow command to a bot, in a group or in the bot's own chat (`px job take`, `extensions/orca/room.py`),
proved from the record of the session running the command, that session tied to the chat by the app's own record,
and carried only for a job started in that bot and chat, which records that
message (chat, message, the time it was delivered, their words) as the answer's evidence. A notice, mail, another
bot's post or an automation's post is never an answer, and in a terminal session an answer stays the principal's own
typed command.

## Acceptance and endings

Only an inspection's verdict decides acceptance. An inspection is a node another node names in `inspected_by`, or a
member of a review panel; its verdict is `accept`, `revise` or `reject` in its `result.json`. A piece that is not an
inspection is told not to give a verdict; if it gives one, the verdict is kept and reported under its own heading
("said by a piece that is not an inspection"), after the true ending, never as the ending. A run in which an
inspection on the path taken did not accept ends "ended without acceptance", naming each inspection, its verdict and
its report, first in the ending and in `delivery.md`. A loop that runs out ends only its branch. A branch lost under
`continue` ends the run "completed with losses", naming it.

## Stopping and recovery

`px job stop` is the principal's stop. It reaches the planning seat, or every unfinished execution of the job, whether
or not a driver is running, and confirms each has ended through its launcher. An agent that cannot be confirmed ended
(still running, or in a state its launcher cannot tell) is recorded as not stopped, and nothing starts for it until it
has ended or the principal says `px job retry`. After the driver's process dies, `px job go` reconciles each unfinished piece: one
shown to be running or finished is waited on, one shown to be gone may start again, and one that cannot be told is
never relaunched without the principal's word; a piece whose stop had begun is closed only when its end is confirmed. A launch,
wait or collection that fails is not taken to mean that nothing started: unless its launcher shows it gone, it is
stopped and confirmed in the same way.

The planning seat's lifecycle is journaled in the job's `planning/` folder: its finisher holds a lock for as long as it
lives, so a lost finisher is seen; `px job go` starts the finisher again without starting the seat twice; a plan that
cannot be read or put at the checkpoint ends the attempt as failed, in words; the principal's stop and the finalisation take turns.
A collected result, ok or failed, closes the attempt only once the seat is confirmed ended; one that cannot be stopped
keeps the attempt open and blocks another. Nothing terminal is written without the finalisation lock: the principal's stop is
written down first and applied by whoever holds the lock; until then it is reported as pending. Their stop stays on
record as theirs (who, when), applied or not, and decides the attempt's ending on every path: a seat that ends after
that stop, even one whose end could not be confirmed when it was applied, ends stopped by the principal and its plan is
never put at the checkpoint. The engine's own stop of the seat is never taken for theirs.

`px job unresolved` answers, reading only, whether any workflow or planning execution of the home is running or not
accounted for, from the recorded attempts and their launcher and session receipts, never from the absence of a driver
process. It looks at each execution through its route's own read-only observer, so it sees what the route sees; a
process table that cannot be read blocks it, and an attempt closed on the principal's word while its stop was not confirmed counts
until its end is shown. The apply procedure uses it as its gate.

## Records

A job is a folder under `{state}/jobs/<job id>/` in the home: the graph and the catalogue it was checked against,
`state.json` (the resume point), `checkpoints/`, `decisions/`, `notices/` (only with a notifier), `results/`, `work/<node>/<key>/attempt-<n>/` (the
agent's `work/` and the engine's `engine/` records), replaced plans, `delivery.md` at the end, and the record:
`record.jsonl`, or, when the plan sets `"ledger": "on"`, a hash ledger in `trace/` (`core/engine/ledger.py`, verified
by `core/engine/check.py`). The ledger is optional, for serious research runs only.

## What is the tree's and what is the home's

The tree holds code, the public skills, examples with role ids and made-up material, and tests against a made-up
home. Everything about one person stays in the home and is read through `core/engine/home.py`, the one module that
reads it:

- `engine.json` (schema `praxis-engine-config-v2`, credential-free): the engine's interpreter, `d2`, the send guard,
  the accounts with the words for each and the login identity that proves each, the route settings (Hermes profile
  and sign-ins, the Claude profile folder), the Orca workspace, further bounds for every brief, any folders of
  earlier runs and graphs the catalogue should count, and the notifier (a command, optional).
- the planner's standing settings, in the `workflow-plan` skill's data folder (`{skill:data}/settings.json`): the
  planning seat and its models, permissions with their scope (`not_for`), the allowance exception, the ledger rule.
- `praxis.yaml`: the state handle, the principal's name for briefs, and `skill_names` for the home's own names of
  public skills.
- generated at run time, never committed: the catalogue at `{state}/engine/catalogue.json`, its copies of earlier
  graphs, and draft pages.

## What the engine never does

It sends nothing, except that it hands a notice (a checkpoint shown, a run ended, a plan not made) to the notifier the
home names, which tells only the chat the job came from; it answers no checkpoint; it starts no piece before the principal's approval; it relaunches no agent whose fate
is unknown without their word; it signals no process that is not the one it recorded at spawn or one that carries the
custody mark it gave that execution's agent (a process that is merely in the work folder is named and left alone); it
copies no material, used or not, before every material has been checked against the files no agent may open; and it
never deletes a record: what it sets aside is moved.

What it can claim about a process that leaves the work folder: it finds such a process only by the custody mark in
the process's environment, which every descendant of the agent inherits through a double fork and a change of
folder (on `claude-fable` and `orca-openai` the agent is started with it; on `hermes-opus` only what the three
traced paths above start gets it from the gateway). A process that has no mark, leaves the work folder and names it
nowhere (one that cleared its environment, one another program started for it, or on `hermes-opus` one started by an
untraced path) is neither owned nor ambiguous: the engine cannot see it, on any route. A confirmed end is therefore a
statement about the processes the engine could observe by mark or by work folder, and says nothing about any other.
The mark is cooperative custody, not containment: a route's qualification covers the paths its probe exercised and
no more, and the decision to use a route is put to the principal with that limit stated.
