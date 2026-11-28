# Changelog

## 5.0, 27 November 2026

A new structure: a public core, a private home and generated doorways.

- Contracts for context, memory, skills, tools, roles, bots, routines and the engine, with a checker
  (`core/tools/check.py`) that enforces what a program can check.
- Public skills rewritten to the skill contract: procedure only, with handles for places, tool interfaces for
  programs and routing classes for models. Personal instances moved to private overlays, and procedures that only
  make sense for one person's office stay in that person's home as private skills.
- A private home, with a generic template in `core/template-home/`.
- The `praxis` command (`adapters/praxis_cli.py`): check, install, rollback, sync, status, new skills, connections,
  jobs.
- The installation: `px install` builds one installed copy from a commit of the clone and a commit of the home,
  checks it, and switches the agents to it in one step; `px rollback` goes one step back; `px status` names any
  difference from what was installed.
- Doorways generated for Claude Code and Codex, terminal commands per bot, and Hermes profiles.
- The Obsidian connector: a folder of Markdown notes as a knowledge graph.
- A release check (`core/tools/check_release.py`) for personal information, with terms kept only in the home.
- The workflow engine in `core/engine/`: a job is a graph of agents, shown to the principal once and run only after
  approval, on three routes (a Hermes agent, Claude Code or Codex in an Orca terminal), with each agent's model and
  account read from the program's own record and acceptance decided only by an inspection. Its commands are
  `px job`; its two skills, `workflow-plan` and `workflow-inspect`, are held. It needs Burr.

The Praxis 4.5 runner, its graph engine and its installer scripts are not part of 5.0. See
[from Praxis 4 to 5](guide/from-4-to-5.md).

`experiments/ingolstadt/` and `papers/icis-2026/` are the Ingolstadt experiment's evidence record and its paper
supplement, made with release 4.5 and kept here unchanged; they describe 4.5, not 5.0.

Known installer limits in 5.0.0. Both `px install` and `px install --check` create and write a temporary build
directory under the installation root. This version derives part of its record of the build's contents from a later
inventory, rather than retaining the expected contents from every write. Files added or changed by another process
before that inventory can therefore be accepted into an installation, or removed when the build is discarded,
including after a successful check or a validation failure. A successful manifest check does not distinguish those
contents from what the build was intended to produce.

Some composition writes also follow a symbolic link placed at a build-file name. This can overwrite a file outside the
build directory, even when the command subsequently refuses and never switches the active installation. `--check`
builds files too; it is not a read-only operation.

The reproduced failures involved another writer changing the in-progress build directory. Keep that directory private
to the build and prevent other processes from changing it while the command runs. The install lock serializes
cooperating install and rollback commands; it does not exclude editors, synchronizers or other programs. Running as
one person is not evidence that there is no other writer.

Some replacements and removals have a further interval between checking a file and renaming or unlinking it. Those
checks are not atomic conditional operations: a concurrent change during that interval is not guaranteed to be
preserved. This limitation also applies to affected destinations outside the build directory. A correction to the
build's record and writes is in progress; it is not included or cleared in this release.
