# vault-graph output form

```markdown
# Vault-Graph — <query> (YYYY-MM-DD)

## Seeds
- `concepts/<X>.md` (from "<term>")
- `hubs/<Y>.md` (from "<term>")
- `projects/<Z>.md` (from "<term>")

## Bridge nodes (multi-seed hits)
| Rank | Path | Seeds | Why |
|---|---|---|---|
| 1 | `hubs/<...>` | A, B | outlink of A; backlink of B |
| ... | | | |

## Single-seed neighbors (top 20)
<grouped by tier: concepts → hubs → projects → book → papers → briefings → other>

## Graph gaps to fix
- **Orphan**: `<path>` — no backlinks. Suggest linking from: `<candidate>`.
- **Dead-end**: `<path>` — no outlinks. Suggest linking to: `<candidate>`.

## Notes the user may not have remembered
<1–3 nodes from "Single-seed neighbors" that are NOT obvious from the query but rank in the top 10>
```

Expand mode uses the same form with the section header "## Neighborhood of `<note>`".

Why the gap audit always runs: graph-aware retrieval surfaces gaps as a byproduct of its main work. A note that
should be a hub but has zero backlinks is undiscoverable from any other note — fix it now.
