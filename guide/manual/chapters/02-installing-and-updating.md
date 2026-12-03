# Installing and updating

Installing most AI setups drops configuration straight into your apps, and editing a script immediately changes live behavior with no record of what ran. Praxis 5 avoids both problems. Setup installs the core first with every optional app turned off, and agents run their code and skills from a pinned installation built from one commit of the public code and one commit of your home, not from your live working folders (the parts of your home still read live are listed below).

## Setting up the core (`px setup`)

Clone the public Praxis 5 repository on its `main` branch, then preview what setup will do without writing a file:

```sh
python3 adapters/praxis_cli.py setup --plan
```

When the plan looks right, run setup:

```sh
python3 adapters/praxis_cli.py setup
```

Setup runs in three phases:

1. **Look (writes nothing).** Setup checks Python (3.9 or later), git and a git identity, at least one agent program on `PATH`, whether `~/.local/bin` is on `PATH`, and whether `~/Praxis` is empty or already a Praxis home. It prints the plan and asks `Go ahead? [y/N]`.
2. **Core.** Setup copies the starter home to `~/Praxis`, asks for your name, this computer's name, your briefings folder, and an optional folder of Markdown notes (press Enter to skip), and writes those settings into `praxis.yaml`. It initializes git, commits only the files setup wrote, runs `px install`, `px sync`, `px check`, and `px status`, and links `px` into `~/.local/bin/px` when you confirm.
3. **Optional connections.** Only after the core succeeds does setup ask about each optional extension, each defaulting to No: the notes app (`obsidian`), the scheduled-agent runner (`hermes`), and the bot app (`orca`). Answering No leaves that connection off.

To run setup non-interactively, pass `--yes` with flags or `--answers FILE`. Even with `--yes`, setup never connects an optional extension or replaces an existing entry file unless you pass its explicit flag.

## Switching connections on and off

Praxis works in full without any optional extension. Whenever you want to add or remove one later, preview the change with `--plan` and apply it with `px connect` or `px disconnect`:

```sh
px connect obsidian --plan
px connect obsidian --by YourName
px disconnect obsidian --by YourName
```

The same two commands work for `hermes` and `orca` (for example, `px connect orca --roles coordinator --by YourName`). Each connection writes only its own files, commits only those paths, then installs and syncs. If your home already has other commits waiting to be installed, `px connect` stops and names them so it never makes unrelated changes live by accident. Disconnecting removes only what `connect` wrote and never deletes profiles, bots, or vaults inside the external app itself.

## How updates reach your agents

Your home's procedure lives in git, and agents see it in three ways:

- **Pinned through the installation.** The code `px` runs and the skills your agents load (public skills composed with your private rules, your private skills, context loaders, the skills of the bundles you added, and the references a skill names) are read from the installation the `current` link names. Editing them in `~/Praxis` or pulling a newer commit of the public tree changes nothing agents see until you install it.
- **A snapshot inside the installation.** `px install` also copies your committed procedure, `praxis.yaml` and `tools.yaml` included, into the installation (`homeproc/`). Anything read from that snapshot is pinned too: `px routine` runs your routines tool from it, each skill reads its `{skill:data}` folder from it, and any tool command in `tools.yaml` whose path points under the installation runs that installed copy. Being copied into `homeproc/` does not pin a file whose reader opens `~/Praxis` directly, as handle resolution does with `praxis.yaml` and tool lookup does with `tools.yaml`.
- **Read live from `~/Praxis`.** Handles are resolved from your live `praxis.yaml` (a handle that names a place under the installation's `current` folder then reads that installation's copy for the rest of the run), and tool commands are looked up in your live `tools.yaml`, which is also where the entry files tell agents to look. Your roles, routines, the rest of `context/`, `models.yaml`, the entry files (`AGENTS.md`, `CLAUDE.md`), and `bots/` are read live too. An edit to any of these reaches agents without an install; `px status` names any change in roles, routines, `context/`, `models.yaml`, the entry files, and `bots/` since the installed home commit.

Four commands manage that lifecycle:

- **`px install --by YourName`** builds a complete new installation beside the active one from the tip of `main` in the public tree and `HEAD` of your home (or explicit commits you pass). It composes public skills with your private rules, validates every contract and required file, builds your private manual into the new installation, and switches the `current` link in one atomic step. If the tool cannot build the manual, the install does not stop and prints why. To test a build without switching, run:
  ```sh
  px install --check
  ```
- **`px sync`** runs the contract checks and rebuilds every doorway pointing through `current`: home and user-level skill links, role files, terminal role commands, and any connected Hermes or Orca bot definitions. It is safe to run as often as you need.
- **`px status`** reports what is installed and whether anything has drifted: counts of skills, loaders, roles, and tools; the installed code and home commits; when and by whom the last install ran; whether either repository has moved since; which extensions are connected; whether any file inside the active installation differs from its manifest; and the time of the last sync.
- **`px check`** runs the contract checker on both the public tree and your home, plus the release check for personal information on the public tree.

Praxis never changes an installation once placed, and `px status` names any file in it that differs from its manifest. When an agent loads a skill through `current`, the installed skill names its own installation folder, so a run already in progress keeps reading from the same installation even if you install an update while it runs.

## Versions and the manual

Each installation records its build timestamp, both git commits, and a manifest (`MANIFEST.json`) holding the content hash of every installed file. See [Version and changes](#ref-version) for the release you are running, and [Commands](#ref-commands) for the full help of [px setup](#cmd-px-setup), [px install](#cmd-px-install), [px connect](#cmd-px-connect), and [px manual](#cmd-px-manual).

Every `px install` builds your private manual into the new installation, so its lists of skills and commands come from that installation. Its lists of roles and routines capture your home commit at install time, so an edit to a live role or routine reaches the manual only at the next install. Run `px manual where` to see where your manual lives and whether both placed files (`MANUAL.md` and `manual.html`) match the active installation's manifest (`px status` prints the same `manual:` check against your installations' manifests, flagging missing, older, or edited files; `px sync` places missing files and replaces older generated copies, while keeping edited files). Run `px manual check` to verify that a tree's manual builds whole: every chapter is present, every skill, command, and routine has an entry, every link resolves, and every `px` command named in a chapter is answered by that tree.

## How to undo (`px rollback`)

Each install keeps the previous installation at `previous`. Before rolling back, run `px status` to confirm which installations `current` and `previous` point to and what the last completed switch was:

```sh
px status
px rollback --by YourName
```

`px rollback` switches `current` back one step to `previous`. Do not repeat a rollback blindly if a terminal disconnected before printing the result: running it twice steps back a second time and returns you to the installation you just left. Always read `px status` first.
