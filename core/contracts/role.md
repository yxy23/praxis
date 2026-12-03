# Role contract

A role is a standing responsibility. It is not a model, a product or a bot.

## Folder

    roles/<id>/
      ROLE.md         required; at most 600 words
      PROCEDURE.md    optional; how the role works day to day
      persona.md      optional; voice and manner

## ROLE.md

    ---
    id: coordinator
    name: Alex
    kind: institutional | domain | specialist
    skills: [briefing, pre-meeting-brief, handoff]   # public skills, and the home's own private ones
    loaders: [personal]                 # context loaders the role may use (see context.md)
    access: <named access profile>
    ---
    ## Responsibility        five lines at most
    ## Decision rights       may / may not / must ask
    ## Hands off to          which roles, for what
    ## Memory                {memory:role} and what belongs in it

`roles/registry.yaml` lists every role: id, name, kind, skills. It is the only list of which role may use which skill.
A bundle may offer seats, roles without a name (bundle.md); a home makes one a role by copying it to
`roles/<id>/ROLE.md` with a name and an access profile, and entering it here.
A role that replaced others may add `formerly: [<old name>, <old id>]` to its frontmatter and registry entry: `px ask`
accepts each, and each old name (one word) keeps a terminal command that starts this role.

## Rules

- A role names skills; it never restates them.
- A role never names a model or a product. Routing decides the model each time.
  The one exception is a role whose responsibility is a product itself, such as maintaining a connection: it lists
  that product in its frontmatter, `about: [Hermes]`, and may then name it.
- Access is not authority: reading something never licenses sending, submitting, spending or publishing.
