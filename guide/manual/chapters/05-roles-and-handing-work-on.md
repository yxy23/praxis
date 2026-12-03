# Roles and handing work on

When one chat thread handles every kind of task, responsibilities blur. A drafting session starts making up facts it should have checked, and an administrative thread mixes scheduling with research notes. Separating work into roles gives each domain clear ownership, a fixed set of allowed skills, explicit decision limits, and its own memory of past lessons.

## What a role defines

Each role lives in `~/Praxis/roles/<id>/ROLE.md` (at most 600 words) with four required sections:

- **Responsibility:** what the role owns, in five lines or fewer.
- **Decision rights:** what it may do, what it may not do, and where it must stop and ask you.
- **Hands off to:** which other roles it calls for work outside its own craft.
- **Memory:** what belongs in its lessons file (`{memory:role}`).

Optional `PROCEDURE.md` (day-to-day workflow) and `persona.md` (tone and temperament) sit beside `ROLE.md`. `~/Praxis/roles/registry.yaml` is the single list of every role's id, display name, kind (`institutional`, `domain`, or `specialist`), and allowed skills.

A role never names a model or chat product. Routing classes in `models.yaml` and doorway maps in `bots/` decide which model runs it. One role can have several doorways (a terminal command, a bot in a chat app, a scheduled runner), and all of them write lessons back to the same `memory/roles/<id>.md` file. Roles live in your home rather than in the public code; your private manual lists each role of the home commit it was built from under [Roles](#ref-roles).

## A role's terminal command

Terminal commands are part of the core and require no bot app. Every role listed in `~/Praxis/bots/terminal.yaml` (or in a connected bot map) gets a command in `~/Praxis/bin/`, linked into `~/.local/bin/` when you run `px sync` if that name is free in `~/.local/bin/` or already belongs to Praxis.

If you name your coordinating role Alex (id `coordinator`), typing its name in any terminal starts an interactive session as that role inside your home:

```sh
alex
```

The session is told to read the role's `ROLE.md` (with `PROCEDURE.md` and `persona.md` when present) and `ENTRY.md` before responding. If a role replaced an older role listed under `formerly:` in `ROLE.md` and `registry.yaml`, the old single-word command still starts the replacement role.

## One-shot tasks with `px ask`

When you want one bounded answer without opening an interactive chat, run `px ask` with either the role's id or its display name:

```sh
px ask coordinator --ask "List every item marked waiting in workspace.md."
```

For a longer brief, write it in a file and pass `--ask-file`:

```sh
px ask writer --ask-file brief.md
```

Every role's terminal command supports the same one-shot flags (`alex --ask "..."` or `alex --ask-file brief.md`).

## Handing work from one role to another

When a role is working on a task and hits one piece that belongs to another role's craft (such as verifying citations, building a deck, or editing prose), it uses the [handoff](#skill-handoff) skill and `{tool:role.ask}` rather than asking you to relay files between windows.

The calling role keeps responsibility for the whole task and follows four rules:

1. **Choose the owning role** from `roles/` by its stated responsibility. If no role owns the craft, or two claim it, stop and ask you.
2. **Write a short brief** (under about 200 words) naming the goal, input files by path (never pasting whole documents into the brief), the required format and length, the staging folder where files may be written (never over a file you own), and the limits (no sends, no edits outside the named folder, stop where you must decide).
3. **Call the role once** through `{tool:role.ask}`, without launching duplicate calls for the same piece in parallel.
4. **Never hand off an outward decision.** If the piece would require sending, submitting, publishing, spending, or changing a calendar commitment, the calling role stops and asks you first.

## What comes back

Every `px ask` or `{tool:role.ask}` call tells the called role to end its response with a `Files written:` line listing the exact path of every file it created or edited, or `none`.

Before passing that work on to you, the calling role checks what came back against its brief point by point: whether the goal, format, and length were met, whether every listed file exists inside the stated folder, and whether anything outside the brief changed. If the result falls short, the calling role sends one focused follow-up naming the exact gap. If it falls short a second time, or if the called role wrote outside its permitted folder, the calling role stops and reports the problem to you.

When reporting the finished work, the calling role credits the specialist role by name, provides working links to the files written, and states clearly what was verified and what was not.
