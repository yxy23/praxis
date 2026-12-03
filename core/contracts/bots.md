# Bot contract

A bot is a doorway to a role inside a product. It is generated from the role and holds nothing of its own.

## The maps

Terminal commands are core: `<home>/bots/terminal.yaml` lists the roles that get one, whatever is connected. A role
named Alex is then started with `alex` in any terminal.

    bots:
      - role: coordinator
        name: Alex
        route: frontier          # a routing class from models.yaml, never a model name here
        provider: any            # optional: a provider this role must run on
        provider_preference: any # optional: a provider it should run on when available

A product's map, `<home>/bots/<extension>.yaml`, exists only while that extension is connected, in the same form with
`extension: <name>` above `bots:`. A 5.0 home kept its terminal commands in `bots/orca.yaml`: the command builder
reads `terminal.yaml`, then `orca.yaml`, then `hermes.yaml`, each optional, and a role gets one command.

## Which extensions are on

One rule, in `core/tools/connections.py`, used by setup, status, sync, connect and the builders: Hermes or Orca is on
when its map lists at least one bot (an empty map is off); Obsidian is on when `tools.yaml` maps `knowledge.app`. The
notes folder (`knowledge`) is core, not Obsidian's. A map that cannot be read whole or parsed is not "off": the
question stops.

## Connecting and disconnecting

Each extension has `extensions/<name>/connect.py` with `plan`, `apply`, `off` and `status`
(`adapters/extension.py`). `px connect <name>` and `px disconnect <name>` run it, commit only the files it names,
then install and sync. They do nothing while other home commits wait to be installed. `off` removes only what
`apply` recorded writing on this machine, and never deletes anything in the product itself (a Hermes profile, an
Orca bot): it names them.

## Generation

Each extension has a generator that reads ROLE.md and the map and writes what its product needs: a profile and
identity file for Hermes, a bot or seat for Orca, an agent file for Claude or Codex. Generated files say that they
are generated and are never edited by hand.

## Rules

- One role, many doorways, one memory. Whatever a bot learns that is worth keeping is written to `{memory:role}`.
  A product's own memory is a cache.
- A role appears in a product only if the map says so. Two doorways to one role in one product is an error.
- Deleting every bot loses nothing.
