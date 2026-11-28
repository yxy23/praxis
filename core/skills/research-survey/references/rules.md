# Hard-won rules, word for word (app names replaced)

- never propose papers not actually returned by API or the library — never fabricate citations
- reading-list.md is append-only; each run adds a dated section, never rewrites prior runs
- the citation index API key is passed on every call. Authenticated rate limit is 1 req/sec sustained, with bursts of several hundred per minute tolerated
- if the citation-stance integration is unavailable, fall back to the citation index only — graceful degradation
- missing DOI is recoverable (use title search); missing API access is recoverable (library-only mode)
- always use PDF extraction = true when retrieving annotations (memory rule: without this, margin notes and free-text comments are silently dropped)
- Each retrieval leg has different recall failures. Graph misses material not yet linked; flat misses material linked despite keyword mismatch; semantic misses material that doesn't yet exist in the embedding index (newly added notes). The three legs are complementary, not interchangeable.
- No anchor papers found in Phase 1: ask user to provide anchor citekeys directly; do not proceed with empty Phase 2
- Anchor paper not in the library: ask user to add it (the library is source of truth)
- Scan the reading list for papers consistently suggested but never added — may indicate filter calibration needed.
- Do not change the PDF-extraction rule, the append-only reading-list rule, or the rate-limit rule without explicit user approval.
