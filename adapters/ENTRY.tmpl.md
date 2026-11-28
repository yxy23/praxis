# Praxis 5 entry

<!-- generated from adapters/ENTRY.tmpl.md by adapters/build_entry.py; edit the template, not this file -->

Read `context/ENTRY.md` in this folder in full and follow it. It says who the principal is, where memory, roles and
skills are, and the rules that are never broken.

**Handles.** A name in braces is a handle. `praxis.yaml` in this folder maps each one to a real place:
`{memory:workspace}`, `{context:north-star}`, `{knowledge}`, `{out:briefings}`, `{ref:<name>}`, `{skill:data}`.
`{tool:<interface>}` is a tool: `tools.yaml` gives the command that performs it on this machine. If a tool's status
there is not `verified`, say so before relying on it. If a handle is not set, a tool is not mapped, or a file a
step must read does not exist, do not guess: do the step without it only where the skill says how; otherwise leave
the step undone, say what is missing, and stop if the skill's "done means" needs it.

**Roles.** Roles are in `roles/`; `roles/registry.yaml` lists which role may use which skill. To act as a role, read
its `ROLE.md`, and its `PROCEDURE.md` and `persona.md` when present.

**Effects.** A step marked `[edit]` or `[send]` changes something outside Praxis's own records. `[send]` always needs
the principal. `[edit]` needs the principal's agreement unless producing that document is the skill's stated output.

**Private detail.** A skill's private rules and data are in `skills/<name>/` in this folder; read `rules.private.md`
there together with the skill. When the skill you loaded names its installation, its private rules are already in it
and it names where its data is: use those. This folder is then the working copy, and an edit here is not used until
it is committed and installed.
