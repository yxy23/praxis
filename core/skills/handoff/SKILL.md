---
name: handoff
description: Use when a task in hand needs another role's craft (design, verification, literature, writing, analysis), to brief that role, have it do the piece once, check what it returns against the brief, and report it as that role's work.
scope: public
needs:
  tools: [role.ask]
  memory: [role]
---

## Purpose

Lets any role pull in another role for one piece of work it does not own, such as a deck from the designer or a
citation check from verification, without the principal having to relay it. The calling role stays responsible
for the task; the called role does the piece in its own craft.

## When not to use

- The piece is within your own role's skills: do it yourself.
- The task as a whole belongs to another role: route it to that role or to the coordinating role instead.
- The piece would need a send, a submission, a publication or the principal's decision: stop and ask first.
- The brief would have to carry a credential or key.

## Inputs

- The task in hand and the piece that needs the other role.
- The role whose domain owns that craft, chosen from the roles folder by its responsibility.
- The files the piece needs, by path.

## Procedure

1. **Choose the role** whose responsibility covers the piece. If two could, take the one whose ROLE.md names the
   craft; if none does, stop and ask.
2. **Write a short brief**, under about 200 words, in plain sentences:
   - the goal, in one or two sentences, and who it is for;
   - the inputs, by full path, with what each is (never paste a whole document into the brief);
   - what to return: the form and the length;
   - where to write any files, a folder that suits the task (a staging or working folder, never over a file the
     principal owns), or "write no files";
   - limits: no sends, no edits to records outside the stated folder, and stop where the principal must decide.
   Save it beside the task's other working files when it is longer than a few lines.
3. **Call the role** with `{tool:role.ask}`, giving the role id and the brief. Do not run a second call on the same
   piece while one is in progress.
4. **Check what came back** against the brief, point by point: the goal met, the form and length kept, every path
   on its "Files written:" line exists and lies in the stated folder, and nothing outside the brief was done. If it
   falls short, call once more with a brief that names the gap; if it still falls short, report the gap.
5. **Report** it as that role's work: name the role, give its answer or a faithful summary of it, list the files
   with working links, and say what you checked and what you did not. Do not present it as your own.
6. Note in `{memory:role}` anything learned about briefing that role well, dated, in one line.

## Output

The called role's work, checked against the brief, in the calling role's report, with the files it wrote at the
paths the brief named.

## Done means

- The brief states goal, inputs by path, what to return and where to write files.
- The answer was checked point by point against the brief, and every reported file exists where the brief said.
- The report names the role that did the work and says what was and was not checked.

## Stop and ask

- The piece would need a send, submission, publication, payment, calendar change or any decision the principal
  keeps.
- No role's responsibility covers the craft, or two roles claim it.
- The called role says it cannot do the piece, or it falls short twice.
- The called role wrote outside the folder the brief named.
