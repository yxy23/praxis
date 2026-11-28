---
name: paper-fetch
description: Use to find and download the PDF of an academic paper (by identifier, library key, author-year-title, or every item missing a PDF in a library collection) and deliver it to the reference library.
scope: public
needs:
  tools: [library.search, library.read, library.add, citations.lookup, web.search, web.read]
  memory: []
---

## Purpose

Bridge between finding a paper (research-survey) and reading it (reading): get a verified PDF from open-access or
repository sources into the reference library, trying every automated source before giving up.

## When not to use

- Processing a paper into a note: the reading skill.
- Manuscripts received for review: the paper-feedback skill; they never enter the library.

## Inputs

- One paper: a DOI, a library item key, or an author-year-title description; or a batch: a library collection
  name, "missing PDFs".
- A writable staging folder for downloads: the principal's preferred one, from `{skill:data}`; if the home sets none,
  ask for one before the first delivery.
- A contact address for open-access lookups that require one, from `{skill:data}`; if the home sets none, skip those
  lookups and name them in the report.

## Procedure

Read `references/cascade.md` for the sources, queries and repository notes, and `references/rules.md` for the
rules kept word for word.

1. **Resolve the paper.** By key: read title, authors, year, venue and DOI with `{tool:library.read}`. By DOI:
   confirm metadata with `{tool:citations.lookup}`. By description: search the library first
   (`{tool:library.search}`), then the citation index by title. Resolve ambiguous author-year matches against the
   supplied title, DOI, library item and project references; if identity remains ambiguous, show the candidates and
   ask only for that paper, and continue the unambiguous items in a batch.
2. **Run the acquisition cascade in order**, stopping at the first verified PDF: open-access location lookup; the
   citation index's open-access PDF; the preprint server (by title, exact or near-exact match); institutional
   repositories by web search; author pages and academic sharing sites; the publisher's own PDF when the licence is
   CC BY; finally a scholar-search for direct PDF links. Only use URLs returned by an API or a search result; never
   construct or guess one. Do not retry a source that returned a refusal or an HTML page unless the URL form
   changes.
3. **Download and verify** each candidate `[draft]` to a scratch folder as `LastnameYear-Venue.pdf`. A file that is
   not a PDF, or under 10 KB, is a failure (an error page): try the next source.
4. **Deliver.**
   - The item exists in the library: copy the PDF to the staging folder with its readable name `[draft]` and tell
     the principal how to attach it to the named entry (the library's local interface cannot attach files
     directly).
   - No item yet: add the PDF to the target collection `[edit]` (the library attempts identifier extraction), add the
     full metadata entry by DOI `[edit]`, and ask the principal to merge the two.
   - Nothing found after all seven sources: report which sources were tried, whether an open-access version is
     expected, and the best access route (institutional login, VPN, interlibrary loan, or the institution's link
     resolver for the DOI).
5. **Batch.** List the collection's items, keep those with no PDF child, run steps 2 to 4 for each, and report per
   paper, never only an aggregate.

## Output

Per paper: the verified PDF in the staging folder (or added to the library) with a readable name, or the list of
sources tried and the access route. For a batch, a table: paper | PDF found, source, staging filename | or not
found, access route.

## Done means

- Every requested paper has a verified PDF delivered, or a not-found report naming the sources tried.
- No URL was invented; every file delivered passed the PDF check.
- A batch reports every paper individually.

## Stop and ask

- A paper's identity stays ambiguous after checking the supplied evidence.
- A new library item must be merged with its metadata entry.
- The only route left needs the principal's institutional access.
