# Knowledge tools

Searching and inspecting the principal's linked-note knowledge store. Skills name the interface; the private home maps it to an implementation on this machine (`tools.yaml`).

---

    name: knowledge.search
    effect: read
    inputs: query or seed notes; mode (structural, lexical, semantic or merged)
    outputs: ranked notes with the leg(s) that found each
    implementation: mapped in the private home (tools.yaml)
    needs: read access to the store; for the semantic leg, the knowledge-store app with a built embedding index

Merges the structural (`knowledge.links`), lexical (`knowledge.find`), recency and semantic (`knowledge.semantic`) legs, and says which leg found each note.

---

    name: knowledge.semantic
    effect: read
    inputs: query; number of neighbours
    outputs: top-N section-level cosine neighbours, or why the semantic leg is not available
    implementation: mapped in the private home (tools.yaml)
    needs: the knowledge-store app with its embedding plugin loaded and a non-empty index

---

    name: knowledge.related
    effect: read
    inputs: one note; number of neighbours per kind
    outputs: the note's nearest notes by meaning, grouped as concepts (with hubs), projects, papers, sessions, columns and captures, each with its score and whether a link already joins them; or why the semantic leg is not available
    implementation: mapped in the private home (tools.yaml)
    needs: the knowledge-store app with its embedding plugin loaded and the note embedded

For briefing, synthesis and the writing roles: what the store holds near a note, including what is not yet linked to it.

---

    name: knowledge.find
    effect: read
    inputs: phrase; folders
    outputs: files containing the phrase, ranked by frequency
    implementation: mapped in the private home (tools.yaml)
    needs: read access to the store's folders

---

    name: knowledge.links
    effect: read
    inputs: note path; direction (backlinks or outlinks)
    outputs: linked notes
    implementation: mapped in the private home (tools.yaml)
    needs: read access to the store

---

    name: knowledge.audit
    effect: read
    inputs: none
    outputs: orphans, dead ends and unresolved links store-wide
    implementation: mapped in the private home (tools.yaml)
    needs: read access to the store

---

    name: knowledge.status
    effect: read
    inputs: none
    outputs: whether the store is found and indexed, whether the app is running with the store open; for semantic search, whether it is ready and why not
    implementation: mapped in the private home (tools.yaml)
    needs: read access to the store

---

    name: knowledge.suggest-links
    effect: read
    inputs: text, or a draft note
    outputs: existing notes the text should link to (named in it, sharing its words, or nearest in meaning), each with the exact link to write and why
    implementation: mapped in the private home (tools.yaml)
    needs: read access to the store; for the candidates by meaning, the knowledge-store app with its embedding plugin

---

    name: knowledge.check-note
    effect: read
    inputs: a note file
    outputs: links that resolve; unresolved links with the nearest existing note; frontmatter problems
    implementation: mapped in the private home (tools.yaml)
    needs: read access to the store
