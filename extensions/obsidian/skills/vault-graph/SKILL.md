---
name: vault-graph
description: Use to find notes connected to a query through the knowledge store's links (seeded from concepts, hubs and projects, expanded through backlinks and outlinks, ranked by how many seeds reach them), to map one note's neighbourhood, or to audit the link graph for orphans, dead ends and broken links.
scope: public
about: [Obsidian]
needs:
  tools: [knowledge.status, knowledge.find, knowledge.links, knowledge.audit]
  memory: []
---

## Purpose

The structural leg of retrieval: surface notes that are graph-adjacent to a query through curated links,
backlinks, hubs and shared concepts, not only notes that match the words. Graph gaps surface as a by-product.

## When not to use

- The query is a literal phrase that should appear in the target notes: use keyword search.
- The query is a concept the principal may have described in other words: use vault-semantic.
- Every note touching a topic is needed: run this, keyword search and vault-semantic together and merge
  (`references/wire-in.md`).

## Inputs

- Mode: **full** (a query: seed, expand, rank, audit), **expand** (one known note's neighbourhood), **gaps** (no
  query: store-wide audit), or **deep** (full plus a second hop on bridge nodes).
- A natural-language query; each distinct noun phrase is its own seed. Optional `top=N` (default 30).
- Ranking calibration accumulated in `{memory:skills}`, if any.

## Procedure

0. **Pre-flight.** Confirm with `{tool:knowledge.status}` that `{knowledge}` is found and indexed; if it is not,
   stop and give the reason it reports.

**Full mode**

1. **Resolve seeds.** For each noun phrase: match filenames case-insensitively, ignoring punctuation and Unicode
   form (compare and union paths in the composed form, as the knowledge tools' contract says), among
   the concept, hub and project notes (by default the folders `concepts/`, `hubs/` and `projects/`; a home adds its
   own under `knowledge_kinds` in its settings); try the phrase as given, pluralized and singularized. If no
   filename matches, find files containing the phrase among those notes with `{tool:knowledge.find}` and take the top five by rank. Never merge distinct phrases into one seed.
   If there are no seeds, stop with "no anchors found"; never degrade silently to a store-wide listing.
2. **Expand one hop.** For each seed, fetch backlinks (`{tool:knowledge.links}`, direction in) and outlinks
   (`{tool:knowledge.links}`, direction out). Record each neighbour with the seed that brought it in and the
   direction. Union across seeds and keep full provenance: a node reached by several seeds is worth more.
3. **Expand a second hop** only with `deep` or when the query yields two or more seeds: fetch backlinks and
   outlinks for nodes in more than one seed's neighbourhood (bridge nodes). At most ten bridge nodes; never past
   hop two.
4. **Rank.** Score each node:

   | Signal | Weight |
   |---|---|
   | Reached by 2+ seeds (bridge) | +5 |
   | Reached by 1 seed | +1 |
   | A concept or hub note | +2 |
   | A project note | +2 |
   | A paper note | +1 |
   | A capture (for example in `inbox/`) or an imported highlight | 0 |
   | Direction in (the note cites the seed) | +1 |
   | Direction out (the seed cites it: already curated) | +2 |
   | Updated within 30 days (`date_updated` or modification time) | +1 |

   Keep the top 30, or `top=N`.
5. **Audit gaps (always).** For each seed and each of the top ten: no backlinks means **orphan**; no outlinks
   means **dead end**.
6. **Write the output** in the form in `references/output.md`: seeds, bridge nodes, single-seed neighbours (top
   20, grouped concepts, hubs, projects, papers, other), graph gaps to fix with a suggested
   link for each, and one to three notes the principal may not have remembered: top-ten nodes not obvious from the
   query.

**Expand mode**: resolve the note by exact or fuzzy filename among the concept, hub, project and
paper notes; it is the single seed. Run steps 2, 4 (single-seed scoring), 5 and 6, headed
"Neighbourhood of <note>". No second hop.

**Gaps mode**: list orphans, dead ends and unresolved links with `{tool:knowledge.audit}`. Group orphans
and dead ends by folder, focusing on concept, hub and project notes. Show the top 20 unresolved links by
count. For each high-value orphan (a concept, hub or project note) propose one likely link
target from a one-hop search on its filename keywords.

**Calibration**, after every ten runs or whenever the principal corrects the ranking: read the accumulated
patterns in `{memory:skills}`. An orphan or dead end flagged in three or more runs without being fixed is
downgraded (the principal has implicitly accepted it). A folder whose notes the principal consistently rejects is
downgraded in the weights kept there.

Throughout:

- **Never invent links.** Only nodes returned by the link tools or the file search count as edges.
- **Never deduplicate concept and hub twins** (a singular note in `concepts/` and a plural one in `hubs/` for the
  same construct). They are distinct nodes by curatorial choice; different folders carry different intent.
- **Never write to the knowledge store.** Gap fixes are recommendations, not edits.

## Output

A ranked report in chat or to the calling skill, in the form of `references/output.md`. Nothing is written.

## Done means

- Every listed node and edge came from a tool result; nothing is inferred.
- The report has seeds (or the single note), ranked nodes within the cap, and a graph-gaps section, even if empty.
- Zero seeds produced "no anchors found", not a store-wide listing.

## Stop and ask

- The knowledge store is not found or not indexed.
- Changing the never-invent-links or never-deduplicate-twins rules: only with the principal's explicit approval.
