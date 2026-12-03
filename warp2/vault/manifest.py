# WARP3/warp2/vault/manifest.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/vault/manifest.py
#  Used by   : warp2/vault/check.py (the third stage of the deep check).
#  Uses      : warp2/vault/reader.py (the index it is compared against);
#              stdlib hashlib, json, zlib.
#  Description:
#    Reads the manifest WARP wrote when it captured a tree, and compares it
#    against the index the vault is served from. Two records of the same
#    capture, written at the same moment by different code paths.
#  User intention (Andrew):
#    The object walk proves that what is stored is intact, and the reference
#    walk proves that every file points at something that exists. Neither
#    notices if the INDEX ITSELF has drifted — an entry silently changed or
#    lost since capture would make both walks agree on the wrong answer. The
#    manifest is the independent witness, written once at capture and never
#    touched since, and its digest is recorded in the roots table.
#  Format (WARP's): one zlib stream of canonical JSON lines, one per entry,
#  ordered by path (case-insensitive, then exact), each line the entry row with
#  `chunks_json` replaced by a `chunks` list. `roots.manifest_sha256` is the
#  digest of the UNCOMPRESSED lines.
# ============================================================================
from __future__ import annotations

import hashlib
import json
import time
import zlib
from pathlib import Path

# How much compressed manifest to pull in at a time. The raw stream is far
# larger than the file, so this bounds memory rather than time.
READ_BYTES = 1 << 20


def stream(path: Path):
    """Yield the manifest's raw lines, decompressing as it goes.

    Intention: 182 MB compressed expands to something much bigger, and the
    whole point of a manifest is to be checkable on a machine that cannot hold
    the tree it describes. Nothing here loads the file.
    """
    decompressor = zlib.decompressobj()
    tail = b""
    with Path(path).open("rb") as handle:
        while True:
            block = handle.read(READ_BYTES)
            if not block:
                break
            tail += decompressor.decompress(block)
            while True:
                cut = tail.find(b"\n")
                if cut < 0:
                    break
                yield tail[:cut + 1]
                tail = tail[cut + 1:]
        tail += decompressor.flush()
    while tail:
        cut = tail.find(b"\n")
        if cut < 0:
            yield tail
            break
        yield tail[:cut + 1]
        tail = tail[cut + 1:]


def digest(path: Path, seconds: float = 0.0, parse: bool = False) -> dict:
    """The manifest's own digest and shape, computed by reading it through.

    Intention: this is the single strongest check available on the vault, and
    the cheapest. If this digest matches what the roots table recorded at
    capture, the manifest is exactly the document that was written then — so
    anything it disagrees with the index about is the index having moved.

    `parse` is off by default and the reason is measured: parsing every line to
    count files cost 16 seconds on the smaller of the two manifests and adds
    NOTHING to the digest, which is over the raw bytes. Hashing alone runs at
    the speed of zlib. The counts are worth having, so they are available — but
    a check that cannot finish is not a check, and the digest is the part that
    matters.
    """
    started = time.monotonic()
    raw = hashlib.sha256()
    lines = 0
    files = 0
    original = 0
    if not parse:
        # Intention: THE FAST PATH, AND THE REASON IT EXISTS. The digest is over
        # the raw bytes, so splitting them into lines to hash them is work that
        # changes nothing — and it was the whole cost: cutting a growing buffer
        # once per line copies the buffer once per line. Hashing the blocks as
        # they decompress and counting newlines runs at the speed of zlib. On
        # THE_LOOM's 40 MB manifest the line-splitting version could not finish
        # inside 42 seconds; this one does the same work in a fraction of it.
        decompressor = zlib.decompressobj()
        with Path(path).open("rb") as handle:
            while True:
                block = handle.read(READ_BYTES)
                if not block:
                    break
                chunk = decompressor.decompress(block)
                raw.update(chunk)
                lines += chunk.count(b"\n")
                if seconds and time.monotonic() - started > seconds:
                    return {"sha256": "", "lines": lines, "files": 0,
                            "original_bytes": 0, "complete": False,
                            "seconds": round(time.monotonic() - started, 2)}
            chunk = decompressor.flush()
            raw.update(chunk)
            lines += chunk.count(b"\n")
        return {"sha256": raw.hexdigest(), "lines": lines, "files": 0,
                "original_bytes": 0, "complete": True,
                "seconds": round(time.monotonic() - started, 2)}
    for line in stream(path):
        raw.update(line)
        lines += 1
        if parse:
            try:
                record = json.loads(line)
            except ValueError:
                continue
            if record.get("kind") == "file":
                files += 1
                original += int(record.get("size") or 0)
        if seconds and time.monotonic() - started > seconds:
            return {"sha256": "", "lines": lines, "files": files,
                    "original_bytes": original, "complete": False,
                    "seconds": round(time.monotonic() - started, 2)}
    return {"sha256": raw.hexdigest(), "lines": lines, "files": files,
            "original_bytes": original, "complete": True,
            "seconds": round(time.monotonic() - started, 2)}


