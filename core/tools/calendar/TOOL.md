# Calendar tools

Reading and changing the principal's calendars. Skills name the interface; the private home maps it to an implementation on this machine (`tools.yaml`).

---

    name: calendar.read
    effect: read
    inputs: window length in days; optional start date; structured (JSON) or text output
    outputs: events per day with title, start/end, all-day flag, display zone and event zone, availability, location, provenance and warnings; a complete empty result means no events
    implementation: mapped in the private home (tools.yaml)
    needs: a calendar app with an agent interface and a configured list of calendars

---

    name: calendar.write
    effect: edit
    inputs: target calendar (named destination); title; start/end with explicit time zones; all-day flag; location; notes; optional attendees; event identifier for update or delete
    outputs: event identifier and readback, or awaiting_confirmation when the app asks the person to confirm
    implementation: mapped in the private home (tools.yaml)
    needs: a calendar app that accepts structured event creation; write access to the named calendar

With attendees, creating or changing an event sends invitations or updates, which is `send`: it needs a person.
