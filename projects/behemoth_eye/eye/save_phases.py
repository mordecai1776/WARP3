# WARP3/projects/behemoth_eye/eye/save_phases.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/save_phases.py
#  Used by   : projects/behemoth_eye/eye/warp_eye.py (WarpEye._write_all),
#              warp2/work/side/chat.py (ChatStep.body — the save's receipt);
#              projects/behemoth_eye/eye/tests/test_every_written_save_logs_its_parts.py,
#              projects/behemoth_eye/eye/tests/test_the_save_line_carries_its_reads.py,
#              projects/behemoth_eye/eye/tests/test_the_save_line_names_files_written_or_skipped.py.
#  Uses      : stdlib json, os, time, datetime, pathlib.
#  Description:
#    The seconds each part of one Eye save took, by name: the Eye's own
#    file, the books beside it, hierarchy.json and concept_web.json. A save
#    that was not due records nothing. The chat turn puts these seconds in
#    its receipt, so a save's total time and each file write show apart.
#    BUILD_LOG 2206 (2026-11-23): every written save also adds one line to
#    save_phases.jsonl beside the Eye (SavePhaseLog), whichever step saved -
#    train_chat runs seldom, so its receipt alone left the 2201 marks unseen.
#    BUILD_LOG 2737: callers can attach the save timer's UTC started_at beside the existing writer PID and at.
#    BUILD_LOG 2968 (2026-12-15; Muse 3803): and the room cycle - reads of a pair let go before, distinct pairs
#    read back, and pairs in memory when room was made (eye/room_cycle.py).
#    BUILD_LOG 2422 (2026-11-29; Muse 2706): the same line carries how many
#    pairs this save wrote and how many pairs this process read back (and of
#    those, from the tensor book) since its last save (ReadsSinceSave), so
#    "files written against pairs read" comes from one record.
#    BUILD_LOG 2741 (Muse 3257): the same line carries the saving process's
#    peak memory so far and the peak on the log's last line that had one
#    (SaveMemory), so a before/after of a save change is one line.
#    BUILD_LOG 2975 (2026-12-15; Muse 3815): the line names the step that saved
#    ("step": the supervisor's child verb, or "runner" for the runner's own
#    save), so a teach save is told from a task trial on the line itself, and
#    it says which read numbers count since the last save and which are levels.
#    BUILD_LOG 2986 (Muse 3824): and "company_overlap" (eye/company_mark.py), the
#    company reads an earlier child probably read too, filed apart from read_again.
#  User intention (Andrew, 2026-11-11 21:31): "It works in chunks of time and
#    not in the moment ... even if we need to breake things into smaller
#    parts" — the save's parts are measured so the slow one can be found.
# ============================================================================
from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

# Intention (BUILD_LOG 2206): the log's name in the Eye's own folder.
LOG_NAME = "save_phases.jsonl"
# Intention (BUILD_LOG 2975; Muse 3815): the name of the setting the supervisor hands a child with its step's verb
# (warp2/record/supervisor.py STEP_ENV is the same text); unset in the runner itself.
STEP_ENV = "WARP3_CHILD_STEP"
# Intention (BUILD_LOG 2975; Muse 3815): the step named on a save made outside any supervised child.
RUNNER_STEP = "runner"


class SavePhases:
    """The seconds each named part of one save took, in the order they ran."""

    def __init__(self, clock=time.monotonic) -> None:
        """Intention: the clock starts when the save starts; no part is measured yet."""
        self._clock = clock
        # Intention (BUILD_LOG 2737): wall-clock identity of this save's start, separate from its final log time.
        self.started_at = datetime.now(timezone.utc).isoformat()
        self._last = clock()
        self.seconds: dict = {}

    def mark(self, name: str) -> float:
        """Intention: the part named here ended now; its seconds are the time since the last mark."""
        now = self._clock()
        spent = max(0.0, now - self._last)
        self.seconds[str(name)] = round(self.seconds.get(str(name), 0.0) + spent, 3)
        self._last = now
        return spent

    def total(self) -> float:
        """Intention: the whole save's measured seconds — the sum of its parts."""
        return round(sum(self.seconds.values()), 3)


