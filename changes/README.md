# Change notes

One file per pull request whose change is not yet in `CHANGELOG.md`, directly in this folder: `changes/<name>.md`,
where `<name>` is the branch name with each `/` written `-` (`feature/new-command` gives
`changes/feature-new-command.md`), in letters, digits, `.`, `_` and `-`. It holds one line saying what a user gains, in
plain words. Nothing else belongs here but this README: a folder, a link, a hidden or other file, an empty note or a
note of more lines fails the release check in both modes, by name. The release gathers the notes into its section of
`CHANGELOG.md` and removes them; the strict check fails while any is left. Why a file and not a line in
`CHANGELOG.md`, and the rest of the rule: `RELEASING.md`.
