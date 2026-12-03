# Context contract

Context is what an agent must know before it acts. It is short by rule.

    <home>/context/
      ENTRY.md            what every agent reads first; at most 400 words
      principal.md        who the person is, how they work, how they want to be addressed
      north-star.md       what matters this year
      rules.md            standing rules, each one line with its reason
      voice/              voice packs: how the person writes, by genre and language
      loaders/<domain>/LOADER.md   how to assemble context for one domain; at most 300 words

## ENTRY.md says

Who the principal is in three lines; where memory, roles and skills are; the handful of rules that are never
broken; how to find the role for a request. It never restates a skill or a role.

## Loaders

A loader names what to read for a domain (a paper, a course, a programme) and the questions to answer before
working. It reads from memory and knowledge by handle and produces a short working brief. It is not a skill:
it has no output of its own. A loader folder may hold `references/` and `tools/` like a skill, and a private
loader lives in `<home>/context/loaders/` or in an added bundle's `loaders/` (bundle.md). Modes that change a record (closing a session, scaffolding a note) are
labelled with their effect class.

## Handles

`<home>/praxis.yaml` maps handles to places on this machine: `memory`, `context`, `knowledge`, `out:<name>`,
`state`, and the implementation of each tool interface. Skills, roles and loaders use handles only. `ref` also
names each added bundle's `references/<name>.md`, as an installation maps it.

## Budget

Entry 400 words. Role 600. Loader 300. Skill 1,200, loaded only when used. An agent that needs more reads a
reference, on purpose.