class ReadsSinceSave:
    """How many pairs one process read back since its last save, and how many the save wrote."""

    # Intention (BUILD_LOG 2422): the counters of keeping.ROOM this line carries.
    COUNTED = ("read_back", "read_from_book", "read_again")
    # Intention (BUILD_LOG 2968; Muse 3803): the room cycle's levels for this process, carried as they stand -
    # distinct pairs read back so far and pairs in memory the last time room was made (eye/room_cycle.py).
    LEVELS = ("distinct_read_back", "resident_when_full")
    # Intention (BUILD_LOG 2970; Muse 3807): the same, split by why a pair was read (part, company, own) - as they
    # stand for this process, so company and parts can be told apart in what comes and goes.
    BY_KIND = ("read_again_by_kind", "distinct_by_kind")

    @classmethod
    def labels(cls) -> dict:
        """Intention (BUILD_LOG 2975; Muse 3815: "Label them on the face - level vs since-last-save"): which of the
        line's read numbers count since the last save and which are levels for the whole process."""
        return {"since_last_save": ["pairs_written", *cls.COUNTED], "level_for_process": [*cls.LEVELS, *cls.BY_KIND]}

    def __init__(self) -> None:
        """Intention: nothing was counted before the process's first save, so its first line counts from zero."""
        self._before = {name: 0 for name in self.COUNTED}

    def take(self, room: dict, pairs_written) -> dict:
        """Intention (BUILD_LOG 2422; Muse 2706: "all three from the save record"): what was read since the last
        take and what this save wrote, for the save's line; the counts now become the next take's start. A count
        that went down (a new process's ROOM) counts from zero again rather than going negative."""
        line = {"pairs_written": int(pairs_written or 0)}
        for name in self.COUNTED:
            now = int((room or {}).get(name, 0) or 0)
            before = self._before.get(name, 0)
            line[name] = now - before if now >= before else now
            self._before[name] = now
        for name in self.LEVELS:
            line[name] = int((room or {}).get(name, 0) or 0)
        for name in self.BY_KIND:
            line[name] = {str(k): int(v) for k, v in dict((room or {}).get(name) or {}).items()}
        return line


class SaveMemory:
    """The saving process's memory, and the peak the log's last line carried."""

    # Intention (BUILD_LOG 2741): only the log's end is read for the last peak - the log grows every save.
    TAIL_BYTES = 65536

    @staticmethod
    def now() -> dict:
        """Intention (BUILD_LOG 2741; Muse 3257): this process's peak memory so far and its memory now, in MB -
        on Windows the peak working set, elsewhere the most it ever held. {} when it cannot be read."""
        try:
            import psutil
            info = psutil.Process().memory_info()
            peak = getattr(info, "peak_wset", None)
            if peak is None:
                import resource
                peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
            return {"process_peak_mb": round(int(peak) / 2**20), "now_mb": round(int(info.rss) / 2**20)}
        except Exception:  # fault: ok - the save never fails for its log; the line then has no memory
            return {}

    @classmethod
    def last_peak(cls, path) -> int | None:
        """Intention (BUILD_LOG 2741): the peak on the log's last line that carried one, None when none did."""
        try:
            with open(path, "rb") as handle:
                handle.seek(0, os.SEEK_END)
                handle.seek(max(0, handle.tell() - cls.TAIL_BYTES))
                tail = handle.read().decode("utf-8", "replace").splitlines()
        except OSError:  # fault: ok - no log yet (or unreadable): there is no last peak to set beside this one
            return None
        for text in reversed(tail):
            try:
                peak = json.loads(text).get("memory", {}).get("process_peak_mb")
            except (ValueError, AttributeError):
                continue
            if peak is not None:
                return int(peak)
        return None

    @classmethod
    def line(cls, path) -> dict:
        """Intention (BUILD_LOG 2741): this save's memory beside the peak the last line carried."""
        memory = cls.now()
        if memory:
            memory["previous_peak_mb"] = cls.last_peak(path)
        return memory


