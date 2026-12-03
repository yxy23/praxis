# Obsidian extension

Optional. The notes folder itself is core (`core/tools/knowledge/`): any folder of Markdown notes, with or without the
Obsidian app. This extension adds only what needs the app: search by meaning through the app's Smart Connections index.

- `app.py`: that leg of the knowledge connector. The connector loads it only while `tools.yaml` maps `knowledge.app`.
- `connect.py`: `px connect obsidian` maps `knowledge.app`; `px disconnect obsidian` (or `px connect obsidian --off`)
  removes exactly what connect wrote. Neither touches the `knowledge` handle or the other knowledge.* tools.
- `connector.py`: the knowledge connector's earlier place, kept so that tools.yaml mappings to it still answer; it runs
  `core/tools/knowledge/connector.py`.
- `skills/`: `vault-graph` and `vault-semantic`, the skills that use the notes folder's links and meaning.

What the app leg needs: the app running with the notes folder open, its command-line tool on `PATH`, and the Smart
Connections plugin; see `core/tools/knowledge/README.md`. The connector never starts the app.
