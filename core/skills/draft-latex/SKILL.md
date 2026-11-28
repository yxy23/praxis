---
name: draft-latex
description: Use to draft, revise or split LaTeX section files in a version-controlled paper repository, or to check that every citation resolves, with voice, citation and version-control discipline.
scope: public
needs:
  tools: [bib.check, repo.sync, repo.commit, repo.push, knowledge.search]
  memory: []
---

## Purpose

Refine the principal's own drafts into LaTeX section files that keep their voice, cite only what the bibliography
holds, and leave a clean commit history. The skill never originates the ideas.

## When not to use

- Prose outside a LaTeX repository: not this skill (proposal-write for proposals; otherwise a home's own writing
  skill, if it has one).
- Format conversion or a Word copy for collaborators: use the convert skill.
- A citation gap needing new literature: use the reading or research-survey skill.

## Inputs

- **Mode**: `draft <project> <section>` (default), `revise <project> <section>`, `split <project> <section>`, or
  `bib-check <project>`.
- **Project**: matched against the known paper repositories; if several match, ask; if none, list the available
  ones.
- **Source**: the principal's outline or notes (from the request or the paper's Knowledge section). Without them,
  refuse to originate and ask for an outline or notes: first drafts belong to the principal.
- The paper's project note, loaded through the paper loader. If it is missing, scaffold it there first; do not
  draft blind.

## Procedure

Read `references/conventions.md` for the repository layout, structure and commit conventions, and
`references/rules.md` for the rules kept word for word.

1. **Pre-write checklist (before any write).**
   - Load the paper context through the paper loader if not already loaded this session.
   - Read the voice rules that exist: the home's general voice rules (its writing skill), if it has them, and the paper
     voice pack in `{context:voice}`, if it exists. If neither exists, say so before the first write; the voice then
     comes from the principal's own prose in the repository and from `references/rules.md`. The paper pack governs
     how the paper earns a reframe, reconstructs inherited theory, moves between concrete and abstract, traces
     consequences through a mechanism, and completes inferential work at paragraph level. It does not require a
     claim-first paragraph, a fixed three-move sequence at every level, a new construct, or alternating sentence
     lengths.
   - Inspect the repository: status and existing diffs first. `{tool:repo.sync}` only when that is safe; otherwise
     use an isolated checkout or hold only the overlapping write. Never stash, reset or commit unrelated edits. A
     merge conflict halts the work: surface the conflicts, never resolve them automatically.
   - Read the bibliography's entry keys: it is the authoritative list of what can be cited. If it is missing, halt
     and ask the principal to regenerate it from the reference library.
   - Read the target section file, even when drafting new, to see whether it exists or holds placeholder content.
2. **Draft.** If the section already has substantive content (over 200 words), preserve it and revise instead;
   ask only if replacement versus revision is unresolved. Otherwise write `sections/<section>.tex`:
   - LaTeX structure per `references/conventions.md`; each paragraph completes one inferential task; keep the
     paper's existing section and paragraph architecture; let the controlling problem organize the section without
     forcing a fixed three-move sequence.
   - Cite only keys in the bibliography. Never invent a key. When unsure, write
     `[CITATION NEEDED: <topic or author year>]` inline.
   - Apply the voice rules read in step 1; use the exact terminology of the paper's project note.
   - Add the comment header, save, run step 5 on this section's citations, and commit
     `agent-draft draft: <section> <date>` `[edit]`.
3. **Revise: surgical edits only.** Read the section in full, identify the specific request, and make the minimum
   changes that address it. Preserve the author's voice, structure, terminology, citation choices and existing
   LaTeX conventions. Apply the voice rules to changed lines only, unless a broader voice edit is requested. Save,
   run step 5 if citations changed, commit `agent-draft revise: <section> after <reason> <date>` `[edit]`.
4. **Split.** When a section passes 500 lines or three subsections, move it into `sections/<section>/` with a main
   file and subsection files, update `main.tex` inputs, and commit `[edit]`.
5. **Bib-check.** Run `{tool:bib.check}` over the project. Report missing keys. Never create entries: the principal
   adds them to the reference library, regenerates the bibliography, then the check is rerun. Never edit the
   bibliography file by hand.
6. **Commit and push.** Commit after any section draft (even rough), after any meaningful revision, before ending
   a session and before handing off for review, staging only this task's changes `[edit]`. Use `human revise:` when
   the principal asks you to log their own edits and `fix:` for a small correction. Push only at a milestone: end of
   section, end of review cycle `[send]`.
7. **Report** every `[CITATION NEEDED]` placeholder left and every missing key at the end of the session.

## Output

The section file(s) in the repository, committed with the prefixes above; a list of citation gaps and missing keys.

## Done means

- Every citation in the touched sections resolves in the bibliography or is an explicit `[CITATION NEEDED]`.
- Revisions changed only what the request required; unchanged lines are untouched.
- Only this task's changes are committed; unrelated work is intact; nothing pushed except at a milestone.

## Stop and ask

- No outline or notes from the principal.
- The project matches several repositories, or none.
- Replacement versus revision of a substantive section is unresolved.
- A merge conflict, or overlapping uncommitted edits that cannot be preserved.
- The bibliography is missing.
