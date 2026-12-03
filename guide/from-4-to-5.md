# From Praxis 4 to 5

Praxis 4.5 was published as a runner and seven methods. Praxis 5 is a different shape: a public core of contracts,
skills and tools, a private home for everything personal, and doorways generated for each agent program. This page
says what changed and why.

## Why it changed

In Praxis 4 the runners were mixed into the agents and the skills. A skill could say which product ran it, which
model to use, when to run, and where on the machine its files were. That made every skill depend on one setup, and
it made a public edition hard: the personal parts were spread through the same files as the general ones.

Praxis 5 separates them.

- **Contracts first.** Every kind of part has a contract in `core/contracts/`: context, memory, skill, tool, role,
  bot, routine, engine, install, bundle. The checker enforces the parts that a program can check.
- **Skills hold procedure only.** No runner, product, model, schedule or machine path. Handles stand in for places,
  tool interfaces for programs, routing classes for models.
- **A private home.** Context, memory, roles, bot maps, tool implementations and the private parts of skills live in
  one folder outside the repository. Personal instances that used to sit in shared skills are in overlays.
- **Doorways are generated.** Agent files, entry files, terminal commands and Hermes profiles are built from the
  roles and the maps by `px sync`, and are never edited by hand.
- **Connections are optional.** Hermes, Orca and Obsidian each add something; none is required.
- **One record of memory.** The home's memory is the record; each product's memory is a cache.

## What happened to the 4.5 parts

- **The seven methods** (`convert`, `paper-fetch`, `reading`, `pdf-annotations`, `research-survey`, `vault-graph`,
  `vault-semantic`) are public skills in Praxis 5, rewritten to the skill contract. `vault-graph` and
  `vault-semantic` are in `extensions/obsidian/skills/`, beside the connector they need.
- **The runner and its graph engine**, the room coordination and the switchboard are not in Praxis 5. Praxis 5 has
  its own workflow engine, built on Burr: a job is a graph shown to the principal once and run only after approval;
  see [workflows](workflows.md).
- **The installer scripts and the configuration template** are replaced by the template home, `px install` and
  `px sync`. The 4.5 installer made nothing that `px install` reads or upgrades: an existing setup moves by hand,
  as below.
- **The Ingolstadt experiment's evidence record and its paper supplement**, which 4.5 published, are kept unchanged
  at `experiments/ingolstadt/` and `papers/icis-2026/`. They describe 4.5, not Praxis 5. The rest of 4.5 remains in
  the repository's history, at the tag `public/v4.5.0`.
- **The public catalog holds general procedures only.** 4.5 left personal workflows out as whole categories, and so
  does Praxis 5: the procedures for one person's day, inbox, travel, voice and teaching are private skills in that
  person's home. A public skill that can use such a capability names it and says what it does when a home has none.

## Moving an existing setup

1. Make a home from `core/template-home` and move your own context, memory and rules into it.
2. For each personal rule in an old skill, decide whether it is general (it can stay in a public skill, worded for
   anyone) or personal (it goes to that skill's overlay, `skills/<name>/rules.private.md`).
3. Put the old names of your skills and commands in a file and point the `praxis4-names` handle at it
   (`context: {praxis4-names: ...}` in `praxis.yaml`). `px sync` then moves old command files of those names (and
   agent files named as one of your roles) into a dated archive folder instead of leaving them beside the new ones.
   It does the same for old user-level skill folders of those names only while your home does not yet run from an
   installation. Once it does, `px sync` does not archive skill folders by that list: `px install` keeps the skill
   doorways, refuses a name it needs that an entry not Praxis's holds, and leaves any other such folder where it is.
   An obsolete entry of such a name that Praxis owns (a link into this clone, the home or the installation root, or a
   file Praxis generated) is removed instead; one that is not Praxis's is moved or kept, never deleted. The archive
   is not a recovery copy: copy anything you want to keep before you run `px sync` or `px install`.
4. If you want to keep an old name for a public skill, add it under `skill_names:`.
5. Run `px check`, commit the home, then `px install --by <your name>` and `px sync`.
