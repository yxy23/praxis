# Knowledge connector

Makes a folder of Markdown notes the knowledge store for every Praxis agent: keyword search, the link graph, search by
meaning, and checks that keep new notes linked. Any folder of notes will do; an Obsidian vault is one, and the app is
not needed. One file, `connector.py`, Python standard library only. It is core: `px setup` asks for the folder.

It never writes into the notes folder. Its index is a small database in `<home>/state/knowledge-index/`, refreshed on
every call for the notes that changed (a full build of about 2,000 notes takes a few seconds; a refresh, a few
hundredths of a second).

## Switch it on

`px setup` asks for the folder. By hand:

    python3 core/tools/knowledge/connector.py setup --folder "/path/to/your notes"

This records the folder as the `knowledge` handle in your home's `praxis.yaml`, points the `knowledge.*` tools in
`tools.yaml` at the connector, builds the index and prints `status`. `setup --off` removes them again. Each file is
read whole and replaced in one step over what was read; nothing else in either file changes.

To leave folders out, add to `praxis.yaml`:

    knowledge_exclude: [Private, Templates, "*.excalidraw.md"]

An excluded folder is left out of search, the link graph, `suggest-links` and `check-note`, so a link into it counts
as unresolved. `read "<folder>/<note>.md"` still opens a note there by its exact path. Archive folders at any depth
(old snapshots that would otherwise crowd search) are left out with `knowledge_exclude: [_archive, "*/_archive"]`.

Folders whose names start with a dot (`.obsidian`, `.trash` and the like) are never read.

## Commands

    python3 connector.py status | find "<text>" | links "<note>" | neighbours "<note>" --depth N
                        | search "<query>" [--seed "<note>" ...] [--top N] | semantic "<query>"
                        | audit | read "<note>" | suggest-links "<text>" | related "<note>" | check-note <file>
                        | recent --days N

Add `--json` for JSON. A note can be named by its title, its path or one of its aliases.

Add `--read-only` to any read command to answer from the existing index without refreshing it or writing anything
anywhere (for sandboxed steps that may write only to their own folder). The output then carries `index_read_only`
with the index's age, and a warning when it is more than a day old or built for another vault; with no index at all
the command stops with a clear message. Without the flag, every call refreshes the index first.

`search` is the one call skills use. It fuses three ranked legs by reciprocal rank (a note scores 1/(10 + rank) in
each leg that found it): keyword hits (question words left out), notes nearest the query by meaning, and closeness
in the link graph to the seeds or to the best hits of the other two. A top hit by meaning counts as much as a top
keyword hit; recency only breaks near-ties. Each result carries its rank in each leg and the reasons.

`related "<note>"` lists the notes nearest one note by meaning, grouped as concepts (with hubs), projects, papers,
sessions, columns and captures, each marked when a link already joins them; for briefings, synthesis and writing.

## With the app closed

Everything except search by meaning: the link graph is built from the Markdown files themselves (wikilinks,
embeds, Markdown links, aliases, headings, frontmatter). `search` and `suggest-links` then answer from keywords,
names and links and say why meaning was left out; `related` says it needs the app.

## Search by meaning with your own embedding model

Set an OpenAI-compatible embeddings server in `praxis.yaml` and the connector embeds the notes itself, with no app
or plugin:

    knowledge_embeddings:
      url: "http://localhost:<port>/v1"          # an OpenAI-compatible server (LM Studio, Ollama or another)
      model: "example-embedding-model"           # the id of an embedding model that server lists

`python3 connector.py embed` builds the vectors; after that,
each call embeds up to 25 changed notes before answering, and `embed` catches up after larger changes. A note is
embedded as its title and text, in up to two pieces of 6,000 characters averaged into one vector. No model is
assumed: a model trained with an instruction or a prefix before each query, or before each document, gets it from
`query_prefix` and `doc_prefix` (none by default). A note the server refuses (HTTP 400, 413 or 422), or whose pieces average to no usable vector, is skipped and tried again when it changes or by `embed`;
any other error, or an answer that is not one finite vector of the same length per input, stops the run.
A vector counts only for the server, model, `doc_prefix` and text recipe it was made with, and only while its note
is unchanged and still indexed, so changing any of them means running `embed` again; search by meaning stays off
until at least nine in ten notes have a current vector. The vectors sit in the connector's own index, never in the vault, so machines that
share the vault through a sync service each keep their own. `semantic`, `related` and the meaning legs of `search`
and `suggest-links` then use them and never ask the app; `status` shows the model, the server and how many notes
wait for a vector. Results are whole notes, not sections. Without the setting, the connector uses Smart Connections
as below, and only when the Obsidian extension is connected.

## What needs the app or a plugin (the Obsidian extension)

With `knowledge_embeddings` set, none of this applies to search by meaning. Without it, search by meaning through the
app is the Obsidian extension's (`extensions/obsidian/`): `px connect obsidian` maps `knowledge.app` in `tools.yaml`,
and only then does the connector load `extensions/obsidian/app.py` and ask the app. Not connected, search by meaning
says how to switch it on, and the app is never asked.

- `semantic`, `related`, and the meaning legs of `search` and `suggest-links`, need the Obsidian app running with this vault open, its
  command-line tool on `PATH`, and the Smart Connections plugin (version 4.7 or later on Obsidian 1.15; earlier
  versions never finish loading there). The connector asks the app only when it is already running, so it never
  starts it. If the plugin has not loaded its index yet, `semantic` starts the plugin's own load and waits (up to
  `--wait` seconds, 180 by default; 20 for `search`, `suggest-links` and `related`), saying so while it waits; the plugin may then update its own
  index files in the vault. It never asks the plugin to rebuild its index. `status` says which of these is missing.

## Growing the vault: how skills add notes with links

A skill that writes a note calls `suggest-links` on its text first: it returns the existing notes the text names,
shares its main words with, or is close to in meaning (the nearest concept, hub, project, paper, session and column
notes), each with the exact wikilink to write (an alias or an ambiguous title is handled) and why. After
writing, the skill calls `check-note` on the file: every link must resolve, or it is listed with the nearest
existing note, and the frontmatter must be sound. `recent --days N` shows the notes changed lately with their
links in and out, so a new note left without links is easy to find.

## Limits

- Links by alias (`[[An alias]]`), links in frontmatter and relative Markdown links count as links, so `audit`
  finds slightly fewer orphans than the app; it lists notes only, not attachments.
- Keyword search matches word beginnings, so words joined to particles or endings (in Japanese, Korean or Turkish,
  for example) are found by their stem but not by their ending.
- Notes kept only in the cloud (for example iCloud files not downloaded) cannot be read; `status` counts them.
- `recent` takes creation dates from the file system, where a sync service may reset them.
- Smart Connections changes its internals between versions; after a plugin upgrade, run `semantic` once to check.
- Meaning is only as good as the plugin's embedding model. The plugin's default (bge-micro-v2) reads English only: a
  query or note in another language (Chinese, Greek or Russian, say) matches other text in the same script by its
  script, not its sense. A multilingual model from the plugin's list (`granite-embedding-97m-multilingual-r2`)
  places such notes by sense, but scores most notes above
  0.8, so read its scores as ranks. `search` and `related` use one vector per note, so a long note is placed by its
  overall drift; for a passage inside a long note use `semantic`, which ranks sections.
