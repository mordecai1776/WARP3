# WARP3/warp2/app/parts/eye_learning_reads.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/app/parts/eye_learning_reads.py
#  Used by   : warp2/app/parts/eye_learning.py (the panel at the top of the Eye tab);
#              warp2/app/tests/test_the_eye_tab_says_what_the_eye_is_learning.py.
#  Uses      : the Eye's own small kept files, read only: state/models/eye/{door.json, set_aside_parts.json,
#              parts.json, array_web_tags.json (its size alone)}, state/sound_learning/esc50/progress_web_tags.json,
#              state/video_learning/kinetics_mini/progress_web_tags.json, and each lesson kind's
#              progress_changes.json (sound_learning/esc50, picture_learning/curated, video_learning/kinetics_mini); warp2/record/kept_file.py (read_kept);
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


def _lessons(state: Path, words: str, folder: str, kept: str = "progress_web_tags.json") -> list:
    """Intention: one kind of lessons - clips taught, and held-apart clips answered right - from its kept progress
    (web tags, or change forms - BUILD_LOG 2829). Legacy web-tag progress is omitted once change-form progress
    exists for the same folder so the tab shows only the active pipeline."""
    if kept == "progress_web_tags.json" and (state / folder / "progress_changes.json").is_file():
        return []
    said = _kept(state / folder / kept)
    if not isinstance(said, dict):
        return []
    answers = said.get("held_answers") if isinstance(said.get("held_answers"), dict) else {}
    right = sum(1 for answer in answers.values() if answer)
    line = f"{int(said.get('taught', 0)):,} clips taught"
    if answers:
        line += f" · {right} of {len(answers)} held-apart clips right"
    return [(words, line)]


def _depth(state: Path) -> list:
    """Intention (BUILD_LOG 2848): depth lessons progress (frames taught, last held-apart error in metres)."""
    said = _kept(state / "visual_learning" / "depth_progress.json")
    if not isinstance(said, dict) or not said.get("taught"):
        return []
    line = f"{int(said.get('taught', 0)):,} frames taught"
    before = said.get("before_lesson")
    if isinstance(before, list) and before:
        last_off = before[-1].get("off_m")
        if isinstance(last_off, (int, float)):
            line += f" · last off {float(last_off):.2f} m"
    return [("Depth lessons (picture changes)", line)]


def _model_totals(said: dict) -> tuple:
    """Intention: (kinds_dict, asked, right) from eye_from_models.json."""
    kinds = said.get("kinds") or {}
    asked = sum(int(v["asked"]) for v in kinds.values() if "asked" in v)
    right = sum(int(v["right"]) for v in kinds.values() if "right" in v)
    return kinds, asked, right


def _from_models(state: Path) -> list:
    """Intention (BUILD_LOG 2848): learning from nanny models — taught count, pre-lesson accuracy, graduated kinds."""
    said = _kept(state / "training" / "eye_from_models.json")
    if not isinstance(said, dict):
        return []
    kinds, asked, right = _model_totals(said)
    taught = len(said.get("taught") or [])
    if not taught and not kinds:
        return []
    try:
        from warp2.work.side.eye_from_models import graduated_kinds
        grad = sorted(graduated_kinds(kinds))
    except Exception:
        grad = list(said.get("graduated") or [])
    acc = f"{right}/{asked} right ({right / asked:.0%})" if asked else "not asked yet"
    grad_txt = f" · graduated: {', '.join(grad)}" if grad else " · 0 graduated yet"
    return [("Learning from nanny models", f"{taught:,} lessons across {len(kinds)} kinds · {acc}{grad_txt}")]


def _speech(home: Path) -> list:
    """Intention (BUILD_LOG 2848): Eye speech status — longest learned, mastered/watched vs queued."""
    said = _kept(home / "speaking.json")
    if not isinstance(said, dict):
        return []
    longest = int(said.get("longest") or 0)
    watched = len(said.get("watched") or [])
    to_say = len(said.get("to_say") or [])
    if not (longest or watched or to_say):
        return []
    return [("Speech", f"up to {longest} words · {watched} watched · {to_say} queued")]


