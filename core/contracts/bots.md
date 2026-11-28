# Bot contract

A bot is a doorway to a role inside a product. It is generated from the role and holds nothing of its own.

## The map

`<home>/bots/<extension>.yaml`, one per connected product:

    extension: hermes
    bots:
      - role: coordinator
        name: Alex
        route: frontier          # a routing class from models.yaml, never a model name here
        provider: any            # optional: a provider this role must run on
        provider_preference: any # optional: a provider it should run on when available
        channels: [desktop]

## Generation

Each extension has a generator that reads ROLE.md and the map and writes what its product needs: a profile and
identity file for Hermes, a bot or seat for Orca, an agent file for Claude or Codex. Generated files say that they
are generated and are never edited by hand.

## Rules

- One role, many doorways, one memory. Whatever a bot learns that is worth keeping is written to `{memory:role}`.
  A product's own memory is a cache.
- A role appears in a product only if the map says so. Two doorways to one role in one product is an error.
- Deleting every bot loses nothing.
