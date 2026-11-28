# Text tools

Text similarity. Skills name the interface; the private home maps it to an implementation on this machine (`tools.yaml`).

---

    name: text.similarity
    effect: read
    inputs: texts; texts to compare against; model; threshold
    outputs: similarity scores and a near-duplicate verdict at the stated model and threshold
    implementation: mapped in the private home (tools.yaml)
    needs: a local embedding model server
