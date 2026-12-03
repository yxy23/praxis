# Workflows

| Skill | When | What it produces |
|---|---|---|
| [workflow-plan](core/skills/workflow-plan/SKILL.md), source held | the planning seat breaks a complex task into a graph, or re-plans after a send back | one checked plan at its checkpoint, or a statement that no workflow is needed |
| [workflow-inspect](core/skills/workflow-inspect/SKILL.md), source held | an inspection piece of a job, or a retrospective of a finished run | a report with its verdict in `result.json`, or evidence-linked lessons |

The workflow engine runs a complex task as a graph of pieces of work. The principal sees the whole plan once, on one
page, and approves it or sends it back with their words; only then does any agent start. Agents use every tool they
have; the engine limits what a piece may change, never what it may use. Pieces run on three kinds of route (a Claude model as a
Hermes agent, Claude Code in an Orca terminal, Codex in an Orca terminal), and the engine reads each agent's model and
account from the program's own record. Only an inspection's verdict decides acceptance. A hash ledger is optional, for
serious research runs. The rules are in [the engine contract](core/contracts/engine.md); the verbs are in
[the job interfaces](core/tools/job/TOOL.md).

## What a machine needs

- A Python with Burr (the distribution `apache-burr`). This engine was built and tested with apache-burr 0.43.0
  on Python 3.14.4; no other version has been tried. `px job` runs `core/engine/job.py`, which hands itself to the interpreter the home's `engine.json`
  names, always as `-I -B`. Nothing is installed by `px job`.
- `d2`, for the picture on the checkpoint page.
- The programs for the routes the plans use: Hermes with a profile whose `pre_tool_call` hooks run the home's send
  guard with `fail_closed: true`; Claude Code with a profile folder signed in to the account the home names; Orca
  running, for Claude and Codex pieces; Codex for OpenAI pieces.
- In the home, `engine.json` of schema `praxis-engine-config-v2`, credential-free. A made-up example:

```json
{"schema": "praxis-engine-config-v2",
 "python": "<the engine's Python, with Burr>",
 "d2": "~/.local/bin/d2",
 "send_guard": "<your send guard program>",
 "accounts": {"work": {"words": "on your work account", "provider": "anthropic",
                       "identity": {"email_domain": "work.example"}},
              "personal": {"words": "on your personal account", "provider": "anthropic",
                           "identity": {"email": "you@personal.example", "orgId": "your-org-id"}},
              "openai": {"words": "on your OpenAI account", "provider": "openai"}},
 "routes": {"hermes-opus": {"account": "work", "profile": "<your Hermes profile>", "models": ["<model id>"],
                            "signins": {"anthropic-oauth-1": {"account": "work", "source": "your statement"}}},
            "claude-fable": {"account": "personal", "config_dir": "<the Claude configuration folder of that account>",
                             "models": ["<model id>", "<another>"]},
            "orca-openai": {"account": "openai", "models": ["<model id>"]}},
 "orca": {"workspace": "path:/the/folder/of/your/checkout"},
 "brief_bounds": ["One more bound every brief carries, in words."]}
```

- The planner's standing settings in the `workflow-plan` skill's data folder (`{skill:data}/settings.json`): the
  planning seat with its role and models, permissions per provider with their scope (`not_for`), the allowance
  exception and the ledger rule. Each entry gives its source.
- Run folders go to `{state}/jobs/`, and the generated catalogue to `{state}/engine/`. Neither is ever in the tree.

## Quick start

These are the commands for a made-up job with two notes in parallel and an inspection. A plan is written by hand,
or by the planning seat.

```sh
px job catalogue                          # what can be planned with, and what can run now (--rebuild to rebuild)
px job check plan.json                    # every problem, in words; fix until clean
px job dry-run plan.json                  # what runs first, in parallel and after; the estimate
px job submit plan.json --id my-job       # a job at its checkpoint; nothing starts
px job show my-job                        # the path of the principal's page
px job answer my-job v1 approve           # the principal's answer (or: v1 send back WORDS, or: v1 stop)
px job go my-job                          # the work starts in the background
px job status my-job                      # where it stands
px job stop my-job                        # the principal's stop: every unfinished agent, confirmed ended
px job unresolved                         # read only: anything running or not accounted for, in every job
```

Or let the planning seat plan it: `px job plan request.md --id my-job` starts the seat on its route (a Claude Code seat in
an Orca terminal the principal can see); when it finishes, its plan is checked and put at the checkpoint. The planning
procedure, `workflow-plan`, stays held (its `RELEASE-HOLD`): no installation composes it, and only this seat gets it.
From an installation, `px job plan` binds the seat to that installation's own copy of the skill's source
(`code/core/skills/workflow-plan`), each file checked against the installation's manifest and recorded in the attempt
and its brief; a home's private overlay for the skill, or anything that cannot be shown, refuses the plan before the
seat starts. From a checkout the seat reads the skill where it is. After a send back,
`px job plan my-job --again` re-plans with their words, and they answer the new version. If the driver dies while work
runs, `px job go my-job` picks the job up again: agents still running are waited for, and an agent whose fate cannot
be told is not started again until the principal says `px job retry my-job PIECE`. If the planning seat's finisher is lost,
`px job go my-job` starts it again (never the seat). The earlier engine's verbs: `resume` works as `go`; `start`,
`hold` and `release` say what replaced them.

## Tests

Seven suites, with the engine's interpreter, against a made-up home and fake programs; they cost nothing and write
under `PRAXIS_ENGINE_TEST_OUT` (default `<TMPDIR>/praxis-engine-tests`), never in the tree:

```sh
PYTHON -I -B core/engine/tests/run_tests.py              # the engine with stand-in agents
PYTHON -I -B core/engine/tests/test_routes.py            # the three real launchers against fake programs
PYTHON -I -B core/engine/tests/test_job_cli.py           # px job end to end through the adapter
PYTHON -I -B core/engine/tests/test_failure_paths.py     # stops, exceptions, materials, identity, with in-memory doubles
PYTHON -I -B core/engine/tests/test_endings_and_gate.py  # a planning seat's ending, the read-only gate, the OpenAI identity
PYTHON -I -B core/engine/tests/test_planning_stop.py     # the principal's stop of a planning seat, at every moment
PYTHON -I -B core/engine/tests/test_hermes_custody.py    # custody of what a Hermes agent's tools start
```

`PRAXIS_TEST_D2` names `d2` when it is not on `PATH`. A ledger is verified by `core/engine/ledger.py`, and also by an
independent verifier when `PRAXIS_TRACE_REFERENCE` names one.

## Activation (pending)

`workflow-plan` and `workflow-inspect` keep their `RELEASE-HOLD` markers, which keep them out of discovery. Removing a
marker changes the doorways at the next `px sync`, and that is the principal's decision, made apart from any change
to the code. The proposed allowlist additions, once the principal decides, are `workflow-plan` to the home's planning role
and `workflow-inspect` to its inspection role, in each role's ROLE.md and the role registry. The home's `tools.yaml` maps
the `job.*` interfaces to `px job`; their status follows what has been observed, never what was prepared.
