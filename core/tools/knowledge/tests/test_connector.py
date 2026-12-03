"""Tests for the knowledge connector on a small made-up notes folder, with the Obsidian extension's app leg mapped.
python3 -m unittest discover core/tools/knowledge/tests"""
import json, os, subprocess, sys, tempfile, threading, time, unicodedata, unittest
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
        # The Obsidian extension is connected (knowledge.app mapped), so the app leg is asked; the app is closed: no
        # command-line tool answers. Without knowledge.app the app is never asked (tests/test_knowledge_core.py).
        (self.home / "tools.yaml").write_text('tools:\n  knowledge.app:\n    effect: read\n    implementation: "x"\n    status: fixed-untested\n')
        self.env = {**os.environ, "PRAXIS_HOME": str(self.home), "PRAXIS_OBSIDIAN_CLI": "obsidian-not-installed"}

    def tearDown(self):
        self.tmp.cleanup()

    def run_s(self, *args):
        r = subprocess.run([sys.executable, "-B", str(CONNECTOR), *args], capture_output=True, text=True, env=self.env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr); return r.stdout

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
        self.assertIn("notes: 6", self.run_s("status"))              # no exclusion now: Private/Secret.md counts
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


# Note names in both Unicode forms. A file name can be decomposed (NFD) or composed (NFC); the file system opens either
# spelling, but a string comparison does not see them as equal. Made-up titles in several scripts (Latin, Greek,
# Cyrillic); every word of each has a letter whose two forms differ (FormsDifferTest), so no word matches by itself.
# Every path the connector returns is the file's spelling on disk, unchanged; whatever compares, keys or deduplicates
# notes compares the composed forms.
D = lambda s: unicodedata.normalize("NFD", s)
C = lambda s: unicodedata.normalize("NFC", s)
SEA, WAVE, KEEP, OLD, GONE = "Écume côtière", "Ήχος κύματος", "Мой ёжик", "Lời nhắn cũ", "Ztracená poznámka"
NEW, ROOT = "Güzel düşünce", "Κουτί σημειώσεων"
SEA_P = "concepts/" + D(SEA) + ".md"            # decomposed on disk
WAVE_P = "columns/" + C(WAVE) + ".md"           # composed on disk
OLD_P = D(KEEP) + "/" + D(OLD) + ".md"          # decomposed on disk, in an excluded folder
FORMS = {
    SEA_P: f"---\ntype: concept\n---\n# {D(SEA)}\n\nkelp drift. See [[{D(WAVE)}]] and [[{D(GONE)}]].\n",
    WAVE_P: f"# {C(WAVE)}\n\nharbour swell. See [[{C(SEA)}]], [[{C(GONE)}]] and [[Tide]].\n",
    OLD_P: f"# {D(OLD)}\n\nold kelp.\n",
}


class FormsDifferTest(unittest.TestCase):
    def test_every_word_of_every_made_up_name_has_two_different_forms(self):
        for name in (SEA, WAVE, KEEP, OLD, GONE, NEW, ROOT):
            for word in name.split():                     # else a word the same in both forms would match by itself
                self.assertNotEqual(D(word), C(word), name)


