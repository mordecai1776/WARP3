# WARP2/warp2/research/carried.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/research/carried.py
#  Used by   : warp2/ask/taking.py (at the known point where what was asked
#              for is taken, each pass).
#  Uses      : warp2/research/look.py (MOST_CONFIDENCE — the same confidence a
#              found source gets), warp2/util.py (atomic_write_bytes, now_iso,
#              sha256_hex); stdlib json, pathlib.
#  Description:
#    Research brought in from outside the warp — by Claude or a person — put
#    into the KG in the same shape the warp's own research leaves: a finding
#    (kind, question, summary, found_at), each source with its fields and
#    "supports" the finding, each method as a concept the finding derives.
#    One JSON file per batch in state/research_inbox/; a file beside it says
#    it was carried in, so nothing is stated twice. Findings stay "not known"
#    until the models' review passes them, like every finding.
#  User intention (Andrew, 2026-10-01): "store the research in the kg for
#    later". (2026-09-23) "research should look up papers and put findings
#    into the KG; look for what methods caused improvement". The fact lane
#    keeps one writer: the loop.
# ============================================================================
"""Research from outside the warp, carried into the KG in the warp's own shape."""
from __future__ import annotations

import json
from pathlib import Path

from warp2.util import atomic_write_bytes, now_iso, sha256_hex

INBOX = "research_inbox"
FIELDS = ("title", "authors", "published", "venue", "provider", "source_type")


def waiting(state) -> list:
    """Intention: the inbox files not yet carried in, oldest first."""
    home = Path(state) / INBOX
    if not home.is_dir():
        return []
    return sorted(p for p in home.glob("*.json") if not p.with_suffix(".carried").exists())


def _finding(store, item: dict, confidence: int) -> str:
    """Intention: one finding and its sources and methods, stated the way look._record states the warp's own."""
    question = str(item.get("question") or "")
    finding = f"finding:{sha256_hex(('carried:' + question).encode('utf-8'))[:16]}"
    store.assert_fact(finding, "has", attr="kind", value="finding")
    store.assert_fact(finding, "has", attr="question", value=question)
    store.assert_fact(finding, "has", attr="found_at", value=now_iso())
    if item.get("summary"):
        store.assert_fact(finding, "has", attr="summary", value=str(item["summary"]))
    if item.get("caused"):
        store.assert_fact(finding, "has", attr="caused", value=str(item["caused"]))
    for method in item.get("methods", []):
        cid = f"concept:{sha256_hex(str(method['name']).encode('utf-8'))[:16]}"
        store.assert_fact(cid, "has", attr="kind", value="concept")
        store.assert_fact(cid, "has", attr="name", value=str(method["name"]))
        store.assert_fact(cid, "has", attr="definition", value=str(method.get("definition", "")))
        store.assert_fact(finding, "derives", cid)
    for source in item.get("sources", []):
        url = str(source.get("url") or "")
        if not url:
            continue
        for key in FIELDS:
            if source.get(key):
                store.assert_fact(url, "has", attr=key, value=str(source[key]))
        store.assert_fact(url, "supports", finding, confidence=confidence)
    return finding


def carry_in(store, state) -> list:
    """Every waiting inbox file carried into the store; returns the findings stated.

    Intention: a file that cannot be read is marked with why, not retried for
    ever and not allowed to stop the pass.
    """
    from warp2.research.look import MOST_CONFIDENCE
    stated = []
    for path in waiting(state):
        try:
            batch = json.loads(path.read_text(encoding="utf-8"))
            made = [_finding(store, item, int(MOST_CONFIDENCE)) for item in batch.get("findings", [])]
            note = {"carried_at": now_iso(), "findings": made}
            stated.extend(made)
        except Exception as exc:                 # one bad file must never stop a pass
            note = {"carried_at": now_iso(), "refused": repr(exc)[:200]}
        atomic_write_bytes(path.with_suffix(".carried"), json.dumps(note).encode("utf-8"))
    return stated
