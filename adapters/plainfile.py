"""One file or folder looked at, and one file replaced, strictly: what the installer (install.py), the doorway builders,
their publisher (publish.py) and the Hermes builder (extensions/hermes/build.py) use before they decide or write.

  kind(path)        what path itself is, never followed: "absent", "file", "link", "dir" or "other" (a FIFO, a device,
                    a socket). "absent" only when lstat says there is no such name and the folder is listed without it
                    (or the folder is itself absent in this same sense), or when lstat says ENOTDIR and the folder is
                    seen to be a file. Any other failure raises Unknown.
  read(path)        (kind, bytes, stat). A plain file is opened only when its lstat shows one, then without following
                    and without blocking; fstat must show the same file, plain, with one link (\"links\" otherwise; with
                    any_links, more are allowed) before the first read; it is read whole and must be unchanged while read.
  names(folder)     the names in a folder (a path, or a descriptor of a folder opened by the caller), None when the
                    folder is established absent; listed twice, and the two lists must be the same (an answer cut short
                    is not taken); any other failure raises Unknown.
  acl(fd)           whether the file or folder open at fd carries an extended access-control list (macOS:
                    acl_get_fd_np; Linux: a POSIX ACL attribute); Unknown when that cannot be told, never "none".
  flags(stat)       the file flags a stat shows (st_flags; 0 where the system has none).
  target(path)      where the link path points (read twice, the same and not empty), None when path is established
                    absent; Unknown when it cannot be read; NotALink when path is something else.
  real(path)        path with every link in it resolved, each looked at as above (a link that cannot be read is
                    Unknown, never \"not a link\"); what does not exist is kept as written.
  walk(root)        {relative path: (kind, sha256 for a file, mode)} of everything under root, every folder listed and
                    every entry looked at as above, every file read whole: an inventory that is complete or refused.
  is_file, is_dir, exists, text
                    the pathlib questions, answered strictly: followed through links (each link resolved as real()
                    does), and any failure to look raises Unknown instead of answering False.
  replace(path, data, expect, mode)
                    data at path by one rename, only over `expect`: the bytes read and judged before (None: path was
                    established absent). The new file is a temporary created exclusively beside path under a name no
                    other run holds (never reused), written, read back whole through its descriptor, and given the
                    replaced file's mode and group (a new file: `mode`). Immediately before the rename both sides are
                    read again: path must still be the same file with the same bytes, mode, owner and group (or still
                    absent); the temporary must still be this run's own file with exactly the bytes written and the
                    mode, owner and group set. Then the rename, then path is read back as data with that mode and owner.
                    Raises Unknown (an observation failed: nothing replaced), Refused (path or the temporary is not what
                    may be published: nothing replaced) or Failed (path was replaced and its folder could not be put
                    on disk, or it does not read back as it should). A temporary is never removed: on any refusal or failure it is kept and named.
  which(name)       shutil.which, strictly: the first PATH entry holding name as an executable file (followed through
                    links); a look that fails raises Unknown, never reads as \"not installed\".
  inside(p, base), points_into(link, bases)
                    containment by whole path components; whether a link points inside one of `bases` (a relative
                    target read from the link's own folder): who owns a doorway is decided by these, never by a prefix.
  remove(path, expect)  unlink a plain file only while it still holds `expect`; a link only while it still points to
                    `expect` (a str). Refused otherwise.
  rename_new(a, b)  rename a to b only where b does not exist (one exclusive step; never over an entry).
  make_folders(path)  path made a folder, with every folder above it that is established absent: each looked at
                    strictly (kind), each made by one mkdir; an entry that appears meanwhile must be a folder, and
                    anything else on the way (a file, a link, other) is Refused. Never follows a link it did not find.
  leftovers(path)   the temporaries stopped runs left beside path. They are kept: never truncated, deleted or reused.

`stop`, where a caller passes one, is called with \"written\" (the temporary complete, before the last checks and the
rename) and \"replaced\" (after the rename, before the read-back): the callers' rehearsal hooks.
"""
import ctypes, errno, hashlib, os, secrets, stat, sys
from pathlib import Path