class NoteNameFormsTest(unittest.TestCase):
    run_c = ConnectorTest.run_c
    stand_in = ConnectorTest.stand_in

    def setUp(self):
        ConnectorTest.setUp(self)
        for rel, text in FORMS.items():
            p = self.vault / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
        for rel in FORMS:                       # the fixture's spellings, as the folders list them
            parts, cur = rel.split("/"), self.vault
            for part in parts:
                if part not in os.listdir(cur):
                    self.skipTest(f"this file system does not keep the spelling of {part!r}; the fixture cannot be made")
                cur = cur / part
        self.exclude(C(KEEP))
        self.disk = {f"{os.path.relpath(d, self.vault)}/{n}".replace(os.sep, "/").removeprefix("./")
                     for d, _, ns in os.walk(self.vault) for n in ns}

    def exclude(self, pattern):
        y = self.home / "praxis.yaml"
        t = y.read_text(encoding="utf-8")
        start = t.index("knowledge_exclude:")
        end = t.index("\n", start)
        y.write_text(t[:start] + f'knowledge_exclude: [Private, _archive, "*/_archive", "{pattern}"]' + t[end:], encoding="utf-8")

    def assertOnDisk(self, paths):
        paths = list(paths)
        self.assertTrue(paths)
        for p in paths:
            self.assertIn(p, self.disk, f"{p!r} is not a spelling on disk")

    def test_the_fixture_holds_both_forms(self):
        self.assertNotEqual(SEA_P, C(SEA_P)); self.assertEqual(WAVE_P, C(WAVE_P)); self.assertNotEqual(OLD_P, C(OLD_P))
        self.assertTrue({SEA_P, WAVE_P, OLD_P} <= self.disk)

    def test_find_either_form(self):
        for title, path in ((SEA, SEA_P), (WAVE, WAVE_P)):
            for q in (C(title), D(title)):
                r = self.run_c("find", q)["results"]
                self.assertEqual(r[0]["path"], path, q)
                self.assertIn("title", r[0]["matched"], q)       # the title comparison sees the two forms as one
                self.assertOnDisk(x["path"] for x in r)

    def test_links_either_form(self):
        for name in (C(SEA), D(SEA), C(SEA_P), SEA_P, C(SEA_P)[:-3]):
            r = self.run_c("links", name)
            self.assertEqual(r["note"], SEA_P, name)
            self.assertIn(WAVE_P, [x["path"] for x in r["outgoing"]])          # a link written in the other form
            self.assertEqual([x["path"] for x in r["backlinks"]], [WAVE_P])
        for name in (C(WAVE), D(WAVE), D(WAVE_P)):
            r = self.run_c("links", name)
            self.assertEqual(r["note"], WAVE_P, name)
            self.assertIn(SEA_P, [x["path"] for x in r["outgoing"]])
            self.assertEqual([x["path"] for x in r["backlinks"]], [SEA_P])
            self.assertOnDisk([r["note"]] + [x["path"] for x in r["outgoing"] + r["backlinks"]])

    def test_a_link_into_an_excluded_folder_names_the_disk_spelling(self):
        (self.vault / "inbox/Points back.md").write_text(f"See [[{C(OLD)}]].\n", encoding="utf-8")
        r = self.run_c("links", "Points back")
        self.assertEqual([(x["path"], x["via"]) for x in r["outgoing"]], [(OLD_P, "excluded")])
        self.assertEqual(r["unresolved"], [])

    def test_neighbours_either_form(self):
        for name in (C(SEA), D(SEA)):
            r = self.run_c("neighbours", name)
            self.assertEqual(r["note"], SEA_P)
            self.assertEqual({(x["path"], x["via"]) for x in r["neighbours"]}, {(WAVE_P, SEA_P)})
            r = self.run_c("neighbours", name, "--depth", "2")
            self.assertOnDisk(x["path"] for x in r["neighbours"])

    def test_search_seed_either_form(self):
        for seed in (C(SEA), D(SEA)):
            r = self.run_c("search", "harbour", "--seed", seed)
            self.assertEqual(r["seeds"], [SEA_P])
            top = {x["path"]: x for x in r["results"]}
            self.assertIn("links", top[WAVE_P]["legs"])
            self.assertOnDisk(top)

    def test_semantic_and_search_with_the_app_answering_in_either_form(self):
        for form in (C, D):
            self.stand_in({"nearest": [], "lookup": [{"path": form(SEA_P), "score": 0.8}, {"path": form(WAVE_P), "score": 0.7},
                                                     {"path": form(OLD_P), "score": 0.9}]})        # excluded: never returned
            r = self.run_c("semantic", "drift")
            self.assertEqual([x["path"] for x in r["results"]], [SEA_P, WAVE_P], form)
            r = self.run_c("search", "kelp")                    # keyword finds the note; meaning names it in `form`
            top = {x["path"]: x for x in r["results"]}
            self.assertLessEqual({"keyword", "meaning"}, set(top[SEA_P]["legs"]), form)
            self.assertOnDisk(top)
            self.assertEqual(len([p for p in top if C(p) == C(SEA_P)]), 1)          # one note, one entry

    def test_related_either_form(self):
        for form in (C, D):
            self.stand_in({"lookup": [], "nearest": [[form(WAVE_P), 0.8], ["concepts/Tide.md", 0.5]]})
            for name in (C(SEA), D(SEA)):
                r = self.run_c("related", name)
                self.assertEqual(r["note"], SEA_P)
                self.assertEqual(r["groups"]["columns"], [{"path": WAVE_P, "score": 0.8, "kind": "column", "linked": "both ways"}])

    def test_read_either_form(self):
        for name in (C(SEA), D(SEA), C(SEA_P), SEA_P):
            r = self.run_c("read", name)
            self.assertEqual(r["note"], SEA_P, name)
            self.assertTrue(r["text"].startswith("# "))
        for name in (OLD_P, C(OLD_P), C(OLD_P)[:-3], OLD_P[:-3]):              # an excluded note, by its path
            r = self.run_c("read", name)
            self.assertEqual((r["note"], r.get("excluded")), (OLD_P, True), name)

    def test_exclusion_pattern_in_either_form(self):
        for pattern in (C(KEEP), D(KEEP)):
            self.exclude(pattern)
            self.assertNotIn(OLD_P, [x["path"] for x in self.run_c("find", "old kelp")["results"]], pattern)
            self.assertEqual(self.run_c("status")["notes"], 7, pattern)
            self.assertNotIn(OLD_P, self.run_c("audit")["orphans"], pattern)

    def test_audit_counts_a_missing_note_named_in_both_forms_once(self):
        a = self.run_c("audit")
        gone = [x for x in a["unresolved"] if C(x["target"]) == C(GONE)]
        self.assertEqual(len(gone), 1)
        self.assertEqual((gone[0]["count"], gone[0]["from"]), (2, sorted([SEA_P, WAVE_P])))
        self.assertOnDisk(a["orphans"] + a["dead_ends"])

    def test_suggest_links_either_form(self):
        for name in (C(SEA), D(SEA)):
            got = {x["path"]: x for x in self.run_c("suggest-links", f"Again on {name} today.")["suggestions"]}
            self.assertEqual(got[SEA_P]["kind"], "mention", name)
            self.assertOnDisk(got)
        draft = Path(self.tmp.name) / "draft.md"
        draft.write_text(f"Linked: [[{D(SEA)}]]. And {C(SEA)} again.\n", encoding="utf-8")
        got = {x["path"]: x for x in self.run_c("suggest-links", "--file", str(draft))["suggestions"]}
        self.assertTrue(got[SEA_P]["already_linked"])
        for spelling in (SEA_P, C(SEA_P)):                     # the draft is the note itself, named in either form
            got = {x["path"] for x in self.run_c("suggest-links", "--file", str(self.vault / spelling))["suggestions"]}
            self.assertNotIn(SEA_P, got, spelling)

    def test_two_notes_whose_titles_differ_only_in_form_are_one_title(self):
        twin = "inbox/" + C(SEA) + ".md"
        (self.vault / twin).write_text("A second note of the same title.\n", encoding="utf-8")
        got = {x["path"]: x for x in self.run_c("suggest-links", f"About {D(SEA)}.")["suggestions"]}
        self.assertEqual(got[SEA_P]["wikilink"], f"[[{SEA_P[:-3]}|{C(SEA)}]]")    # ambiguous: the path is needed
        r = self.run_c("links", D(SEA))
        self.assertEqual({r["note"], *r["also_named"]}, {SEA_P, twin})

    def test_check_note_either_form(self):
        note = self.vault / "inbox" / (D(NEW) + ".md")
        note.write_text(f"Links [[{C(SEA)}]] and [[{D(WAVE)}]].\n", encoding="utf-8")
        for spelling in (note, self.vault / "inbox" / (C(NEW) + ".md")):
            r = self.run_c("check-note", str(spelling))
            self.assertTrue(r["ok"], r)
            self.assertEqual([x["path"] for x in r["links"]], [SEA_P, WAVE_P])

    def test_recent_names_the_disk_spelling(self):
        r = self.run_c("recent", "--days", "1")
        paths = [x["path"] for x in r["notes"]]
        self.assertIn(SEA_P, paths); self.assertIn(WAVE_P, paths)
        self.assertOnDisk(paths)

    def test_own_vectors_name_the_disk_spelling(self):
        server = HTTPServer(("127.0.0.1", 0), FakeEmbeddings)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with open(self.home / "praxis.yaml", "a", encoding="utf-8") as f:
                f.write(f'knowledge_embeddings:\n  url: "http://127.0.0.1:{server.server_port}/v1"\n  model: "fake-embed"\n')
            FakeEmbeddings.REJECT = "kelp"
            self.assertEqual(self.run_c("embed")["failed"], [SEA_P])
            FakeEmbeddings.REJECT = None
            self.assertEqual(self.run_c("embed")["embedded"], 1)
            self.assertOnDisk(x["path"] for x in self.run_c("semantic", "harbour")["results"])
            for name in (C(SEA), D(SEA)):
                r = self.run_c("related", name)
                self.assertEqual((r["note"], r["meaning"]), (SEA_P, True))
        finally:
            FakeEmbeddings.REJECT = None
            server.shutdown(); server.server_close()

    def test_the_earlier_entry_answers_the_same(self):
        old = Path(__file__).resolve().parents[4] / "extensions/obsidian/connector.py"
        for name in (C(SEA), D(SEA)):
            r = subprocess.run([sys.executable, "-B", str(old), "links", name, "--json"], capture_output=True, text=True,
                               encoding="utf-8", env=self.env)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(json.loads(r.stdout)["note"], SEA_P)


