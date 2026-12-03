# WARP3/warp2/record/retention.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/retention.py
#  Used by   : a person, through `python -m warp2.run keep [--apply]`.
#  Uses      : warp2/record/{journal,bounds,chain,evidence}.py, warp2/settings.py.
#  Description:
#    Applying the entry bound to what is already on disk. Preview by default:
#    it says what it would reclaim and changes nothing.
#  User intention (Andrew, 2026-08-08):
#    "keep out bloat and recurrence to where it keeps the needed memory and
#    gets rid of repetitive logs."
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path

from warp2.record import chain
from warp2.settings import number
from warp2.util import atomic_write_bytes, sha256_hex

# How many archived files to leave alone at the newest end, whatever their
# size. The most recent history is the one somebody is most likely to be
# reading right now, and reclaiming it saves the least.
KEEP_NEWEST = number("WARP3_KEEP_NEWEST", 2, minimum=0)


def weigh(lane) -> dict:
    """What this lane costs, per file and in total.

    Intention: THE FIRST QUESTION, AND WARP NEVER ASKED IT UNTIL 7.84 GB. A
    retention tool that can only condense is a tool for an emergency; one that
    can also just say what things weigh is a tool somebody runs on a Tuesday.
    """
    files = []
    total_bytes = total_lines = 0
    for path in lane.files():
        try:
            size = path.stat().st_size
        except OSError:
            continue
        lines = sum(1 for _ in _lines(path))
        files.append({"file": path.name, "bytes": size, "lines": lines,
                      "per_line": round(size / lines, 1) if lines else 0.0,
                      "live": path == Path(lane.path)})
        total_bytes += size
        total_lines += lines
    return {"files": files, "bytes": total_bytes, "lines": total_lines,
            "per_line": round(total_bytes / total_lines, 1) if total_lines else 0.0}


def plan(lane, only_archived: bool = True) -> dict:
    """What condensing would reclaim, without changing anything.

    Intention: PREVIEW BY DEFAULT. WARP wrote 7.84 GB across 908 journal
    lines — 795 of them auto-saves carrying a copy of the graph — before
    anybody looked. A tool that reclaims that must be safe to run out of
    curiosity, or it will only ever be run in an emergency.
    """
    files = _files(lane, only_archived)
    total_before = total_after = lines = shrunk = 0
    per_file = []
    for path in files:
        before = after = held = smaller = 0
        for raw in _lines(path):
            before += len(raw.encode("utf-8"))
            held += 1
            condensed = _condense(lane, raw)
            after += len(condensed.encode("utf-8"))
            if condensed != raw:
                smaller += 1
        per_file.append({"file": path.name, "lines": held,
                         "before": before, "after": after,
                         "reclaims": before - after, "condensed": smaller})
        total_before += before
        total_after += after
        lines += held
        shrunk += smaller
    return {"files": per_file, "lines": lines, "condensed": shrunk,
            "before": total_before, "after": total_after,
            "reclaims": total_before - total_after, "applied": False,
            # Intention: THE ANSWER THAT PROVES THE WRITER. WARP wrote 7.84 GB
            # across 908 lines before anybody looked, because its writer was
            # unbounded and the bound arrived afterwards. Here the bound was
            # there from the first entry, so "nothing to reclaim" is not a
            # tool that failed — it is the tool reporting that the rule held.
            "says": ("nothing to reclaim: every entry already obeys the bound a "
                     "live write applies" if not shrunk else
                     f"{shrunk} entr{'y' if shrunk == 1 else 'ies'} would be "
                     f"condensed, reclaiming {total_before - total_after:,} bytes")}


def apply(lane, only_archived: bool = True) -> dict:
    """Condense what is on disk, and re-link the chain over what changed.

    Intention: AN OLD ENTRY IS CONDENSED BY EXACTLY THE RULE A NEW ONE OBEYS —
    there is no second policy, so the two can never disagree about what a
    bounded entry is. And condensing changes an entry, which changes its
    digest, which breaks every link after it: the chain is rebuilt over the
    file so it still verifies, and each condensed entry records the digest and
    length of the line it replaced. **The entry stays attributable; the bytes
    stop being stored twice.**
    """
    report = plan(lane, only_archived)
    for path in _files(lane, only_archived):
        rebuilt, previous = [], None
        for raw in _lines(path):
            try:
                entry = json.loads(_condense(lane, raw))
            except ValueError:
                continue
            if previous is None:
                previous = str(entry.get(chain.PREV_FIELD, chain.GENESIS))
            entry.pop(chain.HASH_FIELD, None)
            entry[chain.PREV_FIELD] = previous
            linked = chain.link({key: value for key, value in entry.items()
                                 if key != chain.PREV_FIELD}, previous)
            previous = chain.head(linked)
            rebuilt.append(json.dumps(linked, sort_keys=True,
                                      separators=(",", ":"), default=repr))
        if rebuilt:
            atomic_write_bytes(path, ("\n".join(rebuilt) + "\n").encode("utf-8"))
    report["applied"] = True
    return report


# Intention: THE SAME BOUND A LIVE WRITE APPLIES — `lane._fit`, the very method
# `append` calls — so an old entry is condensed by exactly the rule a new one
# obeys and the two can never disagree about what a bounded entry is. Plus a
# note saying what was replaced: a value condensed away leaves the digest and
# length of the ORIGINAL LINE behind, so an entry that no longer carries the
# bytes still proves exactly what it carried. That is the whole trade, stated
# in the record itself.
def _condense(lane, raw: str) -> str:
    try:
        entry = json.loads(raw)
    except ValueError:
        return raw
    if not isinstance(entry, dict):
        return raw
    body = {key: value for key, value in entry.items()
            if key not in (chain.HASH_FIELD, chain.PREV_FIELD)}
    fitted = lane._fit(dict(body))
    if fitted == body:
        return raw
    original = raw.encode("utf-8")
    fitted["condensed_from"] = {"sha256": sha256_hex(original),
                                "bytes": len(original)}
    fitted[chain.PREV_FIELD] = entry.get(chain.PREV_FIELD, chain.GENESIS)
    fitted[chain.HASH_FIELD] = entry.get(chain.HASH_FIELD)
    return json.dumps(fitted, sort_keys=True, separators=(",", ":"), default=repr)


# Intention: the archived files only, by default, and never the newest few. The
# live file is being appended to right now, and the newest archive is the one
# somebody is most likely to be reading.
def _files(lane, only_archived: bool) -> list:
    files = list(lane.files())
    if only_archived and files and files[-1] == Path(lane.path):
        files = files[:-1]
    keep = int(KEEP_NEWEST)
    return files[:-keep] if keep and len(files) > keep else files


def _lines(path: Path):
    """Intention: the non-empty lines of a file, one at a time; an unreadable file gives none."""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as handle:
            for line in handle:
                line = line.strip()
                if line:
                    yield line
    except OSError:
        return
