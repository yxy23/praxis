# Citations tools

Bibliographic graph lookups outside the principal's own library. Skills name the interface; the private home maps it to an implementation on this machine (`tools.yaml`).

---

    name: citations.lookup
    effect: read
    inputs: paper identifier or title
    outputs: metadata, references, citing papers, open-access PDF link
    implementation: mapped in the private home (tools.yaml)
    needs: a scholarly graph API key

---

    name: citations.stance
    effect: read
    inputs: library item key
    outputs: supporting, contrasting and mentioning citation counts and snippets
    implementation: mapped in the private home (tools.yaml)
    needs: a citation-stance service reachable through the library tool
