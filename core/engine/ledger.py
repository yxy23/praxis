"""Hash-chained, append-only ledger in the on-disk format of the research trace of Praxis 4.

An independent verifier of that format (a module with verify()) can be supplied to check.py.
Carried over unchanged in behaviour: canonical bytes, record hash, previous_hash chaining, sequence, schema 1,
RESEARCH-TRACE.jsonl, RESEARCH-TRACE.head.json, per-entry turn.json and response copies, verify().
New here: `entry()`, which turns one of our engine events into a ledger entry with the same fields as a
`research_turn`, and `append()`, the locked append that checks the chain first, as `record_turn` does.
"""
from __future__ import annotations

import fcntl, hashlib, json, os, re, tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, Optional

SCHEMA_VERSION = 1
LEDGER_NAME = "RESEARCH-TRACE.jsonl"
HEAD_NAME = "RESEARCH-TRACE.head.json"
LOCK_NAME = ".RESEARCH-TRACE.lock"
ZERO_HASH = "0" * 64


class TraceError(RuntimeError):
    """The trace could not be extended without compromising its evidence."""


@dataclass(frozen=True)
class Integrity:
    ok: bool
    entries: int
    head_hash: str
    errors: tuple[str, ...] = ()


# ---- carried over from the earlier format --------------------------------------------------------------------
def ledger_path(root: Path) -> Path: return Path(root) / LEDGER_NAME
def head_path(root: Path) -> Path: return Path(root) / HEAD_NAME


def _canonical_bytes(value: Dict[str, Any]) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _pretty(value: Dict[str, Any]) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n"


def _sha256_bytes(value: bytes) -> str: return hashlib.sha256(value).hexdigest()
def _sha256_text(value: str) -> str: return _sha256_bytes(value.encode("utf-8"))


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _sync_directory(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _record_hash(record: Dict[str, Any]) -> str:
    body = dict(record)
    body.pop("record_hash", None)
    return _sha256_bytes(_canonical_bytes(body))


def _atomic_write(path: Path, text: str) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text); handle.flush(); os.fsync(handle.fileno())
        os.replace(temporary, path)
        _sync_directory(path.parent)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


def _write_once(path: Path, text: str) -> None:
    path = Path(path)
    if path.exists():
        if path.read_text(encoding="utf-8", errors="strict") != text:
            raise TraceError(f"immutable trace artifact changed: {path}")
        return
    _atomic_write(path, text)


def _load_json(path: Path) -> Dict[str, Any]:
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def _load_ledger_unlocked(path: Path) -> list[Dict[str, Any]]:
    if not path.exists():
        return []
    records = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError as exc:
            raise TraceError(f"invalid ledger JSON at line {number}: {exc}") from exc
        if not isinstance(value, dict):
            raise TraceError(f"ledger line {number} is not an object")
        records.append(value)
    return records


def _validate_chain(records: Iterable[Dict[str, Any]]) -> Integrity:
    errors = []
    previous = ZERO_HASH
    count = 0
    for count, record in enumerate(records, 1):
        if record.get("schema_version") != SCHEMA_VERSION:
            errors.append(f"entry {count}: unsupported schema {record.get('schema_version')!r}")
        if record.get("sequence") != count:
            errors.append(f"entry {count}: sequence is {record.get('sequence')!r}")
        if record.get("previous_hash") != previous:
            errors.append(f"entry {count}: previous hash does not match")
        actual = _record_hash(record)
        if record.get("record_hash") != actual:
            errors.append(f"entry {count}: record hash does not match")
        previous = str(record.get("record_hash") or actual)
    return Integrity(not errors, count, previous if count else ZERO_HASH, tuple(errors))


def _checkpoint_value(path: Path, integrity: Integrity) -> Dict[str, Any]:
    ledger = ledger_path(path)
    return {"schema_version": SCHEMA_VERSION, "entries": integrity.entries, "head_hash": integrity.head_hash,
            "ledger_sha256": _sha256_file(ledger) if ledger.is_file() else _sha256_text("")}


def _write_checkpoint(root: Path, integrity: Integrity) -> None:
    _atomic_write(head_path(root), _pretty(_checkpoint_value(root, integrity)))


def _checkpoint_errors(root: Path, integrity: Integrity) -> list[str]:
    ledger, checkpoint = ledger_path(root), head_path(root)
    if not ledger.exists() and not checkpoint.exists() and integrity.entries == 0:
        return []
    if not checkpoint.is_file():
        return [f"{HEAD_NAME} is missing"]
    value, expected = _load_json(checkpoint), _checkpoint_value(root, integrity)
    return [f"head checkpoint {key} does not match"
            for key in ("schema_version", "entries", "head_hash", "ledger_sha256") if value.get(key) != expected.get(key)]


def _write_copies(root: Path, record: Dict[str, Any]) -> None:
    request_dir = Path(root) / str(record["request_id"])
    for response in record.get("responses") or []:
        body, relative = str(response.get("body") or ""), response.get("response_path")
        if body and relative:
            _write_once(Path(root) / str(relative), body)
    _write_once(request_dir / "turn.json", _pretty(record))
    _sync_directory(root)


