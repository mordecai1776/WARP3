# WARP3/warp2/app/parts/eye_learning_reads.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/app/parts/eye_learning_reads.py
#  Used by   : warp2/app/parts/eye_learning.py (the panel at the top of the Eye tab);
#              warp2/app/tests/test_the_eye_tab_says_what_the_eye_is_learning.py.
#  Uses      : the Eye's own small kept files, read only: state/models/eye/{door.json, set_aside_parts.json,
#              parts.json, array_web_tags.json (its size alone)}, state/sound_learning/esc50/progress_web_tags.json,
#              state/video_learning/kinetics_mini/progress_web_tags.json; warp2/record/kept_file.py (read_kept);
#              (stdlib) pathlib. No Qt.
#  Description:
#    WHAT A PERSON WANTS TO KNOW ABOUT THE EYE FIRST, IN PLAIN LINES: is it being given tags or arrays (the door's
#    own count), how many of its parts are taught on tags and how many are set aside, how the sound and video
#    lessons taught as web tags are going (clips taught, held-apart clips right), and how big the web-tag book
#    is. Each line is read from one small file the Eye or its lessons already keep; a file that is not there
#    gives no line, so nothing is shown that has not happened. Nothing big is opened: the web-tag book is only
#    weighed.
#  User intention (Andrew, 2026-12-03 19:38): "clean it up and just have what a person would want to see on each
#    tab". (16:45): the Eye is to "TAKE IN AND GIVE DEHYDRATED FORMS".
# ============================================================================
"""The Eye tab's first lines: tags or arrays through the door, parts taught and set aside, the web-tag lessons."""
from __future__ import annotations

from pathlib import Path


def _kept(path: Path):
    """Intention: a small kept file's contents, or None when it is not there or is being written this moment."""
    from warp2.record.kept_file import UnreadableKept, read_kept
    try:
        return read_kept(path, None)
    except UnreadableKept:  # fault: ok - caught mid-write; the line is left out this time and read at the next
        return None


def _door(home: Path) -> list:
    """Intention: what has come through the Eye's door - as tags, and as arrays (which should be none)."""
    said = _kept(home / "door.json")
    if not isinstance(said, dict):
        return []
    tags = sum(int(n) for n in (said.get("dehydrated") or {}).values())
    arrays = said.get("not_dehydrated") or {}
    by_kind = ", ".join(f"{kind} {int(n):,}" for kind, n in sorted(arrays.items()))
    return [("Given to the Eye as tags", f"{tags:,} pieces"),
            ("Given to the Eye as arrays", f"{sum(int(n) for n in arrays.values()):,} ({by_kind})" if arrays else "none")]


def _parts(home: Path) -> list:
    """Intention: how many of the Eye's parts are taught on, and how many are set aside for having been taught on
    arrays."""
    parts = _kept(home / "parts.json")
    aside = _kept(home / "set_aside_parts.json")
    aside = (aside or {}).get("parts") or {} if isinstance(aside, dict) else {}
    if not isinstance(parts, dict):
        return []
    return [("Parts being taught", f"{len([name for name in parts if name not in aside]):,}"),
            ("Parts set aside (taught on arrays)", f"{len(aside):,}")]


def _lessons(state: Path, words: str, folder: str) -> list:
    """Intention: one kind of web-tag lessons - clips taught, and held-apart clips answered right."""
    said = _kept(state / folder / "progress_web_tags.json")
    if not isinstance(said, dict):
        return []
    answers = said.get("held_answers") if isinstance(said.get("held_answers"), dict) else {}
    right = sum(1 for answer in answers.values() if answer)
    line = f"{int(said.get('taught', 0)):,} clips taught"
    if answers:
        line += f" · {right} of {len(answers)} held-apart clips right"
    return [(words, line)]


def _book(home: Path) -> list:
    """Intention: the web-tag book weighed, never opened (it can be many megabytes)."""
    book = home / "array_web_tags.json"
    if not book.is_file():
        return []
    size = book.stat().st_size
    return [("Web-tag book for sound and video", f"{size / 1_000_000:.1f} MB")]


def rows(state) -> list:
    """Intention: every line there is something to say for, in the order a person would ask."""
    state = Path(state)
    home = state / "models" / "eye"
    return (_door(home) + _parts(home)
            + _lessons(state, "Sound lessons as web tags", "sound_learning/esc50")
            + _lessons(state, "Video lessons as web tags", "video_learning/kinetics_mini")
            + _book(home))
