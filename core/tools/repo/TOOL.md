# Repo tools

Version-control operations on a manuscript or code repository. Skills name the interface; the private home maps it to an implementation on this machine (`tools.yaml`).

---

    name: repo.status
    effect: read
    inputs: repository folder
    outputs: uncommitted changes; commits not yet pushed
    implementation: mapped in the private home (tools.yaml)
    needs: a version-controlled folder

---

    name: repo.sync
    effect: edit
    inputs: repository folder
    outputs: status, then a fast-forward pull or a stop on conflict
    implementation: mapped in the private home (tools.yaml)
    needs: a version-controlled folder with a remote

---

    name: repo.commit
    effect: edit
    inputs: repository folder; the task's changed files; message with prefix
    outputs: commit identifier
    implementation: mapped in the private home (tools.yaml)
    needs: a version-controlled folder

---

    name: repo.tag
    effect: edit
    inputs: repository folder; tag name
    outputs: the tag, pushed with repo.push
    implementation: mapped in the private home (tools.yaml)
    needs: a version-controlled folder

---

    name: repo.push
    effect: send
    inputs: repository folder; branch or tag
    outputs: push result
    implementation: mapped in the private home (tools.yaml)
    needs: a remote the principal controls

Pushing publishes the work to the remote and is `send`.
