# Loader doctrine

Shared by every context loader: the public paper and project loaders and the private home's own loaders.
Each loader orients on one
working context and routes the task; the substance lives in the loaded records, not the loader. A loader holds only
its own registry and cockpit template.

A working session reads the full `{memory:workspace}` and `{context:north-star}` baseline before it invokes one
loader. The loader adds only the domain context it names; it does not replace the global baseline or load unrelated
shared memory.

## The pattern

1. **Resolve** the named target against the registry (course code, client, programme, paper). If ambiguous, show
   the index and ask; if it belongs to a sibling loader, redirect.
2. **Read together**: the live-state note, the content-folder inventory, the hub or index, and the relevant memory.
3. **Synthesize a cockpit**: the current state in one view.
4. **Route** the task to the right task skill (drafting, convert, pre-meeting preparation, or the home's own marking,
   voice or meeting follow-up skills where it has them); where no skill does the task, say so after the cockpit. The
   loader orients; the work happens in the task skill with the loaded context.
5. **Save state** to the loader's record in `{state}`; prune stale entries.

## Where things live

- **Live state: the project, engagement or course note** in `{knowledge}`. The loader reads it on load and updates
  its fields on close [edit]. This note is the single home for status, owed actions, roster and dates.
- **Content: the document store** (`{out:materials}`): decks, session plans, worksheets, drafts, datasets, slides.
  The note holds an overview, status and links pointing *at* the content, never the artifact itself.
- **The workspace stays lean.** `{memory:workspace}` is the session-start routing table, not a substance store. Do
  not put project detail there; leave a one-line pointer and load the project note on demand when the principal
  names the project.
