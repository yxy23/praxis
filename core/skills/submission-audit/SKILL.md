---
name: submission-audit
description: Use for a final, convergent go/no-go check of the principal's own manuscript (or R&R resubmission) against a fixed standard and the target journal's bar, returning one verdict with the blockers that drive it.
scope: public
needs:
  tools: [web.search]
  memory: []
---

## Purpose

Close the checklist before a manuscript goes out: verify it against a fixed standard and return exactly one verdict,
GO, GO-WITH-FIXES or NOT-YET, with the blockers that drive the call.

## When not to use

- Mid-stream critique to find weaknesses and alternative framings: the council skill. Council over-produces critique
  and never says you are done; it may be an input here, never the audit itself.
- Someone else's manuscript: paper-feedback, or a home's own editorial skill if it has one.

## Inputs

- The manuscript: a file, or a paper loaded through the paper loader (its working folder).
- The target journal; ask if not given. For a field journal the bar is the field's own contribution. A journal's
  bar comes from the home's own editorial skill for it, if it has one; otherwise from the
  journal's published aims and scope, and the report says which.
- Options: `council` (also run a council pass and fold it in); `rnr` (also check every prior required revision is
  closed).
- The shared frame `{ref:paper-analysis-frames}` and the principal's theory concepts `{ref:theory-concepts}`.

## Procedure

`references/rules.md` keeps the rules word for word.

1. **Resolve** the manuscript, the target journal and its contribution bar. Read the frame and the theory concepts.
2. **Read the paper on its own terms, as a skeptical reader would.**
   - Rhetorical: is the contribution constructed cleanly; is the gap real or manufactured; is the terministic screen
     consistent (no construct used two ways); does the representative case carry the claim or quietly narrow it?
   - Methodological, by genre: quantitative, identification airtight, threats answered, magnitude stated;
     qualitative, evidence chain warranted at every step, quotes illustrate rather than prove; conceptual, argument
     architecture valid, boundary conditions and falsifiability stated; formal, assumptions load-bearing and defended.
   The result is the set of substantive risks a referee will actually attack.
3. **Run the readiness checklist**, marking each Met, Gap or N/A with a one-line basis:
   contribution clears the journal's bar on the paper's own terms; every headline claim is supported (no causal voice
   on correlational evidence, no over-claim beyond scope); exhibits stand alone (labels, notes, N, units) and are all
   referenced; load-bearing citations exist and are cited correctly (search the doubtful ones; never trust memory;
   flag any that cannot be verified); the three to five objections a target referee will raise are pre-empted or
   honestly flagged as limitations; framing and positioning are right and as broad as the evidence defensibly
   supports; format and journal fit (length, structure, abstract, submission requirements). In `rnr`, every required
   revision from the prior round is closed with a traceable response; an unaddressed one is an automatic blocker.
4. **Council input (`council`).** Run the council skill on the manuscript with the paper panel, then keep only the
   findings a real reviewer would block on; the rest are polish. Council-and-audit agreements are the
   highest-confidence blockers.
5. **Converge.** Apply the real-threat filter to everything: a blocker only if a real reviewer or editor would block
   on it; everything else is polish. Exactly one verdict:
   - GO: no blockers; polish optional.
   - GO-WITH-FIXES: no blockers, at least one polish item worth doing first; ranked.
   - NOT-YET: at least one blocker; blockers first, ranked, each with its specific fix.
   A paper with an open blocker is NOT-YET, however polished. Never inflate a clean paper into a problem to justify
   the audit, and never wave through an unmet blocker.
6. **Write the audit** `[edit]` from the submission-audit template in `{knowledge}`, saved in the paper's folder (or
   the file's directory) as `<date> — Submission audit (<journal>).md`.

## Output

One audit file beside the manuscript with the verdict, the checklist with bases, the ranked blockers and fixes, and
the ranked polish items.

## Done means

- Exactly one verdict, consistent with the blockers listed.
- Every checklist item is marked with a basis; doubtful citations were checked, not recalled.
- In `rnr`, every prior required revision is accounted for.

## Stop and ask

- The target journal is unknown.
- A load-bearing citation cannot be verified and would change the verdict.
- After a submitted paper meets an objection the audit missed: record the pattern so the checklist catches it next
  time; never weaken the real-threat filter or the single-verdict rule.
