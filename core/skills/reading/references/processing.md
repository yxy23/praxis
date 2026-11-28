# Processing reference

## Paper Tiering System

Every paper starts at **Tier 3**. Promotion happens only when the user explicitly requests it after reviewing the processed note. **Promotion is the trigger for Layer 2: it runs `the synthesize skill <project-or-hub>`, where the connection to the user's constructs is built. The reading note itself never carries that connection.**

### Tier 3 — Background (DEFAULT for all new papers)
Create the Layer-1 paper note in `papers/` and add a row to `hubs/Reading Log.md`. No construct connection, no hub changes, no other files touched.

### Tier 2 — Reference (user-initiated)
**Criterion:** Useful constructs or findings that enrich the program, but the framework can be stated without the paper.
**Hub integration:** Connections or Debates section only. NOT Core Papers table. Reading Log marker updates from blank to 📎.

### Tier 1 — Core (user-initiated)
**Criterion:** Cannot state the user's theory without engaging this paper. Foundational machinery, a formal model to respond to, or a direct theoretical foil.
**Hub integration:** Add to Core Papers table. Update Overview synthesis. Add propositions or debates as warranted. Reading Log marker updates to ⭐.

Tier 1 test questions:
- Could the framework be presented at a talk without mentioning this paper? If yes → not Tier 1.
- Does the paper provide formal machinery the argument is built on or built against? If yes → Tier 1.
- Is it a foil whose assumptions are explicitly inverted to derive the user's own results? If yes → Tier 1.

### Demotion
If the user later decides a promoted paper is less important than assessed, revert hub changes and update the Reading Log accordingly.

## Two-Template Relationship (if applicable)

If the vault has both:

1. **A comprehensive note template** (e.g., `Templates/paper-note-template.md`) — used for deep analysis via this skill. Creates full notes in `papers/`. This is the primary workflow.

2. **A lightweight library-integration template** (e.g., a Nunjucks template) — used by the library's editor-integration plugin for quick imports inside the editor. Lightweight metadata + annotations only.

**Which to use:**
- Deep processing (reading for the research program): full template via this skill
- Quick capture (importing a reference to process later): library's editor-integration plugin

**Upgrading a quick capture to a full note:**
> I have a the reference library import note for [paper]. Please upgrade it to a full analysis using the paper-note template. Keep the existing annotations at the bottom.

## Near-duplicate check

The keyword search on author and year misses a paper already present under a different title rendering, a renamed
citekey, or a working-paper-to-published change. Once metadata and annotation text are in hand, compare
`<candidate title>. <candidate abstract>. <candidate annotation highlights and comments>` against each keyword hit
(`<title>. <its Core Argument section>. <its Annotations excerpt>`). If the keyword search returned nothing, skip:
there is no bounded candidate set, and a full scan of every paper note is out of scope.

- Use an embedding model whose context window holds the whole abstract plus annotations. A silently truncated
  embedding is a confident wrong answer, not a failure.
- The threshold is calibrated per model, on the home's own notes, and must be passed explicitly. Calibrate it on
  pairs known to be the same item and pairs known to be different items, including different papers by the same
  authors, and set it inside the gap between the highest different-item score and the lowest same-item score. The
  home keeps the value and its calibration with the skill's private data.
- At or above the threshold: stop before writing the note and tell the principal which existing note it matches and
  the score. Do not create the new note or overwrite the existing one until they confirm it is a different paper.
  This is a gate-and-ask, not an autonomous skip: a false positive costs one confirmation, a missed true positive
  costs a duplicate note, and the two are not symmetric.
- If the similarity tool fails: proceed on the keyword result alone, exactly as before the check existed, and say
  so in the same turn. Do not fail the whole run over an unreachable local service.

## Note sections by genre

**Read on Its Own Terms — Rhetorical moves** (every paper; Burke + move-analysis blend): terministic screen (god-/devil-terms; what the vocabulary selects vs hides); representative anecdote (the case made to stand for the whole — apt or narrowing?); pentad + driving ratio (act/scene/agent/agency/purpose; which ratio carries the persuasion); contribution moves (territory → niche → occupy; is the gap real or manufactured? what assumption is problematized?); identification (what the reader must accept for the argument to feel inevitable). Use the lens that fits; mark "not the salient move here" where one doesn't apply. Do not force the pentad onto a paper it does not illuminate.

**Methodological moves — branch by genre** (apply only the matching branch):
- **Formal Model Walkthrough** *(if `formal-model`)* — every key equation in three layers: the math, plain English, intuition + what's doing the work. Variable map, the engine (cross-partials), what drives the result, fragile vs defensible assumptions. Layer 1 — no "Your Analogue" column; that mapping is the synthesize skill.
- **Empirical / Quantitative Architecture** *(if `quantitative` or `mixed`)* — research questions in empirical terms; context + generalisability boundary; design with causal-inference assessment; data/sample (N, span, selection, limits); identification strategy with full threat table (endogeneity, OVB, measurement, selection, external validity); findings with effect sizes and practical magnitude. Findings on the paper's own terms — no connection to the user's frameworks here.
- **Qualitative Architecture** *(if `qualitative` or `mixed`)* — logical construction (grounded / process / comparative-case / interpretive / critical); evidence chain (data → codes → constructs → claims; is each step warranted?); analytic moves (constant comparison, temporal bracketing, narrative/discourse analysis); the work of the representative quote (illustrating vs being asked to prove); trustworthiness (triangulation, negative cases, reflexivity).
- **Conceptual Architecture** *(if `conceptual`)* — argument architecture (premises → mechanism → claims; where is the unstated leap?); type of theoretical move (borrow/blend/bridge/problematize, and which order of assumption); boundary conditions + falsifiability; internal consistency.

**Critical Notes** — the user's assessment of the paper on its own terms (strengths, limits, disagreements), anchored in their annotations.

**Annotations Section** — all highlights as `> [!quote]` callouts; all personal margin notes as `> [!critical]` callouts. No highlight may be omitted.

## Annotation colour convention (typical; adapt)

Yellow = important · Red = disagree · Green = method · Blue = connects to my work · Purple = definition.
Note-type annotations with Comment fields are the principal's personal reactions, the most valuable content.

## Quality Standard

Pick one fully-processed note in your `papers/` folder as the benchmark exemplar. Match that depth: a real rhetorical-move read, a complete genre-appropriate methodological analysis, and three-layer explanations for each equation in formal papers. Depth of on-its-own-terms analysis is the bar — not how much the paper is connected to the user's program (that is the synthesize skill).

