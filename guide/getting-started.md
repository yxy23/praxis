# Getting started

This page makes a home from the template, installs Praxis from your clone and your home, builds the doorways for
Claude Code and Codex, checks everything, and runs one skill's tool. Every command was run, in this order, on a fresh copy of this repository and the template.

`px setup`, run in the clone (`python3 adapters/praxis_cli.py setup`), does the rest of steps 1 to 4 in one command: it looks
first and writes nothing until you say yes, copies the template only where there is no home yet, asks for your names,
this computer's name and the folders it needs, commits the home, installs and syncs, then asks about each optional
connection, each left off unless you say yes. The steps below are the same work by hand.

You need Python 3.9 or later and git. No package is installed.

## 1. Get the repository and make your home

```sh
git clone <repository-url> praxis-source
cd praxis-source
cp -R core/template-home ~/Praxis
alias px="python3 $PWD/adapters/praxis_cli.py"
```

The template has no `state/primary`. On the machine that runs routines and the Hermes agents, make it with
`touch ~/Praxis/state/primary` (`px setup` does this on a new home); a machine without it is a satellite (see the end
of this page).

The home must be at `~/Praxis`: the `praxis` command and the doorway builders look for it there. Keep the clone
anywhere else, but not in a folder called `praxis` in your home folder: on a Mac, file names ignore case, so that
folder is the home itself.

## 2. Check

```sh
px check
```

You should see three lines: the contract check of this repository and of your home, each with 0 files with
problems, and the release check with 0 failures. The release check reads the terms in
`~/Praxis/context/private-terms.txt`. The template's terms are invented. One of them, the example role's name
`Alex`, is marked for you to decide, so the check counts where it appears without failing; the template's other
terms are found only in the template itself, and its `[allow]` lines count those as read.

## 3. Fill in the home

Open these files and replace every `<...>`:

- `~/Praxis/praxis.yaml`: your names under `principal:`, the folder for finished briefs under `out:`, and the path
  of this clone under `install: source:` and `ref:`. Step 6 adds your notes folder.
- `~/Praxis/context/ENTRY.md`, `principal.md`, `north-star.md`, `rules.md`: who you are, what matters this year,
  your standing rules.
- `~/Praxis/context/private-terms.txt`: your own names and the names of the people and places in your private
  files, so the release check can find them if they ever reach a public skill. Delete the template's `[allow]`
  lines when you replace its terms.
- `~/Praxis/models.yaml`: the model each routing class means on this machine.

`~/Praxis/roles/coordinator/` is an example role, and `~/Praxis/bots/terminal.yaml` the map of terminal commands,
with one example bot. Change the names or add roles as you need; `px check` tells you when a file breaks a contract.

## 4. Install, and build the doorways

What the agents run is an installation: one copy built from one commit of your clone and one commit of your home,
never the live folders, so a change reaches them only when you install it. Your home is therefore a git repository
of its own (keep it private). The builders write into the standard folders of Claude Code and Codex and into
`~/.local/bin`. Make sure they exist.

