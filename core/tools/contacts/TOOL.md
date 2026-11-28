# Contacts tools

Looking up people and addresses. Skills name the interface; the private home maps it to an implementation on this machine (`tools.yaml`).

---

    name: contacts.read
    effect: read
    inputs: a name or address
    outputs: matching contacts with addresses
    implementation: mapped in the private home (tools.yaml)
    needs: a contacts source the agent may read
