# Library tools

The principal's reference library (items, attachments, annotations). Skills name the interface; the private home maps it to an implementation on this machine (`tools.yaml`).

---

    name: library.search
    effect: read
    inputs: keywords, or a semantic query
    outputs: matching items with keys and basic metadata
    implementation: mapped in the private home (tools.yaml)
    needs: the reference library with its local API

---

    name: library.read
    effect: read
    inputs: item key; what to read (metadata, annotations, full text, children, collection items)
    outputs: the requested data; annotations include PDF-extracted ones when asked
    implementation: mapped in the private home (tools.yaml)
    needs: the reference library

---

    name: library.add
    effect: edit
    inputs: DOI, URL or local file; optional collection
    outputs: new item key
    implementation: mapped in the private home (tools.yaml)
    needs: write access to the reference library
