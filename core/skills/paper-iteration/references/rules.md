# Hard-won rules, word for word (app names replaced)

- master branch always represents the latest canonical version of the paper
- never fork the file for a different journal during the review cycle — use manuscript style for all submissions
- tag every submission snapshot before the next round of revisions begins
- cover letters and reviewer responses live under submissions/<journal>-<yyyy-mm>/, not at the repo root
- source archives (.docx, .pdf) belong in the per-paper folder but go in .gitignore — never push binary archives to the online editor
- Do not multi-version inside one online project: the rendering will be wrong for one of them.
- Do not pre-create branches for hypothetical journals. Do not pre-create the next `submissions/<journal>-<yyyy-mm>/` folder before deciding to submit. The simple version (tag + cover letter) is enough until either substantial divergence or a paper split forces a branch or fork.
- The online editor's token is per-machine. Project IDs and machine tokens belong in a private memory file — never commit them.
- The tracker does not hold paper text.
- If the same friction appears in two consecutive cycles, promote the rule to the skill as a constraint.
- Do not modify the core workflow rules without explicit user approval — they are the principal's own way of iterating papers, not generic academic-publishing convention.
