# vault-semantic failure modes

Search by meaning has two routes. Without `meaning_engine: own` in the status, the app's index answers, and the
first six rows apply. With it, the connector's own vectors answer and no app is needed: the last three rows apply.

| Condition | Action |
|---|---|
| Obsidian Desktop not running | Abort with: "Obsidian must be running for `/vault-semantic`. Please open Obsidian." |
| Smart Connections not enabled | Abort with: "Smart Connections plugin is not loaded. Enable it in Obsidian settings." |
| Index empty or missing | Abort with: "Smart Connections index is empty. Trigger reindex in Obsidian: Smart Connections → Reload Sources." |
| Plugin loaded but its index is still loading | Run the lookup anyway: it starts the plugin's load and waits. Abort only if it reports the index still loading. |
| Lookup still pending past 10s | Abort with: "Lookup timed out. Check Smart Connections status; index may be rebuilding." |
| Returned cosine scores all < 0.5 | Surface with warning: "No strong semantic matches; consider rephrasing query or check that vault is well-embedded for this topic." |
| Own vectors: the embedding server does not answer | Abort with the status's `semantic_why`: "Start the embedding server the home names, then try again." |
| Own vectors: too few notes have a vector | Abort with the status's `semantic_why`: "Run `connector.py embed` to embed the notes." |
| Own vectors: scores are low | No warning and no default floor: the own engine's scores rank within the query only. |
