# The brief and its state record

## Full-depth structure

The brief is one self-contained HTML page (inline CSS, readable in light and dark mode, not a tables-only layout)
unless the principal asks for another format. HTML has no front matter: each field of the header block below is a
`<meta name="<field>" content="<value>">` tag in the page's head, and the headings below are the page's headings.

```markdown
---
type: pre-meeting-brief
ephemeral: true
created: <ISO8601>
meeting_date: <YYYY-MM-DD>
attendee_primary: <Name>
purge_after: <meeting_date + 7 days, ISO date>
distillation_target: <the home's meeting follow-up skill, or none>
---

# Pre-Meeting Brief — <Attendee Name> (<meeting date>)

> ⏱ This brief is **ephemeral working memory**. After the meeting, the home's meeting follow-up, where it has one, distills decisions and new facts into durable memory (people register, owning notes, workspace); without one, nothing distils this file. Default purge: 7 days after meeting date.

## Meeting

- **When**: <day + date + time + duration>
- **Where**: <location or platform from calendar>
- **Format**: <one-on-one / group / panel>
- **Attendees**: <names + roles + emails when available>

## Who they are

<role, institution, credentials, division. If first-time contact: "First-time contact — no prior people-context entry. Inferred from email signatures: ...". If existing entry: surface the relevant excerpt.>

## How this meeting got here

<Chronological 4-8 line summary of how the meeting was scheduled. Who introduced whom, when. What's been promised in prior emails.>

## What they said in prior threads (substantive)

<Bulleted list of key points from email, the recording service transcripts and stored meeting records, with dates and source provenance. Quote direct phrasings where they reveal the attendee's stance or strategic preferences.>

## Project file context (when Phase 0.5 located one)

<Project file path. Summary of what the file already establishes — programme structure, theoretical anchors, prior client constraints, integrated draft state, open design decisions. The brief points to the file as the substantive record; do not duplicate. Format:>

> **Project file:** `<path-to-canonical-project-file>` (date_updated: <YYYY-MM-DD>)
> **Status:** [one-line current state — e.g., "post-pivot integrated outline drafted; review pending"]
> **Already established:** [3-line summary of what the file already says — programme structure, anchor concepts, prior decisions]
> **Open design decisions in the file:** [bullet list]
> **What this meeting needs to advance, given what's already there:** [1-2 sentences]

## Active vault items connected

<Items from workspace, North-Star, project-context, plus the project file from Phase 0.5 if applicable. State the connection explicitly.>

## What's on the table

<Numbered list of substantive items the meeting will likely cover.>

## Talking points

<3-6 bullet points organizing what to lead with, what to push, what to clarify. Includes any items previously promised.>

## Questions to ask

<5-8 specific questions, ordered from most to least important.>

## What you can offer

<3-5 bullet points: connections you can broker, channels you control, materials you can share.>

## Pragmatic outcomes

<2-4 bullet points: concrete decisions or alignments to seek by end of meeting.>

## Open after the meeting

<Items that probably won't resolve in this meeting; flag for follow-up after it.>
```

**Light depth** collapses this to: Meeting / Who they are (1 line) / Last 2 threads / 1 talking point.

## State record

Kept in `{state}`. `distilled` flips to `true` only when a home's meeting follow-up verifies its distillation and records the brief action. Prune sessions where `distilled: true` and `last_run` is over 60 days old; keep undistilled sessions indefinitely, because those are forgotten obligations. On a home without a meeting follow-up `distilled` stays `false` and the session is kept like any other undistilled one: report it as waiting, with the missing follow-up, and prune it only after the principal records it closed or decides its retention.

```json
{
  "schema_version": 1,
  "last_run": "<ISO8601>",
  "machine": "<configured machine name>",
  "sessions": [
    {
      "date": "YYYY-MM-DD",
      "meeting_date": "YYYY-MM-DD",
      "meeting_time": "HH:MM",
      "attendee_primary": "<Name>",
      "depth": "light|full",
      "lookback_days": <N>,
      "brief_file": "{out:briefings}/meetings/<file>.html",
      "first_time_contact": <bool>,
      "active_vault_items_matched": [<labels>],
      "distilled": false
    }
  ]
}
```
