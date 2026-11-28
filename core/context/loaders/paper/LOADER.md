# Loader: paper

Assemble the working context for one academic paper the principal is writing, then hand the work to the right
skill (reading, research-survey, council, draft-latex, convert, synthesize, submission-audit).

## Resolve

Match the name against the paper project notes in `{knowledge}` (exact, then unique substring, then the closest
three to choose from). No match: offer to scaffold. A missing note is recoverable, not a failure.

## Read

1. The project note in full: frontmatter (status, target, authors, folder, updated) and every section.
2. `{memory:people}` for each author; `{memory:workspace}`, `{memory:decisions}` and `{context:north-star}` for
   lines naming the paper (paper-specific lines only, never North Star verbatim).
3. A structural and a semantic search on the paper title plus a one-line abstract (`{tool:knowledge.search}`),
   and the shared source search (`{tool:sources.search}`) keeping each hit's provenance. Items in both are
   strongest; semantic-only items are "content-similar but not yet linked". If the searches are unavailable, say so.
4. The working folder (frontmatter `folder:`, else the default papers folder in `{out:papers}`; else ask): latest
   three manuscripts, meetings and correspondence by date, any council review.

Render the brief in `references/brief.md`, Knowledge section verbatim.

## Answer before working

- What is the status, the target, and the round?
- What is open, who decides, and by when?
- What does the Knowledge section commit us to (theory, voice, collaborator preferences)?
- Is the note older than its folder? Say so.
- What is the next action?

Other modes (list, knowledge, close, scaffold) and the note convention: `references/modes.md`. Rules:
`references/rules.md`.
