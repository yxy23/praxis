# Research tools

Bounded research runs with an independent check. Skills name the interface; the private home maps it to an implementation on this machine (`tools.yaml`).

---

    name: research.deep
    effect: read
    inputs: question with bounds
    outputs: a bounded research answer with sources and an independent check
    implementation: mapped in the private home (tools.yaml)
    needs: the research runner

---

    name: research.factcheck
    effect: read
    inputs: up to six claims
    outputs: per claim: verdict with evidence
    implementation: mapped in the private home (tools.yaml)
    needs: the research runner

---

    name: research.openalex
    effect: read
    inputs: a search query (optionally a year range and a count), a DOI or OpenAlex id, or an OpenAlex id whose citing works are wanted
    outputs: works with title, authors, year, venue, DOI, OpenAlex id and citation count; the total number matching
    implementation: mapped in the private home (tools.yaml)
    needs: the OpenAlex API key stored on this machine
