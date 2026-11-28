"""Tests for the Obsidian connector on a small made-up vault.  python3 -m unittest discover extensions/obsidian/tests"""
import json, os, subprocess, sys, tempfile, threading, time, unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

CONNECTOR = Path(__file__).resolve().parents[1] / "connector.py"

NOTES = {
    "concepts/Tide.md": "---\naliases: [Tides, Sea level rhythm]\ntags: [concept]\n---\n# Tide\n\n"
                              "What the moon pulls. See [[Erosion]] and [[hubs/Coastal Change|coast]].\n",
    "concepts/Erosion.md": "# Erosion\n\n## Origins\nOn the slow wearing of rock. ![[diagram.png]]\n"
                                "Links back to [[Tide#Definition]] and to [[Missing Note]].\n",
    "hubs/Coastal Change.md": "# Coastal Change\n\nA hub. [[Tides]] | [[Harbour]] | [md link](../concepts/Erosion.md)\n",
    "projects/Harbour.md": "# Harbour\n\nHarbour sediment and erosion.\n```\n[[Not A Link]]\n```\n",
    "inbox/Lonely.md": "Nothing links here and it links nowhere. Erosion mentioned once.\n",
    "Private/Secret.md": "[[Tide]] secret erosion notes\n",
    ".trash/Old.md": "[[Tide]] erosion\n",
    "diagram.png": "",
}


class ConnectorTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.vault, self.home = base / "My Vault", base / "home"
        for rel, text in NOTES.items():
            p = self.vault / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
        self.home.mkdir()
        (self.home / "praxis.yaml").write_text(f'home: {self.home}\nhandles:\n  state: {self.home}/state\n'
                                               f'  knowledge: "{self.vault}"\nknowledge_exclude: [Private, _archive, "*/_archive"]\n')
        # The app is closed: no command-line tool answers.
        self.env = {**os.environ, "PRAXIS_HOME": str(self.home), "PRAXIS_OBSIDIAN_CLI": "obsidian-not-installed"}

    def tearDown(self):
        self.tmp.cleanup()

    def run_c(self, *args):
        r = subprocess.run([sys.executable, "-B", str(CONNECTOR), *args, "--json"], capture_output=True, text=True, env=self.env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return json.loads(r.stdout)

    def test_links_backlinks_aliases(self):
        r = self.run_c("links", "Tide")
        self.assertEqual(r["note"], "concepts/Tide.md")
        self.assertEqual({x["path"] for x in r["outgoing"]}, {"concepts/Erosion.md", "hubs/Coastal Change.md"})
        back = {x["path"] for x in r["backlinks"]}
        self.assertIn("concepts/Erosion.md", back)            # heading link
        self.assertIn("hubs/Coastal Change.md", back)          # link by alias
        self.assertNotIn("Private/Secret.md", back)                # excluded folder
        self.assertNotIn(".trash/Old.md", back)                    # dot folder
        self.assertEqual(self.run_c("links", "Sea level rhythm")["note"], "concepts/Tide.md")
        g = self.run_c("links", "Erosion")
        self.assertIn({"target": "Missing Note", "count": 1}, g["unresolved"])
        self.assertIn("diagram.png", {x["path"] for x in g["outgoing"] if x["kind"] == "embed"})
        self.assertIn("hubs/Coastal Change.md", {x["path"] for x in g["backlinks"]})   # relative markdown link

    def test_audit_and_code_blocks(self):
        a = self.run_c("audit")
        self.assertEqual(a["notes"], 5)
        self.assertIn("inbox/Lonely.md", a["orphans"])
        self.assertIn("inbox/Lonely.md", a["dead_ends"])
        self.assertIn("projects/Harbour.md", a["dead_ends"])
        targets = {x["target"] for x in a["unresolved"]}
        self.assertEqual(targets, {"Missing Note"})               # [[Not A Link]] sits in a code block

    def test_rename_and_incremental_update(self):
        self.run_c("status")
        os.rename(self.vault / "projects/Harbour.md", self.vault / "projects/Harbours.md")
        s = self.run_c("status")
        self.assertEqual((s["this_update"]["changed"], s["this_update"]["removed"]), (1, 1))
        self.assertIn("Harbour", {x["target"] for x in self.run_c("audit")["unresolved"]})
        self.assertEqual(self.run_c("links", "Harbours")["backlinks"], [])
        p = self.vault / "inbox/Lonely.md"
        p.write_text("Now it links to [[Harbours]].\n")
        os.utime(p, (time.time() + 5, time.time() + 5))
        s = self.run_c("status")
        self.assertEqual((s["this_update"]["changed"], s["this_update"]["removed"]), (1, 0))
        self.assertEqual([x["path"] for x in self.run_c("links", "Harbours")["backlinks"]], ["inbox/Lonely.md"])
        self.assertEqual(self.run_c("status")["this_update"]["changed"], 0)

    def test_find_ranking(self):
        r = self.run_c("find", "erosion")
        paths = [x["path"] for x in r["results"]]
        self.assertEqual(paths[0], "concepts/Erosion.md")    # title beats body
        self.assertNotIn("Private/Secret.md", paths)
        self.assertEqual(self.run_c("find", "sea level rhythm")["results"][0]["path"], "concepts/Tide.md")

    def test_search_and_neighbours_with_app_closed(self):
        s = self.run_c("status")
        self.assertFalse(s["semantic"])
        self.assertIn("not on PATH", s["semantic_why"])
        r = self.run_c("search", "sediment", "--seed", "Tide")
        self.assertEqual(r["seeds"], ["concepts/Tide.md"])
        self.assertIsInstance(r["meaning"], str)                   # says why meaning was not used
        top = {x["path"]: x for x in r["results"]}
        self.assertIn("projects/Harbour.md", top)
        self.assertEqual(r["results"][0]["path"], "projects/Harbour.md")   # keyword and two links from the seed
        self.assertEqual(set(top["projects/Harbour.md"]["legs"]), {"keyword", "links"})
        self.assertTrue(all(x["why"] for x in r["results"]))
        n = self.run_c("neighbours", "Tide", "--depth", "2")
        d = {x["path"]: x["distance"] for x in n["neighbours"]}
        self.assertEqual(d["projects/Harbour.md"], 2)
        self.assertEqual(self.run_c("semantic", "anything")["available"], False)

    def test_meaning_leg_through_a_stand_in_app(self):
        fake = Path(self.tmp.name) / "fake-obsidian"
        fake.write_text(f"""#!{sys.executable}
import json, sys
a = " ".join(sys.argv[1:])
if "info=path" in a: print({str(self.vault)!r})
elif "PLUGIN_MISSING" in a: print("=> READY 3")
elif "FIRED" in a: print("=> FIRED")
elif "delete window" in a: print("=> ok")
elif "code=window." in a: print("=> " + json.dumps([{{"path": "projects/Harbour.md#Harbour", "score": 0.81}},
                                                    {{"path": "inbox/Lonely.md", "score": 0.6}}]))
else: sys.exit(1)
""")
        fake.chmod(0o755)
        self.env.update(PRAXIS_OBSIDIAN_CLI=str(fake), PRAXIS_OBSIDIAN_ASSUME_RUNNING="1")
        st = self.run_c("status")
        self.assertTrue(st["vault_open"] and st["semantic"], st)
        sem = self.run_c("semantic", "sediment")
        self.assertEqual(sem["results"][0], {"path": "projects/Harbour.md", "section": "Harbour", "score": 0.81})
        r = {x["path"]: x for x in self.run_c("search", "nonexistentword", "--seed", "Tide")["results"]}
        self.assertIn("meaning", r["inbox/Lonely.md"]["legs"])
        self.assertEqual(set(r["projects/Harbour.md"]["legs"]), {"links", "meaning"})
        r = self.run_c("search", "harbour sediment")                     # fused by rank, every leg's reason kept
        top = {x["path"]: x for x in r["results"]}
        self.assertEqual(r["results"][0]["path"], "projects/Harbour.md")  # keyword and meaning rank 1 both
        self.assertEqual(top["projects/Harbour.md"]["ranks"], {"keyword": 1, "meaning": 1})   # an anchor itself
        self.assertTrue(any(w.startswith("meaning rank 1") for w in top["projects/Harbour.md"]["why"]))
        self.assertTrue(any(w.startswith("keyword rank 1") for w in top["projects/Harbour.md"]["why"]))
        self.assertIn("meaning", top["inbox/Lonely.md"]["legs"])

    def stand_in(self, answers):
        fake = Path(self.tmp.name) / "fake-obsidian"
        fake.write_text(f"""#!{sys.executable}
import json, sys
a = " ".join(sys.argv[1:])
if "info=path" in a: print({str(self.vault)!r})
elif "PLUGIN_MISSING" in a: print("=> READY 5")
elif "NEAREST" in a: print("=> NEAREST " + json.dumps({answers["nearest"]!r}))
elif "FIRED" in a: print("=> FIRED")
elif "delete window" in a: print("=> ok")
elif "code=window." in a: print("=> " + json.dumps({answers["lookup"]!r}))
else: sys.exit(1)
""")
        fake.chmod(0o755)
        self.env.update(PRAXIS_OBSIDIAN_CLI=str(fake), PRAXIS_OBSIDIAN_ASSUME_RUNNING="1")

    def test_suggest_links_by_meaning(self):
        (self.vault / "concepts/Tide.md").write_text("---\ntype: concept\n---\n# Tide\n")
        self.stand_in({"nearest": [], "lookup": [{"path": "concepts/Tide.md", "score": 0.74},
                                                 {"path": "inbox/Lonely.md", "score": 0.7},          # a capture: not suggested
                                                 {"path": "projects/Harbour.md", "score": 0.66},
                                                 {"path": "Private/Secret.md", "score": 0.9}]})       # excluded folder
        r = self.run_c("suggest-links", "What the sea does with the shore, and sediment.")
        got = {x["path"]: x for x in r["suggestions"]}
        self.assertIs(r["meaning"], True)
        self.assertEqual(got["concepts/Tide.md"]["kind"], "meaning")
        self.assertEqual(got["concepts/Tide.md"]["wikilink"], "[[Tide]]")
        self.assertIn("close in meaning (0.74; a concept note)", got["concepts/Tide.md"]["why"])
        self.assertEqual(got["projects/Harbour.md"]["kind"], "related")               # keyword candidate, meaning added
        self.assertIn("also close in meaning (0.66; a project note)", got["projects/Harbour.md"]["why"])
        self.assertNotIn("inbox/Lonely.md", got)
        self.assertNotIn("Private/Secret.md", got)
        self.env["PRAXIS_OBSIDIAN_CLI"] = "obsidian-not-installed"                       # app closed: words and names only
        r = self.run_c("suggest-links", "What the sea does with the shore, and sediment.")
        self.assertIsInstance(r["meaning"], str)
        self.assertEqual([x["kind"] for x in r["suggestions"]], ["related"])

    def test_related_groups_by_kind(self):
        self.stand_in({"lookup": [], "nearest": [["concepts/Erosion.md", 0.81], ["projects/Harbour.md", 0.77],
                                                 ["hubs/Coastal Change.md", 0.7], ["inbox/Lonely.md", 0.6],
                                                 ["Private/Secret.md", 0.95]]})
        r = self.run_c("related", "Tide")
        self.assertEqual(r["note"], "concepts/Tide.md")
        g = r["groups"]
        self.assertEqual([x["path"] for x in g["concepts"]], ["concepts/Erosion.md", "hubs/Coastal Change.md"])
        self.assertEqual(g["concepts"][0]["linked"], "both ways")
        self.assertEqual([x["path"] for x in g["projects"]], ["projects/Harbour.md"])
        self.assertIsNone(g["projects"][0]["linked"])
        self.assertEqual([x["path"] for x in g["captures"]], ["inbox/Lonely.md"])
        self.assertNotIn("Private/Secret.md", json.dumps(g))
        self.assertEqual(len(self.run_c("related", "Tide", "--top", "1")["groups"]["concepts"]), 1)
        self.env["PRAXIS_OBSIDIAN_CLI"] = "obsidian-not-installed"
        r = self.run_c("related", "Tide")
        self.assertIn("not on PATH", r["meaning"])
        self.assertEqual(sum(map(len, r["groups"].values())), 0)

    def test_meaning_leg_starts_the_plugin_load(self):
        flag = Path(self.tmp.name) / "loaded"
        fake = Path(self.tmp.name) / "fake-obsidian"
        fake.write_text(f"""#!{sys.executable}
import json, os, sys
a = " ".join(sys.argv[1:]); flag = {str(flag)!r}
if "info=path" in a: print({str(self.vault)!r})
elif "PLUGIN_MISSING" in a: print("=> READY 3" if os.path.exists(flag) else "=> NOT_READY init")
elif "STARTED" in a:
    if os.environ.get("FAKE_LOADS") == "1": open(flag, "w").close()
    print("=> STARTED")
elif "_praxis_sc_load" in a: print("=> PENDING")
elif "FIRED" in a: print("=> FIRED")
elif "delete window" in a: print("=> ok")
elif "code=window." in a: print("=> " + json.dumps([{{"path": "inbox/Lonely.md", "score": 0.7}}]))
else: sys.exit(1)
""")
        fake.chmod(0o755)
        self.env.update(PRAXIS_OBSIDIAN_CLI=str(fake), PRAXIS_OBSIDIAN_ASSUME_RUNNING="1")
        st = self.run_c("status")
        self.assertFalse(st["semantic"]); self.assertEqual(st["semantic_state"], "init")
        t0 = time.time()
        r = self.run_c("semantic", "sediment", "--wait", "4")                   # never loads: bounded wait, clear reason
        self.assertFalse(r["available"]); self.assertIn("still loading", r["why"]); self.assertLess(time.time() - t0, 30)
        self.env["FAKE_LOADS"] = "1"
        r = subprocess.run([sys.executable, "-B", str(CONNECTOR), "semantic", "sediment", "--json"], capture_output=True, text=True, env=self.env)
        self.assertIn("loading its index", r.stderr)                               # the message while waiting
        self.assertEqual(json.loads(r.stdout)["results"][0]["path"], "inbox/Lonely.md")

    def test_read_and_never_writes_vault(self):
        before = {p: p.stat().st_mtime_ns for p in self.vault.rglob("*")}
        r = self.run_c("read", "Tide")
        self.assertEqual(r["frontmatter"]["aliases"], ["Tides", "Sea level rhythm"])
        self.assertTrue(r["text"].startswith("# Tide"))
        self.run_c("search", "erosion")
        self.assertEqual(before, {p: p.stat().st_mtime_ns for p in self.vault.rglob("*")})
        self.assertTrue((self.home / "state/knowledge-index/index.sqlite3").is_file())

    def test_suggest_links(self):
        r = self.run_c("suggest-links", "Sea level rhythm meets harbour sediment.")
        got = {x["path"]: x for x in r["suggestions"]}
        self.assertEqual(got["concepts/Tide.md"]["wikilink"], "[[Tide|Sea level rhythm]]")   # alias-aware
        self.assertEqual(got["concepts/Tide.md"]["kind"], "mention")
        self.assertEqual(got["projects/Harbour.md"]["wikilink"], "[[Harbour]]")
        self.assertTrue(all(x["why"] for x in r["suggestions"]))
        draft = Path(self.tmp.name) / "draft.md"
        draft.write_text("Erosion again, already linked: [[Erosion]].\n")
        g = {x["path"]: x for x in self.run_c("suggest-links", "--file", str(draft))["suggestions"]}
        self.assertTrue(g["concepts/Erosion.md"]["already_linked"])
        (self.vault / "inbox/Harbour.md").write_text("A second note with the same name.\n")
        g = {x["path"]: x for x in self.run_c("suggest-links", "the harbour")["suggestions"]}
        self.assertEqual(g["projects/Harbour.md"]["wikilink"], "[[projects/Harbour|harbour]]")  # ambiguous name: path

    def test_check_note(self):
        good = self.vault / "inbox/New idea.md"
        good.write_text("---\ncreated: 2026-11-21\ntags: [idea]\n---\nLinks [[Tide]] and [[Tides]].\n")
        r = self.run_c("check-note", str(good))
        self.assertTrue(r["ok"], r)
        self.assertEqual({x["via"] for x in r["links"]}, {"name", "alias"})
        bad = Path(self.tmp.name) / "draft.md"
        bad.write_text("---\ntitle: a\ntitle: b\n---\nSee [[Erosin]] and [[Qqqq Zzzz]].\n")
        r = self.run_c("check-note", str(bad))
        self.assertFalse(r["ok"])
        self.assertIn("key 'title' appears more than once", r["frontmatter"]["problems"])
        near = {x["link"]: [n["wikilink"] for n in x["nearest"]] for x in r["unresolved"]}
        self.assertEqual(near["Erosin"][0], "[[Erosion]]")
        self.assertEqual(near["Qqqq Zzzz"], [])
        bad.write_text("---\ntitle: a\nno closing line\n")
        self.assertIn("no closing", self.run_c("check-note", str(bad))["frontmatter"]["problems"][0])

    def test_recent(self):
        old = time.time() - 30 * 86400
        for p in self.vault.rglob("*.md"):
            os.utime(p, (old, old))
        (self.vault / "inbox/Fresh.md").write_text("A new idea with no links.\n")
        p = self.vault / "concepts/Erosion.md"
        os.utime(p, (time.time(), time.time()))
        r = self.run_c("recent", "--days", "3")
        got = {x["path"]: x for x in r["notes"]}
        self.assertEqual(set(got), {"inbox/Fresh.md", "concepts/Erosion.md"})
        self.assertTrue(got["inbox/Fresh.md"]["unlinked"])
        self.assertEqual(r["unlinked"], 1)
        self.assertGreater(got["concepts/Erosion.md"]["links_in"], 0)

    def test_read_only_mode(self):
        r = subprocess.run([sys.executable, "-B", str(CONNECTOR), "find", "x", "--read-only", "--json"], capture_output=True, text=True, env=self.env)
        self.assertEqual(r.returncode, 1)
        self.assertIn("no index", json.loads(r.stdout)["error"])            # nothing built yet: a clear message
        self.run_c("status")                                                # builds the index
        idx = self.home / "state/knowledge-index"
        draft = Path(self.tmp.name) / "draft.md"
        draft.write_text("See [[Tide]].\n")
        (self.vault / "inbox/Later.md").write_text("Written after the index was built.\n")
        before = sorted((p.name, p.stat().st_mtime_ns) for p in idx.iterdir())
        os.chmod(idx / "index.sqlite3", 0o444); os.chmod(idx, 0o555)
        try:
            cmds = [["status"], ["find", "erosion"], ["links", "Tide"], ["neighbours", "Tide"],
                    ["read", "Tide"], ["search", "erosion"], ["suggest-links", "Erosion"],
                    ["check-note", str(draft)], ["recent", "--days", "3"], ["audit"]]
            for c in cmds:
                out = self.run_c(*c, "--read-only")
                self.assertTrue(out["index_read_only"]["read_only"], c)
            self.assertEqual(self.run_c("status", "--read-only")["notes"], 5)          # Later.md not seen: no refresh
            self.assertNotIn("warning", self.run_c("audit", "--read-only")["index_read_only"])
        finally:
            os.chmod(idx, 0o755); os.chmod(idx / "index.sqlite3", 0o644)
        self.assertEqual(before, sorted((p.name, p.stat().st_mtime_ns) for p in idx.iterdir()))   # nothing written
        s = self.run_c("status")                                            # without the flag: refreshes as before
        self.assertEqual((s["notes"], s["this_update"]["changed"]), (6, 1))
        self.assertNotIn("index_read_only", s)

    def test_archive_excluded_but_readable_by_path(self):
        arch = "hubs/_archive/Before triage/Harbour.md"
        (self.vault / arch).parent.mkdir(parents=True)
        (self.vault / arch).write_text("# Harbour snapshot\n\nOld erosion snapshot. [[Tide]]\n")
        self.assertNotIn(arch, [x["path"] for x in self.run_c("find", "snapshot")["results"]])
        self.assertNotIn(arch, [x["path"] for x in self.run_c("search", "erosion snapshot")["results"]])
        self.assertNotIn(arch, [x["path"] for x in self.run_c("suggest-links", "harbour snapshot")["suggestions"]])
        self.assertEqual(self.run_c("read", "Harbour")["note"], "projects/Harbour.md")   # by name: the live note
        r = self.run_c("read", arch)                                                       # by path: still readable
        self.assertEqual((r["note"], r.get("excluded")), (arch, True))
        self.assertTrue(r["text"].startswith("# Harbour snapshot"))
        self.assertTrue(self.run_c("read", arch.removesuffix(".md"))["excluded"])
        (self.vault / "inbox/Points back.md").write_text("See [[hubs/_archive/Before triage/Harbour]].\n")
        self.assertNotIn("hubs/_archive/Before triage/Harbour", [u["target"] for u in self.run_c("audit")["unresolved"]])  # resolves, as in the app
        r = subprocess.run([sys.executable, "-B", str(CONNECTOR), "read", "../outside", "--json"], capture_output=True, text=True, env=self.env)
        self.assertEqual(r.returncode, 1)                                                  # nothing outside the vault

    def test_setup_on_and_off(self):
        (self.home / "praxis.yaml").write_text(f"home: {self.home}\nhandles:\n  state: {self.home}/state\n")
        (self.home / "tools.yaml").write_text("tools:\n  mail.read:\n    effect: read\n    status: verified\n")
        r = subprocess.run([sys.executable, "-B", str(CONNECTOR), "setup", "--vault", str(self.vault)], capture_output=True, text=True, env=self.env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("notes: 6", r.stdout)                        # no exclusion now: Private/Secret.md counts
        tools = (self.home / "tools.yaml").read_text()
        self.assertEqual(tools.count("knowledge."), 9)
        self.assertIn("mail.read", tools)
        self.assertIn("knowledge:", (self.home / "praxis.yaml").read_text())
        subprocess.run([sys.executable, "-B", str(CONNECTOR), "setup", "--vault", str(self.vault)], capture_output=True, env=self.env)
        self.assertEqual((self.home / "tools.yaml").read_text().count("knowledge."), 9)   # idempotent
        subprocess.run([sys.executable, "-B", str(CONNECTOR), "setup", "--off"], capture_output=True, env=self.env)
        self.assertNotIn("knowledge", (self.home / "tools.yaml").read_text() + (self.home / "praxis.yaml").read_text())
        self.assertIn("mail.read", (self.home / "tools.yaml").read_text())


class FakeEmbeddings(BaseHTTPRequestHandler):
    """An OpenAI-compatible /embeddings stand-in: a note's vector counts a few topic words, so nearness is predictable."""
    WORDS = ["erosion", "harbour", "tide", "coast", "lonely"]

    DELAY, REJECT, MODE = 0.0, None, None   # seconds per request; a word refused with HTTP 400; a malformed answer

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        time.sleep(self.DELAY)
        if self.REJECT and any(self.REJECT in t.lower() for t in body["input"]):
            self.send_response(400); self.end_headers(); return
        if isinstance(self.MODE, int):                                        # 401, 429: not a refusal of the note
            self.send_response(self.MODE); self.end_headers(); return
        data = [{"index": i, "embedding": [t.lower().count(w) + 0.01 for w in self.WORDS]} for i, t in enumerate(body["input"])]
        if self.MODE == "dup":
            data = [dict(x, index=0) for x in data] + ([] if len(data) > 1 else [dict(data[0])])
        elif self.MODE == "range":
            data = [dict(x, index=x["index"] + 11) for x in data]
        elif self.MODE == "dims":
            data = [dict(x, embedding=x["embedding"] + [1.0]) for x in data]
        elif self.MODE == "nan":
            data = [dict(x, embedding=[float("nan")] * len(self.WORDS)) for x in data]
        elif self.MODE == "zero":
            data = [dict(x, embedding=[0.0] * len(self.WORDS)) for x in data]
        elif self.MODE == "overflow":                                         # finite in JSON, infinite as a 32-bit float
            data = [dict(x, embedding=[1e39] + [1.0] * (len(self.WORDS) - 1)) for x in data]
        elif self.MODE == "cancel":                                           # a note's two pieces point opposite ways
            data = [dict(x, embedding=[1.0 if x["index"] % 2 == 0 else -1.0] + [0.0] * (len(self.WORDS) - 1))
                    if len(data) == 2 else x for x in data]
        out = json.dumps({"data": data}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers()
        self.wfile.write(out)

    def log_message(self, *a):
        pass


class OwnEmbeddingsTest(unittest.TestCase):
    run_c = ConnectorTest.run_c

    def setUp(self):
        ConnectorTest.setUp(self)
        self.server = HTTPServer(("127.0.0.1", 0), FakeEmbeddings)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_port}/v1"
        with open(self.home / "praxis.yaml", "a") as f:
            f.write(f'knowledge_embeddings:\n  url: "{self.url}"\n  model: "fake-embed"\n')

    def tearDown(self):
        FakeEmbeddings.DELAY, FakeEmbeddings.REJECT, FakeEmbeddings.MODE = 0.0, None, None
        if self.server:
            self.server.shutdown(); self.server.server_close()
        ConnectorTest.tearDown(self)

    def test_embed_semantic_related_without_the_app(self):
        e = self.run_c("embed")
        self.assertEqual((e["embedded"], e["waiting"]), (5, 0))                 # the five indexed notes, not Private/
        s = self.run_c("semantic", "harbour sediment")
        self.assertTrue(s["available"])
        self.assertEqual(s["results"][0]["path"], "projects/Harbour.md")
        st = self.run_c("status")
        self.assertEqual(st["meaning_engine"], "own")
        self.assertTrue(st["semantic"])
        self.assertEqual(st["embeddings"]["notes_without_vector"], 0)
        r = self.run_c("search", "lonely")
        self.assertEqual(r["meaning"], True)
        self.assertIn("meaning", r["results"][0]["legs"])
        self.assertEqual(self.run_c("embed")["embedded"], 0)                       # nothing changed, nothing re-embedded

    def test_changed_and_removed_notes(self):
        self.run_c("embed")
        (self.vault / "inbox/Lonely.md").unlink()
        p = self.vault / "projects/Harbour.md"
        p.write_text("# Harbour\n\nNow about tide only.\n")
        os.utime(p, (time.time() + 5, time.time() + 5))
        e = self.run_c("embed")
        self.assertEqual((e["embedded"], e["removed"]), (1, 1))
        self.assertNotIn("inbox/Lonely.md", {x["path"] for x in self.run_c("semantic", "lonely")["results"]})

    def test_server_down_and_read_only(self):
        self.run_c("embed")
        self.server.shutdown(); self.server.server_close(); self.server = None
        s = self.run_c("semantic", "harbour")
        self.assertFalse(s["available"])
        self.assertIn("did not answer", s["why"])
        ro = self.run_c("related", "Harbour", "--read-only")                       # stored vectors need no server
        self.assertEqual(ro["meaning"], True)

    def index_file(self):
        return next((self.home / "state" / "knowledge-index").glob("index.sqlite3"))

    def test_inline_refresh_picks_up_an_edit(self):
        self.run_c("embed")
        p = self.vault / "inbox/Lonely.md"
        p.write_text("Now this note is all about harbour harbour harbour.\n")
        os.utime(p, (time.time() + 5, time.time() + 5))
        s = self.run_c("semantic", "harbour")                                       # no `embed` in between
        self.assertEqual(s["index"]["embedded"], 1)
        self.assertIn("inbox/Lonely.md", [x["path"] for x in s["results"][:2]])

    def test_model_change_and_read_only_writes_nothing(self):
        self.run_c("embed")
        y = self.home / "praxis.yaml"
        y.write_text(y.read_text().replace("fake-embed", "other-embed"))
        before = self.index_file().read_bytes()
        s = self.run_c("semantic", "harbour", "--read-only")
        self.assertFalse(s["available"])
        self.assertIn("only 0 of 5 notes", s["why"])
        self.assertEqual(self.index_file().read_bytes(), before)                     # read-only: byte for byte

    def test_index_from_before_the_vectors_table(self):
        self.run_c("status")
        import sqlite3
        db = sqlite3.connect(self.index_file()); db.execute("DROP TABLE vecs"); db.commit(); db.close()
        s = self.run_c("semantic", "harbour", "--read-only")
        self.assertFalse(s["available"])
        self.assertEqual(self.run_c("embed")["embedded"], 5)                          # a normal open adds the table

    def test_a_refused_note_is_skipped_not_fatal(self):
        FakeEmbeddings.REJECT = "lonely"
        e = self.run_c("embed")
        self.assertEqual((e["embedded"], e["failed"]), (4, ["inbox/Lonely.md"]))
        s = self.run_c("semantic", "harbour")
        self.assertEqual(s.get("index", {}).get("failed", []), [])                     # a search does not retry it
        self.assertFalse(s["available"])                                              # 4 of 5 is under nine in ten
        self.assertIn("only 4 of 5 notes have a current vector for fake-embed (1 refused by the server)", s["why"])
        FakeEmbeddings.REJECT = None                                                  # e.g. the model is now pulled
        self.assertEqual(self.run_c("embed")["embedded"], 1)                          # `embed` retries refused notes
        self.assertTrue(self.run_c("semantic", "harbour")["available"])

    def test_embed_does_not_lock_the_index(self):
        self.run_c("status")
        FakeEmbeddings.DELAY = 0.5
        bg = subprocess.Popen([sys.executable, "-B", str(CONNECTOR), "embed", "--json"], env=self.env,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        time.sleep(0.8)
        (self.vault / "inbox/New.md").write_text("A new note while embedding runs.\n")   # forces an index write
        r = subprocess.run([sys.executable, "-B", str(CONNECTOR), "find", "embedding", "--json"], env=self.env,
                           capture_output=True, text=True, timeout=30)
        bg.communicate(timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["results"][0]["path"], "inbox/New.md")

    def run_fail(self, *args):
        r = subprocess.run([sys.executable, "-B", str(CONNECTOR), *args, "--json"], capture_output=True, text=True, env=self.env)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        return json.loads(r.stdout)["error"]

    def test_another_embedding_space_is_never_compared(self):
        self.run_c("embed")
        y = self.home / "praxis.yaml"
        y.write_text(y.read_text() + '  doc_prefix: "passage: "\n')                  # same model name, other space
        s = self.run_c("semantic", "harbour", "--read-only")
        self.assertFalse(s["available"])
        self.assertIn("only 0 of 5 notes have a current vector", s["why"])
        self.assertEqual(self.run_c("embed")["embedded"], 5)                          # everything is embedded again
        other = HTTPServer(("127.0.0.1", 0), FakeEmbeddings)                          # same model, another server
        threading.Thread(target=other.serve_forever, daemon=True).start()
        try:
            y.write_text(y.read_text().replace(self.url, f"http://127.0.0.1:{other.server_port}/v1"))
            self.assertEqual(self.run_c("embed")["embedded"], 5)
        finally:
            other.shutdown(); other.server_close()

    def test_malformed_answers_are_never_stored_or_scored(self):
        for mode in ("dup", "range", "nan", "zero", "overflow", 401, 429):
            FakeEmbeddings.MODE = mode
            err = self.run_fail("embed")
            self.assertIn("embedding server", err, mode)
            self.assertFalse(self.run_c("semantic", "harbour")["available"], mode)
            self.assertEqual(self.run_c("status")["embeddings"]["vectors"], 0, mode)   # 401/429 are not "refused" notes
        FakeEmbeddings.MODE = None
        self.assertEqual(self.run_c("embed")["embedded"], 5)

    def test_a_different_dimension_stops_the_run(self):
        self.run_c("embed")
        p = self.vault / "projects/Harbour.md"
        p.write_text("# Harbour\n\nChanged.\n")
        os.utime(p, (time.time() + 5, time.time() + 5))
        FakeEmbeddings.MODE = "dims"
        self.assertIn("dimensions", self.run_fail("embed"))
        self.assertNotIn("projects/Harbour.md", {x["path"] for x in self.run_c("related", "Tide", "--read-only")
                                                  .get("groups", {}).get("projects", [])})

    def test_removed_excluded_or_changed_notes_are_never_returned(self):
        self.run_c("embed")
        (self.vault / "inbox/Lonely.md").unlink()
        self.run_c("find", "x")                                                      # the index drops the note; no embed
        y = self.home / "praxis.yaml"
        y.write_text(y.read_text().replace("knowledge_exclude: [Private,", "knowledge_exclude: [Private, projects,"))
        self.run_c("find", "x")                                                      # projects/ now excluded
        r = self.run_c("semantic", "lonely harbour", "--read-only")
        self.assertEqual(r["index"]["vectors"], 3)
        self.assertEqual(r["index"]["notes"], 3)
        paths = {x["path"] for x in r["results"]}
        self.assertNotIn("inbox/Lonely.md", paths)
        self.assertNotIn("projects/Harbour.md", paths)
        p = self.vault / "concepts/Erosion.md"
        p.write_text("# Erosion\n\nRewritten.\n")
        os.utime(p, (time.time() + 5, time.time() + 5))
        self.run_c("find", "x")                                                      # changed, not re-embedded
        r = self.run_c("semantic", "erosion", "--read-only")
        self.assertFalse(r["available"])                                             # 2 of 3 current: under nine in ten
        self.assertIn("only 2 of 3", r["why"])

    def test_pieces_that_cancel_are_skipped_not_stored_as_zero(self):
        (self.vault / "inbox/Long.md").write_text("harbour " * 1000)              # 8,000 characters: two pieces
        FakeEmbeddings.MODE = "cancel"
        e = self.run_c("embed")
        self.assertEqual((e["embedded"], e["failed"]), (5, ["inbox/Long.md"]))       # the control notes embed normally
        self.assertEqual(self.run_c("status")["embeddings"]["vectors"], 5)            # no zero vector was stored
        r = self.run_c("semantic", "harbour", "--read-only")
        self.assertFalse(r["available"])                                              # 5 of 6 is under nine in ten
        self.assertIn("only 5 of 6 notes have a current vector for fake-embed (1 refused by the server)", r["why"])

    def test_a_damaged_stored_vector_is_never_scored(self):
        self.run_c("embed")
        import sqlite3
        from array import array
        db = sqlite3.connect(self.index_file())
        db.execute("UPDATE vecs SET vec=? WHERE path='projects/Harbour.md'", (array("f", [float("nan")] * 5).tobytes(),))
        db.execute("UPDATE vecs SET vec=? WHERE path='inbox/Lonely.md'", (array("f", [0.0] * 5).tobytes(),))
        db.commit(); db.close()
        r = self.run_c("semantic", "harbour lonely", "--read-only")
        self.assertFalse(r["available"])                                              # only the 3 sound vectors count
        self.assertIn("only 3 of 5 notes have a current vector", r["why"])
        self.assertEqual(self.run_c("status", "--read-only")["embeddings"]["vectors"], 3)


if __name__ == "__main__":
    unittest.main()
