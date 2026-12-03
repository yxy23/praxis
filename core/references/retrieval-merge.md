# The three-leg retrieval merge

Shared by research-survey, paper, pre-meeting-brief, briefing and a home's reading stream, and by the structural and
semantic search skills that supply two of the legs.

The legs, all through `{tool:knowledge.search}`: **structural** (links, backlinks, hubs and shared concepts),
**lexical** (keyword search, filename substring match or a shared-memory scan, depending on the calling skill) and
**semantic** (similarity over the store's embeddings). Calling skills run all three and merge, counting two paths as one
note when their composed forms are equal (the rule in `core/tools/knowledge/TOOL.md`). Structural signal
weighs higher, because the links are curated; lexical-only hits are surfaced separately.

| Hit pattern | Confidence | Routing |
|---|---|---|
| Structural + lexical + semantic | Highest | Lead with these as primary anchors |
| Two of three | High | Strong candidates |
| Structural only | Curated structure | Standard structural value |
| Lexical only | **Link gap** | "May need wiring": a keyword match without a link |
| Semantic only | **Cross-domain reach**, the most informative novel signal | Surface separately as "content-similar but not linked and not keyword-matched": a candidate for connection or citation |

Each leg fails differently. Structural search misses material not yet linked. Lexical search misses material linked
despite a keyword mismatch. Semantic search misses material not yet in the embedding index (newly added notes). The
three legs are complementary, not interchangeable.
