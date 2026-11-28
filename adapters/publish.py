"""Put a generated doorway at its published path in one step, so that the path always holds a complete entry: the one
that was there or its replacement, never nothing and never a half-built one.

A replacement is prepared first in a staging folder of this run's own, next to the published folder
(`<parent>/.praxis-staging/<folder>/<pid>-<random>/`, on the same filesystem and outside every folder an agent scans
for skills), created here and never one that exists; when the entry it replaces is to be kept, the caller then moves
it to the archive path that entry will take. It is put in place by one exclusive rename where the published path is
established absent (never over an entry that appeared since), by one rename (`os.replace`) when neither side is a
directory, and otherwise by one exchange of the two names (`renamex_np` with RENAME_SWAP on macOS, `renameat2` with
RENAME_EXCHANGE on Linux), after which the entry it replaced is deleted from this run's staging folder or, when kept,
already sits at the archive path. Without an exchange on this system or filesystem a directory is not replaced: the
call raises and the old entry stays. A stale entry is retired by one unlink (a link or file) or by one rename into
staging (a directory), and deleted there. The entry replaced or retired must still be what the caller looked at
(`was`: its kind and, for a link, its target), checked immediately before.

Every look here is strict (adapters/plainfile.py): one that fails raises plainfile.Unknown, never reads as absent.
A file is replaced only through `file()`: plainfile.replace, over the bytes the caller read. What a stopped run left
in a staging folder is kept and named (`leftover()`), never cleared, reused or followed.
"""
import ctypes, errno, os, secrets, shutil, sys
from pathlib import Path
import plainfile

STAGING = ".praxis-staging"
_own = {}   # str(folder) -> this run's own staging folder for it


def _where(folder):
    return plainfile.real(folder).parent / STAGING / Path(folder).name


def staging(folder, clear=None):
    """The staging folder of this run's own for `folder`'s replacements, created here. (`clear` is accepted for
    earlier callers and ignored: nothing a stopped run left is removed.)"""
    key = str(folder)
    if key in _own: return _own[key]
    base = _where(folder)
    for d in (base.parent, base):
        if plainfile.kind(d) == "absent":
            try: os.mkdir(d)
            except FileExistsError: pass
        k = plainfile.kind(d)
        if k != "dir": raise plainfile.Refused(f"{d} is {plainfile.WHAT.get(k, k)}, not a staging folder; nothing was changed")
    while True:
        s = base / f"{os.getpid()}-{secrets.token_hex(4)}"
        try: os.mkdir(s); break
        except FileExistsError: continue
    _own[key] = s
    return s


def leftover(folder):
    """What stopped runs left in `folder`'s staging folder (kept, never used again): a list, empty when nothing."""
    base = _where(folder); own = _own.get(str(folder))
    there = plainfile.names(base) if plainfile.kind(base) == "dir" else None
    return [base / n for n in there or [] if own is None or base / n != own]


def done(folder):
    """Remove this run's staging folder for `folder` once it is empty, then the shared ones above it if they are."""
    s = _own.pop(str(folder), None); base = _where(folder)
    for p in ([s] if s is not None else []) + [base, base.parent]:
        try: os.rmdir(p)
        except OSError: return


def discard(p):
    """Delete an entry inside this run's own staging folder (one it prepared, or one it moved there)."""
    shutil.rmtree(p) if plainfile.kind(p) == "dir" else os.unlink(p)


def _fresh(at):
    if plainfile.kind(at) != "absent": raise plainfile.Refused(f"{at} already exists in this run's staging folder; nothing was changed")
    return Path(at)


def link(at, target):
    """Prepare a link to `target` at `at` and check that it reads back."""
    at = _fresh(at); os.symlink(target, at)
    if plainfile.target(at) != str(target): raise plainfile.Refused(f"prepared link {at} does not read back as {target}")
    return at


def text(at, body):
    """Prepare a file holding `body` at `at`, created here, and check that it reads back whole."""
    at = _fresh(at); data = body.encode("utf-8")
    fd = os.open(at, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    try:
        view = memoryview(data)
        while view: view = view[os.write(fd, view):]
    finally: os.close(fd)
    k, back, _ = plainfile.read(at)
    if k != "file" or back != data: raise plainfile.Refused(f"prepared file {at} does not read back whole")
    return at


def tree(at, files, links):
    """Prepare a directory at `at`: `files` {name: text} and `links` {name: target}, each checked."""
    at = _fresh(at); os.mkdir(at)
    for n, body in files.items(): text(at / n, body)
    for n, target in links.items(): link(at / n, target)
    return at


def file(path, body, expect):
    """Replace the file `path` (or the file it links to, so that a linked file is written through as before) with
    `body` in one step, only while it still holds `expect` (the bytes read; None where it is established absent):
    plainfile.replace, from a temporary of this run's own beside it."""
    plainfile.replace(plainfile.real(path), body.encode("utf-8"), expect)


def exchange(a, b):
    """Swap the names `a` and `b` (both existing, one filesystem) in one step."""
    libc = ctypes.CDLL(None, use_errno=True); x, y = os.fsencode(a), os.fsencode(b)
    if sys.platform == "darwin" and hasattr(libc, "renamex_np"): r = libc.renamex_np(x, y, ctypes.c_uint(2))   # RENAME_SWAP
    elif sys.platform.startswith("linux") and hasattr(libc, "renameat2"): r = libc.renameat2(-100, x, -100, y, ctypes.c_uint(2))   # AT_FDCWD, RENAME_EXCHANGE
    else: raise OSError(errno.ENOTSUP, "no one-step exchange on this system; the entry was left as it was", str(b))
    if r != 0: e = ctypes.get_errno(); raise OSError(e, f"{os.strerror(e)}; the entry was left as it was", str(b))


def _still(path, was):
    """The entry at path is still what the caller looked at: `was` = (kind, a link's target or a file's bytes, or
    None where only the kind was looked at)."""
    k = plainfile.kind(path)
    if was is not None and (k != was[0] or (k == "link" and was[1] is not None and plainfile.target(path) != was[1])
                            or (k == "file" and was[1] is not None and plainfile.read(path, any_links=True)[1] != was[1])):
        raise plainfile.Refused(f"{path} changed since it was looked at; left as it is")
    return k


def put(new, path, keep=False, was=None):
    """Move the prepared `new` to `path` in one step. What `path` held is deleted afterwards, or with `keep` stays at
    `new`'s former place (prepare at the archive path to archive it). `was`: what the caller found at path."""
    k = _still(path, was); nk = plainfile.kind(new)
    if k == "absent": plainfile.rename_new(new, path); return
    if not keep and nk != "dir" and k != "dir": os.replace(new, path); return
    exchange(new, path)
    if not keep: discard(Path(new))


def retire(path, was=None):
    """Remove a stale published entry in one step: a link or file by unlink, a directory by a rename into staging."""
    k = _still(path, was)
    if k == "absent": return
    if k != "dir": os.unlink(path); return
    gone = _fresh(staging(path.parent) / path.name); os.rename(path, gone); discard(gone)
