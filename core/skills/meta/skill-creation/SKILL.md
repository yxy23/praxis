---
name: skill-creation
description: Use when a new skill must be created, or an existing one extended, so that it is authored once in its source tree, passes the contract check, reaches every doorway when installed, and appears in the skills catalog.
scope: public
needs:
  tools: [skill.check]
  memory: [decisions]
---

## Purpose

Turn a recurring kind of work into a skill that works everywhere it is invoked. The procedure must complete in
full; a half-integrated skill is invisible, unroutable or fails when called.

## When not to use

- The new behaviour is a mode of an existing skill, or shares more than 70% of its procedure with one: add a
  section or a variant to that skill instead (step 1).
- Editing the wording of an existing skill with no change in what it does: edit the source directly and run the
  check (step 9).
- Moving learnings into existing skills: a proposal to that skill (`{memory:skills}`), as the role's learning loop says.

## Inputs

- The kind of work, the requests that should trigger it, and what it produces.
- Any prior material: earlier drafts, memory excerpts, exemplars, rules already learned.
- The nearest existing skills and their triggers.

## Procedure

1. **Evolve or create.** Create a new skill only when the workflow is genuinely different, the constraints differ
   significantly, or the principal calls it by a name that matches no existing trigger. When the distinction is
   unclear, inspect the nearest existing skills and their triggers and prefer a bounded extension that fulfils the
   request. Ask only if the choice changes the intended workflow or a consequential boundary.
2. **Decide the scope.** After stripping personal identifiers, paths and per-user state, is the residual pattern
   useful to a stranger? Yes: `scope: public`, with anything personal in the private overlay. No (voice rules with
   real exemplars, personal preferences, a skill tied to one course code, journal role or named collaborator):
   `scope: private`, in the home only. If unsure, choose private; it can be promoted later.
3. **Name and place it.** A short, lowercase, hyphenated name. Public skills go in the public skill tree; private
   skills under `{home}`. Author only there: never edit an installed copy, because the next install
   replaces it. A public skill holds nothing personal at any time, so there is no fuller private copy of it: what is
   personal goes in the home's overlay. A release is checked, never scrubbed.
4. **Write SKILL.md to the skill contract.** Frontmatter: `name` (the folder name), a `description` that is one
   sentence naming the requests that should trigger it, including natural-language phrasings the principal is
   likely to use, `scope`, and `needs`. Then the seven sections in order. At most 1,200 words, handles instead of
   paths, tools by interface, no runner, product, model or schedule. Every step that changes something outside
   Praxis's own records carries its effect class in brackets.
5. **Put every behavioural rule in SKILL.md.** Any rule that says must, always, never or required goes in the
   procedure or its Stop and ask, not only in a reference, an overlay or a knowledge file. Only SKILL.md is loaded
   when the skill runs; a rule kept elsewhere is dormant (see `references/rules.md`). Longer material goes to
   `references/`, read only when a step says so; overflow hard-won rules go word for word to `references/rules.md`.
6. **Add sub-structure if it dispatches by a typed parameter** (outlet, journal, audience, programme). Write one
   file per value, public ones in `references/<type>/`, personal ones under `{skill:<name>}`, and have the procedure
   say: once the value is identified, load its file before working. Skip this if there is no typed parameter.
7. **Seed what is already known.** If there is real seed material (prior memory excerpts, canonical exemplars,
   corrections), write it to `references/rules.md` (public) or the overlay's `rules.private.md` (personal). For a
   fresh skill with no prior material, write nothing; learnings accumulate as the skill runs.
8. **Write the overlay** when the skill is public but has personal rules or data: `{skill:<name>}` with
   `rules.private.md` and `data/`. App quirks go there under `## Tool notes: <app>`.
9. **Check it.** Run `{tool:skill.check}` on the folder until it passes.
10. **Make it reachable `[edit]`.** Add it to the roles that may use it (each `ROLE.md` and `roles/registry.yaml`).
    A private skill reaches the agents when it is committed to the home and installed (`px install`); a public one
    goes to the principal as a proposal and lands by pull request, then is installed. The install builds every
    doorway, so invoking the skill by name works in any agent. Never copy files into a program's skill folder by
    hand.
11. **Keep a public skill public.** Run the release check (`px check`) and move anything personal it finds to the
    overlay; a release is built and checked as a separate copy, never published from the working tree.
12. **Update the catalogs `[edit]`** the home keeps. In the same pass: its full skills catalog, never in `{knowledge}`
    (increase the count, add a quick-reference row, and add a section with when, what it does, modes and an example) and, for a public skill, its user guide to the public skills (catalog
    row and what must be set up). Where the home keeps neither, say so in the report; otherwise this step cannot be
    skipped: an undocumented skill is callable but invisible, and small omissions accumulate until the catalog no longer
    matches what runs.
13. **Audit before declaring done.** Confirm that each artifact exists: source SKILL.md, the overlay if any, the role
    entries, the doorway entry after the install, and both catalog entries where the home keeps the
    catalogs. Any missing one means the integration is incomplete. Every agent that creates a skill completes all steps,
    not only the source-side ones.

## Output

A skill folder that passes the check, its overlay where needed, its role entries, a working doorway entry once
installed, and updated catalog entries. Common failures are listed in
`references/rules.md`.

## Done means

- `{tool:skill.check}` passes on the folder.
- Invoking the skill by name works after the install.
- The catalog (and, if public, the user guide) lists it, or the report says the home keeps none.
- No rule saying must, always or never lives only outside SKILL.md.

## Stop and ask

- Whether to extend an existing skill or create a new one changes the intended workflow or a consequential
  boundary.
- Public or private is unclear and the skill carries material that could identify a person.
- A catalog or user-guide update is blocked and the only way past it is to skip the check.
