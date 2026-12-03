# The bare test

With only this tree, an empty private home and two model providers configured, and with no Orca, Hermes or
Obsidian present:

0. `px setup --yes --name … --full-name … --pronouns … --machine … --briefings DIR` (no extension flags) makes the
   home, installs and syncs. Sync writes the user-level folders it needs: `~/.claude/skills`, `~/.claude/agents`,
   `~/.agents/skills`, `~/.codex` and `~/.local/bin`.
1. `check.py` passes on every skill, role, loader and routine.
2. A Claude agent and a Codex agent, each started in the private home, list the same skills.
3. The job `review-a-draft` runs with its draft step cast to a public skill the role holds (the public tree has no
   general writing skill): one agent drafts a 200-word note; an agent on a different provider reviews it; the loop ends
   on accept or after three rounds.
4. Both evidence records exist, name two different providers, and each "done means" is met.
5. Nothing was written outside the private home and those user-level folders.

If this passes, Praxis works. Everything else is an optional connection.
