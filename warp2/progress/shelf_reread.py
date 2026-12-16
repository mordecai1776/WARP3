# WARP3/warp2/progress/shelf_reread.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/progress/shelf_reread.py
#  Used by   : warp2/progress/health.py (the health card down the right).
#  Uses      : warp2/pieces_book/reread_length.py (base_of, wall_seconds_of); reads state/store/pieces_book/{reread.json, reread.going.jsonl}
#              (written by warp2/pieces_book/reread.py); warp2/record/kept_file.py
#              (read_kept); warp2/pieces_book/shelf.py (lines_of).
#  Description:
#    The shelf re-read as the card shows it: how many shelf files were read
#    back and checked, how many did not come back the same, and when. A
#    re-read still going shows its count so far. Zero reads as zero; no
#    re-read filed yet reads as "not re-read yet"; a record that cannot be
#    read says so. With the last re-read's measured length (BUILD_LOG 3006,
#    Muse 3857) the card says how long ago it ended and how long it took, and
#    "stale" first when the time since is more than twice its own length
#    (its rest plus one more re-read) - the word never without its numbers.
#    BUILD_LOG 3007 (Muse 3859): that length is the summed reading time, the
#    wall time shown beside it, apart; with no reading time measured the card
#    says "reading not measured" and "stale (by wall time)". Read only.
#  User intention (Andrew's protocol: measure it, show it; Muse 3850/3852,
#    BUILD_LOG 3004): the count checked and the count not matching on the face.
# ============================================================================
from __future__ import annotations

import time
from pathlib import Path

from warp2.pieces_book.reread_length import READING, base_of, wall_seconds_of
from warp2.pieces_book.shelf import lines_of
from warp2.record.kept_file import UnreadableKept, read_kept

# Intention: the record's and the going file's places under the state folder - the same names reread.py writes.
HOME = ("store", "pieces_book")
RECORD, GOING = "reread.json", "reread.going.jsonl"


def _hours_since(done: dict, now) -> dict:
    """Intention (BUILD_LOG 3006/3007; Muse 3857/3859): {"since_h", "wall_h", "reading_h", "basis", "stale"} from the
    record; {} when it carries no measured length. Stale: the time since is more than twice the re-read's base length
    - its summed reading time when measured, else its wall time, and `basis` says which. Wall and reading stay apart."""
    base, basis = base_of(done)
    ended = done.get("ended_at")
    if base is None or not isinstance(ended, (int, float)):
        return {}
    wall = wall_seconds_of(done)
    since = max((time.time() if now is None else float(now)) - float(ended), 0.0)
    return {"since_h": round(since / 3600, 1), "wall_h": None if wall is None else round(wall / 3600, 1),
            "reading_h": round(base / 3600, 1) if basis == READING else None, "basis": basis,
            "stale": since > 2 * base}


def shelf_reread(state, now=None) -> dict | None:
    """Intention: {"checked", "not_matching", "when", "going"} - the last finished re-read, and how far one still going
    has got ({"checked", "not_matching"}, or None); None when there is neither; {"unreadable": True} when the record is
    there but cannot be read."""
    home = Path(state).joinpath(*HOME)
    try:
        record = read_kept(home / RECORD, None)
    except UnreadableKept:  # fault: ok a record that is there but cannot be read is said so on the card, never a made-up count
        return {"unreadable": True}
    rows = lines_of(home / GOING)
    going = {"checked": len(rows), "not_matching": sum(1 for r in rows if r.get("why"))} if (home / GOING).is_file() else None
    if not isinstance(record, dict) and going is None:
        return None
    done = record if isinstance(record, dict) else {}
    return {"checked": int(done.get("checked", 0)) if done else None, "not_matching": int(done.get("not_matching", 0)),
            "when": str(done.get("when", "")), "going": going, **_hours_since(done, now)}


def reread_words(reread) -> str:
    """Intention: the card's words - "not re-read yet", "record unreadable", else "<checked> checked, <n> not the
    same · <when>", with "going: <k> so far, <m> not the same" when a re-read is under way."""
    if not isinstance(reread, dict):
        return "not re-read yet"
    if reread.get("unreadable"):
        return "record unreadable"
    words = []
    if reread.get("checked") is not None:
        words.append(_stale_word(reread)
                     + f"{reread['checked']} checked, {reread['not_matching']} not the same"
                     + (f" · {reread['when']}" if reread.get("when") else "")
                     + _took_words(reread))
    going = reread.get("going")
    if going:
        words.append(f"going: {going['checked']} so far, {going['not_matching']} not the same")
    return "; ".join(words) or "not re-read yet"


def _stale_word(reread: dict) -> str:
    """Intention (BUILD_LOG 3007; Muse 3859): "stale: " by the reading time; "stale (by wall time): " when only the
    wall time was measured - never a silent swap."""
    if not reread.get("stale"):
        return ""
    return "stale: " if reread.get("basis") == READING else "stale (by wall time): "


def _took_words(reread: dict) -> str:
    """Intention (BUILD_LOG 3007; Muse 3859): " · ended X h ago, took W h wall, R h reading", or "..., reading not
    measured" - the two lengths side by side, never mixed into one."""
    if "since_h" not in reread:
        return ""
    wall = f"{reread['wall_h']} h wall" if reread.get("wall_h") is not None else "wall not measured"
    reading = f"{reread['reading_h']} h reading" if reread.get("reading_h") is not None else "reading not measured"
    return f" · ended {reread['since_h']} h ago, took {wall}, {reading}"
