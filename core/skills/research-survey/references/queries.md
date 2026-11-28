# Query forms, reading-list format and session brief

## Citation index (Semantic Scholar graph API; key header on every call)

- Backward (references): `GET https://api.semanticscholar.org/graph/v1/paper/DOI:<doi>/references?fields=title,authors,year,abstract&limit=100`
- Forward (citations): `GET https://api.semanticscholar.org/graph/v1/paper/DOI:<doi>/citations?fields=title,authors,year,abstract,citationCount&limit=50`
- No DOI: `GET https://api.semanticscholar.org/graph/v1/paper/search?query=<title>&fields=title,authors,year,citationCount,externalIds`, then use the returned `paperId` to fetch citations.
- Authenticated rate limit is 1 req/sec sustained, with bursts of several hundred per minute tolerated. On 429, confirm the key is being sent; if yes and still 429, back off 60 seconds and resume.

## Citation stance (Scite)

Adds a qualitative dimension — supporting vs contrasting citations. Useful for theory papers where stance matters.
Returns papers that support, contrast with, or mention the anchor. If unavailable, skip it and use the citation
index only.

## Field journals (forward-search filter)

The journals of the principal's field, as the home names them in this skill's private rules or data; for example,
for a survey in ecology, *Ecology*, *Ecology Letters* and *Journal of Ecology*.

## Reading-list section format

```markdown
## YYYY-MM-DD — Reading List: <Topic>

**Research question:** <what was investigated>
**Anchor papers:** <list of citekeys>
**Mode:** <full | backward | forward>

### Backward Search Suggestions
Papers found in references of anchor articles — not yet in the library:

| Priority | Title | Authors | Year | Found in | Why relevant |
|---|---|---|---|---|---|
| High | <title> | <authors> | <year> | <citekey> | <reason> |

### Forward Search Suggestions
Papers that cited anchor articles — recent developments:

| Priority | Title | Authors | Year | Cites | Citations | Why relevant |
|---|---|---|---|---|---|---|
| High | <title> | <authors> | <year> | <citekey> | <N> | <reason> |

### Processing Recommendations
**Process with the reading skill next:**
- <citekey or title> — <reason>

**Add to the library first, then process:**
- <title> — <how to find: DOI / scholar search / journal>
```

## Session brief

```
# Research Survey — <Topic> (YYYY-MM-DD)

## Internal coverage
- <N> processed notes used as anchors
- <N> library items unprocessed (recommend reading)

## Backward suggestions
<top-5 with one-line reason each>

## Forward suggestions
<top-5 with one-line reason each>

## Patterns observed
<theoretical tensions, gaps, convergence points>

## Recommended next run
<what to search after these papers are added and processed>
```

## Iteration loop

Run 1 surveys and produces the reading list; the principal reviews, selects and adds papers to the library; the
reading skill processes them; Run 2 re-surveys with the expanded library and new anchors; repeat until coverage is
sufficient.
