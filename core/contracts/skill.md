# Skill contract

A skill is a procedure for one kind of work.

## Folder

    skills/<name>/
      SKILL.md        required; frontmatter and procedure; at most 1,200 words
      references/     optional; longer material, read only when the procedure says so
      tools/          optional; scripts that only this skill uses
      examples/       optional

## Frontmatter

    ---
    name: <the folder name>
    description: <one sentence saying when to use this skill>
    scope: public | private
    needs:
      tools: [calendar.read, mail.draft]        # shared tools, by interface name (see tool.md)
      capabilities: [parallel-agents]           # optional helpers: parallel-agents, schedule, knowledge-graph, viewer
      memory: [workspace, role]                 # memory layers it reads or writes (see memory.md)
    ---

## Body, in this order

1. `## Purpose` in two lines.
2. `## When not to use`.
3. `## Inputs`.
4. `## Procedure` as numbered steps.
5. `## Output`: what is produced and where, by handle.
6. `## Done means`: the rule by which anyone can tell the work is finished.
7. `## Stop and ask`: the points where a person decides.

## Never in a skill

- A runner: no Orca, Hermes, dispatcher, pane, terminal session, worktree, or instruction to run "as a worker".
- A product or model: no Claude, Codex, GPT, Gemini, Opus, Sonnet, Qwen.
- A schedule: no times of day, no cron. Cadence belongs to a routine.
- A machine path: no `/Users/...`, no `~/.something`, no vault paths.

Use handles instead: `{memory:workspace}`, `{memory:role}`, `{context:north-star}`, `{knowledge}`, `{out:briefings}`,
`{tool:calendar.read}`. The private home resolves them (see context.md).

A handle the home does not set, a tool it does not map, or a file the skill must read that does not exist is never
guessed at. The step that needs it is done without it only where the skill says how; otherwise the step is not done,
the skill says which handle or file is missing and what was therefore not done, and it stops if its "done means"
needs that step. A record the skill itself owns is created on first use.

## Steps and what they change

A skill describes the whole procedure. A rewrite never removes something the reference can do. Any step that
changes something outside Praxis's own records carries its effect class from tool.md in brackets: `[draft]`,
`[edit]`, `[send]`. Whether such a step may run unattended is decided where the skill is scheduled, not in the skill.

## Public and private

A public skill holds no personal data: no names of people (roles are fine), no addresses, no account or record
numbers, no private places. What is personal goes in the private overlay, a folder of the same name in the home:

    <home>/skills/<name>/
      rules.private.md     hard-won rules that name people or places, word for word
      data/                lists and samples the skill reads ({skill:data})

When both exist they are read together and the overlay wins. A private skill lives wholly in the home.

A public skill may use something only some homes have, through a private skill of their own: a meeting follow-up, a
reading stream, general voice rules, a deck builder. It names the capability, never a private skill's name, and it
says, before the step that depends on it, what it does when the home has none: follow its own general rule, or say
plainly what was therefore not done. A home has the capability when `<home>/skills/` holds a skill that does that
work; the acting role uses it only if the registry lets it. Public text never promises that a later step, routine or
reader will act on what a skill writes unless the public tree contains that step.

A public text marks a place where a home may qualify a step with a line of its own, `<!-- private: <slot> -->`. The
slot names the kind of decision (`library-access`, `similarity-check`), never anything private; without a home the
line is an invisible comment. The home's `skills/<name>/placement.yaml` says which sections of its `rules.private.md`
go to which slot. An installation (install.md) composes the effective skill from the two: each private section word
for word at its slot, the sections given no slot at the end, nothing dropped. Where inlining is wrong for a skill (an
overlay that is a whole older procedure), `mode: manifest` installs a load order instead. The effective skill is
generated and reproducible from its sources, and never edited.

A home may know a public skill by a name of its own (a name it used before, say): `skill_names:` in
`<home>/praxis.yaml`, one line `<home's name>: <public name>`. The home's doorways then carry the skill under the home's
name, and the public name becomes a short name for it. Its overlay, lessons and records stay under the home's name.

## Products

Skills name tools by interface. An app or service is named only in a TOOL.md. The one exception is a product that
is the subject of the skill; list it in the frontmatter as `about: [Keynote]`.

## Where skills live

Universal skills: `core/skills/<name>/`. Skills that only make sense with one connection: `extensions/<name>/skills/<skill>/`.
Private skills: `<home>/skills/<name>/`. What a skill learns from use is appended to `{memory:skills}`, one file per skill.
A skill that belongs to a bundle lives in its `skills/<skill>/` (bundle.md) and is otherwise a public or private skill
like any other.

A `RELEASE-HOLD` file beside `SKILL.md` keeps reviewable source out of generated skill discovery and suppresses
its shared role instructions. Checkers still inspect the source. Remove that one marker only after independent
review and explicit release authority; later runtime generation/activation and native qualification are separate.

## References and lanes

The "never" rules apply to `references/` too; only the word limit does not. Material shared by several skills lives
in `core/references/<name>.md` and is cited as `{ref:<name>}`. Material that only a home's private skills share lives
in `<home>/references/<name>.md`, cited the same way; the home's `ref` handle names each such reference. A lane is a
sub-procedure inside its parent skill, `lanes/<short>.md`, at most 300 words, with its own "done means".

## Work for several agents

Say what is needed, not how it is run: "Have three independent reviewers assess the draft; none may see another's
assessment." The engine decides who and on which models.

## Keeping what was learned

A rewrite must not lose a hard-won rule. If the rules do not fit in 1,200 words, the procedure keeps the decisive
ones and `references/rules.md` keeps the rest, word for word.
