# Folder pattern, ignore list and writing pipeline

## Folder pattern (one per paper)

```
<repositories-root>/<paper>/
├── <main>.tex                       (canonical, always latest)
├── <main>.md                        (canonical MD canvas, optional)
├── references.bib
├── submissions/
│   ├── <journal>-<yyyy-mm>/
│   │   ├── cover-letter.md
│   │   └── (after rejection: reviewer-comments.md, response.md, decision.md)
│   └── <next-journal>-<yyyy-mm>/
├── (research inputs from the research-survey skill, e.g., literature-review.md)
└── (source archives: .docx, .pdf — ignored)
```

One per-paper folder, all working files together. The knowledge store holds the project tracker only — never the
paper text.

## Ignore list essentials

```
# LaTeX build artefacts
*.aux
*.bbl
*.blg
*.log
*.out
*.toc
*.fdb_latexmk
*.fls
*.synctex.gz
*.pdf

# Editor temp
.DS_Store
*.swp

# Source archives (not pushed to the online editor)
*.docx
```

The `*.pdf` rule covers both build artefacts and source-archive PDFs. `*.docx` keeps Word-format originals out of
the online project.

## Writing pipeline

Write in Markdown, render to TeX, push to version control, submit from the online editor. The Markdown is the
human-editable canvas; the TeX is the rendered artifact. Version control tracks both, with the main branch pushed
to the online editor. Other skills own the roles:

| Skill | Owns | Outputs |
|---|---|---|
| reading | Bibliography: processes library papers into notes, regenerates the bibliography, resolves citation keys | paper notes; bibliography export; Reading Log row |
| research-survey | Literature: backward and forward citation searches; bridge papers and citation gaps | reading-list ledger; synthesis brief |
| draft-latex | Prose: general and paper voice, inferential paragraph work, surgical edits | voice-checked sections committed with the `agent-draft` prefix |
| convert | Format translation and collaborator-edit staging without auto-merge | files in the per-paper folder |

Plus the paper loader (context at the start of any session) and this skill (tag snapshots, cover letters, journal
moves).

Skills coordinate by writing to known places: the per-paper folder; the project note in `{knowledge}` with its
`## Knowledge` section (append through the paper loader's knowledge mode); shared memory (project context, theory
concepts, decisions, people).

## Typical handoff sequence for one revision pass

1. Paper loader — load the paper's context.
2. research-survey (if needed) — identify new citations.
3. reading — process new library papers; regenerate the bibliography.
4. The agent reads the research output, decides what to incorporate, drafts revisions in the Markdown canvas.
5. draft-latex — draft or revise the section; commit.
6. convert (if needed) — Markdown/TeX translation; stage collaborator edits.
7. Push to the online editor's main branch at a milestone.
8. At submission time, this skill — tag the snapshot, write the cover letter, submit.

For minor revisions, only steps 1, 4, 5 fire. The full chain runs only when new literature comes in or the paper
is in a major-revision phase.
