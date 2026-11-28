# Paper analysis frames

Shared by reading, synthesize, research-survey, council, paper-feedback, submission-audit and by a home's own
editorial and marking skills, where it has them.

## Reading on its own terms (Layer 1)

The shared doctrine for analyzing any paper, draft, or student script **on its own terms**, before any connection to the principal's research program. This is Layer 1. The connection to the principal's constructs (structural comparison, borrow/invert, adversarial sketch) is **Layer 2 — project synthesis** and lives elsewhere; it is never forced inside a Layer-1 read.

## The discipline

1. **Understand before you connect.** Establish what the paper is doing, how it argues, and how it warrants its claims — fully — before asking what it means for any of the principal's frameworks. In a general reading note, the Layer-2 connection does not appear at all.
2. **Use the lens that fits; do not force the grid.** These frames are diagnostic tools, not a checklist to fill on every paper. If a move is not the salient thing the paper does, write "not the salient move here" and go to what is. A pentad forced onto a paper it does not illuminate is the same sin as a construct forced onto a paper it does not touch.
3. **Genre first.** Pick the methodological branch that matches the paper. Most papers are dominantly one genre; mixed papers get the relevant branches, not all of them.
4. **The frame deepens the read; it does not deliver the verdict.** Especially in marking: observations from these frames inform a single holistic judgment against the standard. They are not tallied into a defect list. 

---

## Rhetorical-move layer (Burke + move-analysis blend)

Applied to every paper. Asks: how does this paper constitute its problem and persuade its reader?

1. **Terministic screen.** What vocabulary does the paper run on, and what does that lexicon select into view versus deflect out of view? Name the god-terms (what the paper treats as self-evidently good) and the devil-terms (what it treats as the problem). The choice of terms is the first argument the paper makes.
2. **Representative anecdote.** What single case, example, dataset, or scenario does the paper make stand for the whole phenomenon? Is it apt, or does it quietly narrow the claim to the conditions of the exemplar?
3. **Pentad and the driving ratio.** Read the argument as drama — act (what is shown/done), scene (the situation staged as backdrop), agent (whose agency is centered), agency (by what means/method), purpose (to what end). Then name the **dominant ratio**: which pair carries the persuasion? A *scene→act* paper says "the world is now X, so this work is necessary." An *agency→purpose* paper says "this method is what lets us finally answer Y." The ratio is usually where the rhetorical work happens.
4. **Contribution moves.** How is the contribution *constructed*? Trace the CARS arc — establish the territory, establish a niche (a gap, a tension, a counter-claim), occupy the niche. Then ask the harder question (Golden-Biddle & Locke; Alvesson & Sandberg): is the gap **real or manufactured**? Which assumptions does the paper problematize — its own subfield's, a root metaphor, a paradigm, the field's, an ideology — or does it merely "fill a gap" by intertextual coherence?
5. **Identification.** How does the paper recruit the reader into its assumptions — what must you already believe, or be made to believe, for the argument to feel inevitable?

---

## Methodological-move layer (branch by genre)

### Quantitative / empirical
- **Identification strategy.** What is the source of exogenous variation? State the estimand, then the estimator, and whether the estimator recovers the estimand.
- **Threats to inference.** Reverse causality, omitted variables, selection, measurement error, spillovers/SUTVA. For each: is it acknowledged, and is the answer convincing?
- **Robustness logic.** Do the robustness checks test the actual threat, or decorate? What specification is *not* shown?
- **Magnitude.** Economic/practical significance, not just statistical. For nulls: what effect sizes are ruled out (MDE)?

### Qualitative / empirical
- **Logical construction.** Which inferential logic is the paper running — grounded-theory building, process/temporal theorizing, comparative-case logic (replication vs contrast), interpretive/hermeneutic, or critical? Is the chosen logic executed consistently?
- **Evidence chain.** Trace data → codes/categories → constructs → claims. Is each step warranted, or does a construct appear without a traceable path back to data? Is the data corpus adequate to the claim's scope?
- **Analytic moves.** Constant comparison, temporal bracketing, axial coding, narrative analysis, discourse/rhetorical analysis. Are the moves named and applied, or asserted?
- **The work of the quote.** What is each representative quotation doing — illustrating an established construct, or being asked to *prove* it? Quote-as-proof is a common over-reach.
- **Trustworthiness / plausibility.** Member checking, triangulation, negative-case analysis, reflexivity about the researcher's position. Authenticity and plausibility, not "validity" borrowed from the quant frame.

