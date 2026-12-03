# Workflows

A workflow is a bounded job that several agents carry out together: a plan drawn as a graph of pieces of work, one
point where the principal approves the whole plan or sends it back, the pieces done by the seats the plan names, and
an independent inspection before a result is accepted. The engine that runs it is in `core/engine/`, its rules are
in `core/contracts/engine.md`, and its verbs are in `core/tools/job/TOOL.md`. `WORKFLOWS.md` at the top of the
repository is the engine's own setup guide.

Three skills belong to it, all in `core/skills/`: `workflow-plan`, the procedure for breaking a task into a graph,
and `workflow-inspect`, the procedure for one inspection piece, both held (see the status below); and `workflow`, the
command the principal calls from any chat (below).

<!-- ENGINE-COMMANDS: start -->

## How a job runs

1. **A plan.** A plan is one JSON document. Each piece of work names its purpose, its seat (a role, or a new
   combination named for the job), its skills, the tools it is expected to use, its model with the route and account
   it runs on, what it reads, its deliverable with a rule for when it is done, and who inspects it. Pieces can run in
   parallel, once per item of a list, along a named condition, or in a review loop with a round limit. The format is
   the docstring of `core/engine/graph.py`. A plan is written by hand, or by a planning seat following
   `workflow-plan`.
2. **One checkpoint.** Before anything runs, the engine writes one page with the whole plan: a picture of the graph,
   every piece with its seat, model, account, reads, deliverable and inspector, the time estimate, and what the plan
   could not satisfy. The principal answers that version: approve it, send it back with comments (the planning seat
   re-plans and the new version is shown), or stop. Nothing starts before the approval, and no agent may answer for
   the principal.
3. **Running.** Each piece is one agent, started with a brief the engine writes. Agents use every tool they have; the
   engine limits what a piece may change, never what it may use. A piece writes only in its own work folder, sends
   nothing to anyone and never opens a credential file. The home's send guard must be in force on a route before any
   agent starts there.
4. **Acceptance.** Only an inspection's verdict (`accept`, `revise` or `reject`) decides acceptance. A run in which an
   inspection did not accept ends "ended without acceptance" and says which inspection and why.

## Routes

A route is how a piece's agent is started. There are three, and their names are fixed in the code:

- `hermes-opus`: an agent in a Hermes profile the home names. The profile's tool hooks must run the send guard,
  failing closed, and the profile must pass the engine's custody mark to its tools
  (`terminal.client_env_passthrough`).
- `claude-fable`: Claude Code in an Orca terminal, with the profile folder and account the home names.
- `orca-openai`: Codex in an Orca terminal, on the OpenAI account.

The engine reads each agent's model and account from the program's own record, never from what the agent says. A
piece whose record shows another model or account than the plan's has failed.

Custody is cooperative. The engine follows the processes an agent starts by a mark in their environment and by the
work folder. A process that drops the mark and leaves the folder is invisible to it, so a confirmed stop covers only
what the engine could observe. `core/contracts/engine.md` says exactly what each route can claim.

## What a machine needs

- A Python with Burr (the package `apache-burr`). The engine was built and tested with apache-burr 0.43.0 on Python
  3.14; no other version has been tried. `px job` installs nothing.
- `d2`, for the picture on the checkpoint page.
- The programs for the routes the plans use: Hermes for `hermes-opus`; Orca with Claude Code or Codex for the other
  two. A machine that uses one route needs only that route's programs.

## What the home provides

The engine reads the home through one module, `core/engine/home.py`. Everything about one person stays in the home:

- `engine.json`, credential-free, schema `praxis-engine-config-v2`: the interpreter with Burr (`python`), `d2`, the
  send guard (`send_guard`), the accounts (the words for each and the login identity that proves each), each route's
  settings (the Hermes profile and its sign-ins, the Claude profile folder), the Orca workspace, and further bounds
  every brief carries. The template home has one with generic accounts and routes and no send guard, so no agent can
  start until you name your send guard. `WORKFLOWS.md` shows a full example.
- `skills/workflow-plan/data/settings.json`: the planner's standing settings: the planning seat with its role and
  models, the permissions per provider and their scope (`not_for`), the allowance exception, and when the hash
  ledger is used. Each entry gives its source. The template home has an empty one.
- `praxis.yaml`: the `state` handle, the principal's name for briefs, and `skill_names`.
- `tools.yaml`: the `job.*` interfaces, mapped to `px job`. The template home lists them as `fixed-untested`; mark
  each `verified` once it has run on your machine.

Run folders go to `{state}/jobs/<job id>/` and the generated catalogue to `{state}/engine/`. Neither is ever in this
repository. A job folder holds the plan, every checkpoint page and answer, each piece's work and the engine's records
beside it, and `delivery.md` at the end.

## Commands

```sh
px job catalogue                          # what can be planned with, and what can run now (--rebuild to rebuild)
px job check plan.json                    # every problem, in words; fix until clean
px job dry-run plan.json                  # what runs first, in parallel and after; the estimate
px job submit plan.json --id my-job       # a job at its checkpoint; nothing starts
px job show my-job                        # the path of the checkpoint page
px job answer my-job v1 approve           # the principal's answer (or: v1 send back WORDS, or: v1 stop)
px job go my-job                          # the work starts in the background
px job status my-job                      # where it stands
px job stop my-job                        # the principal's stop: every unfinished agent, confirmed ended
px job unresolved                         # read only: anything running or not accounted for, in every job
```

