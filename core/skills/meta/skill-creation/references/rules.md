# Skill creation: hard-won rules

## Behavioural rules belong in SKILL.md

Only SKILL.md is loaded when the skill runs. A rule kept only in a knowledge file, a reference or an overlay's notes is
dormant: it never enters the prompt, and the same complaint comes back. Any rule beginning "must / always / never /
required" goes in SKILL.md; a knowledge file can mirror it, never replace it.

## The doorway

A skill no doorway carries is invisible: the principal asks for it by name and the agent does not know it. The install
(`px install`, or `px sync` for a home that has none yet) builds every doorway from the skill trees; check after it
that the name resolves in each agent the home uses.

## The manual

This step is non-skippable. A skill that exists but isn't documented is callable but invisible to anyone reading the
manual, and small omissions accumulate into a manual that no longer matches what runs. No later pass catches a
missing entry; only this step will.

## Common failure modes

1. **Not installed after editing.** What runs is the installation; an edit in the working copy changes nothing until
   it is committed and installed.
2. **Triggers too narrow.** Include the skill's name and the natural-language phrases the principal is likely to use.
3. **Editing an installed copy.** Edits inside an installation are found and replaced by the next install. Always
   edit the source.
4. **Something personal in a public skill.** It belongs in the overlay; the release check names it.

## Sub-structure

Example: a grant-writing skill's `funders/` folder holds one file per funder. The parent SKILL.md instructs: "once
the funder is identified, load `funders/<funder>.md` before drafting."
