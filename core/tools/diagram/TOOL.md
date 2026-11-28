# Diagram tools

A diagram written as text (boxes, arrows and labels) and laid out by a program, so that it can be revised by editing
the text. Skills name the interface; the private home maps it to an implementation on this machine (`tools.yaml`).

---

    name: diagram.render
    effect: draft
    inputs: a diagram source file in the D2 language, an output path ending in .svg, and optionally the layout (elk or dagre)
    outputs: an SVG at that path; refuses to overwrite; the source stays beside it
    implementation: mapped in the private home (tools.yaml)
    needs: the D2 program with its bundled open layouts; nothing leaves the machine
