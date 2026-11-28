# A Praxis home

This folder is a private Praxis home: your context, memory, roles, bot maps and the private parts of skills. It is a
template. Copy it to `~/Praxis`, then replace every `<...>` in `praxis.yaml` and in `context/`.

Keep it private. Nothing in it is meant for a public repository, and it never lives inside your notes folder.

- `praxis.yaml`: where each handle points on this machine, how the doorways name you, and your own names for public
  skills.
- `context/`: what every agent reads first (`ENTRY.md`), who you are, what matters this year, your standing rules,
  and the private terms the release check looks for.
- `roles/`: one example role and the registry that says which role may use which skill.
- `bots/`: which roles appear in which product, and under what name.
- `skills/`: private overlays. `skills/briefing/` is an example. `skills/workflow-plan/data/settings.json` holds
  your standing settings for planning a workflow; empty until you decide them.
- `engine.json`: the workflow engine's settings for this machine, credential-free. No agent can start until it names
  your send guard. See `guide/workflows.md` in the repository.
- `tools.yaml`: which command performs each shared tool interface here; the workflow engine's `job.*` verbs are listed.
- `memory/`: empty, laid out as the memory contract describes.
- `state/`: work in flight (`open/`) and finished runs (`closed/`).

`px sync` writes the generated doorways into this folder (`CLAUDE.md`, `AGENTS.md`, `.claude/`, `.agents/`, `bin/`).
They are rebuilt on every sync; do not edit them.
