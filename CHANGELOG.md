# Change list

What changed in each release of Praxis, newest first. The number of this copy is in `VERSION`; how numbers are chosen
and how a release is made is in `RELEASING.md`. Releases before 5.0.0 are listed in the public repository.

## 5.1.0, 3 December 2026

- `px job plan` works from an installation: the planning step takes its skill from the installed copy instead of
  refusing to start. (pull request 12)
- The installer records every file as it writes it and never writes through a link, so another program working in the
  build folder can no longer slip files into an installation or have them written elsewhere: the two installer limits
  stated with 5.0.0 are lifted, and what is left is said in the README's known limits. (pull request 11)
- The core no longer assumes Hermes, Orca or Obsidian: `px connect` and `px disconnect` switch each one on or off,
  writing and removing only its own files. (pull request 14)
- `px sync` keeps your own text in `~/.claude/CLAUDE.md` and `~/.codex/AGENTS.md`: it adds one marked line or block
  that brings in Praxis's entry, instead of replacing the files (`entry: replace` in `praxis.yaml` still replaces
  them). (pull request 14)
- `px setup` sets Praxis up on a computer in one command: the core first, then each optional connection asked about,
  each left off unless you say yes; and Orca can be connected, writing each bot's page only where it may. (pull
  request 15)
- Notes whose names hold accented or non-Latin letters are found, matched and left out alike, whichever of the two
  Unicode forms the disk stores them in. (pull request 16)
- A workflow can run from a room you made: the plan, each checkpoint and the end of the job appear there, and your own
  message there answers a checkpoint. (pull request 17)
- Bundles: `px bundle add`, `update`, `remove`, `list` and `check` add a body of work (skills, loaders, references) to
  your home from the tree or from a folder of your own, checked before anything changes. (pull request 13)
- You can start and steer a workflow from any agent's chat, alone or in a group, with `/workflow plan:`, `approve`,
  `send back`, `stop` and `status`: the agent carries only your own typed message, once, and a job answers only in the
  chat it was started in. (pull request 18)
- A bot you have made in Orca but not set up yet no longer stops `px sync`, `px connect` or `px install`: it is listed
  for you to set up, and nothing is written to it. (pull request 20)
- Every copy says its version: `px --version`, `px status` and each installation's record give the number, the
  commit, and whether that commit is a release; a copy that is not a release says so. (pull request 21)
- A manual for Praxis: `px manual build` and `px manual check` make it from the written chapters and from the skills,
  commands, tools, roles and routines themselves, and the check refuses a chapter that names a `px` command or verb
  the code does not answer; every install builds this home's own, `px sync` puts it where the home says, never over a
  page the owner edited (a page is the manual's only when its bytes are an installation's recorded ones), and
  `px status` says whether the page placed is that installation's. What the manual cannot read (a folder it cannot
  list, a link, a file that is not plain or not UTF-8) fails the build, the check and the release check with its
  reason. A manual the tool cannot build does not stop an install (the install goes on without it and says why); a
  fault writing it stops the install before anything switches. (pull request 22)
- The README, the guide, the template home and the licence are kept in the source and published from it, and the
  README and the guide now say what this release does (the template is the one `px setup` copies).

## 5.0.0, 28 November 2026

The first release of the new structure: a public core, a private home, and doorways generated from the home.

- Contracts for context, memory, skills, tools, roles, bots, routines and the engine, with a checker that enforces
  what a program can check.
- The public skills rewritten to the skill contract: procedure only, with handles for places, tool interfaces for
  programs and routing classes for models; what belongs to one person stays in that person's home.
- A private home, with a generic template to start from.
- The `px` command: check, install, roll back, sync, status, new skills, connections and jobs.
- The installation: `px install` builds one installed copy from a commit of the code and a commit of the home, checks
  it, and switches the agents to it in one step; `px rollback` goes one step back; `px status` names any difference
  from what was installed.
- Doorways generated for Claude Code and Codex, a terminal command per bot, and Hermes profiles.
- The Obsidian connector: a folder of notes as a knowledge graph.
- A release check for personal information, with the private terms kept only in the home.
- The workflow engine: a job is a graph of agents, shown once for approval and run only after it, on three routes,
  with acceptance decided by an inspection.
- Known limits: while the installer built a new copy, another program writing in its build folder could have files
  taken in, removed, or written outside the folder. Corrected in 5.1.0.