NEW = ".praxis-new-"   # .<name>.praxis-new-<pid>-<random>: the temporary of one run
OLD = ".praxis-tmp"    # .<name>.praxis-tmp: the fixed name earlier versions used, left by a run they did not finish


class Error(Exception):
    pass


class Unknown(Error):
    """An observation failed: what is there is not known, and nothing was replaced after it."""


class Refused(Error):
    """The target is not what may be replaced (not a plain file, changed since it was read, another owner)."""


class Failed(Error):
    """The target was replaced and does not read back as written, with its mode and owner."""


class NotALink(Error):
    """The path asked about as a link is something else."""


def _why(e):
    return os.strerror(e.errno) if getattr(e, "errno", None) else str(e)


def _absent(p):
    """After lstat said ENOENT for p: True only when its folder is listed without the name, or the folder's own
    lstat says ENOENT and it is absent in this same sense."""
    parent, name = os.path.split(str(p))
    if not name: return False
    try: return name not in os.listdir(parent or ".")
    except OSError as e:
        if e.errno != errno.ENOENT or parent in ("", "/"): return False
    try: os.lstat(parent)
    except OSError as e: return e.errno == errno.ENOENT and _absent(parent)
    return False


def _under_a_file(p):
    """After ENOTDIR for p: True only when its folder is seen (followed) to be something other than a folder, so that
    nothing can be under it."""
    try: return not stat.S_ISDIR(os.stat(os.path.dirname(str(p)) or ".").st_mode)
    except OSError: return False


def _lstat(p):
    """lstat of p, or None when p is established absent; Unknown otherwise."""
    try: return os.lstat(p)
    except OSError as e:
        if e.errno == errno.ENOENT and _absent(p): return None
        if e.errno == errno.ENOTDIR and _under_a_file(p): return None
        raise Unknown(f"{p} cannot be looked at ({_why(e)}); not established absent")


def _kind(s):
    if s is None: return "absent"
    m = s.st_mode
    return "link" if stat.S_ISLNK(m) else "dir" if stat.S_ISDIR(m) else "file" if stat.S_ISREG(m) else "other"


def kind(path):
    return _kind(_lstat(path))


def names(folder):
    try: first = sorted(os.listdir(folder))
    except OSError as e:
        if e.errno == errno.ENOENT and not isinstance(folder, int) and _absent(folder): return None
        raise Unknown(f"{folder} cannot be listed ({_why(e)})")
    try: second = sorted(os.listdir(folder))
    except OSError as e: raise Unknown(f"{folder} cannot be listed ({_why(e)})")
    if first != second: raise Unknown(f"{folder} was listed twice and the lists differ: not a whole answer")
    return first


def target(path):
    k = kind(path)
    if k == "absent": return None
    if k != "link": raise NotALink(f"{path} is not a link ({k})")
    try: a, b = os.readlink(path), os.readlink(path)
    except OSError as e: raise Unknown(f"the link {path} cannot be read ({_why(e)})")
    if not a or a != b: raise Unknown(f"the link {path} was read twice and not the same, or empty")
    return a


def real(path, _hops=None):
    """path with every link in it resolved strictly; components that do not exist are kept as written."""
    hops = [0] if _hops is None else _hops
    parts = os.path.abspath(str(path)).split(os.sep)[1:]; done = os.sep
    while parts:
        c = parts.pop(0)
        if c in ("", "."): continue
        if c == "..": done = os.path.dirname(done); continue
        p = os.path.join(done, c); k = kind(p)
        if k == "link":
            hops[0] += 1
            if hops[0] > 40: raise Unknown(f"{path}: too many links")
            t = target(p)
            done = str(real(t if os.path.isabs(t) else os.path.join(done, t), hops)); continue
        if k == "absent": return Path(os.path.join(p, *parts)) if parts else Path(p)
        done = p
    return Path(done)


