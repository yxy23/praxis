---
name: images
description: Use to make exploratory or finished raster images from a brief (visual directions, illustrations, cover or session images), each returned with its provenance record.
scope: public
needs:
  tools: [image.generate, artifact.link]
  memory: [role]
---

## Purpose

Make images from a brief with the image generation of the program the role runs in, and return every image with a
record of how it was made, so that anyone can tell what it is and where it came from.

## When not to use

- A graph from data, or a diagram that must stay editable: the visuals skill routes those to their own tools.
- A deck, an interface or a document: not this skill; the role that owns them builds them (with a home's own deck or
  design skill, if it has one).
- Editing or replacing an original image or photograph someone supplied: never replace an original.

## Inputs

- The brief: what the image is for, the audience, where it will be used (slide, page, screen, print) and its size or
  aspect ratio.
- Reference images, if any, and any condition attached to them (a no-AI undertaking, a local-only protocol).

## Procedure

1. **Check the tool.** Read `{tool:image.generate}` in the private home's tool map for the program the role runs in.
   If it has no entry, or the entry is not verified, say so before generating; if the call fails, report the exact
   failure. Do not substitute another program, a stock image or hand-made work for the tool.
2. **Check the references.** A reference under a no-AI condition, or not cleared for an outside service, is not sent.
   Record the SHA-256 hash of every reference that is used.
3. **Explore.** Generate a small set of distinct directions, not variations of one. Generated imagery is for
   exploration: a diagram, chart or any image that carries a claim is never final as a generated image. When a
   direction for such a piece is accepted, hand it to the role that builds the deck or document, to be rebuilt as
   editable graphics.
4. **Finish** only what may stay a raster image (an illustration, a mood or cover image): revise the prompt from the
   feedback, regenerate, and inspect the output at the size it will be used for legibility, artifacts and text errors.
5. **Write the provenance record** beside each image, `<image name>.provenance.md`: the brief; references and their
   hashes; the tool and model identity as the program attests it (or "not attested"); the prompt, word for word; the
   date; the output path and its SHA-256 hash; dimensions and format; limitations; and every failed call.
6. **Deliver** the folder with `{tool:artifact.link}`.

## Output

New image files with a provenance record beside each, in a new task folder filed where the subject lives (under
`{out:materials}`), never over an existing file.

## Done means

- Every image has a provenance record with every item in step 5, and no image lacks one.
- No generated image stands as a final diagram or chart; accepted directions for those were handed on to be rebuilt.
- Anything the tool could not do, or any failed call, is reported as such.

## Stop and ask

- Sending a reference to an outside service that the principal has not cleared for that material.
- Any image of a real, identifiable person, an institution's logo or a client's brand.
- Publishing, posting or replacing an original: always the principal's.
