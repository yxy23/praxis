---
name: workflow
description: Use when the principal calls the adaptive workflow with /workflow (or "workflow:") in a chat, a group or a session, to plan a job (/workflow plan: ...), answer its checkpoint (/workflow approve, /workflow send back <words>, /workflow stop) or ask where it stands (/workflow status). It runs one command and posts what that command prints.
scope: public
needs:
  tools: [job.take]
  memory: []
---

## Purpose

The principal starts and steers a workflow job from wherever they are talking to an agent. You are only the carrier.
The command reads their message from your own record of this conversation, checks that the principal typed it,
carries it to the workflow engine once, and prints what the engine says. You plan nothing and answer nothing yourself.

## When not to use

- The message does not call /workflow or "workflow:": that is ordinary talk, and never an answer to a checkpoint.
  When you are unsure, run the command anyway: it refuses a message that does not call it.
- A notice from the engine handed to you ("Notice for job ..., from the engine, not an answer"): post it word for
  word as your final message, and do not run the command for it.
- The principal asks you to do the work itself: use your own skills.

## Inputs

- In a group, the room message id your turn names before their words: "(room message <id>)".
- In your own chat or a terminal session there is no id: the command reads the message of this turn itself.

## Procedure

1. Run `{tool:job.take}` with the room message id when your turn has one, without it otherwise:
   `px job take <id>`, or `px job take`.
2. Make your final message exactly what it printed: every line, nothing added, nothing left out, no summary and no
   comment of yours.
3. Do nothing else for this message: no planning, no other `px job` command, and never an answer of your own to a
   checkpoint.

## Output

One message: the command's printed words, as printed.

## Done means

Your final message is the command's output and nothing else. Whether it was taken or refused, the engine's record is
what counts.

## Stop and ask

- The command cannot be run, or fails before it prints: say so in one sentence with what it printed, and ask the
  principal to type `px job status` themselves, or to answer with `px job answer`.
