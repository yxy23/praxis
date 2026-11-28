# Document tools

Converting documents between formats. Skills name the interface; the private home maps it to an implementation on this machine (`tools.yaml`).

---

    name: document.convert
    effect: edit
    inputs: input file; target format (docx, tex, md, plain); tracked-changes handling (accept, reject, all); output path
    outputs: the converted file
    implementation: mapped in the private home (tools.yaml)
    needs: a document converter
