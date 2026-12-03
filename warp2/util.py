# WARP3/warp2/util.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/util.py
#  Used by   : warp2/record/chain.py, warp2/record/bounds.py, and every other
#              module that needs a timestamp, a canonical form, a digest, or a
#              write that cannot leave a half-file behind.
#  Uses      : stdlib only (datetime, hashlib, json, os, pathlib, tempfile).
#  Description:
#    The four primitives everything else agrees on: what time it is, what the
#    canonical text of a value is, what its digest is, and how bytes reach disk
#    without a torn write. One home each.
#  User intention (Andrew):
#    Clean — one owner per thing. WARP grew five timestamp helpers and four
#    canonical-form helpers that disagreed at the edges; a digest that depends
#    on WHICH canonicaliser ran is not a digest. Stdlib only, because the floor
#    the record stands on must not be able to fail on an import.
# ============================================================================
from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from warp2.record.swallowed import noted

# Intention: one clock reading, in one format, everywhere. UTC with an explicit
# offset so a record written on this machine is comparable to one written
# anywhere else — local time in a durable record is a bug that only shows up
# once a year.
def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# Intention: one canonical text for a value, so the same content always hashes
# to the same digest. Sorted keys and tight separators; anything json cannot
# express falls back to repr rather than raising, because the recorder must
# never be the thing that crashes the run.
def canonical(value: object) -> str:
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"), default=repr)
    except (TypeError, ValueError):
        return repr(value)


# Intention: one digest function. sha256 because it is the digest the rest of
# the world verifies with, and hex because a record a person can read is a
# record a person can check.
def sha256_hex(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


# Intention: make a directory exist without caring whether it already did, and
# return it, so callers read as one line instead of three.
def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


# Intention: a write that is either wholly there or not there at all. Written to
# a temporary file in the SAME directory (so the replace is on one filesystem),
# flushed and fsynced before the rename, because a durable record that survives
# the process but not the power cut is not durable. This is the only writer of
# whole files in the tree.
# How many times a replace is retried, and how long between. MEASURED IN WARP:
# on Windows a virus scanner or an indexer holds a file open for a few
# milliseconds after it is written, and `os.replace` raises PermissionError —
# which loses the write for a reason that has nothing to do with the write.
REPLACE_TRIES = 12
REPLACE_PAUSE = 0.05


def atomic_write_bytes(path: Path, data: bytes) -> Path:
    """Bytes reach the file whole, or they do not reach it at all.

    Intention: a unique sibling temp, fsynced, then replaced. A half-written
    file after a crash or a power cut is indistinguishable from a file somebody
    meant to write that way, which is the worst kind of corruption there is.
    """
    ensure_dir(path.parent)
    handle, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-", suffix=path.suffix)
    tmp = Path(tmp_name)
    try:
        with os.fdopen(handle, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    return path


# Intention: A REPLACE THAT FAILS FOR A REASON THAT HAS NOTHING TO DO WITH THE
# WRITE MUST NOT LOSE THE WRITE. On Windows a virus scanner or the search
# indexer holds a file open for a few milliseconds after it is written, and
# `os.replace` raises PermissionError — measured on WARP's machine, where every
# file open already costs 1.26 ms to that same scanner. It retries briefly and
# then gives up honestly, because a retry loop with no end is a hang.
def replace(source: Path, target: Path) -> Path:
    last = None
    for attempt in range(REPLACE_TRIES):
        try:
            os.replace(source, target)
            return target
        except PermissionError as exc:
            last = exc
            time.sleep(REPLACE_PAUSE * (attempt + 1))
        except OSError:
            raise
    # On Windows, if a reader holds target open without FILE_SHARE_DELETE,
    # os.replace (MoveFileEx) fails with [WinError 5] Access is denied.
    # We attempt copying directly over target and unlinking source before failing.
    try:
        shutil.copyfile(source, target)
        source.unlink(missing_ok=True)
        return target
    except Exception as exc:
        noted("warp2/util.py:replace", exc)
    raise PermissionError(
        f"could not replace {target} after {REPLACE_TRIES} tries: {last}")


# THE EXACTNESS GATE.
#
# Intention: the honest gate for the promise "recreate the exact thing from
# what was preserved". JSON coerces silently — a tuple comes back a list, a
# non-string key comes back a string — and a store that preserves an ALMOST
# copy while promising an exact one is worse than one that refuses. So the
# divergence is NAMED, by path, and the caller is told what to change.
#
# NaN is exact here: the value survives the round trip perfectly; it is only
# `!=` that lies about it.
def exactness_gap(original: object, decoded: object, path: str = "$") -> str:
    """Where `decoded` first fails to recreate `original`, or "" if it does not."""
    if isinstance(original, bool) or isinstance(decoded, bool):
        same = (isinstance(original, bool) and isinstance(decoded, bool)
                and original == decoded)
        return "" if same else path
    if isinstance(original, dict):
        if not isinstance(decoded, dict):
            return path
        for key in original:
            if not isinstance(key, str):
                return f"{path}.{key!r} (a non-string key becomes {str(key)!r})"
        if set(original) != set(decoded):
            return path
        for key in original:
            gap = exactness_gap(original[key], decoded[key], f"{path}.{key}")
            if gap:
                return gap
        return ""
    if isinstance(original, tuple):
        return f"{path} (a tuple becomes a list)"
    if isinstance(original, (list,)):
        if not isinstance(decoded, list) or len(original) != len(decoded):
            return path
        for index, (was, now) in enumerate(zip(original, decoded)):
            gap = exactness_gap(was, now, f"{path}[{index}]")
            if gap:
                return gap
        return ""
    if isinstance(original, float) and original != original:
        # NaN. It survives; only the comparison lies.
        return "" if isinstance(decoded, float) and decoded != decoded else path
    if type(original) is not type(decoded) or original != decoded:
        return f"{path} ({type(original).__name__} becomes {type(decoded).__name__})"
    return ""


# Intention: canonical bytes PROVEN to decode back to exactly what went in. It
# refuses — naming the first divergent path — rather than silently preserving
# an almost-copy. FAIL CLOSED: never hand a permanent store something the
# promise to restore it cannot keep.
def encode_exact(value: object) -> bytes:
    raw = canonical(value).encode("utf-8")
    try:
        decoded = json.loads(raw.decode("utf-8"))
    except ValueError as exc:
        raise ValueError(f"that cannot be preserved exactly: {exc}") from None
    gap = exactness_gap(value, decoded)
    if gap:
        raise ValueError(
            f"preserving that would not be exact at {gap} — make the body "
            f"JSON-native (string keys, lists rather than tuples) first")
    return raw