# Round two. (1) An index built by the base keeps what the base computed: the first refresh at this version must
# bring every persisted value to what a fresh index holds. The base index is built by the base's own connector,
# kept byte for byte as a fixture (its git blob id is checked below); its helpers (praxis_home.py, connections.py,
# adapters/plainfile.py) are this tree's, unchanged since the base. (2) A path is related to the store's root in
# equivalent forms: a root decomposed or composed, configured directly, in the other form, or through a link.
FIXTURES = Path(__file__).resolve().parent / "fixtures"
BASE_BLOB = "307af468b4db70840c8d830a8218b06265d1ab5c"     # core/tools/knowledge/connector.py at d6b93ad
TREE_ROOT = Path(__file__).resolve().parents[4]


def base_tree(where: Path) -> Path:
    """A tree holding the base connector and this tree's unchanged helpers; returns the base connector's path."""
    import hashlib
    data = (FIXTURES / "connector-d6b93ad.py").read_bytes()
    assert hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest() == BASE_BLOB, "the base fixture is not the base"
    con = where / "core/tools/knowledge/connector.py"
    con.parent.mkdir(parents=True)
    con.write_bytes(data)
    for rel in ("core/tools/praxis_home.py", "core/tools/connections.py", "adapters/plainfile.py"):
        (where / rel).parent.mkdir(parents=True, exist_ok=True)
        (where / rel).write_bytes((TREE_ROOT / rel).read_bytes())
    return con