def _followed(path):
    k = kind(path)
    return kind(real(path)) if k == "link" else k


def exists(path): return _followed(path) != "absent"
def is_file(path): return _followed(path) == "file"
def is_dir(path): return _followed(path) == "dir"


def text(path, errors="strict"):
    """The text of a file (followed through links), read whole and unchanged; Unknown when it cannot be read or is
    not a plain file."""
    k, raw, _ = read(real(path), any_links=True)
    if k != "file": raise Unknown(f"{path} is not a plain file to read ({k})")
    try: return raw.decode("utf-8", errors=errors)
    except UnicodeDecodeError as e: raise Unknown(f"{path} is not UTF-8 text ({e})")


def walk(root):
    """Everything under root: {relative posix path: ("file", sha256, mode) | ("dir",) | ("link", target) | ("other",)}."""
    out = {}
    def go(d, rel):
        there = names(d)
        if there is None: raise Unknown(f"{d} is gone while it was walked")
        for n in there:
            p = os.path.join(d, n); r = f"{rel}/{n}" if rel else n; k = kind(p)
            if k == "dir": out[r] = ("dir",); go(p, r)
            elif k == "file":
                k2, raw, s = read(p, any_links=True)
                if k2 != "file": raise Unknown(f"{p} changed while it was walked")
                out[r] = ("file", hashlib.sha256(raw).hexdigest(), stat.S_IMODE(s.st_mode))
            elif k == "link": out[r] = ("link", target(p))
            elif k == "absent": raise Unknown(f"{p} was listed and is not there: not a whole answer")
            else: out[r] = ("other",)
    go(str(root), "")
    return out


_ACL_TYPE_EXTENDED = 0x100   # macOS <sys/acl.h>


_ACL = []   # (acl_get_fd_np, acl_free), loaded once


def acl(fd):
    if sys.platform == "darwin":
        if not _ACL:
            libc = ctypes.CDLL(None, use_errno=True); get, free = libc.acl_get_fd_np, libc.acl_free
            get.restype, get.argtypes, free.argtypes = ctypes.c_void_p, [ctypes.c_int, ctypes.c_int], [ctypes.c_void_p]
            _ACL[:] = [get, free]
        get, free = _ACL
        ctypes.set_errno(0); a = get(fd, _ACL_TYPE_EXTENDED); e = ctypes.get_errno()
        if a: free(a); return True
        if e == errno.ENOENT: return False                     # the system's answer for "no extended list"
        raise Unknown(f"whether a file carries an access-control list cannot be told ({os.strerror(e) if e else 'no answer'})")
    if sys.platform.startswith("linux"):
        try: there = os.listxattr(fd)
        except OSError as e:
            if e.errno in (errno.ENOTSUP, getattr(errno, "EOPNOTSUPP", errno.ENOTSUP)): return False   # a filesystem without them
            raise Unknown(f"whether a file carries an access-control list cannot be told ({_why(e)})")
        return any(n in ("system.posix_acl_access", "system.posix_acl_default") for n in there)
    raise Unknown(f"whether a file carries an access-control list cannot be told on {sys.platform}")


def flags(s):
    return getattr(s, "st_flags", 0)


def _sig(s):
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_mode, s.st_nlink, s.st_uid, s.st_gid)


def _whole(fd, size):
    chunks = []
    while True:
        c = os.read(fd, 1 << 16)
        if not c: break
        chunks.append(c)
    data = b"".join(chunks)
    return data if len(data) == size else None


