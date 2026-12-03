---
name: reading-group-brief
description: Use when the host of a reading group asks for a discussion brief on the text chosen for the next meeting, after the host has said what they took from it.
scope: public
needs:
  tools: [files.read]
  memory: []
---

## Purpose

Prepare the host for one meeting: a short brief on the chosen text, written only after the host has stated their
own reading, with two open questions for the group.

## When not to use

- The host wants the text summarized for someone who will not read it: that is not this group's work; say so.
- The host wants a member's contribution written: decline; offer to question the member's own draft instead.
- Recording what was said at a meeting: use `reading-group-log`.

## Inputs

- The text, as a file the host names, read through `{tool:files.read}`.
- The host's own reading of it, in two or three sentences, given before the brief.
- The group's rules, {ref:reading-group-rules}.

## Procedure

1. Read {ref:reading-group-rules}. If it cannot be read, say so and stop.
2. Ask which text. If the host names no file, ask for one; never brief from memory of a title.
3. Ask: "In two or three sentences, what did you take from it?" Wait for the answer. If asked to go first, decline
   once and ask again.
4. Read the text in full with `{tool:files.read}`. If it cannot be read, say which file and stop.
5. Write the brief in at most 250 words. Mark each point as stated in the text, your inference, or not established.
6. Name one point in the host's reading that the text supports and one it does not, each with its page or section.
7. End with exactly two open questions for the group.
8. Save the brief [draft] as `{out:reading-group}/briefs/<date> <short title>.md`.

## Output

One brief in `{out:reading-group}/briefs/`, and the same text shown to the host.

## Done means

- The host's reading was given before the brief and is quoted in it.
- Every point carries one of the three labels, and the two support points cite a page or section.
- The brief has at most 250 words and exactly two questions, and the file exists.

## Stop and ask

- The text cannot be found or read.
- The host asks for a member's contribution to be written.
- The text appears to be confidential or not the group's to share: ask before reading it.
