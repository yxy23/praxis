"""The strict look and the checked replacement (adapters/plainfile.py), in a temporary folder: a failed look is
unknown, never "nothing there"; a replacement goes through a temporary created exclusively, read back through its
descriptor, renamed only over the bytes judged, with the mode and owner kept; a stopped run's temporary is kept.
Standard library only: python3 -m unittest test_plainfile"""
import errno, os, stat, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "adapters"))
import plainfile as pf  # noqa: E402


class Stopped(Exception):
    pass


class Strict(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.d = Path(self.tmp.name).resolve()
        self.f = self.d / "SOUL.md"; self.real_lstat = os.lstat

    def tearDown(self):
        os.lstat = self.real_lstat
        for p in self.d.rglob("*"):
            if p.is_dir() and not p.is_symlink(): p.chmod(0o700)
        self.tmp.cleanup()

    def others(self):
        return sorted(n for n in os.listdir(self.d) if n != "SOUL.md")

    def fail_lstat(self, code, name="SOUL.md"):
        real = self.real_lstat
        def lstat(p, *a, **k):
            if os.path.basename(str(p)) == name: raise OSError(code, os.strerror(code), str(p))
            return real(p, *a, **k)
        os.lstat = lstat

    # the look
    def test_absence_is_established_through_the_folder(self):
        self.assertEqual(pf.read(self.f), ("absent", None, None))
        self.assertEqual(pf.kind(self.d / "no/such/deeper"), "absent")     # its folder is itself absent
        self.assertIsNone(pf.names(self.d / "no"))

    def test_a_failed_look_is_unknown_not_absent(self):
        self.f.write_text("x")
        for code in (errno.EIO, errno.EACCES):
            with self.subTest(code=errno.errorcode[code]):
                self.fail_lstat(code)
                with self.assertRaises(pf.Unknown): pf.read(self.f)
                with self.assertRaises(pf.Unknown): pf.replace(self.f, b"new", b"x")
                os.lstat = self.real_lstat
                self.assertEqual(self.f.read_bytes(), b"x"); self.assertEqual(self.others(), [])   # nothing written
        self.fail_lstat(errno.ENOENT)                    # "no such name", while the folder lists it: not absent
        with self.assertRaises(pf.Unknown): pf.read(self.f)

    def test_an_unreadable_folder_is_unknown(self):
        sub = self.d / "p"; sub.mkdir(); (sub / "SOUL.md").write_text("x"); sub.chmod(0o000)
        if os.geteuid() == 0: self.skipTest("root reads every folder")
        with self.assertRaises(pf.Unknown): pf.read(sub / "SOUL.md")
        with self.assertRaises(pf.Unknown): pf.names(sub)
        with self.assertRaises(pf.Unknown): pf.replace(sub / "SOUL.md", b"new", None)

    def test_kinds(self):
        self.f.write_text("x"); (self.d / "l").symlink_to(self.f); (self.d / "dir").mkdir(); os.mkfifo(self.d / "fifo")
        os.link(self.f, self.d / "second")
        self.assertEqual(pf.read(self.d / "l")[0], "link"); self.assertEqual(pf.read(self.d / "dir")[0], "dir")
        self.assertEqual(pf.read(self.d / "fifo")[0], "other")                 # never opened: nothing blocks
        self.assertEqual(pf.read(self.f)[0], "links")                         # two names for one file

    # the replacement
    def test_a_plain_file_keeps_its_mode(self):
        self.f.write_bytes(b"old"); self.f.chmod(0o600); old = os.umask(0o022)
        try: pf.replace(self.f, b"new", b"old")
        finally: os.umask(old)
        self.assertEqual(self.f.read_bytes(), b"new"); self.assertEqual(stat.S_IMODE(self.f.stat().st_mode), 0o600)
        self.assertEqual(self.others(), [])
        pf.replace(self.d / "px", b"#!/bin/sh\n", None, mode=0o755)
        self.assertEqual(stat.S_IMODE((self.d / "px").stat().st_mode), 0o755)

    def test_only_over_the_bytes_judged(self):
        self.f.write_bytes(b"edited by hand")
        with self.assertRaises(pf.Refused): pf.replace(self.f, b"new", b"old")
        with self.assertRaises(pf.Refused): pf.replace(self.f, b"new", None)  # judged absent, now there
        self.assertEqual(self.f.read_bytes(), b"edited by hand"); self.assertEqual(self.others(), [])

    def test_a_later_edit_between_the_write_and_the_rename(self):
        self.f.write_bytes(b"old")
        def edit(stage):
            if stage == "written": self.f.write_bytes(b"a later edit")
        with self.assertRaises(pf.Refused) as e: pf.replace(self.f, b"new", b"old", stop=edit)
        self.assertEqual(self.f.read_bytes(), b"a later edit")
        left = pf.leftovers(self.f); self.assertEqual(len(left), 1); self.assertIn(left[0].name, str(e.exception))   # kept, named
        pf.replace(self.f, b"new", b"a later edit")                                                   # the retry, judged again
        self.assertEqual(self.f.read_bytes(), b"new"); self.assertEqual(pf.leftovers(self.f), left)

    def test_a_link_fifo_folder_or_second_link_is_left_as_it_is(self):
        target = self.d / "elsewhere"; target.write_bytes(b"someone's file")
        cases = {"link": lambda: self.f.symlink_to(target), "fifo": lambda: os.mkfifo(self.f), "dir": lambda: self.f.mkdir(),
                 "links": lambda: os.link(target, self.f)}
        for name, make in cases.items():
            with self.subTest(name=name):
                make()
                with self.assertRaises(pf.Refused): pf.replace(self.f, b"new", None)
                self.assertEqual(target.read_bytes(), b"someone's file")
                self.assertEqual(sorted(set(self.others()) - {"elsewhere"}), [])
                self.f.rmdir() if name == "dir" else self.f.unlink()
                pf.replace(self.f, b"new", None); self.assertEqual(self.f.read_bytes(), b"new")   # the retry, once it is gone
                self.f.unlink()

    def test_a_link_left_at_a_temporary_name_is_never_followed(self):
        target = self.d / "elsewhere"; target.write_bytes(b"someone's file"); self.f.write_bytes(b"old")
        planted = self.d / ".SOUL.md.praxis-tmp"; planted.symlink_to(target)
        pf.replace(self.f, b"new", b"old")
        self.assertEqual(self.f.read_bytes(), b"new"); self.assertFalse(self.f.is_symlink())
        self.assertEqual(target.read_bytes(), b"someone's file"); self.assertTrue(planted.is_symlink())
        self.assertEqual(pf.leftovers(self.f), [planted])                    # identified, kept

    def test_a_stop_during_the_write_and_the_retry(self):
        self.f.write_bytes(b"old"); self.f.chmod(0o600)
        def stop(stage):
            if stage == "written": raise Stopped()
        with self.assertRaises(Stopped): pf.replace(self.f, b"new", b"old", stop=stop)
        self.assertEqual(self.f.read_bytes(), b"old")                       # whole, as it was
        left = pf.leftovers(self.f); self.assertEqual(len(left), 1); kept = left[0].read_bytes()
        pf.replace(self.f, b"newer", b"old")                                  # the retry: a new temporary of its own
        self.assertEqual(self.f.read_bytes(), b"newer"); self.assertEqual(stat.S_IMODE(self.f.stat().st_mode), 0o600)
        self.assertEqual(pf.leftovers(self.f), left); self.assertEqual(left[0].read_bytes(), kept)   # not reused, truncated or deleted

    def test_a_stop_after_the_rename_and_the_retry(self):
        self.f.write_bytes(b"old")
        def stop(stage):
            if stage == "replaced": raise Stopped()
        with self.assertRaises(Stopped): pf.replace(self.f, b"new", b"old", stop=stop)
        self.assertEqual(pf.read(self.f)[1], b"new"); self.assertEqual(self.others(), [])
        pf.replace(self.f, b"new", b"new"); self.assertEqual(self.f.read_bytes(), b"new")

    def test_a_failed_read_back_is_failed(self):
        self.f.write_bytes(b"old")
        def spoil(stage):
            if stage == "replaced": self.f.write_bytes(b"not what was written")
        with self.assertRaises(pf.Failed): pf.replace(self.f, b"new", b"old", stop=spoil)

    # what the last look before the rename binds: both sides, bytes and metadata
    def test_a_mode_change_of_the_file_replaced_is_seen_before_the_rename(self):
        self.f.write_bytes(b"old"); self.f.chmod(0o644)
        def tighten(stage):
            if stage == "written": self.f.chmod(0o600)                     # the same bytes, another mode
        with self.assertRaises(pf.Refused) as e: pf.replace(self.f, b"new", b"old", stop=tighten)
        self.assertEqual(self.f.read_bytes(), b"old"); self.assertEqual(stat.S_IMODE(self.f.stat().st_mode), 0o600)   # left as it is
        left = pf.leftovers(self.f); self.assertEqual(len(left), 1); self.assertIn(left[0].name, str(e.exception))      # kept, named
        self.assertEqual(left[0].read_bytes(), b"new")

    def test_a_group_change_of_the_file_replaced_is_seen_before_the_rename(self):
        other = [g for g in os.getgroups() if g != os.stat(self.d).st_gid]
        if not other: self.skipTest("this user belongs to one group only")
        self.f.write_bytes(b"old")
        def regroup(stage):
            if stage == "written": os.chown(self.f, -1, other[0])
        with self.assertRaises(pf.Refused): pf.replace(self.f, b"new", b"old", stop=regroup)
        self.assertEqual(self.f.read_bytes(), b"old"); self.assertEqual(self.f.stat().st_gid, other[0])

    def test_the_temporary_changed_after_its_read_back_is_seen_before_the_rename(self):
        self.f.write_bytes(b"old")
        def overwrite(stage):   # the same inode, other bytes, after the temporary was read back through its descriptor
            if stage == "written":
                t = pf.leftovers(self.f)[0]
                with open(t, "r+b") as fh: fh.write(b"OTH")
        with self.assertRaises(pf.Refused) as e: pf.replace(self.f, b"new", b"old", stop=overwrite)
        self.assertEqual(self.f.read_bytes(), b"old")                         # the live file as it was
        left = pf.leftovers(self.f); self.assertEqual(len(left), 1); self.assertIn(left[0].name, str(e.exception))

    def test_the_temporary_replaced_or_its_mode_changed_is_seen_before_the_rename(self):
        for how in ("chmod", "swap"):
            with self.subTest(how=how):
                self.f.write_bytes(b"old"); before = set(pf.leftovers(self.f))
                def change(stage):
                    if stage != "written": return
                    t = (set(pf.leftovers(self.f)) - before).pop()             # this run's own temporary
                    if how == "chmod": t.chmod(0o666)
                    else: t.unlink(); t.write_bytes(b"new")                 # the same bytes in another file
                with self.assertRaises(pf.Refused): pf.replace(self.f, b"new", b"old", stop=change)
                self.assertEqual(self.f.read_bytes(), b"old")

    def test_a_folder_that_cannot_be_put_on_disk_after_the_rename_is_a_failure(self):
        self.f.write_bytes(b"old"); real = os.open; folder = os.fspath(self.f.parent)
        def failing(p, flags, *a, **k):
            if os.fspath(p) == folder and not flags & (os.O_WRONLY | os.O_RDWR): raise OSError(errno.EIO, "Input/output error", folder)
            return real(p, flags, *a, **k)
        os.open = failing
        try:
            with self.assertRaises(pf.Failed): pf.replace(self.f, b"new", b"old")
        finally: os.open = real

    def test_the_unchanged_control_replaces(self):
        self.f.write_bytes(b"old"); self.f.chmod(0o640)
        pf.replace(self.f, b"new", b"old", stop=lambda stage: None)
        self.assertEqual(self.f.read_bytes(), b"new"); self.assertEqual(stat.S_IMODE(self.f.stat().st_mode), 0o640); self.assertEqual(self.others(), [])

    # a listing, a link and an inventory are taken only whole
    def test_a_listing_that_differs_when_read_again_is_unknown(self):
        (self.d / "a").write_text("x"); (self.d / "b").write_text("y"); real = os.listdir; n = [0]
        def half(p):
            n[0] += 1; r = real(p); return r[: len(r) // 2] if n[0] == 1 else r
        os.listdir = half
        try:
            with self.assertRaises(pf.Unknown): pf.names(self.d)
        finally: os.listdir = real
        self.assertEqual(pf.names(self.d), ["a", "b"])

    def test_a_link_read_differently_or_empty_is_unknown(self):
        (self.d / "l").symlink_to("somewhere/else"); real = os.readlink
        for answer in (lambda p: "somewh", lambda p: ""):
            n = [0]
            def once(p, answer=answer, n=n):
                n[0] += 1; return answer(p) if n[0] == 1 else real(p)
            os.readlink = once
            try:
                with self.assertRaises(pf.Unknown): pf.target(self.d / "l")
            finally: os.readlink = real
        self.assertEqual(pf.target(self.d / "l"), "somewhere/else"); self.assertIsNone(pf.target(self.d / "none"))

    def test_an_inventory_with_an_entry_that_cannot_be_looked_at_is_refused(self):
        (self.d / "sub").mkdir(); (self.d / "sub/stray.pyc").write_bytes(b"x"); (self.d / "kept").write_text("k")
        self.assertEqual(sorted(pf.walk(self.d)), ["kept", "sub", "sub/stray.pyc"])
        for code in (errno.EIO, errno.EACCES):
            with self.subTest(code=errno.errorcode[code]):
                self.fail_lstat(code, "stray.pyc")
                with self.assertRaises(pf.Unknown): pf.walk(self.d)
                os.lstat = self.real_lstat



class TheBuildsLooks(unittest.TestCase):
    """What the installer's build looks at besides bytes and mode: an access-control list through an open descriptor,
    the flags, and a folder listed through its descriptor."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.d = Path(self.tmp.name); self.addCleanup(self.tmp.cleanup)
        (self.d / "f").write_bytes(b"x"); (self.d / "sub").mkdir()

    def opened(self, p):
        fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW); self.addCleanup(os.close, fd); return fd

    @unittest.skipUnless(sys.platform == "darwin", "chmod +a is macOS's")
    def test_an_access_control_entry_is_seen_on_a_file_and_a_folder(self):
        import subprocess
        self.assertFalse(pf.acl(self.opened(self.d / "f"))); self.assertFalse(pf.acl(self.opened(self.d / "sub")))
        subprocess.run(["/bin/chmod", "+a", "everyone allow write", str(self.d / "f")], check=True)
        subprocess.run(["/bin/chmod", "+a", "everyone allow add_file", str(self.d / "sub")], check=True)
        self.assertTrue(pf.acl(self.opened(self.d / "f"))); self.assertTrue(pf.acl(self.opened(self.d / "sub")))

    def test_a_descriptor_that_cannot_answer_is_unknown(self):
        fd = self.opened(self.d / "f"); bad = os.dup(fd); os.close(bad)
        self.assertRaises(pf.Unknown, pf.acl, bad)

    def test_flags_and_a_folder_listed_through_its_descriptor(self):
        self.assertEqual(pf.flags(os.lstat(self.d / "f")), getattr(os.lstat(self.d / "f"), "st_flags", 0))
        self.assertEqual(pf.names(self.opened(self.d)), ["f", "sub"])


if __name__ == "__main__":
    unittest.main()
