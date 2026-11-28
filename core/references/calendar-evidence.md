# Calendar evidence

Shared by the meeting skills, and by any private skill of a home that reads the calendar. It is the calendar
read contract, with the app named by interface; app quirks belong with the calendar tool's implementation in the home
(tool.md), and where it keeps none, the tool is used as its interface describes it.

## Reading

- `{tool:calendar.read}` is the calendar reader. It reads the explicitly configured calendars, independent of the
  visible calendar set. Do not read events through the mail tool. Ask for structured output to get location, display
  timezone, event timezone, all-day flag, availability, metadata provenance and warnings.
- An exit-zero, complete query with zero events means no events in the selected calendars and window. A nonzero exit
  is a reader failure, never an empty day; report the actual error. Never silently switch to another calendar
  backend; label any explicit fallback result with its source.
- The reader splits saturated windows and returns nothing partial on failure.

## What the fields prove

- Missing fields are unknown, never false. Only `availability = free` has been verified; other values remain unknown.
  Do not count free banners or test fixtures as busy commitments.
- Do not claim an exact free block when relevant availability, RSVP or event type remains unresolved. When overlap is
  absent but those remain unknown, say `No calendar overlap observed`; never upgrade that to `No conflict`.
- Attendees and RSVP are not returned; they require invitation evidence where the skill permits it. Otherwise report
  the gap; missing attendees are unknown, not an empty list.
- Preserve visible overlaps and distinguish them from confirmed conflicts.
- Preserve start and end times and the timezone basis. If system, calendar, session or known travel timezone evidence
  conflicts, report the conflict as unresolved.
- **Declined events look live.** A title beginning `Declined:`, `Canceled:` or `Cancelled:` is reconciled against mail
  before it is treated as live. Do not silently keep it and do not silently drop it.
- For the scheduled date, time and timezone use the calendar; for duration, format and material deadlines use the
  organizer's invitation or latest inbound logistics message. The principal's outgoing reply proves what was
  communicated, not the governing event fact. If authoritative sources conflict, surface the discrepancy.

## Location timeline

Never infer the principal's physical location. Where no trip note covers a date, raise no location flag for it.
Where an active trip note in `{knowledge}` covers a date, reconstruct
location from the ordered flight legs: the arrival city of a leg is the location until the next departure, and home
before the first and after the last. Use it to flag a commitment or prep deadline that falls mid-flight or in the
wrong city. Report the flag; do not silently adjust the date.
