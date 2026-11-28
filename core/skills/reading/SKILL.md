---
name: reading
description: Use to process an academic paper from the reference library (or an uploaded PDF) into a structured paper note that reads it on its own terms, annotations first, and to promote or demote a processed paper between tiers.
scope: public
needs:
  tools: [library.search, library.read, sources.search, sources.read, knowledge.search, knowledge.suggest-links, knowledge.check-note, text.similarity, web.read]
  memory: []
---

## Purpose

Layer 1 of the principal's reading: a rigorous reading of one paper on its own terms (rhetorical moves and
genre-matched methodological analysis), built on the principal's annotations. Output is one paper note and one
Reading Log row; nothing else changes. Connecting the paper to the principal's work is Layer 2, the synthesize skill.

## When not to use

- Breadth (citation searches): research-survey. A PDF to find: paper-fetch.
- Manuscripts received for review: paper-feedback; they never enter the library.
- Re-surfacing a paper already processed without new annotations: reading-resurface.

## Inputs

- A paper (title, citekey or library key), a library collection (process all), an uploaded PDF, or a tier change
  ("upgrade to Tier 1, update <hub>").
- The paper-note template in `{knowledge}` and the shared frame `{ref:paper-analysis-frames}`, read fresh every run.
- The paper's project context, if working for a specific paper (paper loader).

<!-- private: places -->

## Procedure

Read `references/processing.md` for the analysis branches, tiers and duplicate check, and `references/rules.md` for
the rules kept word for word. Hubs, projects and concepts in `{knowledge}` are the principal's working spaces: never
modify them while processing, except the Reading Log.

1. **Read the template and the frame.** If the template is missing, stop and ask for it; never invent a structure.
2. **Retrieve every annotation before reading the paper.** The principal's annotations are the primary interpretive
   layer.
   - Library annotations through `{tool:library.read}` with PDF extraction always on: without it, margin notes and
     free-text comments are silently dropped. Count them; the final note must contain all N. If the count is zero,
     confirm the principal actually annotated; never fabricate.
   - If the PDF carries ink or was annotated outside the library, run the pdf-annotations skill and transcribe the
     handwriting as personal annotations.
   - Any existing note on the paper (search by author and year, including legacy folders): read it all; the plain
     text outside highlight callouts is the principal's marginal commentary. If one exists at the target path,
     preserve its annotations and offer to upgrade or replace.
   - Standalone library notes attached to the item.
<!-- private: library-access -->

3. **Locate the paper and its metadata.** Library path: confirm the title match, `source: library`. Uploaded PDF:
   take metadata from the first page, check the library, switch to the library path if found, else
   `source: uploaded` and offer to add it.
4. **Check for a near-duplicate note** with `{tool:text.similarity}` against the candidates the keyword search
   returned (skip if none), per `references/processing.md`. At or above the threshold, stop before writing and tell
   the principal which note matches and the score. If the check is unavailable, continue on the keyword result and
   say so.
<!-- private: similarity-check -->

5. **Classify the genre**: conceptual, formal-model, quantitative, qualitative, design-science or mixed. Genre
   selects the methodological branch.
6. **Read the full paper directly** through `{tool:sources.read}` or the library's full text (the web if neither
   has it), with the annotations in mind: deepen the principal's first pass, not an independent summary. Verify
   extraction is complete before treating the paper as read; a short extraction may be a page cap (raise it).
   Source-specific no-AI conditions and commissioned blind or local-only protocols still apply.
<!-- private: full-read -->

7. **Find connections to read material** with `{tool:sources.search}` (keep source, path and score) and
   `{tool:knowledge.search}`: related paper notes (as links) and relevant hubs (named in Connections, not edited).
<!-- private: retrieval -->

8. **Write the note** `[edit]`, its links from {tool:knowledge.suggest-links} and checked after with {tool:knowledge.check-note}, at the paper-notes folder as `firstauthor-secondauthor-thirdauthor-YYYY.md` (up to
   three authors) or `firstauthor-etal-YYYY.md`, lowercase, every template section present: the rhetorical-move
   read; only the matching methodological branch; Critical Notes anchored in the annotations (contradictions
   flagged, never silently overridden); every highlight as a quote callout and every margin note as a critical
   callout. No structural comparison, borrow/invert or adversarial sketch: those are Layer 2.
9. **Add the Reading Log row** `[edit]` under the right topic cluster:
   `[[citekey]] | Authors | Year | (blank = Tier 3) | One-line relevance note`. Stop.
10. **Tier changes, only on the principal's request** `[edit]`: Tier 2 adds to the hub's Connections or Debates
    and marks the log 📎; Tier 1 adds to Core Papers, updates the Overview, adds propositions or debates, and marks
    ⭐. Promotion triggers the synthesize skill. Demotion reverts the hub changes and the log marker.

## Output

One paper note in the paper-notes folder and one Reading Log row; on promotion, the named hub edits.

## Done means

- Template and frame were read fresh this run; extraction was complete.
- Annotation count in the note equals the count retrieved; every margin note appears in Critical Notes and Annotations.
- Rhetorical analysis and the genre's methodological branch are present; no forced connection to the principal's work.
- Connections link existing notes and hubs; the Reading Log has the row; no hub, project or concept note changed
  except on a requested tier change.

## Stop and ask

- The template is missing, or the library is unreachable (ask the principal to start it).
- A near-duplicate at or above the threshold.
- An existing note at the target path: upgrade or replace.
- Any hub change without an explicit tier instruction.
