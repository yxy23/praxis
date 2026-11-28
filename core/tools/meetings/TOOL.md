# Meetings tools

Historical meeting records held by the mail client's meeting service. Skills name the interface; the private home maps it to an implementation on this machine (`tools.yaml`).

---

    name: meetings.read
    effect: read
    inputs: date range or filter; meeting identifier
    outputs: meeting list; transcript with notes for one meeting
    implementation: mapped in the private home (tools.yaml)
    needs: the meeting-transcript service; for meetings after a provider cutoff the home sets, use recordings.read

Where a home sets a provider cutoff, recordings made after it are read with `recordings.read`; where it sets none,
both are searched (core/references/meeting-sources.md).
