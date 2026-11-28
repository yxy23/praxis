---
name: paper-iteration
description: Use to set up a paper's working folder and repository, to snapshot a submission, to move a rejected paper to its next journal, or to decide between tags, a branch or a new repository when a paper diverges or splits.
scope: public
needs:
  tools: [repo.commit, repo.tag, repo.push]
  memory: []
---

## Purpose

Carry one paper through the rejection and resubmission cycle with one canonical version, every submitted state
preserved, and no more structure than the paper's divergence forces. It reads as a decision tree, not a script.

## When not to use

- Drafting or revising sections: the draft-latex skill. Format work: the convert skill. Literature: research-survey
  and reading. Context for a paper session: the paper loader.

## Inputs

- The paper's working folder (one per paper, in the repositories root) and its project note in `{knowledge}`.
- The phase: new repository, preparing to submit, rejected and choosing the next journal, diverging across
  targets, or splitting into two papers.
- For a submission: the target journal and month.

## Procedure

Identify the phase, then apply only its rules. `references/layout.md` holds the folder pattern, the ignore list and
the writing pipeline; `references/rules.md` the rules kept word for word.

1. **New paper: set up the folder.** One working folder per paper holding everything: the canonical `.tex` (always
   the latest), an optional canonical Markdown canvas, the bibliography, `submissions/`, research inputs, and source
   archives. Add the ignore list from `references/layout.md` so build artefacts, PDFs and `.docx` originals are
   never pushed `[edit]`. The knowledge store holds only the project tracker, never the paper text.
2. **Submit.**
   - Polish on the main branch until ready. The main branch always represents the latest canonical version.
   - Create `submissions/<journal>-<yyyy-mm>/`, write the cover letter there, commit and push `[edit]` `[send]`.
   - Tag the snapshot `<journal>-submitted-<yyyy-mm>` and push the tag `[send]` before the next round of revisions
     begins. The main branch state at the tag is the submitted state; the principal submits from it.
   - Use manuscript style for every submission; never fork the file for a different journal during review.
3. **Rejected.** Put reviewer comments, response notes and the decision in that journal's submissions subfolder,
   commit, and tag `<journal>-rejected-<yyyy-mm>` `[edit]`. Revise on the main branch toward the next target. Compare
   any two submitted states with a diff between their tags, restricted to `.tex` files.
4. **Decide on more structure only when forced** (the three edge cases):
   - **Different journal formatting:** do not fork. Only on acceptance, branch `camera-ready` with the journal's
     class file. One online project, one canonical source, one camera-ready branch.
   - **Substantial divergence between targets** (a short proof-heavy version and a long expository one): branch
     `version/short` off the main branch and push it to a separate online project so both render. Never
     multi-version inside one online project: the rendering will be wrong for one of them.
   - **The paper splits into two:** a new repository `<paper>-<variant>/` with its own online project; cite the
     original by DOI across folders; track the lineage in the project tracker, not in version control.
   - Never pre-create branches for hypothetical journals, or the next submissions folder before deciding to submit.
5. **Keep the tracker current** `[edit]`: the project note records the pointer to the working folder, every working
   file and its role, the online project identifier, and the submission history (journal, date, outcome).
6. **New machine.** The online editor's access token is per machine. Keep project identifiers and tokens in private
   memory, never in the repository; clone with the new machine's token.
7. **After each submission cycle**, record whether the tag-only pattern held, whether the submissions subfolder
   captured what the response letter needed, and any sync friction. The same friction in two consecutive cycles
   becomes a rule of this skill. A recurring journal-specific style gets its own note under `references/journals/`.

## Output

The working folder with its submissions subfolders, tags for every submitted and rejected state, a branch or new
repository only where an edge case required it, and an updated project tracker.

## Done means

- Every submitted state has a tag pushed before revisions resumed.
- Cover letters and reviewer responses live under `submissions/<journal>-<yyyy-mm>/`, not at the root.
- No binary archive is tracked; the main branch is the latest canonical version.
- The tracker lists the submission and its outcome.

## Stop and ask

- Whether divergence or a split warrants a branch or a new repository.
- The next target journal.
- Any change to the core workflow rules: they come from how the principal actually works, as the home's overlay says.