def _actions(home: Path) -> list:
    """Intention (BUILD_LOG 2848): Eye action evaluations and acted counts."""
    said = _kept(home / "answers.json")
    if not isinstance(said, dict) or not said:
        return []
    times = sum(int(v.get("times", 0)) for v in said.values() if isinstance(v, dict))
    did = sum(int(v.get("did", 0)) for v in said.values() if isinstance(v, dict))
    return [("Eye actions", f"{len(said)} tracked ({', '.join(sorted(said))}) · {times:,} checks · {did:,} acted")]


def _saves(home: Path) -> list:
    """Intention (BUILD_LOG 2848): derived hierarchy & web snapshot weights and pending delta entries."""
    parts = []
    for label, fname, delta in (("hierarchy", "hierarchy.json", "hierarchy.delta.jsonl"),
                                ("concept web", "concept_web.json", "concept_web.delta.jsonl")):
        p = home / fname
        if p.is_file():
            gb = p.stat().st_size / 1_000_000_000
            dp = home / delta
            d_cnt = len([l for l in dp.read_text(encoding="utf-8").splitlines() if l.strip()]) if dp.is_file() else 0
            suffix = f" (+{d_cnt} delta)" if d_cnt else ""
            parts.append(f"{label} {gb:.2f} GB{suffix}")
    return [("Derived snapshots", " · ".join(parts))] if parts else []


def _focus(state: Path) -> list:
    """Intention (BUILD_LOG 2848): paused training steps from training_focus.json so nothing is hidden."""
    said = _kept(state / "control" / "training_focus.json")
    if not isinstance(said, dict):
        return []
    paused = said.get("paused_steps")
    if not isinstance(paused, list):
        return []
    if not paused:
        return [("Paused training steps", "none")]
    return [("Paused training steps", f"{len(paused)} ({', '.join(str(s) for s in paused)})")]


def _book(home: Path) -> list:
    """Intention: the web-tag book weighed, never opened (it can be many megabytes)."""
    book = home / "array_web_tags.json"
    if not book.is_file():
        return []
    size = book.stat().st_size
    return [("Web-tag book for sound and video", f"{size / 1_000_000:.1f} MB")]