class SavePhaseLog:
    """Every written save's part seconds, one line each, beside the Eye."""

    def __init__(self, home) -> None:
        """Intention: the log lives in the Eye's own folder."""
        self.path = Path(home) / LOG_NAME

    def add(self, seconds: dict, mixes=None, carry=None, reads=None, files=None, web=None, inside=None,
            books=None, started_at=None, overlap=None) -> str:
        """Intention (BUILD_LOG 2206; Grok 731 via Muse 2242): one line per written save - when, which process,
        each part's seconds, their total and the mix work - so the slow part shows on every save, whichever step
        saved. Gives "" when written, else why not (the caller says it aloud): the save never fails for its log.
        BUILD_LOG 2219 (Codex 583 via Muse 2273): the hierarchy carry's way of reading ("how": trusted by stat,
        checked clean, hashed, missed, stale, no record) and what it learned ("clean", "since") on the same line
        as "hierarchy_before", so its seconds show which path ran without joining records.
        BUILD_LOG 2422 (Muse 2706): "reads" (ReadsSinceSave.take) - pairs this save wrote, pairs read back since the
        last save - on the same line, so the two numbers the 2421 mark compares come from one record."""
        line = {"at": datetime.now(timezone.utc).isoformat(), "pid": os.getpid(), "seconds": dict(seconds),
                "total": round(sum(float(v) for v in seconds.values()), 3), "mixes": dict(mixes or {}),
                "step": os.environ.get(STEP_ENV) or RUNNER_STEP}
        if started_at is not None:
            line["started_at"] = str(started_at)
        if carry is not None:
            line["carry"] = dict(carry)
        if reads is not None:
            line["reads"] = dict(reads)
            line["reads_are"] = ReadsSinceSave.labels()
        # Intention (BUILD_LOG 2530; Codex 737 via Muse 2927): each file the save was asked to write - written whole
        # or skipped as the same bytes, its bytes and seconds - and the web key's decision (action, reason), on the
        # same line as the part seconds, so a mix-due save's rewrites are told from its skips without joining records.
        if files is not None:
            line["files"] = dict(files)
        if web is not None:
            line["web"] = dict(web)
        # Intention (BUILD_LOG 2531; Codex 738 via Muse 2931): the inside of eye_pt (eye/save_inside.py) - pairs,
        # apart, tidy, kept, home seconds and the pairs/apart seen, lazy and written - so the next change aims at the
        # stage that costs, not at the payload's size alone.
        if inside is not None:
            line["eye_pt_inside"] = dict(inside)
        # Intention (BUILD_LOG 2539; Codex 743 via Muse 2949): the jobs inside "books" (eye/books_inside.py) - each
        # job's seconds, tensor-book writes and bytes - so the part is not read as one write.
        if books is not None:
            line["books_inside"] = dict(books)
        # Intention (BUILD_LOG 2986; Muse 3824): how many of this child's company reads the newest earlier child
        # probably read too (eye/company_mark.py) - filed apart from read_again, with what it is on its face.
        if overlap is not None:
            line["company_overlap"] = dict(overlap)
        # Intention (BUILD_LOG 2741; Muse 3257): the saving process's peak memory beside the last line's peak.
        memory = SaveMemory.line(self.path)
        if memory:
            line["memory"] = memory
        try:
            with open(self.path, "a", encoding="utf-8") as out:
                out.write(json.dumps(line, ensure_ascii=False) + "\n")
        except OSError as why:
            return f"{self.path}: {type(why).__name__}: {why}"
        return ""