**Read the [known installer limits](#known-installer-limits) before running `px install` or `px install --check`.
Both write files, and a change another program makes in the same files at the same moment can be lost.**

```sh
git -C ~/Praxis init -b main && git -C ~/Praxis add -A && git -C ~/Praxis commit -m "my home"
mkdir -p ~/.claude/skills ~/.claude/agents ~/.agents/skills ~/.codex ~/.local/bin
px install --by <your name>
px sync
```

`px install` builds the installation under `install: root:` from the tip of the clone's `main` and your home's
last commit, checks all of it (the skill names, the files a skill requires, the contract checks), and only then
switches to it in one step. It records who installed it and from which commits, points every skill doorway at it,
and writes the launcher `~/Praxis/bin/px`, which runs the installed `px`; after that you can use it instead of the
alias. Uncommitted changes in your home are not installed, and it says which. `px install --check` builds and
checks without switching.

`px sync` checks first, then:

- links every public skill and your private skills into `~/Praxis/.claude/skills/` and `~/Praxis/.agents/skills/`,
  and writes a short page for each context loader and short name;
- writes `~/Praxis/CLAUDE.md` and `~/Praxis/AGENTS.md`, and one agent file per role in `~/Praxis/.claude/agents/`;
- does the same at user level: links in `~/.claude/skills/` and `~/.agents/skills/`, role files in
  `~/.claude/agents/`, and the entry: Praxis's own `~/.claude/praxis-entry.md`, one marked line in
  `~/.claude/CLAUDE.md` that imports it, and one marked block in `~/.codex/AGENTS.md`;
- writes one command per bot of `bots/terminal.yaml` in `~/Praxis/bin/` and links it into `~/.local/bin/` (the
  example bot is `alex`);
- when Hermes is connected (`px connect hermes`, only on the primary machine and with Hermes installed), creates or
  updates one Hermes profile per bot in `bots/hermes.yaml`; when Orca is connected (`px connect orca`), writes the
  page of each Orca bot in `bots/orca.yaml`. The template connects neither.

At user level it can remove obsolete doorway entries that Praxis owns: a skill doorway or agent file that Praxis made
for a skill the installation no longer has or a role the home no longer has. An ordinary skill, agent file or command
that is not Praxis's is kept where it is. Two kinds of entry that are not Praxis's can move, as part of the move from
Praxis 4 ([from Praxis 4 to 5](from-4-to-5.md), step 3): an agent file in `~/.claude/agents/` named as one of your
roles, and a command file in `~/.claude/commands/` named in your `praxis4-names` list or as one of your roles. `px
sync` moves those into a dated `praxis4-archive-<date>/` folder beside them; before your home runs from an
installation it moves user-level skill folders named in that list the same way. That folder is not a recovery copy.
Your own text in `~/.claude/CLAUDE.md` and `~/.codex/AGENTS.md` is kept: Praxis adds only its marked line and
block, and a whole file that an earlier Praxis wrote becomes that line or block alone. `entry:` in `praxis.yaml`
changes this: `replace` writes the whole files, first copying an earlier one that Praxis did not write to a dated
`praxis4-archive-<date>/` folder beside it; `skip` leaves them alone.

```sh
px status
```

This counts the skills, loaders, roles and tools, says when the last sync ran, and names the current installation:
since when, installed by whom, from which commits; whether any installed file or doorway differs from what was
installed (the word DIFFERS, with the paths); whether the clone or your home has moved past it; and whether the
launcher is as generated. The template's `.gitignore` keeps what `px sync` generates in your home (`CLAUDE.md`,
`AGENTS.md`, `.claude/`, `.agents/`, `bin/`) and `state/` out of your home's commits. "installed by <name> (as
<account>)" records the name you gave and your system account; "(as ?)" only means the shell had no `USER` set.

To take a change in (a new commit of the clone, or a change you committed in your home), run `px install --by <your
name>` again; the earlier installation is kept. If the new one does not serve, go back in one step:

```sh
px rollback --by <your name>
```

`px rollback` switches back to the previous installation and points the doorways at it; the one you left becomes
the previous one. Each `px rollback` is one more step back, so it is not safe to repeat blindly: after a rollback
whose answer was lost (the terminal closed, the output went missing), asking again steps back again and can make
active the version you just left. First read `current`, `previous` and the last switch with `px status`, and stop
if that read is incomplete.

`px rollback` returns only to an installation that is still as installed. If files were added to the previous
installation or changed in it (bytecode, for example, that Python writes when the installed code is run without
`-B`, as the launcher of a `px install` older than 5.0.0 did), the rollback refuses and names them; move them out
of that installation and ask again. `px install` over an installation that differs goes ahead and names the
differences.

An install stopped part-way (the terminal closed, the machine went down) leaves what it had done in the
installation root. Stopped while it was still building, it switched nothing: its build folder is kept as
`.staging-<id>`, the next `px install` names it and builds afresh, and you move the folder aside when you no
longer need it. Stopped during its switch, it leaves its journal `switch.json`: `px status` says so, and the next
`px install` or `px rollback` finishes the switch or puts it back before doing anything else. The same install
asked again finishes one whose installation was already placed, rather than building a second installation of the
same two commits; a rollback after that returns to the installation that was current before it. A completed
rollback whose answer was lost must not simply be asked again: a second rollback can make active the installation
just left. First read `current`, `previous` and the last switch with `px status`, and stop if that read is
incomplete.

