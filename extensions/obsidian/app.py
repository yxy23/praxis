"""The Obsidian extension's one leg in the knowledge connector (core/tools/knowledge/connector.py): search by meaning
through the Obsidian app's Smart Connections index, asked through the app's command-line tool, and only while the app
is already running with the notes folder open. The connector loads this file only when the home's tools.yaml maps
`knowledge.app` (`px connect obsidian`); without it, search by meaning is the connector's own vectors
(`knowledge_embeddings`) or not available, and the app is never asked. Standard library only."""
from __future__ import annotations

import json, os, shutil, subprocess, sys, time, uuid
from pathlib import Path

CLI = os.environ.get("PRAXIS_OBSIDIAN_CLI", "obsidian")


def run_cli(name: str, *args, timeout=10) -> str | None:
    try:
        r = subprocess.run([CLI, f"vault={name}", *args], capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None
    out = r.stdout.strip()
    if r.returncode != 0 or not out:
        return None
    return out[3:].strip() if out.startswith("=> ") else out


def app_running() -> bool:
    if os.environ.get("PRAXIS_OBSIDIAN_ASSUME_RUNNING") == "1":  # tests with a stand-in command-line tool
        return True
    try:
        if sys.platform == "win32":
            r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Obsidian.exe"], capture_output=True, text=True, timeout=5)
            return "Obsidian.exe" in r.stdout
        return subprocess.run(["pgrep", "-i", "-x", "obsidian"], capture_output=True, timeout=5).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def same_folder(a, b) -> bool:
    """The same folder on disk, however each is spelled (the other Unicode form, a link); an answer that names no
    folder there is not this one."""
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


def app_state(root: Path) -> dict:
    """Ask the app only when it is already running, so that nothing here starts it."""
    st = {"app_running": app_running(), "cli": shutil.which(CLI), "cli_answers": False, "vault_open": False,
          "semantic": False, "semantic_why": ""}
    if not st["cli"]:
        st["semantic_why"] = f"the Obsidian command-line tool ({CLI}) is not on PATH"
    elif not st["app_running"]:
        st["semantic_why"] = "the Obsidian app is not running"
    else:
        got = run_cli(root.name, "vault", "info=path", timeout=5)
        st["cli_answers"] = got is not None
        st["vault_open"] = bool(got) and same_folder(os.path.expanduser(got), root)
        if not st["vault_open"]:
            st["semantic_why"] = "the app is running but does not answer for this vault (open the vault in Obsidian)"
        else:
            code = ('code={const p=app.plugins.plugins["smart-connections"]; '
                    'const s=p?.env?.smart_sources; s && p?.env?.lookup_lists && p.env.state === "loaded" ? "READY " + (s.items ? Object.keys(s.items).length : -1) '
                    ': p ? "NOT_READY " + (p.env?.state || "none") : "PLUGIN_MISSING"}')
            probe = run_cli(root.name, "eval", code) or run_cli(root.name, "eval", code)  # the app now and then misses one call
            if probe and probe.startswith("READY"):
                st["semantic_entries"] = int(probe.split()[1])
                st["semantic"] = st["semantic_entries"] != 0
                st["semantic_why"] = "" if st["semantic"] else "the Smart Connections index is empty; rebuild it in Obsidian"
            elif probe and probe.startswith("NOT_READY"):
                st["semantic_state"] = probe.split()[-1]
                st["semantic_loadable"] = st["semantic_state"] in ("init", "loading")
                st["semantic_why"] = (f"Smart Connections has not finished loading its index (state: {st['semantic_state']}); "
                                      "`semantic` starts the plugin's own load and waits for it")
            elif probe == "PLUGIN_MISSING":
                st["semantic_why"] = "the Smart Connections plugin is not installed or not enabled"
            else:
                st["semantic_why"] = "the app did not answer the plugin probe"
    return st


FIRE = ("(()=>{{const q={q};const top={top};const env=app.plugins.plugins['smart-connections'].env;window.{v}='PENDING';"
        "let pr;if(env.lookup_lists?.new_item){{const l=env.lookup_lists.new_item({{query:q}});"
        "pr=l.get_results({{query:q,results_collection_key:{coll},limit:top}});}}"
        "else if(env.smart_sources?.lookup){{pr=env.smart_sources.lookup({{hypotheticals:[q],filter:{{limit:top}}}});}}"
        "else{{window.{v}='ERROR: no supported Smart Connections lookup';return 'ERROR';}}"
        "Promise.resolve(pr).then(r=>{{window.{v}=JSON.stringify(r.slice(0,top).map(x=>({{path:x.item?.path||x.item?.key||x.path,score:x.score}})))}})"
        ".catch(e=>{{window.{v}='ERROR: '+e.message}});return 'FIRED';}})()")


LOAD = ("(()=>{const e=app.plugins.plugins['smart-connections'].env;if(e.state!=='init')return 'ALREADY '+e.state;"
        "window._praxis_sc_load='PENDING';Promise.resolve(e.before_load()).then(c=>c===false?'SKIPPED':e.load())"
        ".then(()=>{window._praxis_sc_load='DONE'}).catch(err=>{window._praxis_sc_load='ERROR: '+err.message});return 'STARTED'})()")


def ensure_loaded(root: Path, st: dict, wait: int) -> dict:
    """Start Smart Connections' own environment load when it sits in `init`, then wait up to `wait` seconds."""
    if st["semantic"] or not st.get("semantic_loadable"):
        return st
    started = run_cli(root.name, "eval", "code=" + LOAD) or ""
    t0 = time.time()
    print(f"Smart Connections is loading its index ({started.lower() or 'no answer'}); waiting up to {wait} s",
          file=sys.stderr)
    while time.time() - t0 < wait:
        time.sleep(3)
        err = run_cli(root.name, "eval", "code=String(window._praxis_sc_load||'')") or ""
        if err.startswith("ERROR"):
            return {**st, "semantic_why": f"Smart Connections failed to load its index: {err[7:]}"}
        st = app_state(root)
        if st["semantic"] or not st.get("semantic_loadable"):
            return st
        print(f"  still loading ({int(time.time() - t0)} s)", file=sys.stderr)
    return {**st, "semantic_why": f"Smart Connections was still loading its index after {wait} s; try again shortly"}


def semantic(root: Path, query: str, top: int, st: dict | None = None, wait: int = 180, notes: bool = False) -> dict:
    """Sections nearest the query by meaning, or whole notes with notes=True (one vector per note, one hit per note)."""
    st = ensure_loaded(root, st or app_state(root), wait)
    if not st["semantic"]:
        return {"available": False, "why": st["semantic_why"], "results": []}
    v = "_praxis_sem_" + uuid.uuid4().hex[:8]
    t0 = time.time()
    coll = "'smart_sources'" if notes else "env.smart_blocks?'smart_blocks':'smart_sources'"
    if run_cli(root.name, "eval", "code=" + FIRE.format(q=json.dumps(query), top=int(top), v=v, coll=coll)) != "FIRED":
        return {"available": False, "why": "the lookup could not be started", "results": []}
    while time.time() - t0 < 10:
        got = run_cli(root.name, "eval", f"code=window.{v}")
        if got and got != "PENDING":
            run_cli(root.name, "eval", f"code=(()=>{{delete window.{v};return 'ok'}})()")
            if got.startswith("ERROR"):
                return {"available": False, "why": got, "results": []}
            res = []
            for x in json.loads(got):
                p = str(x.get("path") or "")
                note, _, section = p.partition("#")
                res.append({"path": note, "section": section, "score": round(float(x.get("score") or 0), 4)})
            return {"available": True, "seconds": round(time.time() - t0, 2), "results": res}
        time.sleep(0.3)
    return {"available": False, "why": "the lookup was still pending after 10 seconds", "results": []}


NEAREST = ("(()=>{{const e=app.plugins.plugins['smart-connections'].env;const P={p};"
           "const s=e.smart_sources.get(P)||e.smart_sources.get(P.normalize('NFC'))||e.smart_sources.get(P.normalize('NFD'));"
           "if(!s)return 'NO_SOURCE';const v=s.vec;if(!v)return 'NO_VECTOR';const r=[];"
           "for(const x of Object.values(e.smart_sources.items)){{const w=x.vec;if(!w||x.key===s.key||w.length!==v.length)continue;"
           "let d=0,a=0,b=0;for(let i=0;i<v.length;i++){{d+=v[i]*w[i];a+=v[i]*v[i];b+=w[i]*w[i]}}r.push([x.key,d/Math.sqrt(a*b)])}}"
           "r.sort((m,n)=>n[1]-m[1]);return 'NEAREST '+JSON.stringify(r.slice(0,{top}))}})()")


def nearest(root: Path, path: str, top: int, wait: int = 180) -> dict:
    """Notes nearest one note by meaning: the cosine of Smart Connections' stored note vectors, computed in the app.
    Reads the vectors only; nothing is embedded, queued or saved."""
    st = ensure_loaded(root, app_state(root), wait)
    if not st["semantic"]:
        return {"available": False, "why": st["semantic_why"], "results": []}
    got = run_cli(root.name, "eval", "code=" + NEAREST.format(p=json.dumps(path), top=int(top)), timeout=30) or ""
    if got in ("NO_SOURCE", "NO_VECTOR"):
        return {"available": False, "why": f"Smart Connections has no vector for {path} yet (new, excluded there, or not embedded)",
                "results": []}
    if not got.startswith("NEAREST "):
        return {"available": False, "why": "the app did not answer the nearest-notes lookup", "results": []}
    return {"available": True, "results": [{"path": p, "score": round(float(x), 4)} for p, x in json.loads(got[8:])]}
