# The workflow

Most tasks take one role and one skill. If a single agent can produce the draft and your own reading is the right check, ask that role directly. A task does not need a workflow just because it is important.

Use a workflow when a task splits into several dependent or parallel pieces, when the number of branches depends on what an earlier step discovers, or when you want an independent agent on a different model to inspect the work before it reaches you. The workflow engine has a planning agent turn your request into a graph of pieces, shows you the entire plan on one page, and waits. `px job plan` starts that planning agent; no piece of the plan starts until you approve that page.

## Starting a workflow

You can start a workflow from a terminal or through any connected bot. Both paths feed the same engine and produce the same checkpoint page.

### By typed commands

Write your request in a plain Markdown file stating what you want delivered, in what form, for whom, by when, and which source files to read. Then ask the planning seat to plan it:

```sh
px job plan request.md --id my-job
```

The planning seat reads your request and every file you point to, checks what skills, tools, and models can run right now (`px job catalogue`), and builds a checked plan. If the task really takes only one step, the planner says so, names the role, skill, and model, and submits nothing.

You can also write or edit a plan JSON by hand, validate it, preview its execution order and time estimate, and submit it to a checkpoint without starting any work:

```sh
px job check plan.json
px job dry-run plan.json
px job submit plan.json --id my-job
```

### Through a bot with `/workflow`

When you have connected a bot app, you can start and control workflows from a bot's own chat or any group chat (for bot agents that run Claude Code or Codex; any other agent's message is refused, and you are told to type the command yourself). Write `/workflow` (or `workflow:`) at the start of your message, right after any `@Bot` mention:

```text
/workflow plan: Read the three drafts in this folder, compare their arguments, and produce a revised summary by Friday.
```

In a group chat, mention the bot first if needed (`@Bot /workflow plan: <request>`). Once the checkpoint page is posted, answer or check status with the same prefix:

```text
/workflow approve
/workflow send back Remove the third branch and add a separate check on the citations.
/workflow stop
/workflow status
```

When more than one checkpoint waits in the same chat, name the job id and version before the answer (for example, `/workflow my-job v1 approve`).

Every job started through a chat is bound to that bot and that chat. Ordinary conversation is never read as an answer, and a message sent from another chat is refused:

- Missing prefix: `Not taken: that message does not call /workflow. Nothing was recorded as your answer.`
- Wrong chat: `Not taken: job <id> belongs to <its chat>, and your message came from <this chat>; a chat answers only its own jobs. Nothing was recorded as your answer.`

In a terminal agent session, `/workflow plan: <request>` can start a planning run because planning only reaches a checkpoint and answers nothing. Answering a checkpoint there is refused because a terminal transcript cannot prove a typed line came from your keyboard rather than an automated command (`Not taken: this is a terminal session: no record can show a message there is yours. To answer, type it yourself: px job answer <id> vN approve. Nothing was recorded as your answer.`). Type `px job answer` yourself in a terminal.

A group chat carries a signed room-message header from the bot app and is the strictest chat doorway; a bot's own chat accepts only the newest user turn calling `/workflow` once. Either way, the engine keeps the record and the chat is only a doorway.

## What the plan shows

A workflow plan is a graph of pieces of work. Before you approve it, the checkpoint page lists every piece with eight concrete facts:

1. **Purpose:** what the piece must accomplish.
2. **Seat:** a role, a bundle from the catalogue, or a combination named for this job.
3. **Skills:** the skills the piece follows.
4. **Expected tools:** the tool interfaces the work is expected to need.
5. **Model, route, and account:** which model runs the piece and on which configured account.
6. **Reads:** the input files and earlier pieces the agent receives as read-only copies.
7. **Deliverable and done rule:** what file the piece produces and how anyone can verify it.
8. **Inspector:** which independent piece inspects the deliverable, or why none is needed.

Pieces connect according to the shape of the task. Independent pieces run in parallel and join. A `for-each` group creates one branch per item discovered at run time, up to a fixed ceiling. Conditional edges choose a path from a piece's result, and review loops send a draft back for revision up to a set round limit.

Four rules hold across every plan and every run:

