# Using a skill

Suppose you have several PDFs and emails on one topic, and you need a single brief before tomorrow's meeting. Without a written procedure, you re-explain how to check your notes, flag contradictions across sources, and save the result in the right folder every time. With a skill, that procedure is written once, installed into your home, and followed the same way every time.

A skill is a procedure for one kind of work. Public skills cover common tasks; private skills in your home cover work specific to you. See [the list of skills](#ref-skills) for every skill available and when to use each one.

## Calling a skill by name

You can call a skill from any role session or directly from a terminal.

In a chat or terminal session with a role, name the skill and point it at your inputs:

```text
Use briefing on the files in this folder. Deadline is Friday; audience is the review committee.
```

Some skills also accept a short alias (such as `brief` for `briefing`) or a slash command (`/briefing`) in apps that support slash commands.

From a terminal, you can run a role once on a brief with `px ask`:

```sh
px ask coordinator --ask "Use quick-capture on this idea: ..."
```

Each role uses only the skills listed for it in your home's role registry (`roles/registry.yaml`). If you ask a role to run a skill outside its list, it tells you rather than improvising.

## What a skill reads

Every skill follows the same seven sections: purpose, when not to use it, inputs, numbered steps, output, a "done means" rule, and "stop and ask" conditions. Because the procedure is short (at most 1,200 words), an agent loads the whole skill only when you call it and reads longer guides in its `references/` folder only when a step asks for them.

Before running a skill, the agent checks two records in your home:

1. **The skill's lessons** in `~/Praxis/memory/skills/<name>.md`, where mistakes and fixes from earlier runs are recorded.
2. **Your home's handles and tools** in `praxis.yaml` and `tools.yaml`. Inside its procedure, a skill never names a disk path or a specific app. It writes handles such as `{memory:workspace}`, `{knowledge}`, `{out:briefings}`, and tool interfaces such as `{tool:mail.read}` or `{tool:knowledge.search}`. Your home resolves each handle to the real folder or command on your computer.

If a handle is not set, a tool is not mapped, or a required file is missing, the skill does not guess. It continues without that piece only if the procedure explicitly allows it. Otherwise it reports which handle or file is missing, states what was not done, and stops when its completion rule depends on that step.

## What `[draft]`, `[edit]`, and `[send]` mean

Any step in a skill that changes something outside Praxis's own records carries a bracketed label. Those labels come from the five effect classes defined for tools (see [Tool interfaces](#ref-tools)):

| Label | What the step does | When an agent may do it |
|---|---|---|
| (none) `read` | Reads files, mail, calendar, or notes; changes nothing. | Always allowed when the role has access. |
| (none) `record` | Writes Praxis's own bookkeeping: ledgers, run logs, or permitted memory. | Allowed to the skill that owns the record. |
| `[draft]` | Creates something outside Praxis that still waits for you to release it, such as an unsent email or a file in a staging folder. | Allowed in interactive sessions and routines whose ceiling permits drafts. |
| `[edit]` | Changes a document, note, or record that you own. | Allowed when producing or updating that file is the skill's stated output, or when you agree to the edit. |
| `[send]` | Leaves your computer or commits you: sending mail, submitting a paper, publishing, paying, or booking an event. | Always requires your explicit instruction, whatever role is running. |

A skill describes the full procedure, including outward steps when they exist, while schedules decide what may run unattended. A scheduled routine sets an effect ceiling (at most `read`, `record`, `draft`, or an `edit` that is the skill's own output, and never `send`), so unattended work cannot send or publish on your behalf.

## Private rules and local names

Public skills contain no personal names, accounts, or local folders. When you need a public skill to follow a rule specific to your work (for example, checking a particular source list or applying a personal naming convention), put that rule in your home under a folder with the same skill name:

```text
~/Praxis/skills/<name>/
  rules.private.md     your private rules, kept word for word
  placement.yaml       optional: maps rule sections to slots in the public skill
  data/                private lists or files the skill reads as {skill:data}
```

Public skills mark places where a home may qualify a step with an HTML comment on its own line (`<!-- private: <slot> -->`). When you install a new version of your home, Praxis composes the public `SKILL.md` and your `rules.private.md` into one effective skill file inside the installation. Each section named in `placement.yaml` is inserted word for word at its slot, and any unmapped section is appended at the end. Nothing is reworded or dropped. You never edit the installed file directly because the next install rebuilds it from your sources.

If you prefer to call a public skill by another name, map it under `skill_names:` in `~/Praxis/praxis.yaml`:

```yaml
skill_names:
  my-notes: quick-capture
```

After you install and sync, your doorways expose the skill under `my-notes`, while `quick-capture` remains a short name for it, and your private manual lists it as `my-notes`, reached by links to either name. Your private rules, lessons, and records stay under your chosen name.

To create a brand-new private skill from the standard outline, run:

```sh
px new-skill my-procedure --private
```

Fill in the generated `SKILL.md`, add its name to a role in `~/Praxis/roles/registry.yaml` and that role's `ROLE.md`, then commit, install, and sync.
