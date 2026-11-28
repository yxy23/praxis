# Signal template

Written to the library-stream inbox that the home's reading stream reads (named in this skill's private overlay) as
`<slug>.md`, and only where that stream exists.

```markdown
---
source: library
source_id: <library item key>
paper_note: <paper-notes folder>/<slug>.md
captured: <today's ISO date>
library_annotation_count: <N total>
library_user_authored_count: <M with user commentary>
resurface_reason: "user requested resurfacing"
---

# <Paper title>

**Authors:** <authors> · **Year:** <year> · **Citekey:** <citekey>

## Thesis (1–2 sentences)
<pulled from the existing paper note's Architecture of the Argument section>

## Key quotes (top 3 from the user's highlights/margin notes)
> "<quote 1 — prefer margin notes with user commentary>"
>
> "<quote 2>"
>
> "<quote 3>"

## Why it matters now
<1–2 sentences on why this paper is being resurfaced — pull from the paper note's Connections, Template Lessons, or Adversarial Paper Sketch; if user provided a reason in the invocation, use it>
```

If the paper note has zero user-authored annotations, still write the signal and set `force: true` in frontmatter,
noting it in the body.

Field names: where the private overlay names the keys the reading stream actually reads, those names win.
