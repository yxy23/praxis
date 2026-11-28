# Workflow job interfaces

The workflow engine's verbs, for the planning seat and for whoever runs a job. The implementation is the public
CLI's `job` command (`px job VERB`, which hands its arguments to `core/engine/job.py`); the home's `engine.json` names
the interpreter it runs with. None of them sends anything. Only the principal answers a checkpoint.

| Name | Effect | Inputs | Output |
|---|---|---|---|
| job.catalogue | read | optional words, `--kind`, `--read NAME`, `--rebuild` | what can be planned with: bundles, skills, tools, models with route, account and whether each can run now, standing instructions, earlier graphs |
| job.check | read | a plan (graph JSON) | every problem the engine's checker and the planner's rules find, in words; `px job dry-run` with the same plan says what runs first, in parallel and after, and the time estimate |
| job.show | record | a plan, or a job ID | the checkpoint page the principal would see, written to the home's state |
| job.submit | record | a plan; optional job ID | a new job folder under `{state}/jobs/`, waiting at its checkpoint; no agent started |
| job.plan | record | a request file, or a job ID with `--again`; optional `--model` | the planning seat started on its route (a Claude seat in an Orca terminal); its plan is checked and put at the checkpoint when it finishes |
| job.replan | record | job ID, plan | a new version of a sent-back job's plan, at a new checkpoint |
| job.answer | record | job ID, version, `approve` or `send back WORDS` or `stop` | the principal's answer recorded; principal only |
| job.go | record | job ID | the approved work started or continued in the background |
| job.stop | record | job ID, optional words | the planning seat or the running work stopped, with what stopped and what could not be confirmed |
| job.status | read | optional job ID | where each job stands, in one line |
| job.retry | record | job ID, piece (or `planning`) | one piece whose agent was lost or could not be stopped, started again on the principal's word; with `planning`, a planning attempt whose seat could not be stopped or whose fate is unknown, closed on the principal's word |
| job.unresolved | read | optional `--json` | every workflow or planning execution of the home that is running or not accounted for, from the recorded attempts and their launcher and session receipts (and the earlier engine's job folders); exit 0 when none, 1 when any |

The earlier engine's verbs: `resume` works as `go`; `start`, `hold` and `release` are refused with what replaced
them. See `core/contracts/engine.md` for the rules and `WORKFLOWS.md` at the top of the tree for the setup and a
quick start.
