# Hard rules and edge cases, word for word (names and apps replaced)

## Constraints

- loader and router, not a doer — orient, surface state, hand off to the task skill
- never edit a project note's structure; append and update fields (owed items, dates, `date_updated`)
- treat Knowledge sections as append-only
- client- and partner-facing — never send correspondence without explicit approval
- registry membership is a marker the principal sets, never a status string this skill infers

## Membership test

> **Support plus a delivery obligation.** The work exists, someone is backing you into it, and a named counterparty is waiting on something.

Two entry triggers, by funder type:

- **Corporate** — mutual understanding to proceed seriously. Scoping and budget-building are the first project work, not pre-work, because there is no proposal phase to hold them.
- **Funder** — proposal submitted *and* funded.

Adjudicated cases, which define the test more precisely than the sentence does:

- **In without funding** when the institution backs it and there are dated obligations. Money landing is not the test.
- **Out despite a named role** when the underlying work is itself unfunded — there is nothing to deliver into yet.
- **Out** when there is data in hand but nobody waiting. That is the paper loader.
- **Out** when the work is to *create* a project rather than deliver one — unless an institution is already committed and dates exist.

## HARD RULES

**Never create a folder for a project that already has one.** Most projects already have a working folder, and it is rarely where a naive search looks first — corporate work sits together under a partnerships folder, ventures under the research area they came from. Search before concluding none exists. A parallel folder splits the project's materials permanently and nothing will reconcile them.

**A folder names the current phase, not the origin.** A proposal folder stops being right the moment the proposal is funded; a briefings folder stops being right when the engagement is commissioned. When a project's folder still describes how it started, say so. Move only on instruction, and update every inbound reference in the same pass.

**Tracking material goes in `_tracking/` inside the existing folder.** It holds tracking *documents* — meeting notes, correspondence records, agreements and budgets in flight, Gantt charts. It never holds live state, which stays in the knowledge note. Multi-track projects get one `_tracking/` per track. Violating this split produces artifact drift, where two files disagree about the same fact and neither is obviously wrong.

**Unset money is a line, not an omission.** Never render an empty MONEY block. Say what is unset and, critically, **distinguish deliberately deferred from not started** — a cost waiting on the other side's procurement is the plan working; an agreed commitment with no fee, no budget and no contract conversation opened is a live exposure. Rendering both as "no budget" hides the only difference that matters.

**Trust the artifact over the note.** Where the working folder or the live thread contradicts the note, trust the artifact, show both, and mark the note stale with `⚠`. A planning document that reassigns a work package is truth; a note recording the old assignment is not.

**Surface unsent staged drafts first.** A written reply sitting unsent in Drafts is a silent block — it is invisible to any inbox scan because nothing is unread, and it reads as handled to the person who wrote it. Check Drafts on every load and put anything found at the top of OWED with the age of the draft.

**Compute overdue; never rely on the note remembering.** Any owed item whose date is behind today is flagged, whatever the note's prose says.

**Freshness.** Compare the note's `date_updated` against the newest file in the working folder and the newest message in the thread. If either is newer, say so before rendering the cockpit. A note that trails its own project by weeks is the normal failure here, not the exception.

## Edge cases

- **A project with no email thread.** Some counterparties run entirely on messaging apps or in person. The thread read returning nothing is correct, not a failure. The working folder is the record.
- **A project with no working folder.** Inventory is empty. Say so and ask where materials should live rather than inventing a location.
- **A venture rather than a commission.** No counterparty deliverable. OWED becomes IP disclosures, entity formation and rights questions.
- **An open personal decision** — an invitation to join, an offer to accept or refuse. Surface it on every load until it resolves. It is the project's live question and it will not appear in any deliverable list.
- **Confidential materials.** Point at the message or file holding a password; never restate the credential in the note.

## Keeping lessons

When a load surfaces something this loader did not anticipate — a new shape, a folder convention, a failure mode — record it dated. If the lesson is a *rule* ("must", "always", "never"), it belongs in these hard rules, not only in a knowledge note, because a knowledge note is not auto-loaded and a rule that lives only there never fires.
