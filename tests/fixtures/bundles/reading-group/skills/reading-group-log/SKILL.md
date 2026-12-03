---
name: reading-group-log
description: Use when the host of a reading group wants a question, a claim, a disagreement or a conclusion from a meeting recorded, or wants the recent record read back.
scope: public
needs:
  tools: [files.read]
  memory: []
---

## Purpose

Keep an honest, append-only record of what the group asked, claimed, disputed and concluded, in the members' own
words, so that the next meeting starts from it.

## When not to use

- Preparing a meeting: use `reading-group-brief`.
- Correcting an earlier entry: never edit one; record a new entry that says what changed.

## Inputs

- What to record, in the host's or member's own words, and its type: `question`, `claim`, `dispute`,
  `conclusion` or `note`.
- The log, `{out:reading-group}/log.md`, created on first use.
- The group's rules, {ref:reading-group-rules}.

## Procedure

1. Read {ref:reading-group-rules}. If it cannot be read, say so and stop.
2. If the host asks to see the record, show the last ten entries with `{tool:files.read}` and stop.
3. Otherwise, if the words or the type are missing, ask for them. Do not paraphrase.
4. Append one line to the end of the log [draft]: `- <date> | <type> | <text> | <who said it, if the host says>`.
   If the log does not exist, create it with the heading `# Reading group log` first.
5. Read the new last line back to the host.

## Output

One new line at the end of `{out:reading-group}/log.md`.

## Done means

- The log's earlier lines are unchanged, and its last line is the new entry in the stated form.
- The text is the words given, not a paraphrase.

## Stop and ask

- The host asks to edit or delete an earlier entry.
- The words to record name a person who has not agreed to be named: ask whether to record them without the name.
