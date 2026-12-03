"""The engine's notices: a checkpoint shown, a run ended, a plan not made. Only when the home's engine.json names a
`notifier` (a command, as a list of words); without one nothing here writes or runs anything.

    tell(run, key, kind, words)   writes notices/<key>.json once (created exclusively: a repeated event tells nothing
                                  again), then runs the notifier once with that file as its last word, for at most
                                  NOTIFY_SECONDS, and writes notices/<key>.told.json (exit 0) or notices/<key>.failed.json
                                  (anything else) with what it said. It never raises and never changes the job: a
                                  checkpoint waits whether or not anyone was told.
    untold(run)                   the notices of a job that have no .told.json, with why, for `px job status`.

The notifier is the home's: the Orca extension's room doorway (extensions/orca/room.py notify) is one. The engine
knows no product; what the notifier does with a notice is its own."""
from __future__ import annotations

import json, os, subprocess, time
from pathlib import Path

import home

NOTIFY_SECONDS = 60.0


def notifier() -> list | None:
    try:
        cmd = home.config().get("notifier")
    except Exception:  # noqa: BLE001 - a home that cannot be read tells no one; the engine says so elsewhere
        return None
    return cmd if isinstance(cmd, list) and cmd and all(isinstance(w, str) and w for w in cmd) else None


def tell(run: Path, key: str, kind: str, words: str) -> None:
    cmd = notifier()
    if cmd is None:
        return
    try:
        folder = Path(run) / "notices"
        folder.mkdir(exist_ok=True)
        path = folder / f"{key}.json"
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
        except FileExistsError:
            return  # this event was told (or its telling began) once already
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(json.dumps({"job": Path(run).name, "key": key, "kind": kind, "words": words, "t": time.time()},
                                ensure_ascii=False, indent=1) + "\n")
        try:
            p = subprocess.run([*cmd, str(path)], capture_output=True, text=True, timeout=NOTIFY_SECONDS,
                               stdin=subprocess.DEVNULL)
            ok, said = p.returncode == 0, (p.stdout + p.stderr).strip()[-1000:]
            outcome = {"exit": p.returncode, "said": said, "t": time.time()}
        except (OSError, subprocess.SubprocessError) as exc:
            ok, outcome = False, {"exit": None, "said": f"the notifier could not be run ({exc})", "t": time.time()}
        (folder / f"{key}.{'told' if ok else 'failed'}.json").write_text(json.dumps(outcome, ensure_ascii=False, indent=1) + "\n")
    except Exception:  # noqa: BLE001 - a notice never stops the engine; untold() shows what is missing
        return


def untold(run: Path) -> list:
    folder = Path(run) / "notices"
    out = []
    for p in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        if p.name.endswith((".told.json", ".failed.json")) or (folder / f"{p.stem}.told.json").is_file():
            continue
        failed = folder / f"{p.stem}.failed.json"
        try:
            why = json.loads(failed.read_text()).get("said") if failed.is_file() else "the notifier gave no answer"
        except (OSError, ValueError):
            why = "its failure record cannot be read"
        out.append(f"{p.stem} ({why or 'no words'})")
    return out
