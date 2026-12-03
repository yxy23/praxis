# Safety

Praxis is built so that agents prepare and a person decides. This page says how.

## Effect classes

Every tool, and every skill step that changes something outside Praxis's own records, carries one of five effect
classes (`core/contracts/tool.md`):

- `read`: changes nothing.
- `record`: writes Praxis's own bookkeeping: ledgers, checkpoints, run records, and the memory a role may write.
  Always permitted to the skill that owns the record.
- `draft`: creates something outside Praxis that a person must still release: an unsent email, a file in a staging
  folder.
- `edit`: changes a document or record the person owns. Needs the person's agreement, unless producing that
  document is the skill's stated output.
- `send`: leaves the machine or commits the person: sends, submits, publishes, pays, books.

A skill marks such steps in its text, `[draft]`, `[edit]` or `[send]`. Whether a step may run unattended is decided
where the skill is scheduled, never in the skill. A routine may use `read`, `record` and `draft`, and `edit` only
where the edit is the skill's stated output. `send` always needs a person, whatever the role.

## Staging, never sending

The skills that touch mail, calendars or other people stop at the draft. A skill that handles mail would, for example,
turn each message into a staged reply, a brief, a filed document or one precise question, and send nothing. The person
reads the draft and sends it, or tells an agent to, in that conversation. The workflow engine keeps the same rule for
every agent it starts: a piece of a job sends nothing, and the home's send guard must be in force before any agent
starts.

The generated doorways repeat the rule where every agent reads it: a step marked `[send]` always needs the principal,
and a one-shot role run (`alex --ask`) is told never to send, submit or publish and to stop where the work needs the
principal's decision.

## A guard on the send path

Instructions can be misread. Put a guard where the sending happens, so that a mistake is refused rather than
regretted:

- Give each mail account the lowest access its work needs. Many mail clients that agents can drive have separate
  access levels for reading, drafting and sending; an account set below sending cannot send.
- Refuse the send command itself. Most agent programs can run a check before each tool call (a hook or a permission
  rule). A small check that refuses any call to the command that sends, unless the person has just asked for it,
  stops a sending step whatever the instructions say.
- Keep the guard in the home, beside the implementation of the `mail.send` interface. It is part of how one machine
  is set up, so this repository does not ship one.

Do not widen a guard to get a job done. If a job needs to send, the person sends.

## Credentials

No credential or key belongs in context, memory, a skill, a note, a prompt or this repository. Tools that need an
account use the agent program's or the app's own sign-in. The Hermes connection never reads Hermes's secrets or
sign-in files.

## What may be made public

A public release holds only skills and code written for anyone to use, and no personal information: no names,
initials or usernames, no institution, clients or outlets, no named third person, no machine names, addresses or
paths. The release check (`core/tools/check_release.py`) looks for these with generic patterns and with the private
terms the home keeps. A release is built as a separate copy without history, checked file by file there, and
published only on the owner's explicit decision each time. A working tree is never published as it is.

## Who may change the public core

The home is the personal layer: a skill's private rules and data, lessons, role memory, context and records.
Routines, scheduled jobs and the roles' own learning write there and only there.

The public core is this repository. No routine, scheduled job or role edits it. A change to it is written as a
proposal with its exact text and reason (in `{memory:skills}/<skill>/skill-edit-proposals.md`), goes to the principal
first, and is applied only after their yes, by the maintainer, who checks it before it lands.

A correction that holds a general rule inside a personal instance is split: the instance goes to the home at once;
the general rule becomes a proposal for the public core. When it is unclear which layer a change belongs to, it is
personal.
