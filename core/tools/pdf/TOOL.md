# Pdf tools

Reading and producing PDF files. Skills name the interface; the private home maps it to an implementation on this machine (`tools.yaml`).

---

    name: pdf.annotations
    effect: read
    inputs: PDF; summary or render; pages; output folder
    outputs: typed comments, highlights and colours by page; page images where handwriting (ink) is present
    implementation: mapped in the private home (tools.yaml)
    needs: a PDF library and a page rasteriser

---

    name: pdf.read
    effect: read
    inputs: PDF
    outputs: plain text with layout, for reading and word counts
    implementation: mapped in the private home (tools.yaml)
    needs: a PDF text extractor

---

    name: pdf.render
    effect: draft
    inputs: HTML file; output paths
    outputs: a PDF without header or footer, and an image for inspection
    implementation: mapped in the private home (tools.yaml)
    needs: a headless browser
