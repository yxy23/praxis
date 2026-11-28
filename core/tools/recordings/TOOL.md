# Recordings tools

Audio recordings and their transcripts. Skills name the interface; the private home maps it to an implementation on this machine (`tools.yaml`).

---

    name: recordings.read
    effect: read
    inputs: list or search terms; recording identifier; page
    outputs: recording list; raw speaker-attributed transcript, paged; generated notes
    implementation: mapped in the private home (tools.yaml)
    needs: an authenticated recording service
