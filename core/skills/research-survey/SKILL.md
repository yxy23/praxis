---
name: research-survey
description: Use for a systematic literature survey on a topic or anchor papers - what the library and knowledge store already hold, backward reference mining and forward citation tracking - producing an append-only reading list of papers worth adding.
scope: public
needs:
  tools: [sources.search, knowledge.search, library.search, library.read, citations.lookup, citations.stance, research.openalex]
  memory: [ledgers]
---

## Purpose

Build an iteratively deepening reading list: check what is already held, mine the anchors' references, track who
cites them, and suggest only papers that an API or the library actually returned.

## When not to use

- Depth on one paper: reading. Positioning and gap framing: not this skill (a home's own research-design skill, if it
  has one). Fetching a PDF: paper-fetch.

## Inputs

- **Mode**: `<topic>` (full: all three phases), `backward <citekey>`, `forward <citekey>`, or `resume` (report which
  earlier suggestions have since entered the library).
- The paper's context, when the survey serves one paper (paper loader).
- The reading-list ledger in `{memory:ledgers}`; created with a header on first use.

## Procedure

`references/queries.md` holds the query forms and filters; `references/rules.md` the rules kept word for word.

1. **Internal evidence.** Run `{tool:sources.search}` on the topic (top 20; keep source, path and score), then the
   graph, keyword and semantic searches of `{tool:knowledge.search}`, and merge with provenance:
   - in all three: highest confidence, lead with these as anchor candidates; in two: strong;
   - graph-only: curated structure, valuable for cross-domain analogies;
   - keyword-only: a graph gap candidate ("may need wiring");
   - semantic-only: the most informative novel signal, surfaced separately as "content-similar; consider connection
     or citation".
   Each leg fails differently; they are complementary. If the graph search is unavailable, use the others and note
   the degradation. Read the top-ranked paper notes; they are the anchors.
2. **Library items not yet processed.** Search the library on the topic; for items with no paper note, pull their
   annotations with PDF extraction always on, and list them as candidates for the reading skill.
3. **Backward search.** For each anchor, take its reference list from the full text or the citation index
   (`{tool:citations.lookup}`), check each reference against the library, and flag those missing as backward
   suggestions. Flag first: cited by several anchors; called foundational or seminal; cited in the theory section;
   by authors already in the principal's own work.
4. **Forward search.** For each anchor, get its citing papers from your role's search base (`{tool:citations.lookup}` and
   `{tool:research.openalex}`), by DOI, or by title search when there is no DOI. Where stance matters (theory papers), add supporting and contrasting citations with
   `{tool:citations.stance}`; if unavailable, continue without it. Keep: the last three years, high citation counts,
   abstracts connecting to the current questions, field journals. Discard book reviews, conference abstracts,
   unrelated fields and predatory journals.
5. **Append to the reading list** `[record]`: a new dated section (topic, research question, anchors, mode) with
   backward and forward suggestion tables and processing recommendations (process next with reading; add to the
   library first, with how to find each). Never rewrite earlier sections.
6. **Brief in the conversation**: internal coverage (anchors used, unprocessed library items), the top five
   backward and forward suggestions with one-line reasons, patterns observed (tensions, gaps, convergence), the
   keyword-only "needs wiring" list and the graph gap report, and the recommended next run.
7. **Resume mode.** Read the latest reading-list section and report which suggestions have since entered the library.

## Output

A new dated section in the reading-list ledger and a synthesis brief in the conversation.

## Done means

- Every suggested paper was returned by the citation index or the library; none is invented.
- The reading list gained one dated section and lost nothing.
- Every library annotation was retrieved with PDF extraction on.

## Stop and ask

- No anchor papers found: ask for anchor citekeys; never run backward or forward searches on an empty set.
- An anchor paper is not in the library: ask the principal to add it (the library is the source of truth).
- The library is unreachable: ask the principal to start it.