`px job plan request.md --id my-job` starts the planning seat on its route instead; when it finishes, its plan is
checked and put at the checkpoint. After a send back, `px job plan my-job --again` re-plans with the principal's
comments. If the engine's process dies while work runs, `px job go my-job` picks the job up again: an agent still
running is waited for, and an agent whose fate cannot be told is not started again until the principal says
`px job retry my-job PIECE`.

`workflow-plan` stays held: no installation composes it into the doorways, and only the planning seat gets it. From
an installation, `px job plan` binds the seat to that installation's own copy of the skill's source, each file
checked against the installation's manifest; a home's private overlay for the skill, or anything that cannot be
shown, refuses the plan before the seat starts. From a checkout the seat reads the skill where it is. A plan written
by hand needs no seat: `px job check`, `px job submit`, the principal's approval (`px job answer my-job v1 approve`),
then `px job go`.

The principal can also start and steer a job from a chat: in any agent's own chat or in a group, `/workflow plan:
<request>`, then `/workflow approve`, `/workflow send back <words>`, `/workflow stop` or `/workflow status`
(`workflow:` works as well). The agent runs `px job take` and posts exactly what it prints. The command takes only
the principal's own typed message from the agent's own record of the chat, once; a job answers only in the chat it
was started in; ordinary talk is never read as an answer. A session in a terminal may start a plan there, but its
answers stay the principal's own typed `px job answer`. How the Orca connection carries this, and the room doorway,
are in `extensions/orca/README.md`.

Each route runs only the models `engine.json` names for it (`routes.<route>.models`, as the programs name
them); the engine assumes none. Replace `<model id>` in the plan below with one of them.

`px job` runs the engine with the interpreter `engine.json` names. Until you name one, it uses the Python that runs
`px`, which then needs Burr.

## A first plan

A plan with one piece, `plan.json`. Replace the path of the question with the file's absolute path:

```json
{"job": "first-job", "objective": "A one-page note on a question",
 "doorway": "coordinator",
 "planner": {"seat": "coordinator", "model": "<model id>", "planned_at": "2026-11-24T08:00:00+00:00"},
 "plan_review": {"status": "not_available", "note": "a first plan, written by hand"},
 "settings": {"ledger": "off",
              "allowance_exception": {"provider": "anthropic", "reason": "only one provider is set up on this machine"}},
 "materials": {"materials/question.md": "<the absolute path of question.md>"},
 "start": "note",
 "nodes": [{"id": "note", "purpose": "Write a one-page note on the question",
            "seat": "coordinator", "model": "<model id>", "route": "hermes-opus", "account": "work",
            "skills": ["briefing"], "tools": [], "reads": ["materials/question.md"],
            "deliverable": {"name": "note.md", "done": "one page that answers the question"},
            "inspected_by": null, "not_inspected_because": "the principal reads it", "estimate_minutes": 10}],
 "edges": [], "delivers": ["note"], "unmet": []}
```

```sh
px job catalogue --rebuild
px job check plan.json
px job dry-run plan.json
```

On a machine with the template home and no agent program, these were run as written. The catalogue lists the public
skills, the `job.*` tools and the three routes, each "NOT reachable". `check` refuses the plan with two problems, in
words: the piece's model and the planner's model cannot run now, because the Hermes program is missing. `dry-run`
says what would run (one stage, the piece `note`, about ten minutes) and that submitting would still be refused.
`submit` refuses in the same words, so `show` then finds no job. Nothing can be submitted until a route can run: install its programs,
name the send guard and the route's settings in `engine.json`, and run `px job catalogue --rebuild` again.

## Tests

Seven suites run against a made-up home and stand-in programs; they cost nothing and write only under
`PRAXIS_ENGINE_TEST_OUT` (by default a folder in the temporary directory). Run each from `core/engine/tests/`:

```sh
PYTHON -I -B run_tests.py       # the engine with stand-in agents (about ten minutes)
PYTHON -I -B test_routes.py     # the three launchers against stand-in programs
PYTHON -I -B test_job_cli.py    # px job end to end
PYTHON -I -B test_failure_paths.py     # stops, exceptions, materials, identity, with in-memory doubles
PYTHON -I -B test_endings_and_gate.py  # a planning seat's ending, the read-only gate, the OpenAI identity
PYTHON -I -B test_planning_stop.py     # the principal's stop of a planning seat, at every moment
PYTHON -I -B test_hermes_custody.py    # custody of what a Hermes agent's tools start
```

Some of them read the process table, so they fail inside a sandbox that forbids it. The stand-in programs start
with the `python3` on the `PATH`; any Python 3 from 3.9 on starts them, macOS's own among them.

`PYTHON` is the interpreter with Burr. `PRAXIS_TEST_D2` names `d2` when it is not on the `PATH`.

## Status

`workflow-plan` and `workflow-inspect` carry a `RELEASE-HOLD` file, so `px sync` leaves them out of the doorways.
The engine and its commands work without them: a plan can be written by hand, and the planning seat gets
`workflow-plan` from the installation as above. Removing a marker is the owner's decision, apart from any change to
the code.

<!-- ENGINE-COMMANDS: end -->

## What a workflow never does

- It sends nothing: no mail, message, post, upload, submission or calendar change.
- It answers no checkpoint, starts no piece before the principal's approval, and starts no agent again whose fate is
  unknown without the principal's word.
- It deletes no record; what it sets aside is moved.
- It does not widen what a role may do: the role registry in the home still decides which role may use which skill.
