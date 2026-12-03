# Notes

Your notes folder is where lasting thinking lives: reading notes, concepts, projects, drafts, and ideas. Keeping that folder clean matters as much as searching it. Praxis never writes run records, working state, or agent bookkeeping into your notes folder, and it never requires a specific notes app to read or search your files.

## Any folder of Markdown notes works out of the box

The knowledge connector is part of the core. Point the `{knowledge}` handle at any folder of Markdown notes during `px setup`, or set it directly later:

```sh
python3 core/tools/knowledge/connector.py setup --folder "/path/to/your notes"
```

An Obsidian vault is one such folder, and the Obsidian app does not need to be installed or running. The connector stores its small search database in `~/Praxis/state/knowledge-index/` (never inside your notes folder) and refreshes only changed files on each call. Dot-folders (such as `.obsidian` or `.trash`) are skipped automatically.

To leave private, template, or archive folders out of search, link suggestions, and link audits, add `knowledge_exclude:` to `~/Praxis/praxis.yaml`:

```yaml
knowledge_exclude: [Private, Templates, _archive, "*/_archive"]
```

Excluded notes can still be opened by exact path, but they will not crowd search results or link suggestions.

## How search works

Skills call `{tool:knowledge.search}`, which combines three ranked signals into one result list and tells you which signal found each note:

1. **Keyword match (`knowledge.find`):** words and word stems in titles and body text.
2. **Link graph (`knowledge.links`):** notes linked through wikilinks, embeds, Markdown links, aliases, and frontmatter links, expanding from seed notes or top hits.
3. **Search by meaning (`knowledge.semantic` and `knowledge.related`):** notes close in meaning even when they share no keywords or links.

When search by meaning is off or unavailable, `search` and `suggest-links` still answer from keywords, names, and links, and state plainly why meaning was left out.

Sandboxed workflow steps can pass `--read-only` to answer from the existing index without refreshing it or writing outside their work folder.

## Keeping notes linked

When a skill writes a new note (for example [quick-capture](#skill-quick-capture)), it uses two tools from [knowledge tools](#tools-knowledge) to keep your notes folder connected and valid:

- **`knowledge.suggest-links`** reads the draft text and returns existing notes that it names, shares main words with, or sits close to in meaning, giving the exact wikilink to write (handling aliases and duplicate titles).
- **`knowledge.check-note`** inspects the saved file to confirm that its frontmatter is valid and every link resolves, suggesting the nearest existing note for any broken link.

To check the health of the whole folder, run `audit` (lists orphans, dead ends, and unresolved links) or `recent --days 7` (shows recently changed notes along with their links in and out):

```sh
python3 core/tools/knowledge/connector.py status
python3 core/tools/knowledge/connector.py audit
python3 core/tools/knowledge/connector.py recent --days 7
```

## What adding search by meaning gives you

Keywords and links work on every machine with no extra software. Adding search by meaning unlocks `semantic`, `related` (nearest notes grouped by type and marked when already linked), and the meaning leg of `search` and `suggest-links`. You have two choices:

### Option 1: Your own local embedding server (no notes app needed)

Point `knowledge_embeddings:` in `~/Praxis/praxis.yaml` at any OpenAI-compatible local server (such as Ollama or LM Studio) and run the connector's `embed` command:

```yaml
knowledge_embeddings:
  url: "http://localhost:11434/v1"
  model: "example-embedding-model"
```

```sh
python3 core/tools/knowledge/connector.py embed
```

Vectors live inside `~/Praxis/state/knowledge-index/`, never inside your notes folder, so machines sharing notes through a sync service each keep their own index. Search by meaning turns on once at least nine in ten indexed notes have a current vector.

### Option 2: The Obsidian connection (`px connect obsidian`)

If you already use Obsidian with the Smart Connections plugin (version 4.7 or later on Obsidian 1.15) and have Obsidian's command-line tool on `PATH`, switch on the Obsidian extension:

```sh
px connect obsidian --by YourName
```

This maps `knowledge.app` in `tools.yaml` so the connector can query Smart Connections while Obsidian is open with your vault loaded. The connector never starts Obsidian for you; when Obsidian is closed, keyword and link search continue normally and semantic search states that the app is not running. To turn it off again without touching your `{knowledge}` handle or core search tools, run:

```sh
px disconnect obsidian --by YourName
```

One limit to keep in mind: notes kept only in cloud storage and not downloaded to disk cannot be read by the indexer; `status` reports how many notes are missing locally.
