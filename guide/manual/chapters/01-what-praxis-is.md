# What Praxis is

When you use AI agents across several apps, your working life scatters. You repeat the same instructions in each chat window. A decision you made in one app disappears when you open another. If you switch tools or add a new model, you start over.

Praxis 5 keeps your working instructions, memory, and records in one folder of plain text files on your own computer, separate from every agent program. Any agent you start reads that folder first and writes what lasts back to it. Chat apps, terminal commands, and scheduled runners only open doorways to those files. If you replace an app or delete every bot, nothing is lost.

Praxis separates public software from your private folder. The public tree holds shared procedures, tool interfaces, contracts, and the workflow engine. Your private folder holds everything that belongs to you alone: who you are, what you are working on, your roles, your memory, and your private rules.

## The six parts and how they fit

**The home** (by default `~/Praxis`) is your private folder. It stores short-term context, open work, past decisions, lessons learned, role definitions, and private rules. It stays separate from the public code and separate from your long-term notes folder (papers, project notes, and ideas). Your home maps logical names called handles (such as `{knowledge}` or `{out:briefings}`) to real folders on your machine, so shared procedures work without hard-coding your paths.

**Roles** are standing responsibilities, such as a chief-of-staff role, a research role, or a writing role. Each role defines what it owns, what it may decide, what it must ask you before doing, and which skills it may use. A role never names a specific model or chat product because routing chooses the model when work runs. A terminal command or a bot in a chat app is only a doorway into a role.

**Skills** are written procedures for one kind of work, such as synthesizing several documents into one brief or filing a spoken idea as a linked note. A skill lists its inputs, numbered steps, output location, completion check, and the points where an agent must stop and ask you. Public skills contain no personal details; you layer your own private rules and data on top of them inside your home. See [the list of skills](#ref-skills) for every skill included.

**Tools** are executable commands with a fixed interface, such as reading mail, searching notes, or checking links. Skills ask for the interface rather than an app by name, and your home maps each interface to the program or script available on your computer. See [Tool interfaces](#ref-tools) for the full list.

**Routines** are scheduled runs. A routine pairs one role and one skill with a schedule, a limit on what it may change, and a record of every scheduled occurrence. Checking routine records tells you whether a scheduled job succeeded, skipped, failed, or went missing without relying on guesswork.

**Workflows** handle multi-step work across several models. When a task takes more than one step or needs independent review by a second model, a planning agent builds a plan as a graph of pieces, and the workflow engine shows you the whole plan on one page before any piece of it starts. No piece runs until you approve that page.

## One rule that holds everywhere

Access is never authority. Reading your mail, files, or calendar does not allow any role, skill, routine, or workflow to act on the outside world. Every tool declares what it changes, and anything that leaves your computer (sending an email, submitting a document, publishing a page, spending money, or changing a calendar commitment) waits for your explicit decision.

## Core first, connections by choice

Praxis works on its own from a terminal through the `px` command. You run `px status` to see what is installed, `px ask` to give a role a task, and `px job` to plan and run workflows. Connections to a notes app, a scheduled-agent runner, or a bot app are optional extensions. You switch each connection on only when you want it, and you can switch it off again without touching your home or your notes.
