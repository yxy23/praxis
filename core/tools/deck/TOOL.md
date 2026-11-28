# Deck tools

Presentation decks built on the home's own deck templates. Skills name the interface; the private home maps it to an implementation on this machine (`tools.yaml`),
and may name a program's own deck builder for that program (`by_runner`).

---

    name: deck.new
    effect: draft
    inputs: an absolute output path ending in .pptx (or .key) and the template to start from
    outputs: a clone of that template at that path; refuses to overwrite
    implementation: mapped in the private home (tools.yaml)
    needs: the home's deck templates

---

    name: deck.outline
    effect: read
    inputs: a .pptx deck, or a template to list its slide archetypes
    outputs: per slide: layout, picture count, notes present, and each text shape's paragraphs and runs (the slide-list shape)
    implementation: mapped in the private home (tools.yaml)
    needs: nothing beyond the file

---

    name: deck.write
    effect: draft
    inputs: a source .pptx (a fresh clone, or a finished deck to revise), a slide list, an absolute output path
    outputs: a new .pptx: listed slides cloned from the source in order, with text run by run, notes, duration markers
      and figures; masters, layouts, theme, logo and slide size kept; unlisted source slides dropped; refuses to overwrite
    implementation: mapped in the private home (tools.yaml)
    needs: nothing beyond the files

---

    name: deck.render
    effect: draft
    inputs: a .pptx deck and a QA folder
    outputs: a PDF export, one image per slide, a montage and a text dump
    implementation: mapped in the private home (tools.yaml)
    needs: a presentation program on this machine that exports PDF

---

    name: deck.check
    effect: read
    inputs: a .pptx deck, its template, optionally the expected slide count and the session length in minutes
    outputs: pass or fail with errors and warnings: canvas, native text and shapes, the template's fonts and colours,
      leftover template text, empty placeholders, duration markers against the session length;
      and what it cannot see (clipping, hierarchy, the argument)
    implementation: mapped in the private home (tools.yaml)
    needs: the home's structural validator for decks
