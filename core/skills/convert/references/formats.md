# Format matrix and conventions

## Word to LaTeX

Post-conversion cleanup:
- Verify section structure mapped to `\section{}`, `\subsection{}`
- Footnotes to `\footnote{}`
- Bold to `\textbf{}`, italic to `\textit{}`
- Tables: simple to `tabular`; complex tables get a flag for manual review
- Figures: `\includegraphics{PLACEHOLDER}` with original filename in a comment
- Append the bibliography command (`\bibliography` with the project bibliography file) if absent
- Add comment header at top:

```latex
% Converted from: <source filename>
% Conversion date: <YYYY-MM-DD>
```

For full-paper conversion, split into section files matching the project convention:

```
sections/
  introduction.tex
  theory.tex
  methodology.tex
  conclusion.tex
```

## Word to Markdown

- Headings preserved as `#`, `##`, `###`
- Add YAML frontmatter skeleton (`title`, `date`, `source`)
- Flag tables and figures for manual review

## LaTeX to Word

Convert with the bibliography and citation processing. Treat as one-way export: source of truth stays in `.tex`.
Flag any LaTeX-specific features that won't render cleanly (TikZ, custom macros, complex math environments).

## Markdown to LaTeX

Often needed for transfer from the knowledge store to the paper repository.

## Tracked changes

Three options: accept all changes then convert; reject all changes to get the original; show all changes inline
(insertions and deletions both visible). If the converter misses something subtle (e.g., move operations are
flagged as paired ins/del), inspect `word/document.xml` inside the .docx directly. Look for `<w:ins>`, `<w:del>`,
and `<w:moveFromRangeStart>` / `<w:moveToRangeStart>` markers.

## Collaborator stage, step by step

1. Convert the collaborator's edits to a staged file: `collaborator/<name>-revisions-<YYYY-MM-DD>.tex`.
2. Diff against the current section.
3. Show the diff to the user. Do NOT apply changes automatically.
4. Commit the staged file (not merged yet) if in a repository: `collaborator draft: <name> <section> revisions <YYYY-MM-DD>`.
5. Wait for explicit "apply" or "merge" instruction.

After approval: copy the staged file over `sections/<section>.tex` and commit
`agent-convert merge: <name> revisions approved <date>`.

## Save locations

| Output | Default location |
|---|---|
| Word (.docx) export | The owning project folder; `{out:briefings}/<type>/` if no owner exists |
| LaTeX section in a paper repository | `<project-folder>/sections/<section>.tex` |
| Markdown standalone | Same directory as source unless specified |
| Collaborator stage | `<project-folder>/collaborator/<name>-<section>-<YYYY-MM-DD>.tex` |

## Commit prefixes

| Prefix | Use when |
|---|---|
| `agent-convert convert:` | Format conversion (e.g., docx to tex) |
| `collaborator draft:` | Staged collaborator edits, not yet merged |
| `agent-convert merge:` | Approved collaborator edits applied to live section |
| `agent-convert export:` | LaTeX to Word export for sharing |

## Bib-check report

- Total cite keys used: N
- Total bib keys defined: M
- Missing keys: list (these need to be added to the reference library, then re-exported)
