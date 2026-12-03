# Roles and bots

## Roles

A role is a standing responsibility. It is not a model, a product or a bot. Each role has a folder in the home:

```text
~/Praxis/roles/<id>/
  ROLE.md         required; at most 600 words
  PROCEDURE.md    optional; how the role works day to day
  persona.md      optional; voice and manner
```

`ROLE.md` starts with frontmatter (`id`, `name`, `kind`, `skills`, `loaders`, `access`) and has four sections:
Responsibility (five lines at most), Decision rights (may, may not, must ask), Hands off to, and Memory. The
template home has one example, `roles/coordinator/ROLE.md`.

`roles/registry.yaml` lists every role with its id, name, kind and skills. It is the only list of which role may use
which skill. A role names skills; it never restates them. A role never names a model or a product, except a role
whose responsibility is a product itself, which lists it as `about: [<product>]`.

What a role learns that is worth keeping goes to `{memory:role}`, `memory/roles/<id>.md` in the home. Only that role
writes it; the principal may prune it.

Access is not authority: a role that can read something may not, for that reason, send, submit, spend or publish.

A role that replaced others may list `formerly: [<old name>, <old id>]`. Each old name keeps a terminal command that
starts the new role.

## Bots

A bot is a doorway to a role inside one product. The terminal commands are listed in `bots/terminal.yaml` in the
home, and each connected product has a map of its own, `bots/<product>.yaml`, written by `px connect`:

```yaml
bots:
  - role: coordinator
    name: Alex
    route: frontier          # a routing class from models.yaml, never a model name
    provider: anthropic      # optional: the provider this role must run on
```

`px sync` generates the doorways from the roles and the maps:

- for Claude Code, one agent file per role in `.claude/agents/`, in the home and at user level;
- for Claude Code and Codex, the entry files `CLAUDE.md` and `AGENTS.md`, which send every agent to
  `context/ENTRY.md`;
- one terminal command per bot of `bots/terminal.yaml`, named after it (`alex`), which starts the role in the home
  with the agent program its provider calls for; `alex --ask "<brief>"` runs it once and prints the answer, and
  `px ask alex --ask "<brief>"` does the same by role id or name;
- for Hermes, one profile per bot in `bots/hermes.yaml`, with an identity file written from the role (see
  [connections](connections.md#hermes));
- for Orca, the page of each bot in `bots/orca.yaml`, written from the role (see [connections](connections.md#orca)).

Every generated file says that it is generated. Do not edit one; change the role or the map and sync again.

## Rules

- One role, many doorways, one memory. Whatever a bot learns that is worth keeping is written to the role's memory in
  the home. A product's own memory is a cache.
- A role appears in a product only if the product's map says so. Two doorways to one role in one product is an
  error.
- Deleting every bot loses nothing.
- Routing decides the model each time. The map names a class; `models.yaml` in the home names the model.