### Known installer limits

Known installer limits in 5.1.0. Both `px install` and `px install --check` create and write a build folder under
the installation root; `--check` builds files too, so it is not a read-only command. The build records each file and
folder as it writes it and never writes through a link. An entry of the build folder that is not exactly what the
build wrote keeps the build folder, named, and nothing is switched. The two limits stated with 5.0.0, a record taken
from a later inventory and writes that follow a link, are lifted.

What is left: a change another program makes after a step's last look and before its own rename, unlink or removal
of a folder is not caught, in the build folder or in the doorway folders the install changes; nor is a change made and
undone between two looks, or an empty folder of yours with exactly the mode asked put in place of one the build has
just created. The install lock orders install and rollback commands only; it does not stop editors, synchronizers or
other programs, and running as one person is not evidence that there is no other writer. Keep the installation root
to yourself while `px install` or `px install --check` runs. Once placed, an installation is compared with its
manifest by its files' bytes only. The full statement is in `core/contracts/install.md`.

## 5. Start a role

Open Claude Code or Codex in `~/Praxis`, or type the bot's command:

```sh
alex
```

The command starts the role in the home. `alex --ask "<a brief>"` runs it once and prints its answer. The command
starts the agent program named in the bot map, which must be installed and signed in.

## 6. Connect a notes folder and run a skill's tool

The knowledge store is any folder of Markdown notes. The Obsidian connector reads it directly, without the Obsidian
app. Search by meaning has two routes. With an OpenAI-compatible embedding server named in `praxis.yaml`
(`knowledge_embeddings`), the connector embeds the notes itself and keeps the vectors in its own local index; this
route works without the app. Without that setting, search by meaning uses the Smart Connections route, which needs
the Obsidian app running with the folder open as a vault, the Smart Connections plugin, and the app's command-line
tool on the `PATH`. The settings are in
[the connector's README](../extensions/obsidian/README.md#search-by-meaning-with-your-own-embedding-model).

```sh
mkdir -p ~/Notes
printf '# First note\n\nSee [[Second note]].\n' > ~/Notes/"First note.md"
printf '# Second note\n' > ~/Notes/"Second note.md"
px connect obsidian --vault ~/Notes --by <your name>
python3 extensions/obsidian/connector.py links "First note"
```

`px connect obsidian` records the folder as the `knowledge` handle in `praxis.yaml` and adds the `knowledge.*` tools
to `tools.yaml`, commits those two files in your home, and installs and syncs again (so it asks who installs,
`--by`). The connector builds its small index in `~/Praxis/state/knowledge-index/` at the first question. It never
writes into the notes folder.
The last command lists the note's outgoing links and backlinks; `--json` gives the same as JSON.

## 7. Write your first private skill

```sh
px new-skill my-first-skill --private
```

This writes `~/Praxis/skills/my-first-skill/SKILL.md` from the contract's outline. Fill it in, add its name to a
role in `roles/registry.yaml` and that role's `ROLE.md`, commit those changes in your home, run `px install --by
<your name>`, and then run `px sync`. See [skills](skills.md).

## 8. The workflow engine (optional)

The engine needs a Python with Burr and the agent programs of the routes you use. The template home already has its
settings files: `~/Praxis/engine.json` and `~/Praxis/skills/workflow-plan/data/settings.json`. Name the interpreter
and your send guard in `engine.json`, then:

```sh
px job catalogue --rebuild
```

The catalogue says which routes can run now and, for each that cannot, why. [Workflows](workflows.md) has a first
plan to check.

## A second machine

Clone the repository and copy your home (through your own private git repository, for example; the template's
`.gitignore` keeps `state/` out of it). Do not make `state/primary` there: a machine without it is a satellite, and
its entry files say so. Routines and the Hermes agents run
only on the primary machine.
