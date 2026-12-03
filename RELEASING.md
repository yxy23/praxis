# Releasing

## The number

The version is the one line of `VERSION` at the top of the tree, three numbers `X.Y.Z`:

- the third rises for corrections only;
- the second for a new ability (the third goes back to 0);
- the first for a change a home must be altered for (the other two go back to 0).

5.0.0 is the release of 28 November 2026. Between releases `VERSION` holds the number the next release will have, and
the first change that makes it need a higher one raises it in the same pull request (a new ability in a tree on its way
to 5.0.1 makes it 5.1.0). Every command that names the code says the number with its state: `px --version`, `px
status` and each installation's record say "5.1.0, not yet released", never the bare number of a release the copy is
not (`core/tools/versions.py`). An installation's record is its state at installation: a release tag made on that
commit later does not change it, and `px status` says so ("version, as recorded at installation").

## The change list

`CHANGELOG.md`: newest first, one section per release headed `## X.Y.Z, D Month YYYY`, in plain sentences a user can
read, one line per change saying what the user gains. Before the release its section is headed
`## Unreleased, to be X.Y.Z`.

**Each pull request adds one change note, not a line in `CHANGELOG.md`:** a new file directly in `changes/`, named
after its branch with each `/` written `-` (`feature/new-command` gives `changes/feature-new-command.md`), holding one
line in the same plain words. The name is letters, digits, `.`, `_` and `-`, ending `.md`. Nothing else belongs in
`changes/` but its README.md: a folder, a link, a hidden or other file, an empty note or a note of more lines is a
failure of both checks, each named. Two branches that each add a line at the end of the same section meet on the
same lines and conflict; worse, a line merged after a release lands, without conflict, in the section already
released. A file of its own per branch meets no other branch, and a note merged after a release simply waits for the
next one. The release gathers the notes into its section and removes them.

## The release check

Two modes, one list of checks: `python3 core/tools/versions.py --checks` prints every check and the modes it runs in.
**Strict includes the everyday checks, never replaces them**, and then adds the publication checks.

- Everyday (`px check`, on a tree with a `VERSION` file) and strict: `VERSION` is one line `X.Y.Z`; every heading of
  the second level or below in `CHANGELOG.md` is `## X.Y.Z, D Month YYYY` (a day that exists) or `## Unreleased, to be
  X.Y.Z`; no number has two sections; newest first (an Unreleased section first, released sections descending); an
  Unreleased section names the number in `VERSION`; that number has a section; `changes/` holds only one-line notes.
- Strict only (`core/tools/check_release.py --strict --published REPO ...`, on the export): `VERSION` is required and
  names no version already published (a tag `vX.Y.Z` or `public/vX.Y.Z` in any REPO given: give both the general code
  and the public repository; without `--published` it fails, for which versions are published is never assumed); its
  section is not empty; no change note is left in `changes/`, each one left named.

A section for the number still headed `Unreleased, to be X.Y.Z` passes strict with a note, so that the same check runs
on an export of any tree on its way; giving it its date is step 1 below, and the owner reads the dated section at
step 3.

## The steps, in order

A release is one commit with two tags: `vX.Y.Z` on the general code and `public/vX.Y.Z` on the public repository.

1. **Prepare** (the maintainer), on a branch `release-X.Y.Z`: gather every `changes/*.md` into the section, in the
   order the changes were merged, delete the notes, and rename the heading `## X.Y.Z, D Month YYYY` with the day of
   publication. Merge it by pull request.
2. **Check** (the maintainer): export the merged commit as a clean copy without history, build the manual into it
   with `python3 core/tools/manual.py build --tree EXPORT`, and run on it the strict release check with `--published`
   and the private terms, the contract check and the tests. The manual is built only now, after step 1: its reference
   sections are made from the tree, the version and the change list among them, and the strict check refuses an export
   whose manual is not built or differs from what the export builds. Nothing goes further unless every one passes.
3. **Approve** (the owner, for every publication): the owner reads the section and the check results and says yes to
   this number and this commit. No tag is pushed and nothing is published before.
4. **Tag the general code**: an annotated tag `vX.Y.Z` on the merged commit, pushed.
5. **Publish**: the checked export becomes one commit of the public repository, tagged `public/vX.Y.Z` and pushed.
   That commit is the checked export of the merged commit, its built manual included, with two additions only:
   `experiments/` and `papers/` (the 4.5 evidence record and paper supplement), carried from the public repository's
   main as they are, and the holder on line 3 of `LICENSE`, which the source keeps as a placeholder and the cut
   fills. Nothing else is added from outside the source. Stage it with `git add --all --force` and, before the
   commit, compare `git ls-files` with the files of the export and of the two carried folders: they are equal, or
   nothing is committed. A plain `git add --all` leaves out without a word the built manual (`guide/manual/MANUAL.md`
   and `manual.html`, which the source's `.gitignore` ignores) and the three `state/` notes of `core/template-home`
   (which the template's own `.gitignore` ignores).
6. **Open the next**: the first change after the release raises `VERSION` and opens `## Unreleased, to be X.Y.Z` (the
   next third number, unless that change is a new ability).

For 5.0.0 the public tag `public/v5.0.0` exists; its tag on the general code, `v5.0.0`, belongs on commit
`762f9f6a1dbb539e8b2ca8ca6eadd2e0d1e4280e`, the commit it was built from, and is made with the owner's approval like
any other.
