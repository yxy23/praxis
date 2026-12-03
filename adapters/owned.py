"""Whether a generated file is still the builder's own, decided by its whole bytes, never by a marker inside it.

A builder that writes a file it may later replace or remove seals it: the file's last line is a comment holding the
sha256 of every byte before that line (`seal`). The file is the builder's own when that line is there and the hash
matches (`sealed`), or when its bytes equal a generation the builder can reproduce exactly (`ours`: the text it
would write now, or what an earlier release wrote for the same inputs). A file with a marker but other bytes (a
generated file someone edited, a user's file that quotes the marker, a generation from inputs that changed) is not
the builder's: it is named and left as it is. A marker alone is never evidence. Standard library only."""
import hashlib, re

SEAL = re.compile(r"(?:<!--|#) praxis sha256 ([0-9a-f]{64})(?: -->)?\n\Z")


def seal(text, comment="html"):
    """`text` (ending with a newline) with its seal line appended."""
    if not text.endswith("\n"): text += "\n"
    h = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return text + (f"<!-- praxis sha256 {h} -->\n" if comment == "html" else f"# praxis sha256 {h}\n")


def sealed(text):
    """True when the last line is a seal and it is the hash of everything before it."""
    if text is None: return False
    m = SEAL.search(text)
    return bool(m) and hashlib.sha256(text[:m.start()].encode("utf-8")).hexdigest() == m.group(1)


def ours(text, *generations):
    """The file's text is the builder's own: sealed, or exactly one of the generations it can reproduce."""
    return text is not None and (sealed(text) or any(text == g for g in generations if g is not None))
