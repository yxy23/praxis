# Installation contract

What the agents run is an installation: one copy built from one commit of this tree and one commit of the home.
They never run the live checkout or the home's live procedure, so a change to either reaches them only when someone
installs it.

## Layout

The home names the place in `<home>/praxis.yaml`, outside this tree, the home and the knowledge store:

    install:
      root: <a folder of its own>
      source: <the checkout installations are built from>
      branch: main                    # where changes land, by pull request (default main)
      required:                       # private files a skill cannot do without in this home
        <skill>: [data/<file>, ...]

    <root>/current -> installs/<id>   the one link every doorway goes through
    <root>/previous -> installs/<id>  where a rollback returns
    <root>/installs/<id>/             never changed once placed
      code/                           this tree at the commit
      homeproc/                       the home's procedure at the home commit: its skills (private skills, private
                                      rules, placement maps, skill data), its references, its tools, its settings,
                                      the bundles it added and their record (bundle.md)
      skills/<name>/                  the effective skills (skill.md), as files
      MANIFEST.json                   both commits; who installed; the pull requests that brought the code in, as far
                                      as the commit subjects say; the hash of every installed file; the hash of every
                                      home file composed in; each composition
    <root>/switch.json                the journal of a switch under way: the pair of links it starts from and makes
    <root>/last-switch.json           the record of the last switch completed: which, from and to which pair, by whom
    <root>/log.jsonl                  every switch, rollback and difference found

Every skill doorway holds `<name> -> <root>/current/skills/<name>`. The installed text of a skill names its own
installation's folder, its data and the home's tools there, and `{ref:<name>}` as the home commit maps it (the public
default and each reference the home keeps elsewhere, every destination checked at install). A home's settings name
places under `<root>/current/`, which an install moves; the installed text says that a run reads those paths in the
installation it loaded, and the handle resolver (`core/tools/praxis_home.py`) does the same for a tool: it resolves
the installation once (`PRAXIS_INSTALLATION` when the run's starter named it, else the installation the resolver
belongs to, else `current` at the first lookup) and passes it on to every process the run starts. So a run that has
loaded a skill keeps reading, importing and running from the same installation after a switch.

## Procedure and data

A home's procedure is what tells an agent how to act: its skills with their private rules, placement maps and data,
its references, its tools, its settings, its roles, routines and context. Its data is what the agents read and write
as they work: memory, state, records (a workflow job's run folder among them), the knowledge store. Procedure is
installed from a commit; data is live. A home that does not yet serve part of its procedure from the installation
says which, and status names any change in that part since the installed commit.

A machine's own settings that a home keeps out of its history (the workflow engine's `engine.json`: interpreter,
accounts, routes) cannot be installed from a commit. They are read live; each install records their hash and status
names a change since. The workflow engine runs from the installation: `px job` there is the installed engine, which
reads the home's skills and the planner's settings (`{skill:data}` of `workflow-plan`) from the same installation.
An engine in an installed layout whose manifest is missing, unreadable or names another installation, or whose
`homeproc/` is gone, refuses: it never reads the live home's procedure in its place. `engine.json` and the jobs' run
folders stay live, as above. `px routine` from an installation runs the routines tool installed with it. A `px
routine` or `px job` command started inside a run that names its installation (`PRAXIS_INSTALLATION`) keeps that
installation, whichever installation `current` names; a named value that is not a whole installation of this home is
refused, never replaced. An installed engine's brief names that installation's own `skills/<name>/SKILL.md`; a copy a
program keeps under the same name is never the authority for the step.

## Rules

- The code commit must be on the branch where changes land by pull request; any other commit is refused. The home
  commit is named; uncommitted home changes are not installed, and the install names them.
- Build beside the current installation; validate all of it: the skill-name map (an unresolved name, two skills or
  short names alike, a public skill claimed twice), the required private files, the placement maps, the contract
  checks, and every name resolving to exactly one skill. Build and validate before switching the active
  installation. A failed command may leave build files or an unfinished transition; a non-zero exit does not
  establish that nothing changed. Inspect the reported state and the known installer limits before recovery.
