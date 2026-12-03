---
name: vault-semantic
description: Use to find notes in the knowledge store whose content is semantically similar to a query through the connector's own embedding index or the Smart Connections index, including notes that match neither links nor keywords, alone or as the semantic leg beside vault-graph and keyword search.
scope: public
about: [Obsidian, Smart Connections]
needs:
  tools: [knowledge.status, knowledge.semantic]
  memory: []
---

## Purpose

The semantic leg of retrieval: return the notes and sections whose content is closest to a query in the store's
pre-computed embeddings. Semantic-only hits are the most informative novel finding.

## When not to use

- The query names one of the principal's own constructs: use vault-graph, which traverses from that seed.
- The query is a literal phrase that should appear in the target notes: use keyword search.
- Every note on a topic is needed regardless of link density: run all three and merge
  (`references/wire-in.md`).

## Inputs

- A natural-language query.
- Options: `top=N` (default 30), `dedupe=file` (one entry per file at its best score), `min=0.X` (drop results
  below that cosine score).
- Calibration accumulated in `{memory:skills}`, if any.

## Procedure

1. **Pre-flight; never skip it.** With `{tool:knowledge.status}` confirm, in order:
   1. the Obsidian app is running with `{knowledge}` open;
   2. the Smart Connections plugin is loaded;
   3. its index is not empty (at least about 100 entries for any active store); one still loading is loaded by the
      lookup in step 2.
   If any check fails, stop with the matching message in `references/failure-modes.md`. Do not fall back to graph
   or keyword search; those are separate skills. An agent that may lack access to the desktop app runs this first,
   every time. When status reports `meaning_engine: own` (the connector's own vectors), these three checks do not
   apply: confirm instead that `semantic` is true (the embedding server answers and enough notes have a vector),
   or stop with its `semantic_why`.
2. **Look up.** Run `{tool:knowledge.semantic}` with the query and `top`. A lookup still pending after ten seconds
   is a timeout. Normal latency is under a second, up to about three seconds on large stores. With the own engine
   there is no ten-second limit: the first call after edits embeds the changed notes first and can take several
   seconds.
3. **Read the results.** They arrive sorted by cosine score, 0 to 1. Paths are vault-relative, with section
   sections: `H1#H2`, where a trailing `#{N}` distinguishes repeated subheading names. Keep section-level
   results by default so the principal can go straight to the heading. With the own engine, results are whole
   notes (no section), so step 4 does not apply.
4. **Dedupe if asked.** With `dedupe=file`, strip the `#...` suffix, keep the maximum score per file and re-rank.
   Apply `min` if given.
5. **Write the output.** A ranked table of rank, path, score and section, followed by the score legend, read as
   rank within this one query and never as absolute strength, because the multilingual model scores even unrelated
   notes, in any language, above 0.8:
   - 0.8 and above: very strong semantic match;
   - 0.7 to 0.8: strong;
   - 0.55 to 0.7: moderate (skim for relevance);
   - below 0.55: weak (the default filter; adjust with `min`).
   If every score is below 0.5, show the results with the warning: "No strong semantic matches; consider rephrasing
   query or check that vault is well-embedded for this topic." With the own engine, leave out the legend, the
   default filter and the warning: its scores sit lower (a right answer can score 0.5), so they rank within the
   query only, and `min` applies only when asked.
6. **As a leg in a merge**, mark semantic-only hits separately as "content-similar but not wikilinked / not
   keyword-matched — candidate for connection or citation".

**Calibration**, after every ten runs or whenever the principal corrects the ranking: read the accumulated
patterns in `{memory:skills}`. If `dedupe=file` is preferred consistently, consider making it the default.
If a minimum score proves more useful than the 0.55 floor, record the new calibration there.

Throughout:

- **Never fabricate matches.** Only paths the lookup actually returned.
- **Read-only.** No edits to the knowledge store; the skill suggests, the principal decides.

## Output

A ranked table of semantic neighbours with scores and sections, and the score legend, in chat or to the calling
skill. Nothing is written.

## Done means

- The pre-flight passed, or the run stopped with a diagnostic message.
- Every path shown was returned by the lookup, within the `top` and `min` limits.
- The legend is present, and the weak-match warning appears when all scores are below 0.5.

## Stop and ask

- Any pre-flight check fails: report the diagnostic. With the app's index, the principal must open the app, enable
  the plugin or rebuild the index; with the connector's own vectors (no app), start the embedding server or run
  `connector.py embed`, as its `semantic_why` says.
- Changing the never-fabricate rule: only with the principal's explicit approval; it is load-bearing.
