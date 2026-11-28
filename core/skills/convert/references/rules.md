# Hard-won rules, word for word (app names replaced by interface)

- NEVER auto-merge collaborator edits into a target file. Always stage, diff, and wait for explicit instruction.
- Bibliography file `bibliography.bib` is managed by the reference library's automatic export — never edit manually.
- Do not change the tracked-changes-converter refusal rule, the no-auto-merge rule, or the downloads-folder rule
  without explicit user approval — these are derived from prior incidents.
- Output path exists: for an authorized regeneration, archive the prior generated output in its adjacent
  `_archive/` and replace it. Preserve user-authored material; ask only if the intended replacement is ambiguous.
- Git working tree dirty: inspect the diff and preserve unrelated changes. Use an isolated checkout or a bounded
  patch where feasible; ask only about unresolved overlapping edits. Never stash, reset, or commit someone else's
  changes to clear the gate.
- BibTeX check finds missing keys: report list; do not auto-create entries (the reference library is single
  source of truth).
- Missing converter is a tool dependency; a dirty tree requires inspection and preservation, not an automatic stop
  for unrelated work.
- Downloads may hold an import copy when needed. The human-facing canonical artifact belongs in the owning folder
  and must be linked in the reply.
