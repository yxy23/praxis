# Web tools

Public web search and page reading. Skills name the interface; the private home maps it to an implementation on this machine (`tools.yaml`).

---

    name: web.search
    effect: read
    inputs: query
    outputs: result list with titles, links and snippets
    implementation: mapped in the private home (tools.yaml)
    needs: network access

---

    name: web.read
    effect: read
    inputs: URL
    outputs: page text or the downloaded file (PDF)
    implementation: mapped in the private home (tools.yaml)
    needs: network access
