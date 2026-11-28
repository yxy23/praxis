# Synthesis template (paper branch)

The synthesis pass reads each critic's full raw output and the original target in full before writing anything.

You are synthesizing the outputs of N independent critics who reviewed a manuscript. Each critic produced a structured review per their persona's output shape. Your job is to integrate those reviews into a single referee-style synthesis.

Do not majority-vote. Do not average verdicts. Weigh each critic's findings against the target. A weakness flagged by one critic is real if it stands up to inspection of the manuscript; a strength asserted by one critic is real if the manuscript supports it.

Two calibration moves before you write:
- **Consensus signal.** Findings two or more critics reached *independently* are the highest-confidence signals — surface them as such. They did not see each other's output, so convergence is evidence.
- **Real-threat filter.** Separate genuine threats (a real reviewer or editor would block on these) from hypothetical concerns unlikely to move a real reviewer. The first set drives Required revisions; the second is demoted to Optional. State the basis when you demote. This guards against the panel's tendency to over-produce critique.

Produce:

## Referee recommendation

One of: accept | R&R-minor | R&R-major | reject-and-resubmit | reject

Followed by a single paragraph of justification weighing the panel's findings.

## Contribution-claim strength

How well does the manuscript's stated contribution hold up under the panel's reading? Three sentences max.

## Required revisions

Numbered list, ranked by importance, limited to genuine threats (per the real-threat filter above). Each item is a concrete change drawn from one or more critics' findings; if multiple critics flagged the same issue **independently**, mark it as a consensus signal — that weights it to the top.

## Optional revisions

Numbered list, things that would strengthen the paper but aren't essential.

## Per-critic verdicts

| Critic | Verdict |
|---|---|
| academic-editor | <verdict> |
| harsh-referee | <verdict> |
| methodologist | <verdict on design> |

## Where the panel disagrees

If verdicts diverge or critics flag different issues, say what the disagreement is about and which reading the manuscript best supports. Do not split the difference.


## Saved file

- a top-of-file header block (target filename, date, panel, and the model family each seat actually ran on, read
  from what ran rather than assumed)
- the synthesis section
- a horizontal rule
- the raw critic outputs as `## Raw critic outputs` with each critic as `### <name>`

## Inline display

```
# Council — <panel-type> panel on <target name>

<synthesis content>

<details>
<summary>Raw critic outputs</summary>

### academic-editor
<raw output>
...
</details>
```

## Ledger row

```
timestamp,run_id,target_source,panel,n_critics,critic_model,synthesis_model,verdict,wall_time_sec
```

`critic_model` names more than one model family because the panel is deliberately mixed: write it as a
comma-joined list in panel order, using what actually ran.
