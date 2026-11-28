# The capture file

Lecture: `inbox/lectures/<YYYY-MM-DD> — <Speaker> — <short title>.md`. Spot idea or own lecture: `inbox/quick/<YYYY-MM-DD> — <short title>.md`. Both in `{knowledge}`.

```yaml
---
type: lecture-capture        # lecture; use quick-capture for spot-idea and own-lecture
capture_channel: recording
kind: lecture                # lecture | own-lecture | spot-idea
source_id: "recording:<recording_id>"
captured: <recording start, ISO, principal local time>
duration: <e.g. 9m32s>
coverage: full               # full | joined-late | left-early | fragment
coverage_note: "<what is missing, if anything>"
speaker: "<name or unidentified>"
speaker_basis: "<how established>"
event: "<event name, or none>"
event_note: "[[<owning note>]]"   # when one exists
transcript_block: transaction
transcript_complete: true
transcript_chars: <N>
corrections: ["<timestamp> '<as transcribed>' → <corrected>", ...]
---
```

Body, in this order:

1. **For a lecture:** a faithful account of the argument as delivered — claims, the
   evidence cited, named studies and figures, proposals — in the speaker's order and
   attributed to the speaker. This is a record of what was said, not an evaluation,
   and not how it bears on the principal's work; that is left to triage.
   **For a spot idea or own lecture:** the principal's words, lightly cleaned, in their order.
2. **Studies and sources named** — every paper, dataset, report or person cited, as
   given, marked unverified until checked. These are what the principal will later ask for.
3. **Transcript** — the cleaned verbatim text with timestamps, corrections applied.

## The record entry

Appended to the capture record in `{state}`:

```json
{"recording_id": "...", "kind": "...", "capture_path": "...", "captured_at": "<ISO>",
 "coverage": "...", "speaker": "...", "triaged": true | false}
```