def _copy_errors(root: Path, records: Iterable[Dict[str, Any]], *, allow_missing: bool = False) -> list[str]:
    errors = []
    for record in records:
        request_id = str(record.get("request_id") or "unknown")
        copies = [(root / request_id / "turn.json", _pretty(record))]
        copies.extend((root / str(r["response_path"]), str(r.get("body") or ""))
                      for r in record.get("responses") or [] if r.get("response_path"))
        for path, expected in copies:
            if allow_missing and not path.exists():
                continue
            if not path.is_file() or path.read_bytes() != expected.encode("utf-8"):
                errors.append(f"immutable trace artifact missing or changed: {path}")
    return errors


def _append_unlocked(path: Path, records: list[Dict[str, Any]], entry: Dict[str, Any]) -> Dict[str, Any]:
    previous = records[-1]["record_hash"] if records else ZERO_HASH
    record = {"schema_version": SCHEMA_VERSION, "sequence": len(records) + 1, "previous_hash": previous, **entry}
    record["record_hash"] = _record_hash(record)
    _write_copies(path.parent, record)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":")))
        handle.write("\n"); handle.flush(); os.fsync(handle.fileno())
    records.append(record)
    return record


def verify(root: Path, *, check_copies: bool = True) -> Integrity:
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    with (root / LOCK_NAME).open("a+") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_SH)
        try:
            records = _load_ledger_unlocked(ledger_path(root))
            integrity = _validate_chain(records)
            errors = list(integrity.errors) + _checkpoint_errors(root, integrity)
            if check_copies:
                errors.extend(_copy_errors(root, records))
            return Integrity(not errors, integrity.entries, integrity.head_hash, tuple(errors))
        finally:
            fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


# ---- new: our step records become ledger entries ------------------------------------------------------------
_DECISION = re.compile(r"(?mi)^\s*Decision:\s*(.+?)\s*$")


def _file_evidence(root: Path, label: str, path: Optional[Path]) -> Dict[str, Any]:
    if path is None:
        return {}
    path = Path(path)
    return {label: {"path": os.path.relpath(path, root), "exists_at_capture": path.is_file(),
                    "sha256": _sha256_file(path) if path.is_file() else None}}


