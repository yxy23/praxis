# Image tools

Raster images generated from a prompt, for exploring visual directions. Skills name the interface; the private home
maps it per program (`by_runner`), because generation is a program's own tool.

---

    name: image.generate
    effect: draft
    inputs: a prompt, optional reference images, the size or aspect ratio wanted, and an output folder
    outputs: one or more image files in that folder, with the tool and model identity as the program reports them
    implementation: mapped in the private home (tools.yaml), by program
    needs: image generation built into the program the role runs in
