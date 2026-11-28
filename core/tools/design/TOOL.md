# Design tools

A shared design canvas for original diagrams and visual directions that a person can open, edit and comment on.
Skills name the interface; the private home maps it to an implementation on this machine (`tools.yaml`), per program
(`by_runner`), because the canvas is reached through each program's own connection.

---

    name: design.canvas
    effect: draft
    inputs: a brief (what the diagram must show, what each arrow and boundary means), or an existing canvas file to read
    outputs: a new or updated canvas file with its link, or a reading of an existing file (structure, screenshot, comments)
    implementation: mapped in the private home (tools.yaml)
    needs: Figma, through the Figma connection of the program the role runs in, signed in to the principal's account
      with a seat that may edit