def entry(root: Path, *, kind: str, run_id: str, title: str, prompt: str, lifecycle: str,
          seat: str = "", provider: str = "", model: str = "", body: str = "", step: str = "",
          launch: Optional[Path] = None, record: Optional[Path] = None, decision_text: str = "",
          decision_note: str = "", contract: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """One engine event (plan, replan, step, review, checkpoint, decision, lesson, run) as a research_turn-shaped entry."""
    count = len(_load_ledger_unlocked(ledger_path(root))) + 1
    request_id = f"{kind}-{count:03d}" + (f"-{step}" if step else "")
    responses = []
    if body or contract:  # an execution without an answer (unknown, failed) still records its id and reason
        slug = re.sub(r"[^a-z0-9]+", "-", (seat or "agent").casefold()).strip("-") or "agent"
        responses.append({"seat": seat, "unit_id": step or kind, "status": lifecycle, "provider": provider,
                          "model": model, "effort": "", "fallback": None, "contract": contract or {},
                          "body": body, "body_sha256": _sha256_text(body),
                          "response_path": f"{request_id}/{slug}-response.md" if body else None, "artifacts": []})
    decisions = [{"id": f"D-{request_id}-{n:02d}", "text": m.group(1).strip(), "supersedes": [],
                  "note": decision_note} for n, m in enumerate(_DECISION.finditer(decision_text), 1)]
    return {"entry_type": kind, "request_id": request_id,
            "recorded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "project": {"title": title, "note": str(Path(root).resolve())}, "target": "shared",
            "prompt": prompt, "prompt_sha256": _sha256_text(prompt), "lifecycle": lifecycle, "run_id": run_id,
            "responses": responses, "artifacts": [], "decisions": decisions, "open_questions": [],
            "resolutions": [],
            "evidence": {**_file_evidence(root, "launch", launch), **_file_evidence(root, "record", record)}}


def _locked_append(root: Path, make_value: Any) -> Dict[str, Any]:
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    with (root / LOCK_NAME).open("a+") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        try:
            _recover_unlocked(root)
            records = _load_ledger_unlocked(ledger_path(root))
            value = make_value()
            previous = records[-1]["record_hash"] if records else ZERO_HASH
            record = {**value, "schema_version": SCHEMA_VERSION, "sequence": len(records) + 1,
                      "previous_hash": previous}
            record["record_hash"] = _record_hash(record)
            if any(r.get("request_id") == record.get("request_id") for r in records):
                raise TraceError("request_id already recorded")
            receipt = {"schema_version": 1, "before": _checkpoint_value(root, _validate_chain(records)),
                       "before_size": ledger_path(root).stat().st_size if ledger_path(root).exists() else 0,
                       "record": record}
            receipt["receipt_sha256"] = _sha256_bytes(_canonical_bytes(receipt))
            _write_once(root / PENDING_NAME, _pretty(receipt))
            record = _append_unlocked(ledger_path(root), records, record)
            _write_checkpoint(root, _validate_chain(records))
            _finish_receipt(root, receipt)
            return record
        finally:
            fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


def append(root: Path, value: Dict[str, Any]) -> Dict[str, Any]:
    """Append with an exclusive lock and a durable, single-record recovery receipt."""
    return _locked_append(root, lambda: value)


def log(root: Path, **kwargs: Any) -> Dict[str, Any]:
    # Sequence-derived request IDs must be allocated under the same lock as the append.
    return _locked_append(root, lambda: entry(Path(root), **kwargs))


# ---- new: recovery from a kill inside append() ----------------------------------------------------------------
RECOVERY_NAME = "RESEARCH-TRACE.recovery.jsonl"
PENDING_NAME = ".RESEARCH-TRACE.pending.json"
TRANSACTIONS_NAME = ".RESEARCH-TRACE.transactions"


def _finish_receipt(root: Path, receipt: Dict[str, Any]) -> None:
    archive = root / TRANSACTIONS_NAME
    archive.mkdir(exist_ok=True)
    _write_once(archive / (receipt["receipt_sha256"] + ".json"), _pretty(receipt))
    (root / PENDING_NAME).unlink()
    _sync_directory(root)


def _recover_unlocked(root: Path) -> Optional[Dict[str, Any]]:
    """Roll forward exactly one journaled append; never infer permission from a valid chain alone.

    Receipts are local crash evidence, not signatures against an attacker controlling all trace files.
    A partial JSONL line, changed copy, unrelated head or unjournaled extension is refused without rewriting it.
    """
    root = Path(root)
    ledger = ledger_path(root)
    records = _load_ledger_unlocked(ledger)
    integrity = _validate_chain(records)
    pending = root / PENDING_NAME
    if not pending.exists():
        problems = [*integrity.errors, *_checkpoint_errors(root, integrity), *_copy_errors(root, records)]
        if problems:
            raise TraceError("ledger integrity failed (no pending receipt): " + "; ".join(problems))
        return None
    receipt = _load_json(pending)
    proof = dict(receipt)
    digest = proof.pop("receipt_sha256", None)
    if (set(proof) != {"schema_version", "before", "before_size", "record"}
            or proof.get("schema_version") != 1 or digest != _sha256_bytes(_canonical_bytes(proof))):
        raise TraceError("invalid pending append receipt")
    before, size, record = proof["before"], proof["before_size"], proof["record"]
    if (not isinstance(before, dict) or not isinstance(record, dict) or type(size) is not int or size < 0
            or type(before.get("entries")) is not int or before["entries"] < 0):
        raise TraceError("invalid pending append receipt fields")
    raw = ledger.read_bytes() if ledger.exists() else b""
    prefix, suffix = raw[:size], raw[size:]
    n = before["entries"]
    base_records = records[:n]
    base = _validate_chain(base_records)
    expected_before = {"schema_version": SCHEMA_VERSION, "entries": base.entries,
                       "head_hash": base.head_hash, "ledger_sha256": _sha256_bytes(prefix)}
    line = _canonical_bytes(record) + b"\n"
    after_records = [*base_records, record]
    final = _validate_chain(after_records)
    after = {"schema_version": SCHEMA_VERSION, "entries": final.entries,
             "head_hash": final.head_hash, "ledger_sha256": _sha256_bytes(prefix + line)}
    head = _load_json(head_path(root)) if head_path(root).exists() else None
    problems = [*base.errors, *final.errors, *_copy_errors(root, base_records)]
    if (len(prefix) != size or not base.ok or base.entries != n or before != expected_before
            or (prefix and not prefix.endswith(b"\n")) or suffix not in (b"", line)
            or len(records) != n + bool(suffix) or (head is not None and head not in (before, after))
            or any(r.get("request_id") == record.get("request_id") for r in base_records)):
        problems.append("pending receipt does not match exact ledger prefix, append or checkpoint")
    problems.extend(_copy_errors(root, [record], allow_missing=not suffix))
    audit = root / RECOVERY_NAME
    notes = _load_ledger_unlocked(audit)
    if problems:
        raise TraceError("cannot recover append: " + "; ".join(problems))
    if not suffix:
        _append_unlocked(ledger, base_records, record)
    _write_checkpoint(root, final)
    note = {"receipt_sha256": digest, "head_hash": final.head_hash, "rebuilt_entries": final.entries}
    if not any(item == note for item in notes):
        with audit.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(note, sort_keys=True) + "\n")
            fh.flush(); os.fsync(fh.fileno())
    _finish_receipt(root, receipt)
    return note


def recover(root: Path) -> Optional[Dict[str, Any]]:
    root = Path(root)
    if not root.is_dir():
        return None
    with (root / LOCK_NAME).open("a+") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        try:
            return _recover_unlocked(root)
        finally:
            fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
