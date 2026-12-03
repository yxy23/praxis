# Praxis entry

<!-- generated from adapters/ENTRY.user.tmpl.md by adapters/build_user_level.py; edit the template, not this file -->

{{Name}}'s Praxis home is `{{home}}`. Before acting, read `{{home}}/context/ENTRY.md` and `{{home}}/context/rules.md`
in full and follow them: who {{they}} is, where memory, roles and skills are, and {{their}} standing rules. If `{{home}}` does
not exist on this machine, Praxis runs on {{their}} {{machine}}: say so and work there; do not improvise from older files.

**Handles.** A name in braces in a skill is a handle. `{{home}}/praxis.yaml` maps each one to a real place:
`{memory:workspace}`, `{context:north-star}`, `{knowledge}`, `{out:briefings}`, `{ref:<name>}`, `{skill:data}`.
`{tool:<interface>}` is a tool: `{{home}}/tools.yaml` gives the command that performs it on this machine. If a tool's
status there is not `verified`, say so before relying on it. If a handle is not set, a tool is not mapped, or a file a
step must read does not exist, do not guess: do the step without it only where the skill says how; otherwise leave
the step undone, say what is missing, and stop if the skill's "done means" needs it.

**Roles.** Roles are in `{{home}}/roles/`; `{{home}}/roles/registry.yaml` lists which role may use which skill. To act
as a role, read its `ROLE.md`, and its `PROCEDURE.md` and `persona.md` when present.

**Effects.** A step marked `[edit]` or `[send]` changes something outside Praxis's own records. `[send]` always needs
{{name}}. `[edit]` needs {{their}} agreement unless producing that document is the skill's stated output.

**Private detail.** A skill's private rules and data are in `{{home}}/skills/<name>/`; read `rules.private.md` there
together with the skill. When the skill you loaded names its installation, its private rules are already in it and it
names where its data is: use those; the folder above is then the working copy, not used until committed and
installed. What a skill learns from use goes to `{{home}}/memory/skills/`.

**Knowledge.** {{Their}} notes, papers and projects are in {{their}} knowledge store, the folder of notes `{knowledge}` maps to.
Praxis keeps nothing of its own there.
