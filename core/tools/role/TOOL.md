# Role tools

Calling another Praxis role. Skills name the interface; the private home maps it to an implementation on this machine (`tools.yaml`).

---

    name: role.ask
    effect: whatever the called role does in its own work (read, record, draft or edit); never send
    inputs: a role id (or the role's name) and a brief, as text or as a file
    outputs: the called role's answer, ending with a "Files written:" line that gives the path of every file it wrote, or none
    implementation: mapped in the private home (tools.yaml)
    needs: the role's command in the home, built by sync, and the agent program that role runs on
