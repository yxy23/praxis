# Files tools

Reading local files and folders. Skills name the interface; the private home maps it to an implementation on this machine (`tools.yaml`).

---

    name: files.read
    effect: read
    inputs: path or folder
    outputs: file contents (page ranges for long PDFs) or a directory listing
    implementation: mapped in the private home (tools.yaml)
    needs: read access to the path
