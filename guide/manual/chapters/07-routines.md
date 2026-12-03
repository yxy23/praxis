# Routines

Scheduled automation fails silently more often than it crashes loudly. A cron job exits without error after skipping its work, two computers fire the same morning brief at once, or an old file sits in your briefings folder and looks like today's output. Praxis separates the schedule (run by an optional connection) from the routine definition, ownership, and proof of completion (set by the core's routine contract).

## What a routine defines

A routine contains no procedure of its own. It lives in `~/Praxis/routines/<name>.yaml` and binds an existing role and skill to a schedule, a time zone, an effect ceiling, expected outputs, a delivery check, and an overlap rule:

```yaml
name: weekly-reading
role: coordinator
skill: reading-resurface
cadence: "Mon 08:30"
timezone: America/Chicago
effect_ceiling: draft
outputs: ["{out:briefings}/reading/Weekly reading.html"]
delivery: artifact.link
overlap: never
```

The `effect_ceiling` bounds what an unattended run may change: `read`, `record`, `draft`, or an `edit` when that edit is the skill's stated output. A routine can never `send`. Routines live in your home rather than in the public code; your private manual lists every routine of the home commit it was built from, with its schedule.

## One owner at a time (`OWNERS.yaml`)

When you work on more than one computer, running the same routine in two places creates duplicate outputs and conflicting memory edits. `~/Praxis/routines/OWNERS.yaml` names the single machine and connection allowed to run each routine. The routine contract requires a runner to check that it is the recorded owner before starting.

Moving ownership to another machine or runner takes two recorded steps in order: first mark the old owner settled (which requires no open occurrence and the last occurrence reconciled), then record the new owner. There is never a moment with two owners.

## Checking schedules and aligning a runner

The `px routine` commands run your home's own routines tool (`tools/routines/` in your home, installed with it); the public code does not include one, and a home without it gets `no routines tool at ...`. With that tool, list every defined routine and its owner:

```sh
px routine list
```

See when routines are due next, or print the schedule across a date window (useful when travelling across time zones):

```sh
px routine when
px routine plan --from 2026-12-01 --to 2026-12-07 --show America/New_York
```

When a scheduled-agent runner such as Hermes is connected, preview or apply schedule alignment so its cron jobs match Praxis's routine definitions and time zones:

```sh
px routine align
px routine align --apply
```

## How to see that a routine actually ran

Each scheduled time is one **occurrence**, named by routine, date, time, and time zone. Under the routine contract, each routine writes one JSON record at the end of its run to `{state}/open/routines/<name>/<occurrence>.json` containing the host, runner, model, start and end times, outcome, output file hashes, and delivery evidence.

Check recent occurrences with `px routine status`:

```sh
px routine status
px routine status weekly-reading --since 7d
```

Every occurrence ends with one of five outcomes:

- **`succeeded`:** every expected output exists with its recorded hash and delivery evidence is present.
- **`partial`:** the work finished, but something after it did not (for example, a file was written to disk while its delivery link failed).
- **`skipped`:** a stated precondition showed there was nothing to do.
- **`failed`:** the run stopped with an error.
- **`unknown`:** the occurrence started and wrote no closing record.

An old file on disk or a scheduler exit code proves nothing; only the record for that exact occurrence counts.

Praxis never restarts or replays a missed, failed, or `unknown` routine automatically. When an occurrence does not succeed, inspect the record, resolve the underlying cause, close the open occurrence (`px routine close`), and decide whether to run the skill once by hand.
