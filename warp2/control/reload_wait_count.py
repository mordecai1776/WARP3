# WARP3/warp2/control/reload_wait_count.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/control/reload_wait_count.py
#  Used by   : warp2/run.py (_Reload.asked at each pass end, _Reload.look from the card beat),
#              warp2/control/status.py (status - the wait on the face),
#              warp2/control/tests/test_a_reload_wait_is_counted_on_the_face.py.
#  Uses      : warp2/record/kept_file.py (read_kept, write_kept); stdlib json, re, time, pathlib.
#  Description:
#    HOW LONG NEW CODE HAS WAITED, COUNTED IN THE OPEN. The runner takes up a change to its own source only once it
#    has settled (BUILD_LOG 914, 2780). There is no cap on that wait, and the record showed it rising: 2.0 to 7.5
#    hours over Dec 13-17, then 15.2 hours on Dec 18-19 - all of it silent until after the fact. This counts it
#    while it happens: state/locks/reload.waiting.json holds when the change was first seen, the pass ends passed
#    with it waiting, and which files are waiting (the edits the one restart will take together). When the reload is
#    taken the whole line is kept in state/locks/reload.waits.jsonl (nothing is thrown away). It only counts and
#    says; it never forces a reload (Muse 3992/3995/3998: count first, no cap; a cap needs the measure behind it).
#    WHY IT WAITS, ONLY AS SAID (BUILD_LOG 3075, Muse 4001): a builder who changes code for a fix starts the BUILD_LOG
#    entry's title with "fix:" ("## 3075 — fix: ...") and names the files it changed. A waiting file named by such an
#    entry, dated on or after the day the wait began, is "said fix"; every other file is "not said" - never guessed.
#    ANY HEADING CLOSES AN ENTRY (BUILD_LOG 3076, Muse 4007/4009): a "## " or "### " line (e.g. a Codex worker
#    audit) ends the entry being read, so files named only in a no-edit audit after a fix entry are never credited
#    to that fix. A "## NNNN" number used twice since the wait began is said as a fault, never merged in silence.
#  User intention (Andrew, 2026-10-16): the warp reloads itself when its source changes. Andrew's rule: limits come
#    from what is measured, so the measure comes first.
# ============================================================================
"""Counts a waiting reload on the face, and keeps each wait's line when it is taken."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from warp2.record.kept_file import read_kept, write_kept

NO_CAP = "no cap on this wait"
FIX_TAG = re.compile(r"^## (\d+) \S+ fix:.*\((\d{4}-\d{2}-\d{2})")
NUMBERED = re.compile(r"^## (\d+) .*\((\d{4}-\d{2}-\d{2})")


class ReloadWaitCount:
    """Intention: one wait at a time, kept in one small file; it only writes down, it decides nothing."""

    def __init__(self, state: Path) -> None:
        """Intention: the two files live beside the reload flag in state/locks."""
        locks = Path(state) / "locks"
        self.locks = locks
        self.waiting = locks / "reload.waiting.json"
        self.history = locks / "reload.waits.jsonl"

    def seen(self, first_seen: float, loaded: tuple, now_snapshot: tuple, pass_end: bool,
             now: float | None = None) -> dict:
        """Intention: a change is waiting. Write its line; a pass end adds one to the pass ends it has passed.
        `loaded` and `now_snapshot` are warp2/run.py _source_snapshot tuples (path, mtime_ns, size)."""
        now = time.time() if now is None else float(now)
        old = _read(self.waiting)
        passed = int(old.get("pass_ends_passed", 0)) if old.get("first_seen") == first_seen else 0
        files = sorted({entry[0] for entry in set(now_snapshot) ^ set(loaded)})
        line = {"first_seen": first_seen,
                "first_seen_text": time.strftime("%Y-%m-%d %H:%M:%SZ", time.gmtime(first_seen)),
                "hours_waited": round((now - first_seen) / 3600, 2),
                "pass_ends_passed": passed + (1 if pass_end else 0),
                "files_waiting": len(files), "files": files, "cap": NO_CAP,
                "why": why_said(Path(self.locks).parent.parent / "docs" / "BUILD_LOG.md", files, first_seen),
                "written": time.strftime("%Y-%m-%d %H:%M:%SZ", time.gmtime(now))}
        self.locks.mkdir(parents=True, exist_ok=True)
        write_kept(self.waiting, line, indent=1)
        return line

    def taken(self, reason: str, now: float | None = None) -> dict:
        """Intention: the reload is being taken. The wait's last line goes whole into the history, then the
        waiting file is cleared so the face says nothing is waiting. {} when nothing was waiting."""
        line = _read(self.waiting)
        if not line:
            return {}
        now = time.time() if now is None else float(now)
        line["hours_waited"] = round((now - float(line["first_seen"])) / 3600, 2)
        line["taken"] = time.strftime("%Y-%m-%d %H:%M:%SZ", time.gmtime(now))
        line["taken_because"] = reason
        self.locks.mkdir(parents=True, exist_ok=True)
        with self.history.open("a", encoding="utf-8") as out:
            out.write(json.dumps(line) + "\n")
        self.waiting.unlink()
        return line


def face(state: Path, now: float | None = None) -> dict:
    """Intention: the wait as the status face shows it: hours waited now, pass ends passed, files waiting, the
    plain words "no cap on this wait", and a flag (only a flag) when it is longer than any wait before."""
    count = ReloadWaitCount(state)
    line = _read(count.waiting)
    if not line:
        return {"waiting": False}
    now = time.time() if now is None else float(now)
    hours = round((now - float(line["first_seen"])) / 3600, 2)
    longest = longest_before(state)
    said = {"waiting": True, "hours_waited": hours, "pass_ends_passed": line.get("pass_ends_passed", 0),
            "files_waiting": line.get("files_waiting", 0), "first_seen": line.get("first_seen_text"),
            "why": line.get("why", {}),
            "cap": NO_CAP, "longest_before_hours": longest}
    if longest is not None and hours > longest:
        said["flag"] = f"longer than any wait before ({hours:.1f} h against {longest:.1f} h)"
    return said


def longest_before(state: Path) -> float | None:
    """Intention: the longest wait in the record - the "first seen N hours ago" words in every consumed reload
    flag, and every kept line in reload.waits.jsonl. None when the record holds none."""
    locks = Path(state) / "locks"
    found = []
    for path in locks.glob("reload.*.consumed"):
        try:
            match = re.search(r"first seen ([0-9.]+) hours ago", path.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue  # fault: ok a flag that cannot be read adds nothing to the longest
        if match:
            found.append(float(match.group(1)))
    try:
        for row in (locks / "reload.waits.jsonl").read_text(encoding="utf-8").splitlines():
            try:
                found.append(float(json.loads(row)["hours_waited"]))
            except (ValueError, KeyError, TypeError):
                continue  # fault: ok a broken line adds nothing to the longest
    except OSError:
        pass  # fault: ok no history yet
    return max(found) if found else None


def why_said(build_log: Path, files: list, first_seen: float) -> dict:
    """Intention: split the waiting files into "said fix" and "not said", by the builders' own "fix:" tag only.
    A file counts as said fix when a BUILD_LOG entry whose title starts with "fix:", dated on or after the day the
    wait began (one day of slack for local time), names it. Old untagged entries stay not said; no file-name guess
    from untagged entries ever feeds the count. Any "## " or "### " heading closes the entry being read. A number
    used twice since the wait began is said under "fault". An unreadable log says so and leaves every file not said."""
    since = time.strftime("%Y-%m-%d", time.gmtime(float(first_seen) - 86400))
    try:
        text = Path(build_log).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {"said_fix": [], "not_said": list(files), "entries": [], "note": "BUILD_LOG could not be read"}
    tagged, current, numbers = [], None, {}
    for row in text.splitlines():
        if row.startswith("## ") or row.startswith("### "):
            numbered = NUMBERED.match(row)
            if numbered and numbered.group(2) >= since:
                numbers[numbered.group(1)] = numbers.get(numbered.group(1), 0) + 1
            match = FIX_TAG.match(row)
            current = [match.group(1), []] if match and match.group(2) >= since else None
            if current:
                tagged.append(current)
        elif current is not None:
            current[1].append(row)
    said, entries = [], set()
    for name in files:
        for number, body in tagged:
            joined = "\n".join(body)
            if name in joined or ("warp2/" + name) in joined:
                said.append(name)
                entries.add(number)
                break
    said_line = {"said_fix": said, "not_said": [name for name in files if name not in said],
                 "entries": sorted(entries), "how": 'only entries tagged "fix:" by their builder count'}
    twice = sorted(number for number, seen in numbers.items() if seen > 1)
    if twice:
        said_line["fault"] = "BUILD_LOG number used more than once since the wait began: " + ", ".join(twice)
    return said_line


def _read(path: Path) -> dict:
    """Intention: the kept waiting line; {} only when there is no file (nothing is waiting). A file that cannot be
    read stops with UnreadableKept (warp2/record/kept_file.py) - the callers say so; it is never taken as empty."""
    return read_kept(path, dict)
