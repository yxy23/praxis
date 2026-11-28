# vault-semantic failure modes

| Condition | Action |
|---|---|
| Obsidian Desktop not running | Abort with: "Obsidian must be running for `/vault-semantic`. Please open Obsidian." |
| Smart Connections not enabled | Abort with: "Smart Connections plugin is not loaded. Enable it in Obsidian settings." |
| Index empty or missing | Abort with: "Smart Connections index is empty. Trigger reindex in Obsidian: Smart Connections → Reload Sources." |
| Plugin loaded but its index is still loading | Run the lookup anyway: it starts the plugin's load and waits. Abort only if it reports the index still loading. |
| Lookup still pending past 10s | Abort with: "Lookup timed out. Check Smart Connections status; index may be rebuilding." |
| Returned cosine scores all < 0.5 | Surface with warning: "No strong semantic matches; consider rephrasing query or check that vault is well-embedded for this topic." |
