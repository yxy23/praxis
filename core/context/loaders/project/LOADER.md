# Loader: project

Context for a funded or agreed delivery project: money, people, tracks, cadence and what is owed. The middle of
the lifecycle: proposal-write covers getting the work, the paper loader what comes out the far end. A loader and
router, not a doer: orient, surface state, hand off.

## Resolve

The registry is every project note in `{knowledge}` whose frontmatter carries `stage: delivery`; resolve it at run
time, never from a list. Match exact, then substring, then fuzzy; ask if ambiguous. Redirect what belongs
elsewhere, or say none fits: teaching a client's people (executive education), a manuscript (paper loader),
unfunded or exploratory work. Membership test: `references/rules.md`.

## Read

1. The project note in full.
2. The working folder's inventory, including `_tracking/`.
3. `{memory:people}` for named counterparties; `{memory:workspace}` and `{context:north-star}` for the project.
4. The live counterparty thread through `{tool:mail.read}`, including Drafts.

Then compare the note's `date_updated` with the newest file and the newest message; if either is newer, say so
first. Infer the shape (funded research, corporate research or consulting, institutional partnership, venture or
advisory) and render the cockpit in `references/cockpit.md`.

## Answer before working

- What is owed, to whom, and what is overdue (computed against today, whatever the note says)?
- Is any written reply sitting unsent in Drafts? It goes at the top of OWED with its age.
- Is money unset, and is that deliberately deferred or not started?
- Where do the artifact and the note disagree? Trust the artifact, show both, mark the note stale.
- Is there an open personal decision (an invitation, an equity offer)? Surface it every load.

Then route to draft-latex, convert, pre-meeting-brief, the paper loader on spin-off, or the home's own skill for
correspondence, meeting follow-up or decks; if none fits, say so. Hard rules: `references/`.
