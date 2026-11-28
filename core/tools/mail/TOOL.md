# Mail tools

Reading and acting on the principal's mail. Skills name the interface; the private home maps it to an implementation on this machine (`tools.yaml`).

---

    name: mail.read
    effect: read
    inputs: account or folder scope; a filter (sender, recipient, subject, dates, unread, attachments); optional topic;
            page and page size; message or attachment identifier
    outputs: accounts; folders; message lists (identifier, sender, date, subject, flags); full threads with plain-text
             bodies and their attachments
    implementation: mapped in the private home (tools.yaml)
    needs: read access to the account

Notes. A search by topic is bounded and never a complete listing; say so when a result may be cut off. A keyword or
semantic search of mail (sometimes written `mail.search`) is this interface.

---

    name: mail.draft
    effect: draft
    inputs: recipients; subject; body; the message it replies to or forwards, or the draft it edits; the sending
            account; attachments
    outputs: the draft's identifier and a link that opens it
    implementation: mapped in the private home (tools.yaml)
    needs: draft access on the sending account

Notes. A reply to an existing conversation names the last message in that thread, so the draft stays in it. Give the
principal the link to the draft. Sharing a draft with other people is an `edit` at least.

---

    name: mail.send
    effect: send
    inputs: one or more draft identifiers; optional time to schedule
    outputs: the sent message's identifier, or the schedule confirmation
    implementation: mapped in the private home (tools.yaml)
    needs: send access on the owning account; a person's release every time
