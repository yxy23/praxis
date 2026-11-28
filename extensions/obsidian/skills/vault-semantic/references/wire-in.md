# The three-leg retrieval merge (semantic leg)

Called from research-survey, paper, pre-meeting-brief, briefing and a home's reading stream, if it has one, alongside
vault-graph and flat keyword search. Three-way merge:

| Hit pattern | Confidence | Routing |
|---|---|---|
| Graph + Flat + Semantic | Highest | Lead with these as primary anchors |
| Two of three | High | Strong candidates |
| Semantic-only | **Most informative novel signal** | Surface separately as "content-similar but not wikilinked / not keyword-matched — candidate for connection or citation" |
| Graph-only | Curated structure | Standard graph value |
| Flat-only | Possible graph gap | Surface as "needs wiring" candidate per the vault-graph augment rule |

Semantic-only hits are why this primitive matters: they catch cross-domain analogies the user's wikilink structure
hasn't reached yet AND that don't match keywords.

| Situation | Best primitive |
|---|---|
| Query phrases match the user's named constructs (a term the user coined, say) | vault-graph (graph traversal from seed) |
| Query is a literal phrase that should appear in target notes | flat keyword search |
| Query is a *concept* the user may have described in different words | vault-semantic |
| Need every note touching a topic regardless of wikilink density | All three, merged |