- The build writes only into a folder it creates, and records each write as it makes it: each file's bytes, mode
  and flags, each folder's identity, mode and flags. What the build reads of its own output, the skill-name map
  included, it reads from that record. One test decides whether an entry of that folder is the build's own, at every
  look that leads to keeping, replacing, placing or removing it: a file of one link with the recorded bytes and mode,
  this user's, with the flags it was created with and no extended access-control list; a folder the build created
  (its device and inode), with the mode and flags it was created with, this user's, no extended access-control list.
  Anything else keeps the build folder, named, and nothing is switched. A new folder's identity is taken from its
  creation. The folder is compared with the record after the export, before the manifest, after it is completed,
  after it is put on disk, before it is placed and after; a clean-up confirms every entry before it removes the first
  and says what it removed if it stops. The group, extended attributes and times of the build's entries are neither
  compared nor preserved (the build writes 0644 and 0755 files and 0755 folders). What is left: a change made after a
  step's last look and before its own rename, unlink or removal of a folder; a change made and undone between two
  looks, which the contract checks can read (their verdict can then concern other bytes than those installed, never
  install them); an empty folder of this user's with exactly the mode asked, put in place of one the build has just
  created. Once placed, an installation is compared with its manifest by its files' bytes only.
- Switch in one step, the rename of `current`. Keep the previous installation; a rollback is one step back. Each
  install and rollback records who made it. Before its first link changes, a switch records the pair of links it
  starts from and the pair it makes (`<root>/switch.json`), on disk before the new installation is placed; a switch
  stopped at any point is finished (when `current` already names the new installation, or when it is the same
  install asked again and its installation is placed and whole) or put back (otherwise) by the next install or
  rollback, and status names it meanwhile. An install's switch ends with the launcher, written and read back inside
  the same record: a stop or failure after `current` moved is reported as switched and not finished, the next install
  finishes it first, and `previous` is not moved twice. A completed switch is recorded (`<root>/last-switch.json`)
  before its journal goes; the install of the two commits the current installation holds, whole and with its
  doorways as installed, installs nothing, so that a retry after a lost answer makes no second installation. A
  rollback is one step back each time it is asked; status names the last switch completed. A rollback is therefore
  not safe to repeat blindly: after a rollback whose answer was lost, asking again steps back again and can make
  active the installation just left. The usage and recovery text says so: first read `current`, `previous` and the
  last switch with `px status`, and stop if that read is incomplete.
- A doorway entry is Praxis's when it links to a place inside the installation root, the home or the source
  checkout, by whole path components (a sibling folder whose name merely begins the same is not), a relative target
  read from the link's own folder; only those are replaced or removed. The doorway builders own links into an
  earlier source checkout only when the run names it (`--earlier-tree`), never because one path begins another.
- An installation holds files, never links, and nothing it builds from this tree names the source checkout. A
  home's own text that names it (a private skill, a public skill's overlay) is installed as written, and the install
  names each such place in its notes: that path is read live.
- Required data is checked at install, in the home commit being installed.
- Status and every install compare the installed files and the doorways with the manifest and name each difference.
  Nothing prevents a write into an installation; a write there is found, and the next install replaces it.
- Running an installation writes nothing into it. Each install generates the home's launcher `<home>/bin/px`, which
  starts Python with `-I -B` (written to a temporary of its own run, read back, renamed only over the text it judged,
  with its mode kept, and only over a launcher it generated or where it is established that there is none),
  and every Python that px starts on installed code gets `-B`. A cache file in an installation is a difference like
  any other; status says whether the launcher is as generated.
- Status reports the installed commits, since when and by whom, and whether the code tree or the home has moved.
- A change a routine makes to the home's procedure is a change in the home's working copy: it is not live until it
  is committed and installed by a person: the principal, or the maintainer or reviewer role acting on the
  principal's instruction, never a routine or a scheduled job. Routines and roles write
  lessons, memory and proposals; the agent that proposed a change never commits or installs it.
- Nothing locks these files. Status and the next install find an edit inside an installation; that is detection,
  not a barrier, and it does not show that an edited file was never run before it was found.
