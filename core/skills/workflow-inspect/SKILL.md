---
name: workflow-inspect
description: Use when the inspection role is assigned /workflow-inspect, is an inspection piece of a workflow job ("inspect this deliverable or plan"), or is asked to "extract evidence-linked lessons from this completed run" as one independent inspector.
scope: public
category: admin
cluster: _solo
needs:
  tools: []
  capabilities: []
  memory: []
---

## Purpose

Inspect a supplied payload or completed-run evidence as one independent reviewer, returning evidenced defects
or lessons to the caller without changing the payload or taking the principal's decisions.

## When not to use

- The request needs several critics and a separate synthesis: council.
- Substantive new research or access beyond the supplied evidence is required; report that gap to the caller.
- The owning inspection role, review target, mode or output contract is missing.

## Inputs

The caller selects `inspection` or `retrospective`; provides the target and version, supplied sources and
locators, evidence coverage, applicable constraints and decisions, author/execution identity, the required
response format and allowed verdicts, and any designated output file under `{state}`. Retrospective also needs
the plan, actual outcome, execution records and source-linked ledger entries or explicitly bounded excerpts.
No connector, shared-memory access or parallel capability is required.

As an inspection piece of a workflow job (core/contracts/engine.md), the engine's brief is the calling contract: the
mode is inspection, the inputs are its staged read-only copies, the report goes to the deliverable path it names, and
the verdict (`accept`, `revise` or `reject`) goes in its `result.json`. The engine reads the model and account from the
program's own record, so the inspector's independence from the author is the engine's evidence, not the inspector's.
In a job, an inspection's verdict is the only one that decides acceptance.

## Procedure

1. Recognize the caller's exact markers `Mode: inspection` and `Mode: retrospective`; a missing or conflicting
   mode needs clarification. Confirm the assigned inspection role, target version, permitted output and calling contract. Require
   the caller's evidence of review independence from the author; missing or conflicting identity is unresolved,
   not proof of independence. Keep the role's rights and the principal's approval gates.
2. Read the supplied target and open the supplied sources needed to assess it. Preserve identities, locators,
   version hashes and exact coverage. Distinguish unopened, unavailable and partial material from material
   actually checked. Never invent a source, claim, citation, decision, hash or successful execution. Do not
   search outside the bundle or infer native qualification from source structure or an asserted outcome.
3. In inspection mode, check the controlling claims against supplied sources and citations; examine plan
   dependencies, authority, reviewed versions, recorded identities, required outputs and integrity evidence as
   applicable. For each defect identify the claim/file/record and locator, the supporting evidence, its effect
   on the caller's done rule, and what would resolve it. Separate evidenced defects from assumptions,
   optional improvements and unresolved coverage. Opening a ledger does not itself prove its chain verifies.
   When the caller supplies bound passages for a research draft, use them: each has actual returned text, source
   identity, a locator, and the execution and record hashes that bind it. A researcher's paraphrase,
   retrieval label or nonempty quotation alone is not evidence of retrieval. Read the actual passage, not just
   the dossier assertion. Check each enumerated author claim and look for omitted material claims; an omission,
   empty dossier, missing binding, unavailable passage or inadequate support requires revise. A returned search
   excerpt or abstract establishes only that excerpt, not that the whole publication was read or authenticated.
   Return exactly one fenced `claim-checks` JSON list, one object per supplied claim, with exactly `claim`
   (the claim ID), `verdict` (`supported`, `unsupported` or `unverifiable`) and `passages` (its supplied reference
   list). Do not label unsupported or unverifiable claims supported. Include this exact standalone line once
   in every research inspection report, including a revision report:

   Verification scope: claims checked against supplied passages only.

   Never search or retrieve outside the supplied bundle, copy full papers, or imply independent source retrieval.
4. Return the caller's exact inspection format and verdict vocabulary. When its contract permits
   `accept`, `revise` or `reject`, select only an allowed value supported by the evidence. Accept only if
   every required check is supported, independence is evidenced and no material coverage gap remains.
   Revise identifies remediable defects or missing evidence; reject is available only when the calling
   contract defines it. If the workflow requires a final line, end with exactly `VERDICT: accept` or
   `VERDICT: revise`; do not add another line or reuse an earlier verdict. In a workflow job the verdict is the
   `verdict` key of `result.json`, exactly one of the allowed values. If no allowed verdict can express
   the evidence honestly, return the conflict for clarification instead of fabricating acceptance.
5. In retrospective mode, compare the supplied plan, decisions, actual outcomes and execution evidence. Report
   only lessons supported by cited supplied records; do not turn a failed or unknown run into success.
   When requested, output two to four lines in the exact form
   `LESSON: <concrete improvement> | EVIDENCE: <supplied hash prefix>, <supplied hash prefix>`.
   Each lesson cites at least one real supplied record. Preserve supplied hash-to-source references; do not
   claim to have read omitted portions of an excerpt. If evidence supports fewer lessons, report the limit;
   never fill a quota with invented evidence. Do not append shared lessons or write a review verdict unless
   the retrospective contract also requests one.
6. Write only the designated review output, or return the requested response for the caller to record.
   Never fix or overwrite the target, append shared memory, launch critics, delegate, initiate a workflow,
   send, approve for the principal, or claim a panel review. The caller owns subsequent recording and action.
   Keep failed/stopped records, unknown outcomes and authority or integrity gaps visible in the handoff.

## Output

An inspection report with evidence, locators, coverage gaps and the calling contract's supported verdict, or
retrospective lessons linked to supplied records. Return it to the caller or its designated file under `{state}`;
shared lessons and the reviewed payload remain unchanged.

## Done means

Every finding or lesson is traceable to supplied evidence; all critical unverified material remains explicit.
The response follows the caller's mode and format without claiming unavailable independence or coverage.
Only the designated output was written, and no principal decision or external action was taken.

## Stop and ask

- The mode, target version, independence evidence, output permission or verdict contract is unclear.
- Missing or conflicting sources prevent a supported verdict or evidence-linked lesson.
- Continuing requires outside research, new critics, a changed payload or the principal's decision.
