# Project cockpit and modes

## Four shapes

The registry is not homogeneous. Shape decides which cockpit blocks render and what "owed" means. Infer it from
the note; do not ask.

| Shape | MONEY means | OWED means |
|---|---|---|
| **funded research** | a grant and its constraints | milestones owed to a funder, plus reporting |
| **corporate research / consulting** | an agreement, often unset, and the route the contract takes | negotiated deliverables |
| **institutional partnership** | who funds what; which internal approval is pending | an MOU, named institutional leads |
| **venture / advisory** | IP position, entity status, equity questions | a decision, not a document |

A cockpit that assumed "grant plus milestones" would be wrong for most of the registry.

## Cockpit

```
<Name> · <shape> · delivery
<instrument, funder, dates>

MONEY      what it is, what constrains it, what is unset
PEOPLE     who is on it; OPEN: unfilled posts
TRACKS     only when >1; ⚠ marks contradictions
CADENCE    standing meetings and check-ins
OWED       what is due, to whom, what is overdue
```

## Tracks

Multi-track is the norm. A track can carry its own counterparty, dates and owed items; the project view rolls them
up and track mode drills in. Render the TRACKS block only when a project has more than one, so single-track
projects do not carry empty scaffolding.

## Modes

| Mode | Behavior |
|---|---|
| Load (default) | project cockpit |
| List (no name) | every registry member, one line, overdue flagged |
| Track `<track>` | single-track cockpit |
| Knowledge `<entry>` | append dated entry `[edit]` |
| Close | update owed items, dates, `date_updated`; `stage: closed` when complete `[edit]` |
| Scaffold | stub note for a project entering delivery `[edit]` |

After a load, record the last-loaded project in `{state}`; prune stale entries.

## Marker lifecycle

`stage: delivery` is set at award, by the principal or by Scaffold on the principal's instruction. Close sets `stage:
closed` at completion. A project whose writing phase begins **keeps** the marker: the paper spins off to the paper
loader while the delivery obligations
stay here.

## Boundaries

- Executive education: we teach their people. Project: we do research or advisory work with them. A single project
  may have one thread that crosses over; route that thread, not the project.
- Paper loader: a manuscript being written. Project: the work producing it.
- proposal-write: before award. Project: after.
- A home's own governance loaders, if it has any: engagements route out of them into here.
- This loader owns the registry. A home's own start-of-day brief, if it has one, may read it to surface in-window owed
  items; without one, owed items surface only when this loader runs.