### Formal / modeling
- **The environment and the engine.** Agents, structure, timing; then the cross-partials / interaction terms that actually drive the results.
- **What drives the result.** Which assumptions are load-bearing? Which is the most fragile, which the most defensible? What happens at the boundaries (parameter → 0, → ∞)?
- (For deep reads, the existing formal-model walkthrough template applies — three layers per equation.)

### Conceptual / theory-building
- **Foundation-construct diagnostic — run this first.** Strip the paper to the one load-bearing construct everything hangs on; it is rarely the title (a paper on "open data" is really theorizing *data*). Then four questions, in order:
  1. **Name the foundation construct.** The noun the whole argument depends on.
  2. **Do they unpack it?** Is its composition, its boundary, and its presence-versus-absence specified — or does it slide in as if its referent were already understood? That slide is the canonical failure.
  3. **Do they engage its literature?** Core constructs usually already have one, across law, economics, philosophy, sociology, organization theory, IS. A central construct with its literature absent is not entering the conversation it claims to. This is structural, not a "missing references" complaint.
  4. **Do they engage it within the field's intellectual tradition?** For a field venue: what does the field's own kind of phenomenon force us to update or reformulate about the construct? A generic framework applied to the field's case with no field-specific theorizing gives the venue no reason to publish it.
  The order is diagnostic. Fail Q1 and the paper has no spine. Q1 without Q2 and the construct is decorative. Through Q2 but not Q3 and it is parochial and derivative. Through Q3 but not Q4 and it is a generic social-science paper with field labels pasted on.
- **Argument architecture.** Premises → mechanism → claims. Is the chain valid, and are the premises defensible? Where does an unstated leap occur?
- **Type of theoretical move.** Borrowing, blending, bridging, or problematizing (which order of assumption is being challenged)? Naming the move sizes the ambition.
- **Boundary conditions and falsifiability.** Under what scope does the theory hold? What observation would disconfirm it? A theory that explains every outcome explains none.
- **Internal consistency.** Do later claims contradict earlier commitments? Does the terminology stay stable?
- **Downstream tests (after the diagnostic).** Is the invoked framework *load-bearing or decorative* — strip it out and ask whether the analysis still holds? Can the data *see* the question the paper claims to answer, or only its inputs and outputs? Can the design *produce surprise*, or are propositions induced from inputs and applied to outputs of the same process (circular by construction)?
- **Synthesis — resolve to one root.** After the local issues, ask whether they trace to a single root in the four questions. Usually an under-unpacked, under-grounded construct propagates into the framework, the design, and the claims: one root, many manifestations. State the root; the local issues are its evidence. This synthesis is the load-bearing read, not an optional add-on.

### Design science
- Problem relevance → artifact → design principles → kernel theory → evaluation logic. Does the evaluation actually test the design principles, or only demonstrate the artifact runs?

### Discourse / critical (as primary genre or as a lens)
- Whose discourse, constructed how, serving what interest? The terministic-screen reading above is the entry point; extend it to the field-level discourse the paper participates in or contests.

---

## How each consuming skill uses this frame

- **`reading` (general literature review):** the rhetorical + methodological layers *are* the note. No Layer-2 connection. The clean note is the deliverable.
- **`research-survey`:** apply lightly per paper for the on-its-own-terms summary; synthesis toward a project is Layer 2.
- **`council` / `paper-feedback` (the principal's own drafts):** turn the frame on the draft as a skeptical reader would. Surface where the rhetorical moves over-claim (a manufactured gap, an over-extended representative anecdote) and where the methodological move is under-warranted. Feeds the consensus/real-threat synthesis.
- **Marking (a home's own marking skills, where it has them):** use the frame to read the script deeply on its own terms. Then render **one holistic verdict against the standard**. Do not convert frame observations into a defect tally; do not compare candidates.

## The Layer-1 / Layer-2 boundary

Connection to the principal's constructs — structural comparison against the principal's frameworks, "what to borrow / what to invert," the adversarial paper sketch, the pre-named construct grid — is **Layer 2 (project synthesis)**. It runs only against a specific project, only when warranted, and never as a default section in a general reading note. If a Layer-1 read keeps reaching for the principal's constructs to feel complete, that is the over-connection reflex; stop and leave it for Layer 2.
