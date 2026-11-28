# The three-leg retrieval merge

vault-graph is the structural leg. The other legs are lexical (keyword search, filename substring match or a
shared-memory scan, depending on the calling skill) and semantic (vault-semantic). Calling skills run all three
and merge; graph signal weighs higher (curated links), and flat-only hits are surfaced separately.

| Hit pattern | Confidence | Routing |
|---|---|---|
| Graph + Flat + Semantic | Highest | Lead anchor candidates |
| Two of three | High | Strong candidates |
| Graph-only | Curated structure | Standard graph value |
| Flat-only | **Graph gap** | "May need wiring" — keyword match without wikilink |
| Semantic-only | **Cross-domain reach** | "Content-similar but unconnected" — the most informative novel signal |

Wire-in points:

| Skill | Phase | Graph mode | Wire-in details |
|---|---|---|---|
| research-survey | Phase 1a | Full | Three-leg merge: graph + keyword search + vault-semantic. Anchor candidates for Phase 2/3. |
| paper | Phase 1.5 | Expand | Graph neighborhood + semantic neighborhood (separate output sections). |
| pre-meeting-brief | Phase 1c | Full | Three-pass: shared-memory + graph + semantic. |
| briefing | Step 2.5 | Full | Graph + semantic merged; flag semantic-only hits as substance candidates. |

Rationale: each leg has different recall failures. Graph misses material not yet wikilinked. Flat misses material
wikilinked despite keyword mismatch. Semantic misses material that doesn't yet exist in the embedding index (newly
added notes). The three legs are complementary, not interchangeable.
