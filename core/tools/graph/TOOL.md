# Graph tools

A figure drawn from data by a script, so that one command rebuilds it when the data change. Skills name the
interface; the private home maps it to an implementation on this machine (`tools.yaml`).

---

    name: graph.render
    effect: draft
    inputs: a plotting script that reads its data and writes its figure to a path it is given, and that path
    outputs: the figure (PNG, SVG or PDF) at that path; the script stays beside it as the editable source
    implementation: mapped in the private home (tools.yaml)
    needs: the reviewed plotting environment on this machine
