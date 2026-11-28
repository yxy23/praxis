# The quick-capture note

The capture skill's spot-idea format (`capture/references/capture-file.md`), with the conversation as its channel
and no recording fields.

File: `{knowledge}` `inbox/quick/<YYYY-MM-DD> — <short title>.md`.

```yaml
---
type: quick-capture
capture_channel: conversation
kind: spot-idea
source_id: "conversation:<captured, ISO>"
captured: <when the principal said it, ISO, their local time>
speaker: "<the principal's name>"
---
```

Body, in this order:

1. `# <YYYY-MM-DD> — <short title>`
2. `## <the principal's first name>’s words, in delivery order`: their words exactly as given.
3. `## Studies and sources named`: every paper, report or person they cited, as given, marked unverified. Omit when
   there are none.
4. `## Connects to`: one line per link, the wikilink exactly as `knowledge.suggest-links` gave it.
