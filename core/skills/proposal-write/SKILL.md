---
name: proposal-write
description: Use to draft, revise or structure a research-funding proposal (national science funders, European research councils, foundations) in the principal's proposal voice, from abstract and narrative to research questions, work plan, broader impacts, resubmission and statement of vision.
scope: public
needs:
  tools: [knowledge.search]
  memory: [roles]
---

## Purpose

Draft, revise and structure proposals under the principal's name. The proposal voice pack governs voice and
scientific argument; this skill supplies the workflow, funder constraints, evidence discipline and artifact handling.

## When not to use

- Paper prose: draft-latex inside a paper repository; otherwise not this skill (a home's own writing skill, if it has
  one).
- Managing a funded project's delivery: the project loader.

## Inputs

- **Mode**: the funder or call (default: draft or revise the requested material); `section:<name>`;
  `resubmission`; `dryrun` (a diagnostic outline and evidence map, no prose); `voice:plain` (necessary concepts in
  ordinary language for a cross-domain panel).
- Before any prose, load: the general voice guide (the home's writing skill), if the home has one; the proposal voice
  pack in `{context:voice}`, if it exists; this skill's accumulated corrections in `{memory:skills}`; the funder call,
  the project record, the existing draft and the relevant prior-work record. If neither voice source exists, say so
  before drafting: the voice then rests on steps 2 and 3 and on the existing draft.

## Procedure

`references/rules.md` keeps the constraints and decision rules word for word.

1. **Gather the governing evidence.** Read the call for required sections, evaluation criteria, length limits,
   eligibility rules and terminology. Read the live project record and existing draft before older versions.
   Assemble the prior grants, papers, methods, data, partners and preliminary results that give scientific warrant.
2. **Diagnose the scientific argument**: the consequential phenomenon; the unresolved tension, hidden assumption or
   unexplained mechanism; the actors, technologies, actions and dependencies that constitute the mechanism; the
   alternative relationships or configurations the study will distinguish; the questions and design able to
   distinguish them. This is a diagnostic sequence, not a section order; the funder sets the outer architecture.
3. **Draft the scientific narrative.** Default to the section requested; draft a whole proposal only when asked. If
   a substantive draft exists, revise it surgically even if asked to "draft", preserving the author's sentences,
   terminology and argumentative sequence unless restructuring is requested. Let the problem emerge through concrete
   observations and explicit logical transitions. Reconstruct prior work in its strongest useful form before naming
   the condition that exceeds its scope. Explain the mechanism before introducing a construct. Match claim strength
   to evidence; keep expected findings distinct from established facts. Preserve alternative outcomes until the
   design can distinguish them. When the expected result is also the premise, rewrite the premise as an open
   relationship and state what evidence could disconfirm it. For a cross-domain panel, explain the mechanism in
   ordinary language before any specialized construct.
4. **Build implementation scaffolding locally.** Number research questions, objectives, work components, phases,
   risks, deliverables and contributions when reviewers must track them; counts need not match. Map methods and
   deliverables to the questions without turning the narrative into a work-package table. Keep scientific reasoning
   distinct from work packages, milestones, deliverables and compliance material.
5. **Establish feasibility and impact.** Use prior funded work to show what has been learned and why the next study
   is now possible. State preliminary evidence and partner commitments with documented numbers only. Explain broader
   impacts as a causal pathway to a specific beneficiary, asset, capability, policy or educational outcome.
6. **Self-audit**: funder compliance (every required section present, within its exact limit, with exact character or
   page counts reported); argument (the problem is visible before the conceptual response); mechanism (concrete actors,
   technologies, actions, dependencies); falsifiability; voice (against the voice sources loaded, or steps 2 and 3 where
   there were none; without formulaic cadence or scaffolding); evidence (no invented fact, citation, result, partner,
   date or number); continuity (prior work does scientific work, not ceremonial self-citation); impact (beneficiary,
   output and pathway specific to the project).
7. **Write to the right place** `[edit]`: the project's existing working file or paper repository (then also load
   draft-latex for citation and version-control discipline); otherwise the project's working folder. Keep full text
   with the project artifacts and the knowledge note to status, decisions, paths and next action.
8. **Factual corrections.** When authoritative evidence settles one, fix it in the live draft and trace it through
   every affected proposal artifact `[edit]`.
9. **When the principal corrects prose**: apply it to the live draft; record the reusable lesson in
   `{memory:skills}`; propose a change to the proposal pack only when the lesson is generic to proposals. Never
   hardcode the current proposal's substantive theory into this workflow or the pack.

## Output

The requested proposal material in the project's working file or repository; for `dryrun`, an outline and evidence
map; a self-audit with exact counts; a list of evidence gaps flagged rather than filled.

## Done means

- Every required section is present and within its exact limit, with the counts reported.
- Every fact, number, partner and date traces to a document; each gap is flagged, not filled.
- An existing draft was revised surgically; corrections reached every affected artifact.

## Stop and ask

- Authoritative sources conflict, required evidence is missing, or a consequential choice genuinely remains.
- Proposal voice and funder structure conflict in a way the reasoning principles cannot reconcile.
- Restructuring an existing draft that was not requested.
