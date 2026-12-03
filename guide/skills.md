# Skills

A skill is a procedure for one kind of work. The full rules are in `core/contracts/skill.md`; this page explains
how public skills, private overlays and the checks fit together.

## The folder

```text
<name>/
  SKILL.md        frontmatter and procedure; at most 1,200 words
  references/     longer material, read only when the procedure says so
  tools/          scripts only this skill uses
  lanes/          sub-procedures, at most 300 words each
```

The frontmatter gives `name` (the folder name), `description` (one sentence saying when to use the skill),
`scope` (`public` or `private`) and `needs` (tool interfaces, optional capabilities, memory layers). The body has
seven sections in this order: Purpose, When not to use, Inputs, Procedure, Output, Done means, Stop and ask.

A skill never names a runner, a product, a model, a schedule or a machine path. It uses handles instead
(`{memory:workspace}`, `{tool:calendar.read}`), and the home resolves them. A product may be named only when it is
the subject of the skill, listed in the frontmatter as `about: [Keynote]`. Any step that changes something outside
Praxis's own records carries its effect class: `[draft]`, `[edit]` or `[send]`.

## Public skill and private overlay

A public skill is written for anyone. It holds no names of people, no addresses, no account or record numbers and
no private places. What is personal goes into the overlay, a folder of the same name in the home:

```text
~/Praxis/skills/<name>/
  rules.private.md   hard-won rules that name people or places, word for word
  data/              lists and samples the skill reads, through {skill:data}
```

When both exist, an agent reads them together and the overlay wins. A correction that carries a general rule inside
a personal instance is split: the instance goes into the overlay at once; the general rule is proposed for the
public skill.

A private skill lives wholly in the home (`scope: private`). `px new-skill NAME --private` starts one.

A home may know a public skill by a name of its own: `skill_names:` in `praxis.yaml`, one line
`<home's name>: <public name>`. The doorways then carry the skill under the home's name, and the public name becomes
a short name for it. Its overlay, lessons and records stay under the home's name.

## One source

Each skill is written once, in its source tree: `core/skills/`, `extensions/<name>/skills/`, or the home's
`skills/`. The doorways never hold a copy. Without an installation they link to that folder; once you have
installed, they link to the skill's folder in the composed installation (`<install root>/current/skills/<name>`),
not to the editable source folder. An agent that improves a skill writes the
lesson to `{memory:skills}/<skill>.md` or the rule to the overlay. A change to a public skill is written as a
proposal with its exact text and reason, and applied by the maintainer after the principal agrees. See
[safety](safety.md).

## The checks

The contract checker reads every governed Markdown file:

```sh
python3 core/tools/check.py core/skills/briefing
```

It reports words over the limit, missing or misordered sections, a frontmatter name that differs from the folder, an
app named outside a `TOOL.md` or an `about:` list, a runner, product, model, schedule or machine path, and any
handle it does not know. `px check` runs it on the whole repository and on the home.

The release check looks for personal information in the folders a release is built from:

```sh
python3 core/tools/check_release.py . --home ~/Praxis
```

It reports two kinds of finding in every text file:

- patterns that are the same for everyone: email addresses, home folder paths, IP addresses and phone-like numbers
  (addresses on `example.com` and documentation IP ranges are allowed);
- every term in the home's terms file, `context/private-terms.txt` (the `private-terms` handle). One term per line,
  matched as a whole word and ignoring case; a line that starts with `=` matches exact case. Terms under `[fail]`
  fail the check. Terms under `[decide]` are reported for the principal to judge. Under `[allow]`, a line
  `<file>: <term>` records a match that was read and found generic.

The terms file lives only in the home, and the tool holds no private term itself. `px check` runs the release
check and reports its findings; `px sync` runs even when it finds something, because a sync is not a release. A
release requires zero failures.

## The public skills

Every public skill, by kind:

- **Meetings and briefs:** `pre-meeting-brief`, `briefing`, `handoff`.
- **Reading and research:** `reading`, `reading-resurface`, `capture`, `quick-capture`, `research-survey`,
  `synthesize`, `paper-fetch`, `pdf-annotations`, `council`.
- **Writing papers:** `proposal-write`, `draft-latex`, `convert`, `paper-iteration`, `paper-feedback`,
  `submission-audit`.
- **Making things:** `visuals`, `images`, `animation`.
- **Workflows:** `workflow`, the command the principal calls from a chat; `workflow-plan` and `workflow-inspect`,
  both held.
- **About skills:** `skill-creation`.
- **With the notes connection:** `vault-graph`, `vault-semantic`.

Procedures that only make sense for one person's office (the day's routines, an inbox, travel, a personal voice, a
presentation style) are not here. They live in that person's home as private skills, and a public skill that can use
such a capability says what it does when the home has none.

A `RELEASE-HOLD` file beside `SKILL.md` keeps a skill out of the generated doorways until it is released.