- **Independent inspection across models.** Whoever inspects a piece did not produce it, and runs on a different provider. When only one provider is available on your machine, the plan uses a separate agent on a different model and states that exception on the checkpoint page.
- **Honest gaps.** If a required model, tool, skill, or input file cannot be used, or if a deadline has already passed, the plan lists it under `unmet` instead of hiding it.
- **Full tool access, strict write bounds.** The tools listed on a piece are an expectation, never an allow-list. Each agent uses every tool it has, while the engine bounds what it may change. Each piece is told to write only inside its own work folder, open no credential files, and send nothing outside your computer. The engine accepts a deliverable only from inside that work folder, and every route refuses to start an agent unless the send guard is in force.
- **Verified model and account.** The engine reads which model and account ran from the runner's own record rather than from the agent's self-report. A piece whose record shows a different model or account than the plan is marked failed.

Ordinary jobs keep a plain run log (`record.jsonl`). For serious research runs where you need a verifiable chain of every step and source passage, a plan can enable an optional hash ledger (`trace/`).

## Plan review before the checkpoint (planned)

*Planned, not included in this release.* An automatic review of the plan by a second provider before the checkpoint opens is not part of this version, but the planner's check still asks for a review. A plan marked not reviewed (`not_available`) is refused when another frontier model, from a provider other than the planner's, can run now and your permission for that provider covers a plan review. Such a plan reaches its checkpoint (when its other checks pass) only when no such model can run now, or when your `workflow-plan` settings (`{skill:data}/settings.json`) leave plan review out of that provider's permission (`"not_for": ["plan_review"]`); the checkpoint page then says the plan was not reviewed and that you are its reviewer.

## One checkpoint and three answers

There are no mid-run checkpoint nodes. The whole plan is the one checkpoint. To see every job waiting for your answer and open the checkpoint page (`checkpoints/v1/checkpoint.html`), run:

```sh
px job waiting
px job show my-job
```

Only you (the owner) may answer a checkpoint, and every answer names the exact version waiting (`v1`, `v2`, and so on). A notice, another bot's post, or an automation never counts as an answer. You have three choices:

1. **Approve** the plan and start the work:
   ```sh
   px job answer my-job v1 approve
   px job go my-job
   ```
2. **Send back** the plan with your instructions so the planning seat revises it into `v2` and shows you a new checkpoint page:
   ```sh
   px job answer my-job v1 send back "Remove the third branch and add a separate check on the citations."
   px job plan my-job --again
   ```
3. **Stop** the job at the checkpoint so nothing runs:
   ```sh
   px job answer my-job v1 stop
   ```

## Following, stopping, and recovering a run

`px job go my-job` runs the approved graph in the background. Pass `--wait` if you want the terminal to stay attached until the run ends.

Check where one job or every job stands:

```sh
px job status
px job status my-job
```

Check whether any agent or planning seat across your home is still running or unaccounted for:

```sh
px job unresolved
```

Stop a running job or an active planning seat at any time:

```sh
px job stop my-job
```

The engine reaches every unfinished agent and confirms through its launcher that each one has ended.

If the driver process dies while a job is running, run `px job go my-job` again. The engine waits on any agent still running and starts any piece confirmed gone. An agent whose fate cannot be confirmed is never restarted automatically; once you have checked it, authorize a retry explicitly with:

```sh
px job retry my-job <piece-id>
```

Use `px job retry my-job planning` to close a planning attempt whose seat could not be confirmed stopped.

## Reading the result

Every job lives in its own folder under `{state}/jobs/<id>/`, with a final summary in `delivery.md`.

Only an inspection piece's verdict (`accept`, `revise`, or `reject`) decides acceptance. If an inspection on the path taken did not accept, the run ends as "ended without acceptance" and puts each inspector's verdict and report at the top of `delivery.md`. If a non-inspection piece writes a verdict anyway, the engine reports it separately after the true ending and never treats it as acceptance.

See [px job](#cmd-px-job) in [Commands](#ref-commands) for every verb and option, and [Chapter 10](#ch-10-when-something-goes-wrong) for troubleshooting a stopped job or an expired sign-in.
