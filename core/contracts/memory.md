# Memory contract

Memory is what persists between sessions. There is one record, in the private home. Products keep caches.

    <home>/memory/
      workspace.md        current state: what is open, owed, waiting, decided
      decisions/          one dated file per decision that should outlive the conversation
      roles/<id>.md       what each role has learned; the role writes, a person may prune
      people/             who people are and how the person works with them
      skills/<name>.md    what a skill has learned from use; the skill appends, a person may prune
      domains/<name>.md   standing knowledge of one domain (a programme, a journal, a course)
      shared/             doctrine and knowledge every role reads
      archive/            what was pruned from memory, kept so a prune can be undone
      ledgers/            append-only records (for example what was read, what was promised, what was spent)
    <home>/state/open/    executions not yet reconciled, side-effect checkpoints, original receipts: local, and
                          kept until reconciled, because recovery without repeating work depends on them
    <home>/state/closed/  reconciled runs and logs: local and disposable

## Who writes what

- `workspace.md`: the role that owns the item writes its own lines; the coordinating role reconciles.
- `roles/<id>.md`: only that role.
- `ledgers/`: only the skill that owns the ledger, by appending.
- `decisions/`: any role, when a person has decided something.

## Rules

- Every entry is dated and says where it came from.
- Memory holds conclusions and pointers, not transcripts.
- `state/closed` is never needed to understand the present; if it is, the fact belonged in memory. `state/open` is
  needed to finish or undo what is in flight, and nothing else may stand in for it.
- Short-term lives in the home: the workspace state, the context, what is in flight. Long-term knowledge lives in the
  knowledge store, which may be an Obsidian vault: papers, notes, projects, ideas, people, lasting decisions.
- Praxis feeds the knowledge store. What proves lasting (an idea, a reading, a decision, something learned about the
  subject) is written there as a note with links. Run records, working state and anything about how the agents
  themselves work are never written there.
