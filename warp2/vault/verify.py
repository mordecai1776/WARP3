# WARP2/warp2/vault/verify.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/vault/verify.py
#  Used by   : run by hand against the real vault; later, an automated action.
#  Uses      : warp2/vault/reader.py; stdlib time.
#  Description:
#    The deep verify. Decompresses and re-hashes every stored object, and
#    checks that every captured file's chunks are all present. Bounded by time
#    and resumable by cursor, so a 24 GB vault can actually be finished.
#  User intention (Andrew):
#    WARP's own notes list "deep vault verify receipt" as never having been run
#    locally. That mattered less when the vault was a backup. It captured
#    THE_LOOM's 640,860 files and 126 GB and then the originals were deleted,
#    so it is now the only copy — and an unverified only copy is a belief, not
#    a backup. This is the file that turns it into a fact.
#  Two rules it follows:
#    It never stops at the first failure. You want the full extent of any
#    damage, not the first symptom.
#    It never writes to the vault. Verification that can alter what it checks
#    is not verification.
# ============================================================================
from __future__ import annotations

import time


def object_plan(vault, after: str = "") -> dict:
    """How much there is to check, and how much is already behind the cursor.

    Intention: a job measured in hours needs to be able to say where it is.
    """
    total = vault.db.execute("SELECT COUNT(*) FROM objects").fetchone()[0]
    done = vault.db.execute(
        "SELECT COUNT(*) FROM objects WHERE sha256 <= ?", (after,)).fetchone()[0] if after else 0
    stored = vault.db.execute("SELECT COALESCE(SUM(compressed_bytes),0) FROM objects").fetchone()[0]
    original = vault.db.execute("SELECT COALESCE(SUM(original_bytes),0) FROM objects").fetchone()[0]
    return {"objects": total, "checked_before": done,
            "stored_bytes": stored, "original_bytes": original}


def verify_objects(vault, after: str = "", seconds: float = 20.0,
                   batch: int = 64) -> dict:
    """Decompress and re-hash every stored object, a bite at a time.

    Intention: the objects are ordered by digest, so the cursor is stable and a
    run picks up exactly where the last one stopped — no work repeated, none
    skipped. Each object is read through the reader, which checks the header's
    magic, digest and both sizes against the index row, so one call here is a
    complete check of that object rather than a decompression that happened not
    to raise.
    """
    report = {"checked": 0, "ok": 0, "failed": [], "bytes": 0,
              "cursor": after, "done": False, "seconds": 0.0}
    started = time.monotonic()
    cursor = after
    while True:
        rows = vault.db.execute(
            "SELECT sha256, original_bytes FROM objects WHERE sha256 > ?"
            " ORDER BY sha256 LIMIT ?", (cursor, int(batch))).fetchall()
        if not rows:
            report["done"] = True
            break
        for row in rows:
            sha = row["sha256"]
            report["checked"] += 1
            try:
                raw = vault.object(sha)
                report["ok"] += 1
                report["bytes"] += len(raw)
            except Exception as exc:
                # Intention: recorded, and the walk continues. The first broken
                # object is the least interesting fact about a damaged archive.
                report["failed"].append({"sha256": sha, "error": str(exc)[:200]})
            cursor = sha
        report["cursor"] = cursor
        if time.monotonic() - started >= seconds:
            break
    report["seconds"] = round(time.monotonic() - started, 2)
    return report


def verify_references(vault, root: str, after: str = "", seconds: float = 20.0,
                      batch: int = 500) -> dict:
    """Check that every captured file's chunks are actually in the index.

    Intention: object verification proves that what is stored is intact. It
    says nothing about whether a file's chunk list points at objects that
    exist. A file referencing a missing object is a hole that the object walk
    cannot see, because the missing object is not there to be walked.
    """
    report = {"files": 0, "chunks": 0, "missing": [], "cursor": after,
              "done": False, "seconds": 0.0}
    started = time.monotonic()
    cursor = after
    import json
    while True:
        rows = vault.db.execute(
            "SELECT path, chunks_json FROM entries WHERE root_name = ? AND kind = 'file'"
            " AND path > ? ORDER BY path LIMIT ?", (root, cursor, int(batch))).fetchall()
        if not rows:
            report["done"] = True
            break
        for row in rows:
            report["files"] += 1
            try:
                chunks = json.loads(row["chunks_json"] or "[]")
            except ValueError:
                report["missing"].append({"path": row["path"], "error": "unreadable chunk list"})
                cursor = row["path"]
                continue
            for sha in chunks:
                report["chunks"] += 1
                present = vault.db.execute(
                    "SELECT 1 FROM objects WHERE sha256 = ?", (sha,)).fetchone()
                if present is None:
                    report["missing"].append({"path": row["path"], "sha256": sha})
            cursor = row["path"]
        report["cursor"] = cursor
        if time.monotonic() - started >= seconds:
            break
    report["seconds"] = round(time.monotonic() - started, 2)
    return report


def receipt(vault, objects: dict, references: dict) -> dict:
    """What the verify actually establishes, stated plainly.

    Intention: "verify passed" is not a receipt. A receipt says what was
    checked, how much of it, what failed, and — the part that matters — what
    this run does NOT establish, so nobody reads a partial pass as a clean bill.
    """
    plan = object_plan(vault)
    complete = bool(objects.get("done")) and bool(references.get("done"))
    return {
        "objects_checked": objects.get("checked", 0),
        "objects_total": plan["objects"],
        "objects_failed": len(objects.get("failed") or []),
        "files_checked": references.get("files", 0),
        "chunks_missing": len(references.get("missing") or []),
        "bytes_verified": objects.get("bytes", 0),
        "complete": complete,
        "establishes": ("every stored object decompresses to its recorded digest and size, "
                        "and every checked file's chunks are present")
        if complete else
        ("only the objects and files reached so far; the rest is unverified"),
    }
