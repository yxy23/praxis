# Animation tools

Motion rendered to a video file. Skills name the interface; the private home maps it to an implementation on this
machine (`tools.yaml`) and says which kinds of motion it can render today.

---

    name: animation.render
    effect: draft
    inputs: an animation script (data-driven motion: frames drawn from data by a plotting library) that writes its
      video to a path it is given, and that path (.mp4 or .gif)
    outputs: the video at that path; the script stays beside it as the editable source
    implementation: mapped in the private home (tools.yaml)
    needs: the reviewed plotting environment and a video encoder on this machine
