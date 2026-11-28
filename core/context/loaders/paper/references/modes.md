# Paper loader: other modes

| Mode | Behavior |
|---|---|
| Load (default) | Full context brief for the paper |
| List (no name) | Every active paper with last-modified |
| Knowledge `<entry>` | Append a dated entry to the Knowledge section |
| Close | Session-end review: propose knowledge entries, update Next Action |
| Scaffold | Create a stub project note from the template |

## List

Read frontmatter only of every paper project note. Keep active papers (status not `archived`,
`submitted-final` or `published`). Sort by `date_updated` descending. Output `Title | Status | Target | Next
Action`, then: "Name a paper to load full context."

## Knowledge `[edit]`

Resolve the paper, read the note. If `## Knowledge` is absent, create it just before Next Action. Prepend
`- YYYY-MM-DD — <entry>`. Save. Confirm: "Added to <paper-slug> Knowledge section." Prefer one-line entries with
an implied category: collaborator preference / decision / theory commitment / hidden constraint / voice rule /
reviewer pattern.

## Close `[edit]`

1. Load the paper context.
2. Review the session for paper-relevant lessons: collaborator preferences expressed, decisions made, reviewer or
   editor patterns observed, theory commitments worked through, voice rules applied.
3. Propose Knowledge entries (one per finding); the principal confirms or edits.
4. Append confirmed entries.
5. Optionally update `## Next Action` with the next move surfaced in the session.
6. Record the session (paper, entries added, next action updated) in `{state}`; prune sessions older than 30 days.

## Scaffold `[edit]`

Create the note from the convention below. Fill frontmatter from signals in the conversation (target journal,
collaborators if mentioned). Leave the Knowledge section empty with a placeholder comment.

## Project note convention

```markdown
---
title: "<Paper Name>"
type: project-paper
status: <draft|R&R|submitted|in-revision|published|archived>
target: <journal>
authors: [<list of authors>]
folder: <path to the paper's working folder>
date_updated: YYYY-MM-DD
---

# <Paper Name>

## Status
<one-paragraph current state>

## Target & Editorial
- Journal: <name>
- SE / handling editor (if known): <name>
- Round / status: <e.g., R&R round 2 due YYYY-MM-DD>

## Collaborators
- <Author 1> — <institution> — <role: lead, co-author, advisor>

## Open Decisions
- <decision pending — who needs to decide, by when>

## Knowledge
*(append-only, newest first; one line per entry)*

- YYYY-MM-DD — <entry>

## Next Action
<one-line next action; may include owner and date>
```

Knowledge categories (implicit, not labels): collaborator preference or quirk; decision with stakes (especially
editorial or structural); reviewer or editor pattern from prior rounds; theory commitment (must not drift across
sessions); hidden constraint (timeline, brand disclosure, ethics approval); voice rule specific to this paper.
