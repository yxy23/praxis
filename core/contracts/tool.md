# Tool contract

A tool is something executable with a stated interface. It carries no judgement about when to use it.

## Where tools live

- Used by one skill: inside that skill, `skills/<name>/tools/`.
- Used by several: the interface is public, `core/tools/<domain>/TOOL.md`. The implementation on a given machine is
  private, `<home>/tools/<domain>/`, and `<home>/tools.yaml` maps each interface to it. App names, commands and
  quirks belong with the implementation, never in a skill.

## Interface names

`<domain>.<verb>`: `calendar.read`, `calendar.write`, `mail.read`, `mail.draft`, `artifact.link`,
`knowledge.search`. A skill asks for the interface; the private home says which implementation
provides it on this machine.

## TOOL.md

    name: calendar.read
    effect: read | record | draft | edit | send
    inputs: ...
    outputs: ...
    implementation: <command or script, relative to this folder>
    needs: <accounts, apps or services that must exist>

## Each program's own tools

The agent programs ship tools of their own: document and deck builders, image and video generation, search,
connections to outside services. Praxis uses them. An interface may therefore have one implementation per program,
beside the one any program can run:

    deck.build:
      implementation: <command any program can run>
      by_runner:
        <program>: <that program's own tool or skill>

An agent uses the entry for the program it is running in when there is one. A program's own tool counts only once
it has been verified inside that program, started the way roles are started.

## Effect classes

- `read`: changes nothing.
- `record`: writes Praxis's own bookkeeping: ledgers, checkpoints, run records, and the memory a role is allowed to
  write under memory.md. Internal, and always permitted to the skill that owns the record.
- `draft`: creates something outside Praxis that a person must still release (an unsent email, a file in a staging folder).
- `edit`: changes a document or record the person owns. Needs the person's agreement unless producing that document
  is the skill's stated output.
- `send`: leaves the machine or commits the person (sends, submits, publishes, pays, books).

A routine may use `read`, `record` and `draft` tools. `send` always needs a person, whatever the role.