def cards(state) -> list:
    """Intention (BUILD_LOG 2848): 5 compact glanceable Eye summary cards (pure Python, no Qt)."""
    state = Path(state)
    home = state / "models" / "eye"
    out = []

    door = _kept(home / "door.json")
    if isinstance(door, dict):
        tags = sum(int(n) for n in (door.get("dehydrated") or {}).values())
        arrays = sum(int(n) for n in (door.get("not_dehydrated") or {}).values())
        out.append({"key": "door", "title": "Through the door", "value": f"{tags:,}",
                    "caption": "0 arrays" if not arrays else f"{arrays:,} raw arrays",
                    "tone": "good" if not arrays else "warn"})

    parts = _kept(home / "parts.json")
    aside = _kept(home / "set_aside_parts.json")
    aside_map = (aside or {}).get("parts") or {} if isinstance(aside, dict) else {}
    if isinstance(parts, dict):
        active = len([n for n in parts if n not in aside_map])
        out.append({"key": "parts", "title": "Eye parts", "value": f"{active:,}",
                    "caption": f"{len(aside_map):,} set aside",
                    "tone": "accent" if active else "quiet"})

    efm = _kept(state / "training" / "eye_from_models.json")
    if isinstance(efm, dict) and (efm.get("taught") or efm.get("kinds")):
        kinds, asked, right = _model_totals(efm)
        try:
            from warp2.work.side.eye_from_models import graduated_kinds
            grad = len(graduated_kinds(kinds))
        except Exception:
            grad = len(efm.get("graduated") or [])
        val = f"{right / asked:.0%}" if asked else f"{len(efm.get('taught') or []):,}"
        cap = (f"{right}/{asked} right · {grad} graduated" if asked
               else f"{len(efm.get('taught') or []):,} taught · not asked yet")
        out.append({"key": "models", "title": "Model judging", "value": val, "caption": cap,
                    "tone": "good" if grad else ("accent" if asked and right / asked > 0.5 else "quiet")})

    sp = _kept(home / "speaking.json")
    if isinstance(sp, dict) and (sp.get("longest") or sp.get("watched") or sp.get("to_say")):
        longest = int(sp.get("longest") or 0)
        watched = len(sp.get("watched") or [])
        to_say = len(sp.get("to_say") or [])
        out.append({"key": "speech", "title": "Speech", "value": f"{longest} words" if longest else "learning",
                    "caption": f"{watched} watched · {to_say} queued",
                    "tone": "good" if longest and not to_say else "accent"})

    clips = 0
    modalities = []
    for label, folder in (("sound", "sound_learning/esc50"),
                          ("pic", "picture_learning/curated"),
                          ("video", "video_learning/kinetics_mini")):
        d = _kept(state / folder / "progress_changes.json")
        if isinstance(d, dict) and d.get("taught"):
            n = int(d["taught"])
            clips += n
            modalities.append(f"{label} {n:,}")
    dp = _kept(state / "visual_learning" / "depth_progress.json")
    if isinstance(dp, dict) and dp.get("taught"):
        n = int(dp["taught"])
        clips += n
        modalities.append(f"depth {n:,}")
    if clips:
        out.append({"key": "changes", "title": "Change-form lessons", "value": f"{clips:,}",
                    "caption": " · ".join(modalities), "tone": "good"})
    return out


def home_eye_summary(state) -> tuple:
    """Intention (BUILD_LOG 2848): compact (value, caption, tone) for HomePage's live Eye card."""
    state = Path(state)
    home = state / "models" / "eye"
    parts = _kept(home / "parts.json")
    aside = _kept(home / "set_aside_parts.json")
    aside_map = (aside or {}).get("parts") or {} if isinstance(aside, dict) else {}
    active = None
    if isinstance(parts, dict):
        active = len([n for n in parts if n not in aside_map])
    efm = _kept(state / "training" / "eye_from_models.json")
    asked = right = 0
    if isinstance(efm, dict):
        _, asked, right = _model_totals(efm)
    sp = _kept(home / "speaking.json")
    watched = 0
    if isinstance(sp, dict):
        watched = len(sp.get("watched") or [])
    if active is None and not asked and not watched:
        return ("—", "not read yet", "quiet")
    val = f"{active} parts" if active is not None else "active"
    bits = []
    if asked:
        bits.append(f"{right / asked:.0%} judging ({right}/{asked})")
    if watched:
        bits.append(f"{watched} replies watched")
    return (val, " · ".join(bits) if bits else "dehydrated door active",
            "good" if (asked and right / asked > 0.5) or watched else "accent")


def rows(state) -> list:
    """Intention: every line there is something to say for, in the order a person would ask."""
    state = Path(state)
    home = state / "models" / "eye"
    return (_door(home) + _parts(home)
            + _from_models(state)
            + _speech(home)
            + _actions(home)
            + _lessons(state, "Sound lessons as web tags", "sound_learning/esc50")
            + _lessons(state, "Video lessons as web tags", "video_learning/kinetics_mini")
            + _lessons(state, "Sound lessons as change forms", "sound_learning/esc50", "progress_changes.json")
            + _lessons(state, "Picture lessons as change forms", "picture_learning/curated", "progress_changes.json")
            + _lessons(state, "Video lessons as change forms", "video_learning/kinetics_mini", "progress_changes.json")
            + _depth(state)
            + _saves(home)
            + _focus(state)
            + _book(home))