def check_root(vault, root: str, parse: bool = False) -> dict:
    """Does the manifest still hash to what the capture recorded.

    Intention: one question, answered plainly. A mismatch here means the
    manifest changed after capture, which is the one thing nobody would
    otherwise notice — and it says which, rather than "verification failed".
    """
    row = next((r for r in vault.roots() if r["name"] == root), None)
    if row is None:
        return {"root": root, "ok": False, "reason": "no such root"}
    recorded = row.get("manifest_sha256") or ""
    path = vault.root / "manifests" / f"{root}.manifest.jsonl.zlib"
    if not path.exists():
        return {"root": root, "ok": False, "reason": f"manifest missing: {path.name}"}
    got = digest(path, parse=parse)
    agrees = bool(recorded) and got["sha256"] == recorded
    return {
        "root": root, "ok": agrees,
        "recorded_sha256": recorded[:16], "computed_sha256": got["sha256"][:16],
        "manifest_lines": got["lines"], "manifest_files": got["files"],
        "index_entries": row["entries"], "index_files": row["files"],
        "entries_agree": got["lines"] == int(row["entries"]),
        # Only meaningful when the lines were parsed; stated as None otherwise
        # rather than as a False that reads like a failure.
        "files_agree": (got["files"] == int(row["files"])) if parse else None,
        "bytes_agree": (got["original_bytes"] == int(row["original_bytes"])) if parse else None,
        "seconds": got["seconds"],
        "reason": "" if agrees else "manifest digest does not match the capture record",
    }


def check_tags(vault, root: str) -> dict:
    """The second manifest: the dehydrated tag records written by `tagify`.

    Intention: the vault holds more than files. When each entry and content
    object was made into a tag and dehydrated, a second manifest was written —
    1,243,295 records for THE_LOOM and 94,351 for `other` — with its own digest
    in the roots table. It is checked exactly like the entry manifest and for
    exactly the same reason: it is the independent record of what the tagging
    produced, and nothing else would notice if the tag rows had moved.

    This checks the MANIFEST. Whether each tag's dehydrated body still restores
    from the KG ledger is a further check that needs the ledger, and is not
    this file's business.
    """
    row = next((r for r in vault.roots() if r["name"] == root), None)
    if row is None:
        return {"root": root, "ok": False, "reason": "no such root"}
    recorded = row.get("tag_manifest_sha256") or ""
    count = int(row.get("tag_count") or 0)
    if not recorded:
        return {"root": root, "ok": False, "reason": "root was never tagified"}
    path = vault.root / "manifests" / f"{root}.tag-web.jsonl.zlib"
    if not path.exists():
        return {"root": root, "ok": False, "reason": f"tag manifest missing: {path.name}"}
    got = digest(path)
    agrees = got["sha256"] == recorded
    return {
        "root": root, "ok": agrees and got["lines"] == count,
        "recorded_sha256": recorded[:16], "computed_sha256": got["sha256"][:16],
        "manifest_tags": got["lines"], "index_tags": count,
        "tags_agree": got["lines"] == count, "seconds": got["seconds"],
        "reason": "" if agrees else "tag manifest digest does not match the capture record",
    }


def compare_entries(vault, root: str, after: str = "", seconds: float = 20.0) -> dict:
    """Walk the manifest line by line against the index rows.

    Intention: the digest says the manifest is unchanged; this says the index
    still agrees with it, entry by entry — the same path, size, digest and
    chunk list. Resumable by path, because 642,307 entries do not fit in one
    sitting.
    """
    report = {"compared": 0, "differs": [], "absent": [], "cursor": after,
              "done": False, "seconds": 0.0}
    started = time.monotonic()
    path = vault.root / "manifests" / f"{root}.manifest.jsonl.zlib"
    for line in stream(path):
        try:
            record = json.loads(line)
        except ValueError:
            continue
        entry_path = record.get("path") or ""
        if after and entry_path <= after:
            continue
        row = vault.entry(root, entry_path)
        report["compared"] += 1
        report["cursor"] = entry_path
        if row is None:
            report["absent"].append(entry_path)
        else:
            same = (int(row["size"]) == int(record.get("size") or 0)
                    and (row["file_sha256"] or "") == (record.get("file_sha256") or "")
                    and json.loads(row["chunks_json"] or "[]") == (record.get("chunks") or []))
            if not same:
                report["differs"].append(entry_path)
        if time.monotonic() - started >= seconds:
            report["seconds"] = round(time.monotonic() - started, 2)
            return report
    report["done"] = True
    report["seconds"] = round(time.monotonic() - started, 2)
    return report
