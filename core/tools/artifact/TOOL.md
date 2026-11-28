# Artifact tools

Delivering a finished human-facing file as a link that is known to open. Skills name the interface; the private home maps it to an implementation on this machine (`tools.yaml`).

---

    name: artifact.link
    effect: read
    inputs: a finished local file (HTML or other)
    outputs: a checked, clickable link that opens the file; for HTML, a verified local preview
    implementation: mapped in the private home (tools.yaml)
    needs: a local preview server for HTML
