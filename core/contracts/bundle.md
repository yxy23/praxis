# Bundle contract

A bundle is a folder that adds one body of work to a home: the skills, loaders, references and seats that work
needs, named and versioned together so that they are checked, shared, added and removed as one. It is not a product,
a runner or a role, and nothing in it runs when it is added.

## Folder

    <name>/
      bundle.md         required; frontmatter and instruction; at most 300 words below the frontmatter
      skills/<skill>/   skills, under skill.md unchanged
      loaders/<domain>/ loaders, under context.md unchanged
      references/       material several of its skills share, cited {ref:<name>}; a reference may carry `about:`
      seats/<seat>.md   reusable combinations for the engine (below)
      graphs/<name>.json   example plans as shapes (below)
      LICENSE           required when public
      README.md         optional; for people, never read as instruction, and checked like every other file

A bundle holds at least one skill, loader or seat. It holds files and folders only: no link, no hidden entry, nothing
that is not UTF-8 text, no control character other than tab and newline and no direction character in a file or a
name, no `THIRD-PARTY.md` and no `*.private.md`. Its skills, loaders, references and seats are named
in lower-case letters, digits and single hyphens. A file that can run (an executable bit, or a first line `#!`) is
accepted only in a skill's `tools/` (skill.md). Besides a skill's `tools/`, a bundle holds only the text kinds of this
contract (`.md` files, `LICENSE`, `graphs/*.json`). An interface several bundles need is proposed to `core/tools/`
(tool.md).

## bundle.md

    ---
    bundle:
      name: <the folder name>          lower-case letters, digits and single hyphens
      version: 1.2.0                    major.minor.patch, raised by its author on every change
      description: <one sentence: the work this bundle equips a home for>
    scope: public | private
    license: MIT                        an SPDX identifier; required when public
    includes: [<bundle>@<major.minor>]  other bundles this one uses; optional
    needs:
      tools: [files.read]               shared tool interfaces its skills ask for (tool.md)
      capabilities: []                  as in skill.md
      handles: [out:<name>]             handles the home must set (context.md)
      extensions: []                    obsidian | hermes | orca: what its skills cannot do without
    ---
    <instruction to the agent>

The `bundle:` block is the three-key header of an existing open bundle format, kept so that tools which read that
format can read this one. The body is instruction, read the way a loader is read when work enters the bundle's
domain: what the work is, which loader or skill to start from, and what must never happen in it. What the bundle is
for, said to people, goes in `description` and `README.md`. A skill may not name a product it runs on, so an
extension a bundle needs is said here, under `needs.extensions`, and nowhere else.

## Seats and graphs

A seat is a combination that is worth reusing: a role without a name.

    ---
    id: <the file name>
    kind: domain | specialist
    skills: [...]         skills of this bundle or of a bundle it includes
    loaders: [...]
    tools: [...]          expected, never a limit
    route: <class>        optional; a routing class of the home, never a model or a product
    ---
    ## Responsibility     five lines at most
    ## Decision rights    may / may not / must ask
    ## Done means         how anyone can tell its piece of work is finished

A home that wants a seat as a standing role copies it to `roles/<id>/ROLE.md`, adds a name and an access profile, and
enters it in the registry (role.md). A seat's id is never a role's id. A graph is a shape in the engine's format
without `model`, `route`, `account`, `planner` or `plan_review` anywhere: the planner fills those from the home.
Seats and graphs reach the planner in a later change; until then they are checked and carried, not planned with.

## Where bundles live

- Public bundles that ship with the tree: `bundles/<name>/`. A home uses one only by adding it, which copies it.
- A home's bundles: `<home>/bundles/<name>/`, its own private bundles and copies of bundles from elsewhere.
- `<home>/bundles.yaml` holds one line per added bundle, `<name>: {version, scope, source, commit, sha256, added,
  by}`: `source` is `tree` or `folder:<path>`; `commit` is the tree's full commit (none for a folder); `sha256` is the content hash of what was placed (each
  file's path, whether it is executable, and the hash of its bytes, in order). A bundle not listed is not installed.

## Adding, updating, removing

    px bundle add <name | folder>
    px bundle update <name> [<source>]
    px bundle remove <name>
    px bundle list
    px bundle check <folder>

- A bundle comes from the tree or from a folder on the person's machine. A git address is refused at the first
  check, before anything is read: bundles from a git address are not available yet.
- A bundle is added from a folder you wrote or trust. The check finds mistakes; it does not make a stranger's bundle
  safe. `add` prints these two sentences before it asks "Add?".
- `add` reads the source once, stages that copy in the home, checks it (below), shows what it adds, what it needs and
  its instruction in full, asks, places it by one rename, writes its line, and commits those two paths only. The same
  source at the same pin is "nothing to do"; the same name at another pin is `update`.
