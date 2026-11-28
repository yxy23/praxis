---
name: pdf-annotations
description: Use before working from a PDF the principal may have annotated (marking, manuscript or editorial review, paper feedback, reading, supervision) or when asked to read their comments, notes or handwriting on a PDF.
scope: public
needs:
  tools: []
  memory: []
---

## Purpose

Recover every annotation the principal saved into a PDF, including handwritten ink, which has no text layer and
must be read from rendered images. Text extraction alone returns only the typed comments.

## When not to use

- A PDF nobody has annotated, read for its own content: read it directly.
- Annotations made inside the reference library are retrieved by the reading skill; run this skill as well when
  the PDF carries ink or was annotated outside the library.

## Inputs

- The PDF. The principal's annotations may be handwritten ink in margins and over text, typed text boxes, sticky
  notes or coloured highlights, saved into the PDF itself, usually the copy filed in the owning folder.
- Whether the document carries an explicit no-AI condition (see step 7).
- The helper `tools/pdf_annotations.py` (needs a PDF library and a page renderer; see its header).

## Procedure

`references/rules.md` keeps the rules word for word.

1. **Find the annotated copy.** Check the owning folder's copy first: its modification time and size change when
   the annotation app saves. An email attachment or cached copy usually predates the annotations.
2. **Summarize.** Run the helper's `summary` on the PDF. It lists, by PDF page, annotation types, typed comments,
   highlight colours and an approximate reading of highlighted text; "Handwriting present" marks pages with ink.
3. **Render** when any page has ink, or highlights whose text matters: the helper's `render` with an output folder
   in scratch space. It writes one image per annotated page, sharper crops around each ink cluster, and
   `annotations.md` / `annotations.json` with the file's SHA-256. Keep images in scratch space, never in the owning
   folder.
4. **Read every listed image.** Use the page image for placement (which passage an arrow, bracket or circle points
   at) and the crops for the words.
5. **Transcribe for the principal** by printed page number (PDF page numbers often differ because of a cover page):
   each note, the passage it attaches to, and typed comments verbatim. Mark uncertain readings in [brackets] and say
   which lines are uncertain. Never fill an illegible phrase with a plausible guess presented as the principal's
   words.
6. **Re-run on change.** The principal often annotates in sessions. When they say they have added notes, or the
   SHA-256 differs from the last run, render again and update the transcription; never reuse an earlier read.
7. **Comments-only mode**, only when the document carries an explicit no-AI condition (a journal, funder, committee
   or author instruction that it must not be read by AI) and the principal asks for help with their own comments:
   - Run `summary` and `render` with `--comments-only`. The document's text is never extracted; highlights report
     colour and position only; pages render from a temporary copy with page content removed, so images show only
     the annotations on blank pages, and the copy is deleted.
   - Read only those images and the typed comments. Never open, read, extract, summarize or quote the original with
     any other tool, and never ask another agent to.
   - Locate each note by page and position. Where a note's meaning depends on the passage it marks, ask the
     principal or use text they supply.
   - Draft their comments from their notes and what they say, labelled as built from the annotations without
     reading the document. Words of the paper in their own handwriting are their notes and may be used.

## Output

A transcription by printed page: each note with its anchoring passage, typed comments verbatim, uncertain readings
bracketed, and the file's SHA-256 for the run. Rendered images stay in scratch space.

## Done means

- Every annotated page in the summary was rendered (where it had ink) and every listed image read.
- Every note is transcribed or explicitly marked illegible; nothing guessed is presented as the principal's words.
- The PDF is unchanged: never modified, flattened or re-saved.
- In comments-only mode, nothing but the annotation images and typed comments was read.

## Stop and ask

- A highlight colour decides a judgment in the calling skill: confirm the colour against the page image (the helper
  names colours by hue).
- The next step would treat the notes as complete: ask whether the principal has finished annotating. Pages without
  notes are not evidence of agreement.
- In comments-only mode, a note whose meaning depends on the unread passage.
