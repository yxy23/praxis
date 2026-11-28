# Praxis 5

Praxis is context, memory and skills for a person who works with several AI agents. It gives every agent the same
picture of who the person is and what matters, one record of what happened, and written procedures for the work.

- **Context** is what an agent must know before it acts: who the person is, what matters this year, the standing
  rules.
- **Memory** is what persists between sessions: what is open, what was decided, what each role and skill has
  learned. There is one record. An agent program's own memory is only a cache.
- **Skills** are procedures for one kind of work each: prepare a meeting, fetch and read a paper, survey a
  literature, put a draft before independent critics.
- **Roles** use skills. A role is a standing responsibility (a chief of staff, a literature researcher, a
  verifier), with decision rights. It is not a model and not a product.
- **Bots are doorways to roles.** The same role can be reached from a coding agent, a terminal command or a chat
  bot. Every doorway is generated from the role and holds nothing of its own.

Praxis is multi-agent and multi-model by design. Skills and roles never name a model or a product. A routing
class (`frontier`, `standard`) is mapped to a model in one file of the person's home, so the same role can run on
different providers, and a reviewer can run on a different provider from the author it reviews.

Three connections are optional: [Hermes](guide/connections.md#hermes) (chat bots and scheduled jobs),
[Orca](guide/connections.md#orca) (a workspace for terminal agents) and [Obsidian](guide/connections.md#obsidian)
(a notes folder as the knowledge store). Praxis works without any of them.

## The three places

```text
  this repository                 your private home              your knowledge store
  (the public core)               (~/Praxis by default)          (a folder of notes)
 +-----------------------+       +------------------------+      +----------------------+
 | contracts             |       | context: who you are,  |      | papers, notes,       |
 | public skills         | ----> |   your rules           |      | projects, ideas      |
 | shared tool           | read  | memory: one record     | ---> | written as linked    |
 |   interfaces          |  by   | roles and bot maps     | feeds| notes                |
 | adapters, connections |       | private skill overlays |      |                      |
 | checks and tests      |       | doorways (generated)   |      | never holds Praxis's |
 +-----------------------+       +------------------------+      | own records          |
                                                                 +----------------------+
```

The **public core** is this repository. Its code, skills and guides are the same for everyone and hold no personal
data. The **private
home** is yours alone: your context, memory, roles, bot maps and the private parts of skills. It is never published
and never lives inside the notes folder. The **knowledge store** holds what lasts: papers, notes, projects, ideas.
Praxis writes there what proves lasting, as linked notes, and keeps its own run records out of it.

## What is in this repository

- `core/contracts/`: the rules every part follows: context, memory, skills, tools, roles, bots, routines, the engine.
- `core/skills/`: 26 public skills (23 in `core/skills/`, 1 in `core/skills/meta/`, 2 in `extensions/obsidian/`),
  of which the two workflow skills are held. `MANIFEST.md` lists each with its purpose.
- `core/references/`: material several skills share.
- `core/tools/`: the shared tool interfaces (`TOOL.md` files), the contract checker and the release check.
- `core/context/loaders/`: two public context loaders (a paper, a project).
- `core/template-home/`: a small, generic home to copy.
- `adapters/`: the `praxis` command and the builders that generate each product's doorways from a home.
- `extensions/`: the Hermes and Obsidian connections.
- `tests/` and the `test_*.py` files beside the tools: tests that need no real agent.
- `core/engine/`: the workflow engine, which runs a job as a graph of agents after one checkpoint. `WORKFLOWS.md` is
  its setup guide and [workflows](guide/workflows.md) explains it.

`experiments/ingolstadt/` and `papers/icis-2026/` are the Ingolstadt experiment's evidence record and its paper
supplement, made with release 4.5 and kept here unchanged; they describe 4.5, not 5.0. The three `verify_*.py`
scripts in `experiments/ingolstadt/` need the 4.5 release's asset files, which are attached to the 4.5 release and
are not in this tree.

What is deliberately not here: anyone's context, memory, people, roles, bot maps, private skills or overlays; the
implementations of the shared tools on a particular machine; run records and logs. Those live in a private home.

## Quick start

You need Python 3.9 or later and git. No package is installed. The quick start below was run with Python 3.9 and 3.15 on macOS.
The workflow engine alone needs more (a Python with Burr, and the agent programs its routes start); see
[workflows](guide/workflows.md).

```sh
git clone <repository-url> praxis-source
cd praxis-source
cp -R core/template-home ~/Praxis
alias px="python3 $PWD/adapters/praxis_cli.py"
px check
```

`px check` runs the contract checker on this repository and on your home, and the release check. Then replace the
`<...>` placeholders in `~/Praxis/praxis.yaml` and `~/Praxis/context/`, and build the doorways.

**Read the [known installer limits](#known-limits) before running install or install --check. Both write files; under
the conditions described below they can overwrite files outside the installation.**

```sh
git -C ~/Praxis init -b main && git -C ~/Praxis add -A && git -C ~/Praxis commit -m "my home"
mkdir -p ~/.claude/skills ~/.claude/agents ~/.agents/skills ~/.codex ~/.local/bin
px install --by <your name>
px sync
px status
```

`px install` builds one installed copy from your clone and your home (a git repository of its own) and switches
the agents to it; `px status` names it and any difference from it; `px rollback --by <your name>` goes back to
the previous one. A rollback is one step back each time, so it is not safe to repeat blindly: after one whose answer
was lost, asking again steps back again and can make active the version just left. First read `current`,
`previous` and the last switch with `px status`, and stop if that read is incomplete. What an install stopped part-way
leaves, and how the next `px install` or `px rollback` finishes it, is in [getting started](guide/getting-started.md).

`px sync` links the skills into the home and into your user-level skill folders, writes one agent file per role,
writes the entry files, and writes one terminal command per bot. It overwrites `~/.claude/CLAUDE.md` and
`~/.codex/AGENTS.md`, keeping a dated copy of any earlier version beside them. Read
[getting started](guide/getting-started.md) before running it on a machine where you already use those programs.

To try a skill's tool, point the knowledge store at a folder of notes and ask for a note's links:

```sh
mkdir -p ~/Notes
printf '# First note\n\nSee [[Second note]].\n' > ~/Notes/"First note.md"
printf '# Second note\n' > ~/Notes/"Second note.md"
px connect obsidian --vault ~/Notes
python3 extensions/obsidian/connector.py links "First note"
```

The Obsidian app is not needed for this: the connector reads the Markdown files.

## Status

**In daily use:** the contracts and the checker; the private home with its handles; the doorway builders for Claude
Code and Codex; the Hermes connection (one profile per bot); the Obsidian connector; the release check.

**New in this release, with little use so far:** the workflow engine. Its tests pass against stand-in programs, and
it has run real agents on all three routes, but on one machine only. Its two skills are held. See
[workflows](guide/workflows.md).

**Written but not yet proven:** the routine contract (scheduled work, one record per occurrence); its records tool is
not in this repository. The bare test in `tests/BARE-TEST.md`, which proves that Praxis works with no connection at
all, has not been run for this release. Several skills have been used rarely or not at all outside one home.

**Designed but not built:** the Orca connection as a generated room; saved workflow bundles.

## Known limits

Known installer limits in 5.0.0. Both `px install` and `px install --check` create and write a temporary build
directory under the installation root. This version derives part of its record of the build's contents from a later
inventory, rather than retaining the expected contents from every write. Files added or changed by another process
before that inventory can therefore be accepted into an installation, or removed when the build is discarded,
including after a successful check or a validation failure. A successful manifest check does not distinguish those
contents from what the build was intended to produce.

Some composition writes also follow a symbolic link placed at a build-file name. This can overwrite a file outside the
build directory, even when the command subsequently refuses and never switches the active installation. `--check`
builds files too; it is not a read-only operation.

The reproduced failures involved another writer changing the in-progress build directory. Keep that directory private
to the build and prevent other processes from changing it while the command runs. The install lock serializes
cooperating install and rollback commands; it does not exclude editors, synchronizers or other programs. Running as
one person is not evidence that there is no other writer.

Some replacements and removals have a further interval between checking a file and renaming or unlinking it. Those
checks are not atomic conditional operations: a concurrent change during that interval is not guaranteed to be
preserved. This limitation also applies to affected destinations outside the build directory. A correction to the
build's record and writes is in progress; it is not included or cleared in this release.

Read [concepts](guide/concepts.md), [structure](guide/structure.md), [skills](guide/skills.md),
[roles and bots](guide/roles-and-bots.md), [connections](guide/connections.md), [safety](guide/safety.md) and
[from Praxis 4 to 5](guide/from-4-to-5.md).

## License

MIT. See [LICENSE](LICENSE).
