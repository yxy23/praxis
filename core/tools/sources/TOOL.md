# Sources tools

Source-level search and reading across library PDFs, read-later captures and notes. Skills name the interface; the private home maps it to an implementation on this machine (`tools.yaml`).

---

    name: sources.search
    effect: read
    inputs: query; optional source filter; top N
    outputs: ranked source-level hits across library PDFs, read-later captures and notes
    implementation: mapped in the private home (tools.yaml)
    needs: the shared source index

---

    name: sources.read
    effect: read
    inputs: source identifier
    outputs: the source text with locators
    implementation: mapped in the private home (tools.yaml)
    needs: the shared source index
