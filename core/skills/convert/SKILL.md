---
name: convert
description: Use to convert a document between Word, LaTeX and Markdown, to stage a collaborator's tracked-changes edits for review without merging them, to merge approved edits, or to check that every citation key resolves.
scope: public
needs:
  tools: [document.convert, bib.check, repo.sync, repo.commit, repo.push, artifact.link]
  memory: []
---

## Purpose

Change a document's format with an audit trail. No content is originated; only the format changes, and
collaborator edits are never merged without an explicit instruction.

## When not to use

- Drafting or revising prose in a LaTeX section: use the draft-latex skill (it calls this one when a section must
  ship as Word).
- Voice or content review: that is a content concern, never a format one.

## Inputs

- **Mode**: `convert <file> to <format>` (default), `collab <file>` (stage collaborator edits), `merge <staged-file>
  <target>` (apply approved edits), or `bib-check <project>`.
- The source file, readable, and a writable target.
- For a paper, its context loaded first through the paper loader, especially its working folder.

## Procedure

Read `references/formats.md` for the format matrix and post-conversion cleanup before converting, and
`references/rules.md` for the rules kept word for word.

1. **Check the converter.** If `{tool:document.convert}` is unavailable, report the missing dependency and stop.
   If the source does not exist, report the path and suggest checking that the file has finished syncing.
2. **Inspect the repository before any write into it.** For a version-controlled paper repository, inspect status
   and existing diffs, then `{tool:repo.sync}` only when that preserves current work. A dirty tree is inspected and
   unrelated changes preserved: use an isolated checkout or a bounded patch where feasible; ask only about
   unresolved overlapping edits. Never stash, reset or commit someone else's changes to clear the gate. An
   unresolved overlap blocks the affected write, not a read-only conversion or a reviewable output outside the
   repository.
3. **Convert.** Apply the matrix in `references/formats.md`:
   - Word to LaTeX: map structure, add the conversion header, split a full paper into the project's section files.
   - Word to Markdown: keep headings, add a frontmatter skeleton, flag tables and figures.
   - LaTeX to Word: a one-way export; the source of truth stays in the `.tex`. Flag what will not render cleanly.
   - **Tracked changes:** never use a converter that flattens insertions and deletions to plain text. Convert with
     changes accepted, rejected or shown inline, as the task requires; if something subtle is missed (moves show as
     paired insertions and deletions), read the document's XML directly for the change markers.
   - A lossy conversion (complex tables, drawing code) still runs; flag each element needing manual review.
4. **Stage collaborator edits (collab).** Convert the collaborator's file to a dated staged file in the project's
   `collaborator/` folder, diff it against the current section, and show the diff. If in a repository, commit the
   staged file only, as `collaborator draft: <name> <section> revisions <date>` `[edit]`. **Never auto-merge.** Wait
   for an explicit "apply" or "merge".
5. **Merge (merge), only after that instruction.** Apply the approved changes to the live section and commit
   `agent-convert merge: <name> revisions approved <date>` `[edit]`.
6. **Bib-check.** Run `{tool:bib.check}` over the project's `.tex` files against the bibliography. Report keys
   used, keys defined and the missing list. Never create bibliography entries: the reference library is the single
   source of truth, and the bibliography file is generated from it and never edited by hand.
7. **Save.** A human-facing Word output goes in the owning project folder (or a type folder under
   `{out:briefings}` when no owner exists) unless the principal names another target; a downloads folder may hold
   only a temporary import copy. A LaTeX section goes in `<project>/sections/`; standalone Markdown beside its
   source. If the output path exists and regeneration is authorized, archive the prior generated output in an
   adjacent `_archive/` and replace it; preserve material the principal authored and ask only if the intended
   replacement is ambiguous.
8. **Commit and push.** Commit after any conversion that writes into a tracked repository, before ending a session
   and before handing off for review `[edit]`, staging only this task's changes, with the message form
   `<prefix> <action>: <description> <date>` (prefixes in `references/formats.md`). Push only at a milestone (end
   of section, after a review cycle), never after every commit `[send]`.

## Output

The converted file in its save location, linked with `{tool:artifact.link}`; for collab, the staged file and the
diff shown; for bib-check, the counts and the missing-key list; a list of elements flagged for manual review.

## Done means

- The output exists where step 7 says, and its link is in the reply.
- Every lossy element is named for manual review.
- No collaborator edit reached a live section without an explicit merge instruction.
- In a repository: only this task's changes are committed; unrelated work is intact.

## Stop and ask

- Before any merge of collaborator edits.
- Overlapping uncommitted edits in the repository that cannot be preserved.
- The replacement of an existing output is ambiguous.
- The bib-check finds missing keys: the principal adds them to the reference library and regenerates the bibliography.
