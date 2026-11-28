---
name: animation
description: Use to make motion from a brief (an animated chart, a data-driven sequence, or a storyboard for explanatory motion), storyboarded first, then rendered, inspected and repaired.
scope: public
about: [Remotion, Manim]
needs:
  tools: [animation.render, graph.render, artifact.link]
  memory: [role]
---

## Purpose

Turn a brief into motion that shows what it claims to show: a storyboard first, then a render that is inspected and
repaired until it holds. Say plainly which kinds of motion can be rendered today.

## When not to use

- A still graph or diagram: the visuals skill.
- A build sequence of slides inside a deck: not this skill (a home's own deck skill, if it has one, or the deck tools
  through the visuals skill).
- Video footage, or video generated from a prompt: not covered here.

## Inputs

- The brief: what the motion must show, for whom, where it will play (slide, screen share, web, phone) and how long.
- For data-driven motion: the data and where it comes from.

## Procedure

1. **Storyboard first.** Write the beats in order: what is on screen, what changes, why it changes, and how long
   each beat lasts. State whether the motion shows an observed process, a mechanism or an illustration, and keep
   assumptions visible. Agree the storyboard before rendering anything long.
2. **Choose what can render today.**

   | Kind | Today |
   |---|---|
   | Data-driven motion: a chart that grows, moves or reorders as the data change | `{tool:animation.render}`: a script draws each frame from the data and writes an .mp4 or .gif |
   | Conceptual motion: shapes, labels and arrows that move to explain a mechanism | **not available yet** (below); offer the storyboard and a build sequence of slides instead |

3. **Render.** Write one script that reads the data and writes the video, so one command rebuilds it. Keep it beside
   the output. Render a short draft first.
4. **Inspect.** Read the video's properties (codec, size, frame rate, frame count, duration) and look at frames from
   the start, the middle and the end at the size it will be shown. Check legibility, that labels never overlap, that
   scales do not jump, and that every beat matches the storyboard.
5. **Repair** what inspection finds and render again, until a full inspection finds nothing. Report what was repaired.
6. **Deliver** with `{tool:artifact.link}`, with a provenance note: the brief, the data source and its hash, the
   script, the date, the output path and its hash, and the video's properties.

**Not available yet: conceptual motion.** Neither Remotion nor Manim is installed, and nothing is installed without
a package review and the principal's agreement. What each would need (more detail sits in the home's implementation
notes for `{tool:animation.render}`, where it keeps them): for Remotion, a project with its packages and the headless
browser it downloads on first render; for Manim, the package in a reviewed environment, a build helper and a
typesetting system for formulas.

## Output

The video, its script and a still of the last frame, in a new task folder filed where the subject lives (under
`{out:materials}`), with the storyboard and the provenance note.

## Done means

- A storyboard exists, and the render matches it beat by beat.
- The last full inspection found nothing to repair, and the properties are recorded.
- A request for conceptual motion was answered "not available yet", with the closest available form offered.

## Stop and ask

- Installing anything, including either program named above.
- Sending data or a script to an outside service the principal has not cleared for that material.
- Publishing or posting the video: always the principal's.