def index_rows(db_path: Path) -> dict:
    """Every value the index persists about the notes (not its timestamps), in a comparable form."""
    import sqlite3
    db = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        return {
            "files": sorted(db.execute("SELECT path, mtime, size, note, title, aliases, headings, fm FROM files")),
            "links": sorted(db.execute("SELECT src, raw, kind, line, style, dst, how FROM links"), key=repr),
            "fts": sorted(db.execute("SELECT f.path, t.title, t.aliases, t.headings, t.body FROM fts t JOIN files f ON f.id = t.rowid")),
            "meta": sorted(db.execute("SELECT k, v FROM meta WHERE k IN ('vault', 'schema', 'exclude')")),
        }
    finally:
        db.close()


def repro_home(path: Path, vault: Path) -> Path:
    path.mkdir()
    (path / "praxis.yaml").write_text(f"home: {path}\nhandles:\n  state: {path}/state\n  knowledge: {json.dumps(str(vault), ensure_ascii=False)}\n"
                                      "knowledge_exclude: [Excluded]\n", encoding="utf-8")
    (path / "tools.yaml").write_text("tools: {}\n", encoding="utf-8")
    return path


def run_at(connector: Path, home: Path, *args, extra=None):
    env = {**os.environ, "PRAXIS_HOME": str(home), "PRAXIS_OBSIDIAN_CLI": "obsidian-not-installed", **(extra or {})}
    r = subprocess.run([sys.executable, "-B", str(connector), *args, "--json"], env=env, capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise AssertionError((args, r.returncode, r.stdout, r.stderr))
    return json.loads(r.stdout)


class ReviewerCasesTest(unittest.TestCase):
    """The reviewer's two reproductions at 682961c, as tests."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_existing_index_preserves_excluded_disk_spelling_after_upgrade(self):
        vault = self.root / "vault"
        (vault / "Excluded").mkdir(parents=True)
        disk_path = "Excluded/" + D("Café") + ".md"
        (vault / disk_path).write_text("Old note.\n", encoding="utf-8")
        (vault / "Anchor.md").write_text("See [[Excluded/Café]].\n", encoding="utf-8")
        self.assertIn(D("Café") + ".md", os.listdir(vault / "Excluded"))
        home = repro_home(self.root / "home", vault)
        base = base_tree(self.root / "base")
        self.assertEqual(run_at(base, home, "links", "Anchor")["outgoing"][0]["path"], C(disk_path))   # what the base stored
        status = run_at(CONNECTOR, home, "status")["this_update"]
        after = run_at(CONNECTOR, home, "links", "Anchor")["outgoing"][0]["path"]
        fresh = run_at(CONNECTOR, repro_home(self.root / "fresh-home", vault), "links", "Anchor")["outgoing"][0]["path"]
        self.assertEqual(fresh, disk_path)
        self.assertEqual(status["changed"], 0)
        self.assertEqual(after, disk_path)

    def test_self_exclusion_with_alternate_unicode_vault_root(self):
        vault = self.root / D("Café vault")
        (vault / "concepts").mkdir(parents=True)
        note = "concepts/Harbour.md"
        (vault / note).write_text("# Harbour\n\nHarbour sediment.\n", encoding="utf-8")
        alternate = self.root / C("Café vault")
        if not vault.samefile(alternate):
            self.skipTest("this file system does not open a name by its other Unicode form")
        link = self.root / "vault-link"
        link.symlink_to(vault, target_is_directory=True)
        home = repro_home(self.root / "home", link)
        for where in (vault, link, alternate):
            got = run_at(CONNECTOR, home, "suggest-links", "--file", str(where / note))["suggestions"]
            self.assertNotIn(note, [r["path"] for r in got], where)


class OneRefreshAfterTheBaseTest(unittest.TestCase):
    """(1) as a class: whatever the base persisted, one refresh at this version holds what a fresh index holds."""
    run_c = ConnectorTest.run_c

    def setUp(self):
        NoteNameFormsTest.setUp(self)
        (self.vault / "inbox/Points back.md").write_text(f"See [[{C(OLD)}]] and [[{D(KEEP)}/{C(OLD)}]].\n", encoding="utf-8")
        self.base = base_tree(Path(self.tmp.name) / "base")

    exclude = NoteNameFormsTest.exclude

    def tearDown(self):
        self.tmp.cleanup()

    def index(self, home):
        return home / "state/knowledge-index/index.sqlite3"

    def test_one_refresh_brings_a_base_index_to_a_fresh_one(self):
        for pattern in (C(KEEP), D(KEEP)):
            self.exclude(pattern)
            shutil_rm(self.home / "state")
            run_at(self.base, self.home, "audit")                                      # the base builds the index
            base_rows = index_rows(self.index(self.home))
            st = run_at(CONNECTOR, self.home, "status")["this_update"]                  # one ordinary refresh, no edit
            upgraded = index_rows(self.index(self.home))
            fresh_home = Path(self.tmp.name) / f"fresh-{len(pattern)}"
            fresh_home.mkdir()
            (fresh_home / "praxis.yaml").write_text((self.home / "praxis.yaml").read_text(encoding="utf-8").replace(str(self.home), str(fresh_home)), encoding="utf-8")
            (fresh_home / "tools.yaml").write_text((self.home / "tools.yaml").read_text(encoding="utf-8"), encoding="utf-8")
            run_at(CONNECTOR, fresh_home, "audit")
            fresh = index_rows(self.index(fresh_home))
            self.assertEqual(upgraded, fresh, pattern)
            self.assertNotEqual(base_rows["links"], fresh["links"], pattern)          # the base did store something else
            again = run_at(CONNECTOR, self.home, "status")["this_update"]               # the second refresh does nothing
            self.assertEqual((again["changed"], again["removed"], again.get("links_resolved_again", 0)), (0, 0, 0), st)


def shutil_rm(p: Path):
    import shutil
    shutil.rmtree(p, ignore_errors=False) if p.exists() else None


def name_of(form):
    return "decomposed" if form is D else "composed"


class RootInEitherFormTest(unittest.TestCase):
    """(2) as a class: a non-ASCII root, decomposed and composed, configured directly, in its other form and through
    a link; every point that relates a path to the root (containment, relative path, equality) gives one answer."""
    run_c = ConnectorTest.run_c

    def make(self, form, configured):
        self.tmp = tempfile.TemporaryDirectory(); base = Path(self.tmp.name).resolve()
        self.real = base / form(ROOT)
        other = base / ({C: D, D: C}[form])(ROOT)
        for rel, text in {"concepts/Harbour.md": "# Harbour\n\nHarbour sediment and tide.\n",
                          "columns/Tide.md": "# Tide\n\nWhat the moon pulls.\n",
                          "Private/Old.md": "# Old\n\nHarbour once.\n"}.items():
            (self.real / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.real / rel).write_text(text, encoding="utf-8")
        if not self.real.samefile(other):
            self.skipTest("this file system does not open a name by its other Unicode form")
        link = base / "notes-link"
        link.symlink_to(self.real, target_is_directory=True)
        self.spellings = {"disk": self.real, "other": other, "link": link}
        self.home = base / "home"; self.home.mkdir()
        (self.home / "praxis.yaml").write_text(f'home: {self.home}\nhandles:\n  state: {self.home}/state\n'
                                               f'  knowledge: {json.dumps(str(self.spellings[configured]), ensure_ascii=False)}\n'
                                               'knowledge_exclude: [Private]\n', encoding="utf-8")
        (self.home / "tools.yaml").write_text("tools: {}\n", encoding="utf-8")
        self.env = {**os.environ, "PRAXIS_HOME": str(self.home), "PRAXIS_OBSIDIAN_CLI": "obsidian-not-installed"}

    def cases(self):
        for form in (D, C):
            for configured in ("disk", "other", "link"):
                yield form, configured

    def test_suggest_links_never_suggests_the_draft_itself(self):
        for form, configured in self.cases():
            self.make(form, configured)
            try:
                for name, where in self.spellings.items():
                    got = self.run_c("suggest-links", "--file", str(where / "concepts/Harbour.md"))["suggestions"]
                    self.assertNotIn("concepts/Harbour.md", [x["path"] for x in got], (name_of(form), configured, name))
            finally:
                self.tmp.cleanup()

    def test_check_note_is_in_the_store_and_resolves_relative_links(self):
        for form, configured in self.cases():
            self.make(form, configured)
            try:
                (self.real / "concepts/Harbour.md").write_text("# Harbour\n\nSee [the tide](../columns/Tide.md).\n", encoding="utf-8")
                for name, where in self.spellings.items():
                    r = self.run_c("check-note", str(where / "concepts/Harbour.md"))
                    self.assertTrue(r["in_vault"], (name_of(form), configured, name))
                    self.assertEqual([x["path"] for x in r["links"]], ["columns/Tide.md"], (name_of(form), configured, name))
            finally:
                self.tmp.cleanup()

    def test_an_excluded_note_is_read_by_its_path(self):
        for form, configured in self.cases():
            self.make(form, configured)
            try:
                r = self.run_c("read", "Private/Old.md")
                self.assertEqual((r["note"], r.get("excluded")), ("Private/Old.md", True), (name_of(form), configured))
            finally:
                self.tmp.cleanup()

    def test_the_root_in_its_other_form_is_the_same_store(self):
        for form in (D, C):
            self.make(form, "disk")
            try:
                self.run_c("status")
                y = self.home / "praxis.yaml"
                y.write_text(y.read_text(encoding="utf-8").replace(json.dumps(str(self.real), ensure_ascii=False),
                                                                   json.dumps(str(self.spellings["other"]), ensure_ascii=False)), encoding="utf-8")
                self.assertNotIn("warning", self.run_c("audit", "--read-only")["index_read_only"], name_of(form))   # not "another vault"
                self.assertEqual(self.run_c("status")["this_update"]["changed"], 0, name_of(form))                  # no rebuild
            finally:
                self.tmp.cleanup()

    def test_setup_writes_the_folder_under_home_with_a_tilde(self):
        for form in (D, C):
            self.make(form, "disk")
            try:
                inner = self.real / "vault"; inner.mkdir()
                env = {**self.env, "HOME": str(self.spellings["other"])}                       # HOME in the other form
                (self.home / "praxis.yaml").write_text(f"home: {self.home}\nhandles:\n  state: {self.home}/state\n", encoding="utf-8")
                r = subprocess.run([sys.executable, "-B", str(CONNECTOR), "setup", "--folder", str(inner)], capture_output=True, text=True,
                                   encoding="utf-8", env=env)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn('  knowledge: "~/vault"', (self.home / "praxis.yaml").read_text(encoding="utf-8"), name_of(form))
            finally:
                self.tmp.cleanup()

    def test_the_app_answering_with_the_root_in_its_other_form_is_this_store(self):
        for form in (D, C):
            self.make(form, "disk")
            try:
                (self.home / "tools.yaml").write_text('tools:\n  knowledge.app:\n    effect: read\n    implementation: "x"\n    status: fixed-untested\n')
                fake = Path(self.tmp.name) / "fake-obsidian"
                fake.write_text(f"#!{sys.executable}\nimport sys\na = ' '.join(sys.argv[1:])\n"
                                f"if 'info=path' in a: print({str(self.spellings['other'])!r})\n"
                                "elif 'PLUGIN_MISSING' in a: print('=> READY 3')\nelse: sys.exit(1)\n", encoding="utf-8")
                fake.chmod(0o755)
                self.env.update(PRAXIS_OBSIDIAN_CLI=str(fake), PRAXIS_OBSIDIAN_ASSUME_RUNNING="1")
                self.assertTrue(self.run_c("status")["vault_open"], name_of(form))
            finally:
                self.tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
