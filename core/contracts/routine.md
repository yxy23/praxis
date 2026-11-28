# Routine contract

A routine is a skill, a cadence and a rule for what counts as finished. It contains no procedure.

`<home>/routines/<name>.yaml`:

    name: weekly-reading
    role: coordinator
    skill: reading-resurface       # any skill the role holds, public or private
    cadence: "Mon 08:30"
    timezone: America/Chicago
    effect_ceiling: draft          # the most a routine may do: read, record, draft, or edit where that edit is the
                                   # skill's stated output (see tool.md); never send
    outputs: ["{out:briefings}/reading/Weekly reading.html"]
    delivery: artifact.link        # the tool that proves the output reached where it is meant to go; or none
    overlap: never

## Occurrences and their record

Each scheduled time is one occurrence, named by routine, date, time and timezone. The routine writes exactly one
record per occurrence, at the end of the work:

    {state}/open/routines/<name>/<occurrence>.json
      occurrence, host, runner in effect (program, provider, model), started, ended
      outcome: succeeded | skipped | partial | failed | unknown
      outputs: each with its hash
      delivery: the evidence that delivery happened, or why it did not

- `succeeded`: outputs exist with the recorded hashes and delivery evidence is present.
- `partial`: the work was done and something after it was not, for example an output written and not delivered.
- `skipped`: a stated precondition said there was nothing to do.
- `unknown`: it started and no record followed. Core reports it; nothing restarts it.

A record counts only for its own occurrence. An old file, or a launcher that exited, proves nothing.

## One owner

`<home>/routines/OWNERS.yaml` names, for each routine, the one machine and connection that runs it. A runner checks
that it is the owner before it starts. Changing the owner is two recorded steps in order: the old owner is marked
settled, which requires that no occurrence is open and the last one is reconciled; only then is the new owner
written. There is never a moment with two owners.

## Rules

- A routine never restarts itself and is never replayed automatically.
- Scheduling comes from a connection (an extension). Checking the records is core's job.