- `update` does the same over an added bundle, showing what changes; the instruction text in full where it changed.
- Before `add`, `update` or `remove` asks or writes anything, the home as it would leave it (the staged version in
  place, or the bundle gone) goes through the installer's own path up to its switch, as `px install` takes it: its
  inputs, the installation root, the build and validation with the composition, and the doorways. The verb goes on
  only when that ends with no problem at all; each problem refuses it, named, with nothing written, and one the home
  as it is already has is marked "(already there)": correct the home first. A name, a reference or an include that
  clashes or no longer resolves, and a bundle that includes this one and would no longer be met, are found there.
  What cannot be told (a read that fails or an answer cut short) stops the verb as not known. A verb with nothing to
  do exits 0 only when the installer would take the home as it is.
- HEAD and `bundles.yaml` are read again immediately before the first write and before the commit; when either is
  not what was checked, the home changed while `px bundle` was asking, and the verb stops.
- Before its first write a run notes its exact change in the home's git folder. A later run on that bundle finishes
  a stopped one only when the home holds exactly that change and nothing else uncommitted under `bundles.yaml` and
  `bundles/`, and when the installer would take the home with that change, checked as above; any other uncommitted
  change there, or a `bundles.yaml` not as `px bundle` writes it, stops every run, named. After a commit, HEAD is
  compared with what was written and with the HEAD that was checked; what git ignores is refused before anything is
  written.
- `remove` is refused while the installer would refuse the home without it (another bundle includes it, a skill or
  loader cites one of its references, the home names one of its skills), the registry lists one of its skills or
  loaders, or a role has one of its seats' ids; otherwise its folder as committed and its
  line go in one commit. Overlays, lessons and records the home kept stay where they are, and are named, as are the
  `out:` handles it needed that `praxis.yaml` still sets. A registry that cannot be read whole stops the removal.
  Git history holds what was removed.
- A bundle reaches agents at `px install`, never before: it is part of the home's procedure (install.md), installed
  from the home commit. A removal leaves them at the next install, and a rollback returns to the installation that
  had it. Nothing updates itself, and a later core does not change a tree bundle a home has added until `update`.
- With `--yes` only the questions Add, Update, Remove and Install now are answered; any other question needs its own
  flag (`--without <extension>`) or stops with exit 2. `--by` names who added it. A run that names an installation
  never changes the home's procedure.

## Composition

- A bundle uses another by naming it in `includes`; that bundle must be added at the same major version and at least
  that minor version. A seat's skills and a `{ref:}` resolve in the bundle, in a bundle it includes, or in the tree.
- Nothing is merged or overridden. Each skill, alias, loader, reference and seat name is unique across the tree, its
  extensions, the added bundles and the home's own, compared as a case-insensitive disk compares names; two of one
  name stop the add and the install. A bundle's name is
  never the name of one of the tree's bundles unless it is that bundle.
- A bundle's skill is used like any public skill: its private overlay is `<home>/skills/<skill>/`, its lessons go to
  `{memory:skills}`, and the registry alone decides which role may use it. `px` never edits the registry.

## Public and private

- Every file of a public bundle follows the public rules of skill.md: no names of people, addresses, accounts,
  private places or machine paths, and products only where its `about:` lists them. It names its licence and ships
  `LICENSE`. In any bundle `about:` lifts the app and product rules only, never a model name, a runner, a schedule
  or a machine path.
- A private bundle lives only in a home, holds the person's own material, and is never part of a release.
- A public bundle never includes a private one. Placing a bundle in the tree is a change to the public core.

## Check

`core/tools/check_bundle.py <folder> --tree <tree> --home <home> --source <folder|tree> [--include <folder>]...`
looks at every entry without following anything, then checks the manifest and its fields, credential-shaped strings
in every file, every skill, loader, reference and seat against its contract and every `.md` file, `README.md` included,
with the tree's `check.py` in its bundle mode (no skip rule; its words matched in any case; an answer that does not
complete fails), seat routes,
graph shapes, seats and references through `includes` (each include's version and scope met), each tool in `needs`
against the tree's interfaces, `LICENSE`
when public, and, for a public bundle, the release check's generic patterns and the home's private terms (the
`includes:` line is not an address). `px bundle` adds the would-be home's validation by the installer (above) and
what the installer does not check: seats against the home's roles and the other bundles' seats, a folder bundle named
like one of the tree's, and the registry and roles on update and removal. The installer runs the checker again on every listed bundle as it builds. A checker cannot judge
instruction text: that is why add and update show it.

## Never in a bundle

- Code that runs on adding, a schedule (cadence belongs to a routine), or a hook.
- A credential, a key, an account, an implementation mapping or a model name.
- A persona, or the home's own memory, context or records.