def read(path, any_links=False):
    s0 = _lstat(path); k = _kind(s0)
    if k != "file": return k, None, s0
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            s1 = os.fstat(fd)
            if (s1.st_dev, s1.st_ino) != (s0.st_dev, s0.st_ino): raise Unknown(f"{path} is not the file looked at")
            if not stat.S_ISREG(s1.st_mode): return "other", None, s1
            if s1.st_nlink != 1 and not any_links: return "links", None, s1
            data = _whole(fd, s1.st_size); s2 = os.fstat(fd)
        finally: os.close(fd)
        s3 = os.lstat(path)
    except OSError as e:
        raise Unknown(f"{path} cannot be read ({_why(e)})")
    if data is None or _sig(s1) != _sig(s2) or _sig(s1) != _sig(s3):
        raise Unknown(f"{path} was not read whole and unchanged")
    return "file", data, s1


WHAT = {"link": "a link", "dir": "a folder", "other": "not a plain file", "links": "a file with more than one link"}


def leftovers(path):
    path = Path(path); there = names(path.parent) or []
    return [path.parent / n for n in there if n.startswith(f".{path.name}{NEW}") or n == f".{path.name}{OLD}"]


def _create(path):
    """A temporary beside path, created exclusively (never a name that exists, never followed): (its path, fd)."""
    while True:
        tmp = path.parent / f".{path.name}{NEW}{os.getpid()}-{secrets.token_hex(4)}"
        try: return tmp, os.open(tmp, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        except FileExistsError: continue


def _meta(s):
    return (stat.S_IMODE(s.st_mode), s.st_uid, s.st_gid)


def replace(path, data, expect, mode=0o644, stop=None):
    path = Path(path); k, have, s = read(path)
    if k not in ("file", "absent"): raise Refused(f"{path} is {WHAT[k]}; left as it is")
    if have != expect: raise Refused(f"{path} is not what was read before (changed since?); left as it is")
    if s is not None and s.st_uid != os.geteuid(): raise Refused(f"{path} is owned by uid {s.st_uid}, not this user; left as it is")
    keep = (s.st_dev, s.st_ino) + _meta(s) if s is not None else None      # what the replaced file is, and keeps
    try: tmp, fd = _create(path)
    except OSError as e: raise Unknown(f"no temporary can be created beside {path} ({_why(e)}); nothing replaced")
    kept = f"; the temporary {tmp} is kept"
    try:
        t = os.fstat(fd); mine = (t.st_dev, t.st_ino)
        os.fchmod(fd, s.st_mode & 0o7777 if s is not None else mode)
        if s is not None and t.st_gid != s.st_gid: os.fchown(fd, -1, s.st_gid)
        view = memoryview(data)
        while view: view = view[os.write(fd, view):]
        os.fsync(fd); os.lseek(fd, 0, os.SEEK_SET)
        t = os.fstat(fd); back = _whole(fd, t.st_size)
        want = (_meta(s) if s is not None else (mode, os.geteuid(), t.st_gid))
        if back != data or not stat.S_ISREG(t.st_mode) or t.st_nlink != 1 or _meta(t) != want:
            raise Refused(f"the temporary does not read back as written, with the mode and owner wanted; nothing replaced{kept}")
    except OSError as e:
        raise Unknown(f"the temporary beside {path} could not be written ({_why(e)}); nothing replaced{kept}")
    finally: os.close(fd)
    if stop: stop("written")
    # The last look, immediately before the rename: everything published and everything preserved, both sides.
    try: k2, have2, s2 = read(path); kt, back2, t2 = read(tmp)
    except Unknown as e: raise Unknown(f"{path} or its temporary cannot be read again before the rename ({e}); nothing replaced{kept}")
    if k2 != k or have2 != have or (s2 is not None and (s2.st_dev, s2.st_ino) + _meta(s2) != keep):
        raise Refused(f"{path} changed (its bytes, mode, owner or group) while its replacement was written; left as it is{kept}")
    if kt != "file" or back2 != data or (t2.st_dev, t2.st_ino) != mine or _meta(t2) != want:
        raise Refused(f"the temporary {tmp} is no longer exactly what this run wrote (bytes, file, mode, owner or group); nothing replaced, and it is kept")
    os.replace(tmp, path)
    try:
        dfd = os.open(path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | os.O_NONBLOCK)   # a folder, or refused at once
        try: os.fsync(dfd)
        finally: os.close(dfd)
    except OSError as e: raise Failed(f"{path} was replaced, and its folder cannot be put on disk ({_why(e)})")
    if stop: stop("replaced")
    try: k3, back3, s3 = read(path)
    except Unknown as e: raise Failed(f"{path} was replaced and cannot be read back: {e}")
    if k3 != "file" or back3 != data:
        raise Failed(f"{path} was replaced and does not read back as written")
    if _meta(s3) != want:
        raise Failed(f"{path} was replaced and does not have the mode and owner it should ({oct(_meta(s3)[0])}, uid {s3.st_uid}, gid {s3.st_gid})")


def inside(path, base):
    """`path` is `base` or lies under it, compared by whole path components after normalising (never as a string
    prefix: a sibling `<base>-other` is not inside `<base>`)."""
    p, b = os.path.normpath(str(path)), os.path.normpath(str(base))
    return p == b or p.startswith(b.rstrip(os.sep) + os.sep)


def points_into(link, bases):
    """Whether the link at `link` points to a place inside one of `bases` (inside()): its target read strictly, a
    relative target read from the link's own folder (that folder's path with its links resolved, as the system reads
    it), each base taken as written and with its links resolved. False when `link` is established absent."""
    t = target(link)
    if t is None: return False
    full = os.path.normpath(t if os.path.isabs(t) else os.path.join(str(real(Path(link).parent)), t))
    return any(inside(full, b) or inside(full, real(b)) for b in bases)


def which(name):
    for d in os.environ.get("PATH", os.defpath).split(os.pathsep):
        p = Path(d or ".") / name
        if is_file(p) and os.access(p, os.X_OK): return str(p)
    return None


def remove(path, expect):
    """Unlink path only while it is still the plain file holding `expect` (bytes) or the link to `expect` (str)."""
    if isinstance(expect, str):
        if target(path) != expect: raise Refused(f"{path} no longer points to {expect}; left as it is")
    else:
        k, have, _ = read(path)
        if k != "file" or have != expect: raise Refused(f"{path} is not what was read before; left as it is")
    os.unlink(path)


def rename_new(a, b):
    """Rename a to b in one step only where b does not exist (renamex_np RENAME_EXCL on macOS, renameat2
    RENAME_NOREPLACE on Linux); FileExistsError when it does."""
    libc = ctypes.CDLL(None, use_errno=True); x, y = os.fsencode(str(a)), os.fsencode(str(b))
    if sys.platform == "darwin" and hasattr(libc, "renamex_np"): r = libc.renamex_np(x, y, ctypes.c_uint(4))   # RENAME_EXCL
    elif sys.platform.startswith("linux") and hasattr(libc, "renameat2"): r = libc.renameat2(-100, x, -100, y, ctypes.c_uint(1))   # RENAME_NOREPLACE
    else: raise OSError(errno.ENOTSUP, "no exclusive rename on this system; nothing was moved", str(b))
    if r != 0: e = ctypes.get_errno(); raise OSError(e, os.strerror(e), str(b))


def make_folders(path):
    path = Path(os.path.abspath(str(path))); todo = []
    while True:
        k = kind(path)
        if k == "dir": break
        if k != "absent": raise Refused(f"{path} is {WHAT.get(k, k)}, not a folder; nothing made under it")
        todo.append(path); path = path.parent
    for d in reversed(todo):
        try: os.mkdir(d)
        except FileExistsError:
            if kind(d) != "dir": raise Refused(f"{d} appeared meanwhile and is not a folder; nothing made under it")
        except OSError as e: raise Unknown(f"{d} cannot be made ({_why(e)})")
