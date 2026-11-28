# Concepts

Each word below has one meaning in Praxis. The contracts in `core/contracts/` are the full statement; this page is
the short one.

**Principal.** The person Praxis works for. Agents prepare; the principal decides. The doorways name the principal
from the `principal:` entry of the home's `praxis.yaml`, or say "the principal" when there is none.

**Home.** The principal's private folder, `~/Praxis` by default. It holds context, memory, roles, bot maps, the
private parts of skills, and the generated doorways. It is never published. See [structure](structure.md).

**Public core.** This repository: contracts, public skills, shared references, tool interfaces, adapters,
connections and tests. It holds nothing personal.

**Knowledge store.** Where lasting knowledge lives: papers, notes, projects, ideas. Often a folder of Markdown notes,
which may be an Obsidian vault. It is not memory, and Praxis never writes its own run records there.

**Context.** What an agent must know before it acts, kept short by rule: `context/ENTRY.md` (at most 400 words),
who the principal is, what matters this year, the standing rules, voice packs, and context loaders.

**Context loader.** A short page that says what to read for one domain (a paper, a project) and which questions to
answer before working. It has no output of its own.

**Memory.** What persists between sessions. There is one record, in the home: the workspace (what is open, owed,
waiting, decided), decisions, what each role and skill has learned, people, ledgers. A product's own memory is a
cache.

**Skill.** A procedure for one kind of work, in a folder with `SKILL.md` (at most 1,200 words), and optionally
`references/`, `tools/` and `lanes/`. A skill names no product, model, runner, schedule or machine path.

**Overlay.** The private part of a public skill, in the home under the same name: `rules.private.md` and `data/`.
It holds what names people or places. When both exist they are read together and the overlay wins.

**Tool.** Something executable with a stated interface, named `<domain>.<verb>` (`calendar.read`, `mail.draft`).
A skill asks for the interface; the home says which command provides it on this machine.

**Effect class.** What a step or tool may change: `read`, `record` (Praxis's own records), `draft` (something a
person must still release), `edit` (a document the person owns), `send` (leaves the machine or commits the person).
See [safety](safety.md).

**Handle.** A name in braces that the home maps to a real place: `{memory:workspace}`, `{context:rules}`,
`{knowledge}`, `{out:briefings}`, `{ref:<name>}`, `{skill:data}`, `{tool:<interface>}`. Skills and roles use handles
only, so they hold no machine path.

**Role.** A standing responsibility with decision rights (may, may not, must ask) and a list of skills it may use.
It is not a model, a product or a bot. `roles/registry.yaml` in the home is the only list of which role may use
which skill.

**Bot, or doorway.** A way into a role inside one product: an agent file, a terminal command, a chat profile. It is
generated from the role by an adapter or a connection, and holds nothing of its own. Deleting every bot loses
nothing.

**Routing class.** A name such as `frontier` or `standard` that a bot map uses instead of a model. The home's
`models.yaml` says what each class means on this machine.

**Routine.** A skill, a cadence and a rule for what counts as finished. It contains no procedure. Each scheduled
time is one occurrence with one record. Scheduling comes from a connection; checking the records is the core's job.

**Workflow.** A bounded job that several agents carry out as a graph of pieces of work. The principal sees the whole
plan once and approves it or sends it back; nothing runs before the approval, and only an inspection's verdict
decides acceptance. The workflow engine, `core/engine/`, runs it; `px job` is its command. See
[workflows](workflows.md).

**Route.** How the workflow engine starts one piece's agent: as a Hermes agent, or as Claude Code or Codex in an Orca
terminal. The engine reads each agent's model and account from the program's own record.

**Connection.** An optional product that adds doorways or capabilities: Hermes, Orca, Obsidian. See
[connections](connections.md). Praxis works without any of them.
