# Bundles

A real area of work rarely fits inside a single skill. It often requires several related skills, a domain context loader, shared reference documents, and reusable workflow seats or plan shapes. Copying those files one by one into your home makes updates messy and removal risky. A **bundle** packages one body of work into a single versioned folder so you can check, add, update, and remove it as one piece.

## What is inside a bundle

A bundle folder holds a `bundle.md` manifest and at least one skill, loader, or seat:

```text
my-bundle/
  bundle.md           manifest (name, version, description, scope, includes, needs)
                      plus up to 300 words of domain instruction
  skills/<skill>/     skills following the skill contract
  loaders/<domain>/   context loaders following the context contract
  references/         shared references cited as {ref:<name>}
  seats/<seat>.md     reusable role combinations (a role without a name)
  graphs/<name>.json  reusable workflow shapes without machine-specific models
  LICENSE             required for public bundles
  README.md           optional documentation for people
```

A bundle contains plain UTF-8 text files and folders only; executable scripts are accepted only inside a skill's `tools/` folder. A bundle never contains code that runs when added, hooks, schedules, credentials, accounts, tool mappings, model names, personas, or memory.

Nothing is merged or overwritten when you add a bundle. Every skill, alias, loader, reference, and seat name must be unique across the public tree, extensions, other added bundles, and your home (compared case-insensitively).

## Checking a bundle before adding it

Only add a bundle from a folder you wrote or trust. The bundle checker catches contract mistakes, broken references, missing licenses, and credential-shaped strings, but it cannot judge whether instruction text is safe. That is why `add` and `update` print the full instruction text for you to read before asking you to confirm.

To check a local folder without changing your home, run:

```sh
px bundle check /path/to/my-bundle
```

## Adding a bundle (`px bundle add`)

You can add a public bundle shipped in the Praxis tree by name, or a bundle from a folder on your own computer by path. Git URLs are refused before anything is read because remote git bundles are not supported.

```sh
px bundle add /path/to/my-bundle --by YourName
```

Before writing a single file, `px bundle add`:

1. Reads the source folder once into a snapshot and checks every file against the bundle contract.
2. Simulates a full `px install` on your home as it would look with the bundle in place, stopping cleanly if any name clashes, any `includes:` version is missing, or your home already has an unresolved problem (marked `(already there)` so you can fix the home first).
3. Prints everything the bundle adds, every tool interface, handle, or extension it needs, and its instruction text in full, then asks `Add?`.

When you confirm, Praxis copies the snapshot to `~/Praxis/bundles/<name>/`, records its version, source, commit (for tree bundles), and content hash (`sha256`) in `~/Praxis/bundles.yaml`, commits only those two paths, and offers to run `px install`.

Like any other change to the pinned part of your home's procedure, a bundle reaches agents only after `px install`, never before. Adding a bundle does not edit `roles/registry.yaml`; you decide which roles receive its new skills and loaders. Once added, a bundle's skill works like any public skill: you can add private rules in `~/Praxis/skills/<skill>/`, and its lessons record to `~/Praxis/memory/skills/`.

## Listing, updating, and removing

Inspect every added bundle, its recorded pin, whether its placed copy still matches its source, and whether it is active in the current installation:

```sh
px bundle list
```

Nothing updates itself automatically, even when the public tree advances. To update an added bundle from its recorded source or from a new folder path, run:

```sh
px bundle update my-bundle --by YourName
px bundle update my-bundle /path/to/newer-bundle --by YourName
```

`px bundle update` shows what changed (including the full instruction text whenever it changed), runs the same pre-install validation, asks `Update?`, commits, and offers to install.

To remove a bundle:

```sh
px bundle remove my-bundle --by YourName
```

Removal is refused if another bundle includes it, if `roles/registry.yaml` still lists one of its skills or loaders, if a skill cites one of its references, or if a role uses one of its seat ids. Once those links are cleared, removal deletes the bundle folder and its line in `bundles.yaml` in one commit. Any private overlays, lessons, and output handles you created stay in place and are named for you.

For scripted runs, `--yes` answers only `Add?`, `Update?`, `Remove?`, and `Install now?` (pair with `--no-install` to commit without installing). If a bundle lists an optional extension your home does not use, pass `--without <extension>` explicitly instead of letting it skip silently. See [px bundle](#cmd-px-bundle) in [Commands](#ref-commands) for the full command reference.
