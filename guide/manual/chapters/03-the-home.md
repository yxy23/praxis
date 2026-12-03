# The home

When your private notes, working state, and agent instructions live inside a software repository, every update risks overwriting your work or leaking personal details into a commit. When agent run logs and scratch state live inside your notes folder, searching your notes turns up operational clutter. Praxis separates three places on your computer: the public code tree, your private home (by default `~/Praxis`), and your long-term notes folder.

## What lives where inside `~/Praxis`

Your home is a git repository of plain text files. Each top-level folder has one job:

```text
~/Praxis/
  praxis.yaml       handles, installation settings, local skill names
  tools.yaml        maps tool interfaces to commands on this machine
  models.yaml       routing classes (standard, frontier, etc.)
  engine.json       workflow engine settings for this machine (out of git)
  context/          short files read before agents act
  roles/            role definitions and registry.yaml
  skills/           private skills and private rules for public skills
  bundles/          added bundles (tracked in bundles.yaml)
  routines/         scheduled routine definitions and OWNERS.yaml
  bots/             doorway maps (terminal.yaml, plus connected apps)
  memory/           durable working memory across sessions
  state/            local in-flight state, job folders, and caches
  bin/              generated px launcher and role terminal commands
```

### Context (`context/`)

Context is what an agent reads before acting, kept short by contract so everyday sessions stay focused:

- `ENTRY.md` (at most 400 words): who you are, where memory, roles, and skills live, the standing rules that are never broken, and how to pick a role. Every agent reads this first.
- `principal.md`: how you work and how you want to be addressed.
- `north-star.md`: what matters this year.
- `rules.md`: standing rules, one line each with its reason.
- `voice/`: writing guides by genre and language.
- `loaders/<domain>/LOADER.md` (at most 300 words): instructions for assembling context for one recurring domain (such as a project or course) without producing an output of its own (see [Context loaders](#ref-loaders)).

### Memory (`memory/`) and state (`state/`)

Memory holds conclusions and pointers that should outlive a conversation, never full transcripts. Every entry is dated and cites its source:

- `workspace.md`: current state of what is open, owed, waiting, and decided.
- `decisions/`: one dated file per decision that should persist.
- `roles/<id>.md` and `skills/<name>.md`: lessons learned from past runs, written by that role or skill and pruned by you.
- `people/`, `domains/`, `shared/`, `ledgers/` (append-only records), and `archive/` (pruned items kept so any prune can be undone).

State is machine-local operational data:

- `state/open/`: executions not yet reconciled, side-effect checkpoints, and open routine occurrences. Keep this folder intact because safe recovery without repeating work depends on it.
- `state/closed/`: reconciled logs that are disposable.
- `state/jobs/`: workflow run folders.
- `state/knowledge-index/`: the local search index for your notes folder.

## Procedure vs. data

Everything in your home falls into two categories:

- **Procedure** tells agents how to act: skills, private rules, references, tools, settings, roles, routines, context, and bundles. Procedure is committed in git. The code and the skills agents load (with your private rules, context loaders, the bundles' skills, and the references a skill names) are served from the pinned installation `px install` builds; your settings (`praxis.yaml` and `tools.yaml`), roles, routines, and the rest of `context/` are read live from your home (see [Chapter 2](#ch-02-installing-and-updating)).
- **Data** is what agents read and write as they work: `memory/`, `state/`, workflow run folders, and your long-term notes folder. Data is live.

Machine-local workflow settings (`engine.json`) stay out of git history and are read live, while `px status` tracks whether they have changed since the last install.

## What stays out of your home

Never store credentials, API keys, or sign-in tokens in `context/`, `memory/`, `skills/`, `engine.json`, or your notes. Long-term knowledge (papers, reading notes, project notes, and lasting ideas) belongs in your notes folder (`{knowledge}`), separate from `memory/`. Praxis feeds lasting ideas and decisions into your notes folder as linked notes, and never writes run logs or agent bookkeeping there.

## What a handle is

Skills, roles, and loaders never hard-code paths like `/Users/you/Documents` or app names like an email client. They write **handles** in curly braces, and `~/Praxis/praxis.yaml` resolves each handle to a real location on your computer:

| Handle | What it points to |
|---|---|
| `{home}` | Your Praxis home folder (`~/Praxis`). |
| `{context:principal}`, `{context:north-star}`, `{context:rules}`, `{context:voice}` | Files and folders inside `context/`. |
| `{memory:workspace}`, `{memory:role}`, `{memory:skills}` | Working memory and accumulated lessons inside `memory/`. |
| `{knowledge}` | Your long-term Markdown notes folder. |
| `{out:<name>}` | Output folders where deliverables land (for example `{out:briefings}`). |
| `{state}` | Machine-local working state. |
| `{tool:<domain.verb>}` | A tool interface mapped in `tools.yaml` (for example `{tool:mail.read}`). |
| `{ref:<name>}` | A shared reference file from the public tree or your home. |
| `{skill:data}` | A skill's private `data/` folder (read from the installed snapshot once installed). |

Because every procedure uses handles, moving a folder or setting up a second computer means changing one line in `praxis.yaml` instead of editing dozens of skills. If a skill asks for a handle your home does not set, it does not guess; it names the missing handle and stops when its completion rule depends on it.
