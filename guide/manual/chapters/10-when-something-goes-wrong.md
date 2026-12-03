# When something goes wrong

When an agent refuses a task, a scheduled brief does not arrive, or a command exits with an error, resist the urge to re-run it blindly or patch files inside an installation by hand. Praxis writes down why things stop. Checking five places first resolves most failures without making them worse.

## 1. Check overall state (`px status` and `px check`)

Start here whenever a skill is missing, a role command behaves unexpectedly, or an update did not seem to take effect:

```sh
px status
px check
```

`px status` reports the installed code and home commits, whether your home or code tree has newer changes waiting to be installed, which live parts of your home (roles, routines, context) have changed since the installed commit, whether any file inside the active installation differs from its manifest, which optional extensions are on, any pending clicks needed inside a connected bot app, a `manual:` line showing whether your placed manual page is the one the active installation built, and the time of the last sync.

- If your home has new commits that are not live yet, run `px install --by YourName`.
- If doorways are out of sync with the current installation, run `px sync`.
- If a file inside an installation was edited by mistake, do not patch it there; commit the intended change in `~/Praxis` and run `px install --by YourName` (or step back with `px rollback --by YourName`).

## 2. Check routine records (`px routine status`)

When a scheduled brief is missing or looks stale, read the occurrence record instead of judging by a file's timestamp (these `px routine` commands need your home's own routines tool; see [Chapter 7](#ch-07-routines)):

```sh
px routine status
px routine status <routine-name> --since 7d
```

Each outcome points to a different fix:

- `skipped`: a precondition found nothing to do.
- `partial`: the work finished, but delivery after it failed.
- `failed`: the run stopped with an error; read the recorded message.
- `unknown`: the occurrence started and never wrote a closing record.

If a routine did not fire at all, run `px routine list` to verify that this computer is its recorded owner in `OWNERS.yaml`. If you changed schedules or time zones on a machine running a connected scheduler, check `px routine align` and apply updates with `px routine align --apply`. Praxis never replays a missed or `unknown` routine automatically; inspect the cause, close the open occurrence (`px routine close`), and decide whether to run the skill once by hand.

## 3. A sign-in that expired

Agent programs, chat apps, and external services expire sign-ins on their own schedules. When a role, tool, or workflow piece fails with an authentication error, check what can run right now:

```sh
px job catalogue
```

`px job catalogue` lists every configured model and route and states plainly why any route cannot run. For notes semantic search, run:

```sh
python3 core/tools/knowledge/connector.py status
```

That status reports whether the notes app is closed, whether its plugin index is unloaded, or whether a local embedding server is unreachable.

Sign back in through the underlying program's own login command or app window. Never paste a token, password, or API key into a Praxis file, skill, or chat prompt. After signing in, re-run `px job catalogue` or `px status` to confirm the route is ready again.

## 4. A refused install (or refused `px connect` or `px bundle`)

`px install` builds and validates a complete installation beside the active one before switching anything. A refusal is a safety stop, not corruption, and the output names every problem. Four causes cover almost every refusal:

- **Uncommitted changes or wrong branch:** `px install` installs only committed work from your home's `HEAD` and a commit on the public tree's `main` branch. Commit your edits in `~/Praxis`, make sure the code tree is on `main`, and dry-run with `px install --check`.
- **Contract or composition error:** a missing required `data/` file named in `praxis.yaml`, a duplicate skill name or alias, an invalid `placement.yaml` slot, or a contract rule flagged by `px check`. Fix the named file, commit it, and run `px install --check` until clean.
- **Pending home commits before `px connect` or `px bundle`:** both commands refuse to run while unrelated commits in `~/Praxis` are waiting to be installed, so they never activate other edits by accident. Install or review those commits first.
- **An interrupted switch:** if an earlier install stopped mid-switch, `px status` names the unfinished switch journal (`switch.json`). Running `px install --by YourName` again completes or restores the switch cleanly. If a `px rollback` disconnected before printing its result, always read `px status` before running it again because repeating a rollback steps back onto the installation you just left.

## 5. A workflow job that stopped (`px job status` and `px job unresolved`)

When a workflow appears stuck, a terminal closed mid-run, or a piece failed, check both the job and every active execution in your home:

```sh
px job status <job-id>
px job unresolved
```

`px job status` shows where the job stands, whether a checkpoint is waiting (`px job waiting`), whether a chat notice could not be delivered, and whether an inspection piece returned `revise` or `reject`. `px job unresolved` lists every running or unaccounted-for agent or planning seat across all jobs.

- **Driver process died while agents were running:** run `px job go <job-id>` again. The engine waits on agents still running and starts any piece confirmed gone.
- **Need to halt everything now:** run `px job stop <job-id>`. The engine stops the planning seat or every unfinished agent and confirms through its launcher that each has ended.
- **Agent fate cannot be confirmed (or could not be confirmed stopped):** the engine refuses to launch a second copy automatically. Once you verify the process has ended, authorize a retry explicitly:
  ```sh
  px job retry <job-id> <piece-id>
  ```
  Use `px job retry <job-id> planning` to close an unconfirmed planning attempt.
