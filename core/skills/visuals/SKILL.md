---
name: visuals
description: Use before making any graph, diagram, animation, image or deck, to choose the tool for it and to know what is not available yet.
scope: public
needs:
  tools: [deck.new, deck.write, deck.render, deck.check, design.canvas, diagram.render, graph.render, image.generate, animation.render, pdf.render, artifact.link]
  memory: [role]
---

## Purpose

Send each piece of visual work to the tool that can do it now, and say plainly when none can. The idea chooses the
form; the template is for decks only.

## When not to use

- Building the deck itself, or printed workshop materials: not this skill (a home's own deck or workshop-materials skill,
  if it has one; without one, the Deck row below is the whole route).
- Making an image or an animation: the images and animation skills, once this skill has routed the piece there.
- Deciding what the argument is: that stays with the author and the domain role.

## Inputs

- What the piece must show, for whom, and where it will be used (slide, paper, column, screen share).
- For a graph: the data and the script or table it comes from.

## Procedure

1. **State the visual meaning before drawing**: what each arrow means (causation, information, authority or
   sequence), whether motion shows an observed process, a mechanism or an illustration, and which assumptions and
   boundaries stay visible.
2. **Choose by kind:**

   | Kind | Use | Not available yet |
   |---|---|---|
   | Deck | `{tool:deck.new}`, `{tool:deck.write}`, `{tool:deck.check}`, `{tool:deck.render}`, through the home's deck skill if it has one, otherwise directly | native editable charts inside a slide |
   | Diagram of an argument | at least three different directions, as hand-written SVG rendered with `{tool:pdf.render}` or as diagram source rendered with `{tool:diagram.render}`; the chosen one kept as editable source or rebuilt as editable shapes | `{tool:design.canvas}` until its status is verified |
   | Graph from data | a script that writes the figure from the data with `{tool:graph.render}`, so one command rebuilds it; chart discipline from the program's own charting skill when it has one | native editable charts inside a slide |
   | Animation | the animation skill: data-driven motion with `{tool:animation.render}` | conceptual motion (shapes and arrows that move to explain a mechanism): say so, and offer a storyboard and a build sequence of slides |
   | Image | the images skill, with `{tool:image.generate}` (the image generation built into the program the role runs in), for exploring directions | generation itself while the tool map marks it missing; in a final diagram, never: rebuild the accepted direction as editable graphics |

3. **Check the tool's status** in the private home's tool map before relying on it; a tool not marked verified is
   named as unverified in the report.
4. **Keep sources beside renders**: the script, the SVG or the slide list next to the image, so the piece can be
   revised when a claim changes.
5. **Deliver** with `{tool:artifact.link}`.

## Output

The piece in an editable source and a rendered form, filed where its subject lives, with the tool used named.

## Done means

- Each piece names the tool that made it, and anything asked for that is not available yet is reported as such.
- Every piece has an editable source beside its render; no generated image stands in a final diagram.

## Stop and ask

- Sending material to an outside service the principal has not cleared for that material.
- A piece that needs a tool marked not available: report it and offer the closest available form.
