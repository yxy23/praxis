# Meeting and recording sources

Shared by pre-meeting-brief and capture, and by any private skill of a home that reads meetings or recordings. App
commands, authentication and version quirks belong with each tool's implementation in the home (tool.md), never here;
where the home keeps no such notes, use the tools as their interfaces describe them.

## Which source

- Honor an explicit provider-qualified source ID (`<provider>:<id>`), a known source in an existing record, or a
  supplied transcript or notes first. Never reinterpret one provider's ID as another's, and never silently substitute
  another meeting when an explicit source fails.
- Otherwise, first check whether the home sets a provider cutoff date: a line in the private data of the skill
  reading this reference (`{skill:data}`, `sources.md`). If it does, the meeting date (principal's home timezone)
  decides: meetings before the cutoff are searched in the mail client's meeting history (`{tool:meetings.read}`);
  meetings on or after it use the recording service (`{tool:recordings.read}`). Older recording-service recordings
  remain valid evidence. When a window spans the cutoff, search both periods; check the older history before
  declaring pre-cutoff dialogue missing.
- If the home sets no cutoff, search each of the two sources the home maps over the meeting's date window and name
  every source searched. If it maps neither, say so: only a supplied transcript or notes can then be used.
- Do not discover or retrieve transcripts from a retired provider without explicit direction; its stored records
  remain usable without re-fetching.
- Retrieval authorizes no recording, upload, transcription charge, cloud change, sending or scheduled processing.

## What counts as a transcript

- Fetch the raw speaker-attributed block with timestamps. Follow every page to the end and verify the totals;
  repeated cursors, changed totals, missing pages or tool errors mean incomplete. Do not summarize the first page as
  though it were the whole meeting.
- An empty block, a "not available" message or an AI summary alone is not a transcript, even when the call succeeded.
  Report that transcription has not finished and stop or offer the alternatives the skill defines.
- Provider notes and summaries are secondary evidence. They flatten arguments, invent names, and suggest actions
  nobody agreed to. Cleaned or outline blocks never substitute for the raw block.
- Search matches recording names, not transcript content, and may scan only the newest recordings; a truncated search
  does not establish absence. Distinguish failed access, incomplete retrieval, an untranscribed recording and a
  successful empty search. Unavailable authentication is not an empty library.
- Do not persist temporary signed URLs or tokens as durable source links.

## Identity

- A speaker label or enrolled voice name is evidence, not identity. Keep raw labels separate from verified persons.
  Verify the principal's identity before assigning first-person commitments.
- AI transcripts mangle non-English and uncommon names, institutions and technical terms. Verify every name against
  the calendar event, the matching pre-meeting brief and `{memory:people}`. A name that cannot be verified stays as
  transcribed and is flagged, never silently fixed, and never enters durable records.

## Integrate once

Use the provider-qualified ID as the durable source identity. Match existing records and state before creating
anything; reprocessing updates the existing record and adds the new provenance without relabeling older evidence,
concatenating duplicate dialogue or duplicating commitments.
