# Structure

## This repository

```text
core/
  contracts/        context, memory, skill, tool, role, bots, routine, engine, install, bundle
  skills/           public skills, one folder each; meta/ holds skills about skills
  references/       material several skills share, cited as {ref:<name>}
  tools/            shared tool interfaces (<domain>/TOOL.md), check.py, check_release.py, check_bundle.py,
                    versions.py, praxis_home.py
  context/loaders/  public context loaders (paper, project)
  engine/           the workflow engine and its tests (see workflows.md)
  template-home/    a generic home to copy
adapters/           the praxis command (praxis_cli.py) and the doorway builders
extensions/
  hermes/           build.py: one Hermes profile per bot; connect.py
  obsidian/         connector.py and the two skills that need it; connect.py
  orca/             build.py: each Orca bot's page; connect.py; room.py: the room doorway and the workflow command
tests/              tests of the whole tree
```

Every Markdown file a contract governs must pass `core/tools/check.py`. The release check,
`core/tools/check_release.py`, looks for personal information in the folders a release is built from.

## The home

```text
~/Praxis/
  praxis.yaml       handles, the principal's names, the home's own names for public skills
  tools.yaml        which command provides each tool interface on this machine, with its status
  models.yaml       what each routing class means here; the one file that names a model
  engine.json       the workflow engine's settings for this machine, credential-free (see workflows.md)
  context/          ENTRY.md, principal.md, north-star.md, rules.md, voice/, loaders/, private-terms.txt
  memory/           workspace.md, decisions/, roles/, people/, skills/, domains/, shared/, archive/, ledgers/
  roles/            registry.yaml and one folder per role (ROLE.md, optional PROCEDURE.md and persona.md)
  bots/             terminal.yaml (the terminal commands), and one map per connected product: hermes.yaml, orca.yaml
  skills/           private overlays (<name>/rules.private.md, <name>/data/) and private skills; the planner's
                    standing settings are in workflow-plan/data/settings.json
  tools/            private implementations of the shared tool interfaces
  state/            open/ (in flight, kept until reconciled), closed/ (disposable), primary (marker), jobs/ (one
                    folder per workflow job), engine/ (the engine's generated catalogue)
  routines/         optional: one file per routine, and OWNERS.yaml
```

`px sync` adds the generated doorways: `CLAUDE.md` and `AGENTS.md` (the entry files), `.claude/skills/` and
`.agents/skills/` (a link per skill, a short page per loader or short name), `.claude/agents/` (one file per role)
and `bin/` (one command per bot). They are rebuilt on every sync. Do not edit them. `px install` writes the launcher
`bin/px`, which runs the installed `px`.

The file `state/primary` marks the machine that runs routines and the Hermes agents. A second machine has no such
file; its entry files then say that it is a satellite.

## praxis.yaml

```yaml
home: ~/Praxis
principal:                 # how the doorways name the principal; every key optional
  name: Alex
  full_name: Alex Example
  they: she
  their: her
  machine: the studio computer
skill_names: {}            # this home's own names for public skills: <home's name>: <public name>
install:                   # where px install builds the installations, and the clone it builds from
  root: ~/.local/share/praxis/install
  source: "<where you cloned Praxis>"
handles:
  state: ~/Praxis/state
  knowledge: "<your notes folder>"    # written by px connect obsidian
  memory: {root: ..., workspace: ..., role: ..., skills: ..., people: ..., decisions: ...}
  context: {root: ..., principal: ..., north-star: ..., rules: ..., voice: ..., private-terms: ...}
  out: {briefings: ...}
  ref: "<where you cloned Praxis>/core/references"
  skill: ~/Praxis/skills
  skill-data: ~/Praxis/skills/<skill name>/data
```

The template home has the full file. A handle with a group, such as `memory`, resolves to its `root` when used
alone. `<role id>` and `<skill name>` are filled in when a role or skill uses the handle.

`core/tools/praxis_home.py` resolves handles for tools:

```sh
python3 core/tools/praxis_home.py memory:workspace context:rules
```

`PRAXIS_HOME` names another home, for a test or a rehearsal.

## The praxis command

`adapters/praxis_cli.py`, called `px` here:

- `px setup`: set Praxis up on this computer in one command (see [getting started](getting-started.md)).
- `px --version`: this code's version, its commit, and whether that commit is a release.
- `px check`: the contract check on this repository and on the home, and the release check.
- `px install --by NAME`: build an installation from the tip of the clone's `main` and the home's last commit,
  check it, and switch to it in one step; `--check` builds and checks without switching. See
  [getting started](getting-started.md).
- `px rollback --by NAME`: switch back to the previous installation, one step back each time it is asked.
- `px sync`: check, then rebuild every doorway. Safe to run any number of times.
- `px status`: the version, how many skills, loaders, roles and tools exist, when the last sync ran, which
  connections are on, and which installation is current, with any difference from what was installed.
- `px new-skill NAME [--private]`: start a skill from the contract's outline.
- `px connect obsidian|hermes|orca ... --by NAME` and `px disconnect NAME --by NAME`: switch a connection on or
  off, writing and removing only its own files, then commit them in the home, install and sync.
- `px bundle add|update|remove|list|check`: bundles (`core/contracts/bundle.md`).
- `px ask ROLE --ask BRIEF`: run a role once on a brief and print its answer (needs the role's command from
  `px sync` and the agent program it starts).
- `px job ...`: the workflow engine (plan, check, submit, answer, go, stop, status, and `take`, the workflow command
  in a chat); see [workflows](workflows.md). It runs with the interpreter the home's `engine.json` names, which needs
  Burr.
- `px routine ...`: the routine records; see [concepts](concepts.md). The routine records tool is not part of this
  repository.

The command uses the home at `~/Praxis`.
