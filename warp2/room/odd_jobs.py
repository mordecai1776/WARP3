# WARP3/warp2/room/odd_jobs.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/odd_jobs.py
#  Used by   : warp2/work/card_beat.py (the runner's beat: `look` every beat); by hand:
#              python -m warp2.room.odd_jobs look <state>   (one look, as the beat does it)
#              python -m warp2.room.odd_jobs run <state> <job name>   (the child the look starts); tests.
#  Uses      : warp2/room/budget.py (Budget - one reading of the room), warp2/record/kept_file.py,
#              warp2/room/odd_job.py (OddJob, room_folder), warp2/room/old_vault_job.py (OldVault),
#              warp2/corpus/convert/outside.py (the door for things from outside), warp2/vault/mined/run.py (a dig);
#              psutil; stdlib os, subprocess, sys, time, pathlib.
#  Description:
#    ODD JOBS DONE IN MEMORY THAT IS FREE. Every beat the room is read. When memory is free beyond what the rest of
#    the machine is owed, and no odd job is running, the first job on the list that has work is started as a child
#    of its own, below normal priority, so it takes what is spare and nothing else. The list is in order: the
#    first job with work always goes first. One odd job runs at a time (state/room/odd_job.now.json says which).
#    While it runs its memory is measured, and the most it took is kept (state/room/odd_jobs.json); next time it
#    is started only when that much is spare. When the machine comes short, the job is asked to stop (a stop
#    file); it stops at its next safe place - never cut in the middle of a write - and is started again when the
#    room is back. Nothing here is a set number: spare is measured, and a job's need is what it was seen to take.
#    THE LIST NOW: the transfer (what state/room/transfer.json names - folders outside the warp - brought into the
#    KG through the warp's own door and removed from outside as each file is proved), then the old vault taken into
#    the KG file by file (old_vault_job.py; before it, since BUILD_LOG 2311, the side steps that have waited too long,
#    side_step_jobs.py), BUILD_LOG 2307), then a dig of the vault's mine.
#    (BUILD_LOG 2391) Between the side steps and the old vault: the old zlib evidence files taken out once proved.
#    (BUILD_LOG 2378) THE TRANSFER STANDS ASIDE WHEN IT CAN DO NO MORE. A run that went through a whole folder and
#    brought nothing in keeps what the folder held then (state/room/transfer_left.json: files, bytes, newest write).
#    While the folder still holds exactly that, the transfer has no work, and the jobs below it get the spare
#    memory. A file added, changed or taken away outside makes it work again. Seen 2026-11-27 09:24 to 11-28 14:30:
#    172 files it could keep no smaller were left, and it was started 603 times for nothing, each time ahead of
#    the dehydrate, tag and pieces book jobs, which had no turn in spare memory for a day and a half.
#  User intention (Andrew, 2026-11-26 23:26): "Let's have a system put in that takes advantage of free ram when it
#    is there and have it do odd jobs that would be done other places there but for now we will have the transfer
#    at the top of the list until it is done." BUILD_LOG 2306.
# ============================================================================
"""Odd jobs run as children in the memory that is spare, the first on the list first, one at a time."""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

from warp2.record.kept_file import read_kept, write_kept
from warp2.record.swallowed import noted


from warp2.room.compression_mine_job import DigTheCompression
from warp2.room.lab_mine_job import DigTheLab
from warp2.room.odd_job import OddJob, room_folder
from warp2.room.old_vault_job import OldVault
from warp2.room.side_step_jobs import SIDE_STEP_JOBS


LEFT = "transfer_left.json"


def held_now(folder) -> list:
    """Intention: what a folder outside holds now, as [files, bytes, newest write time] - the same three while
    nothing in it was added, changed or taken away. A file gone between the listing and the reading is not counted."""
    files = bytes_held = newest = 0
    for path in Path(folder).rglob("*"):
        try:
            if not path.is_file():
                continue
            seen = path.stat()
        except OSError:  # fault: ok a file gone since the listing is not there to count
            continue
        files, bytes_held, newest = files + 1, bytes_held + int(seen.st_size), max(newest, int(seen.st_mtime_ns))
    return [files, bytes_held, newest]


def whole_and_empty(done) -> bool:
    """Intention: whether a run went through its whole folder itself and brought nothing in - not one that another
    run was doing, and not one that took files (the folder is then different and is gone through again)."""
    return isinstance(done, dict) and not done.get("other_run") and not done.get("files") and bool(done.get("left"))


class Transfer(OddJob):
    """Intention (Andrew 2026-11-26 23:26: "the transfer at the top of the list until it is done"): every folder
    named in state/room/transfer.json ({collection: folder outside the warp}) brought into the KG through the
    warp's own door - dehydrated, then coded, never put in twice - and removed from outside as it goes in."""

    name = "transfer"
    adapts = True

    def places(self, state) -> dict:
        """Intention: the folders to bring in, by the collection each is kept as; only the ones still there."""
        said = read_kept(room_folder(state) / "transfer.json", dict)
        return {str(c): Path(f) for c, f in (said or {}).items() if Path(f).is_dir()}

    def waits(self, state) -> bool:
        """Intention (BUILD_LOG 2378): there is work while a named folder holds files a whole run has not already
        gone through and left - the folder as it is now is not the folder the last such run left behind."""
        left = read_kept(room_folder(state) / LEFT, dict) or {}
        return any(now[0] and now != left.get(collection)
                   for collection, now in ((c, held_now(f)) for c, f in self.places(state).items()))

    def work(self, state, stop, say) -> None:
        """Intention: each named folder through the door, in turn, until done or told to stop. A run that went
        through a whole folder and brought nothing in keeps what the folder holds, so it is not gone through again
        until it changes (BUILD_LOG 2378)."""
        from warp2.corpus.convert.outside import bring_in
        for collection, folder in self.places(state).items():
            if stop():
                return
            done = bring_in(state, collection, folder, say=say, stop=stop)
            if whole_and_empty(done) and not stop():
                left = read_kept(room_folder(state) / LEFT, dict) or {}
                left[collection] = held_now(folder)
                write_kept(room_folder(state) / LEFT, left)
                say(f"{collection}: {left[collection][0]:,} files are left that this run could not bring in; the "
                    f"transfer stands aside until that folder changes")


class TakeOutEvidence(OddJob):
    """Intention (BUILD_LOG 2391; Andrew 2026-11-28 18:58: "1yes"): the old zlib evidence files taken out once the
    corpus holds each payload and has given it back exactly (warp2/record/evidence_take_out.py) - after the side
    steps that dehydrate, before the old vault."""

    name = "take_out_old_evidence"

    def waits(self, state) -> bool:
        """Intention: there is work while an evidence folder has a sweep part way, none yet, or a corpus that has
        grown since its last whole sweep."""
        from warp2.record.evidence_take_out import has_work
        return has_work(state)

    def work(self, state, stop, say) -> None:
        """Intention: each evidence folder gone on with until told to stop; what each came to is said."""
        from warp2.record.evidence_take_out import take_out
        for said in take_out(state, stop):
            say(f"{said['home']}: {said['taken']:,} old files taken out ({said['bytes'] / 2 ** 20:.1f} MB), "
                f"{said['not_held']:,} left that the corpus does not hold yet; "
                + ("the sweep is whole" if said["ended"] else "stopped part way, carried on next time"))


class Dig(OddJob):
    """Intention: the vault's mine dug a stretch at a time (Andrew 2026-11-20: the mine should keep improving the
    vault) - work that otherwise only happens a few rows at a touch."""

    name = "dig_the_mine"

    def waits(self, state) -> bool:
        """Intention: the mine always has more to dig while the vault is there."""
        return (Path(state) / "vault" / "mined").is_dir()

    def work(self, state, stop, say) -> None:
        """Intention: one stretch after another until told to stop."""
        from warp2.vault.mined import run
        while not stop():
            run.main(Path(state), run.STRETCH, say=say)


# Intention: the list, in order - the first job that has work goes first. (BUILD_LOG 2427; Andrew, 2026-11-29
# 15:19: "The lab should be in the warp now and be a mine. There should also be a mine for the internal
# compression.") The three mines go at the end, after the work that moves things in and keeps them small: they
# always have more to dig, so anything that can be finished goes first. Among themselves: the lab's mine (it
# makes the Eye's pairs better), then the compression mine (it makes everything the warp writes smaller), then
# the vault's. Each sizes its own work to the room, so whatever is spare is enough for them.
JOBS = (Transfer(), *SIDE_STEP_JOBS, TakeOutEvidence(), OldVault(), DigTheLab(), DigTheCompression(), Dig())


def _alive(pid) -> bool:
    """Intention: whether a process with this number is still there."""
    try:
        import psutil
        return bool(pid) and psutil.pid_exists(int(pid))
    except Exception:  # fault: ok no reading of the process list is read as "not known to be there": a job is started
        return False


def _taken(pid) -> int:
    """Intention: the memory a process and its children hold now, in bytes (nought when it cannot be read)."""
    try:
        import psutil
        main = psutil.Process(int(pid))
        every = [main, *main.children(recursive=True)]
        # Intention (BUILD_LOG 2317): what they hold in the machine's memory (seen 01:42: the transfer's child had
        # 7.1 GB set aside and 0.4 GB in memory - counting what was set aside made its need look like 7 GB)
        return sum(int(p.memory_info().rss) for p in every)
    except Exception:  # fault: ok a process gone between two looks took nothing now
        return 0


def _start(state, job) -> int:
    """Intention: the job's child started on its own, below normal priority, its lines kept in a log beside the
    slot; its process number."""
    home = room_folder(state)
    home.mkdir(parents=True, exist_ok=True)
    quiet = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
    with (home / f"odd_job_{job.name}.log").open("ab") as out:
        child = subprocess.Popen([sys.executable, "-B", "-u", "-m", "warp2.room.odd_jobs", "run", str(state), job.name],
                                 stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                 cwd=str(Path(__file__).resolve().parents[2]), creationflags=quiet, close_fds=True)
    return int(child.pid)


class Slot:
    """Intention: the one place an odd job runs in - which job, which process, since when - and the stop asked of it."""

    def __init__(self, state, alive=_alive) -> None:
        """Intention: the slot's file and its stop file, under state/room."""
        self.file, self.stop_file, self.alive = room_folder(state) / "odd_job.now.json", room_folder(state) / "odd_job.stop", alive

    def running(self) -> dict | None:
        """Intention: the job running now ({name, pid, since}), or None when the slot is empty or its process gone."""
        now = read_kept(self.file, dict) or {}
        return now if now.get("pid") and self.alive(now["pid"]) else None

    def take(self, name: str, pid: int) -> None:
        """Intention: the slot given to a job just started; any old stop taken away."""
        self.stop_file.unlink(missing_ok=True)
        write_kept(self.file, {"name": name, "pid": int(pid), "since": time.time()})

    def ask_stop(self) -> bool:
        """Intention: the running job asked to stop at its next safe place; whether this is the first asking."""
        if self.stop_file.exists():
            return False
        self.stop_file.parent.mkdir(parents=True, exist_ok=True)
        self.stop_file.write_bytes(b"")
        return True

    def stop_asked(self) -> bool:
        """Intention: whether the running job has been asked to stop."""
        return self.stop_file.exists()


class Turns:
    """When each job last had the slot, so the jobs take turns instead of standing in a fixed queue.

    Intention (Andrew, 2026-11-30: asked how it is all going, and the answer was that two of the mines he asked
    for had never run; BUILD_LOG 2459): the list was kept strictly - the first job with work went, and a job below
    it was never started in its place (2316). `keep_in_the_pieces_book` has work nearly always and sits above the
    two mines, so `dig_the_lab` and `dig_the_compression` had no turn in the whole day since they were built: no
    log, no line in the needs file. Now the job that has gone longest without a turn goes first among those with
    work, which is the rule the side steps already use for themselves (warp2/work/side/turns.py _fair_turn).
    A job that has never had a turn has waited the longest there is, so a new job runs at once.
    """

    def __init__(self, state) -> None:
        """Intention: read when each job last started; kept in state/room/odd_job_turns.json."""
        self.file = room_folder(state) / "odd_job_turns.json"
        self.known = read_kept(self.file, dict) or {}

    def took(self, name: str, now: float | None = None) -> None:
        """Intention: this job has the slot as of now."""
        self.known[str(name)] = float(time.time() if now is None else now)
        write_kept(self.file, self.known)

    def waited(self, name: str, now: float | None = None) -> float:
        """Intention: how long since this job last had the slot, in seconds. A job that has never had one has
        waited since the clock began, which puts it first."""
        now = float(time.time() if now is None else now)
        return max(0.0, now - float(self.known.get(str(name), 0.0)))


class Needs:
    """Intention: the most each job was seen to take while it ran - what must be spare before it is started again."""

    def __init__(self, state) -> None:
        """Intention: read what is known; kept in state/room/odd_jobs.json."""
        self.file = room_folder(state) / "odd_jobs.json"
        self.known = read_kept(self.file, dict) or {}

    def of(self, name: str) -> int:
        """Intention: what this job needs spare, in bytes; nought while it has never been measured."""
        return int((self.known.get(name) or {}).get("peak", 0))

    def saw(self, name: str, taken: int) -> None:
        """Intention: a measure of a running job - the most THIS RUN has been seen to take, and the need raised at
        once when it goes above it (a job already over its need must not be started again below it)."""
        taken = max(0, int(taken))
        row = dict(self.known.get(name) or {})
        if taken <= int(row.get("run", 0)) and taken <= int(row.get("peak", 0)):
            return
        row["run"] = max(taken, int(row.get("run", 0)))
        row["peak"] = max(taken, int(row.get("peak", 0)))
        self.known[name] = row
        write_kept(self.file, self.known)

    def ended(self) -> None:
        """Intention (BUILD_LOG 2409): THE NEED COMES DOWN AGAIN. A run that took less than the need moves it
        HALFWAY DOWN towards what that run took - the rule the side steps' own peaks already use
        (warp2/room/peaks.py, BUILD_LOG 1482). Before, the need only ever went up, so one bad run shut a job out
        for good: dehydrate_what_is_not peaked at 5,416,407,040 bytes in the turn that stuck on 2026-11-28, and
        from then on it was only started when 5.4 GB was spare - and the jobs below it on the list, which are
        never started in its place, waited with it. Called when no job is running, for every job with a run to
        settle; `last` keeps what that run took."""
        changed = False
        for name, row in list(self.known.items()):
            if not isinstance(row, dict) or "run" not in row:
                continue
            ran, was = int(row.get("run", 0)), int(row.get("peak", 0))
            self.known[name] = {"peak": ran if ran >= was or was <= 0 else (was + ran) // 2, "last": ran,
                                "runs": int(row.get("runs", 0)) + 1}
            changed = True
        if changed:
            write_kept(self.file, self.known)


def look(state, budget=None, jobs=JOBS, start=_start, alive=_alive, taken=_taken, record=None) -> dict:
    """Intention: one look, as the beat makes it. A running job is measured, and asked to stop when the machine is
    short or when another job's turn has come. With none running and memory spare, the job that has work, has gone
    longest without a turn and fits the room is started (BUILD_LOG 2459).
    What was done: {"did": "started"|"asked to stop"|"running"|"waiting for room"|"nothing", "job", "spare", "short"}."""
    from warp2.room.budget import Budget
    reading = (budget or Budget()).reading(held=False)
    known = reading.get("free_known", True)
    spare = int(reading["new"]) if known else 0
    short = max(0, int(reading["owed"]) - int(reading["free"])) if known else 0
    slot, needs, turns = Slot(state, alive), Needs(state), Turns(state)
    now = slot.running()
    slot_pid = now.get("pid") if now is not None else None

    def said(did, job, reason, first=None, need=None, adapts=None, higher=None, stop_reason=None):
        """Intention: record the values this decision used, without re-reading or changing its result."""
        result = {"did": did, "job": job, "spare": spare, "short": short}
        if record is not None:
            row = {**result, "spare": spare if known else None, "short": short if known else None,
                   "decision_result": result, "reason": reason, "free_known": reading.get("free_known"),
                   "decision_known": known, "free_from": reading.get("free_from"),
                   "free": reading.get("free") if known else None, "owed": reading.get("owed"),
                   "new": reading.get("new") if known else None,
                   "running_pid": slot_pid, "job_order": [item.name for item in jobs],
                   "first_waiting_job": first, "need": need, "adapts": adapts,
                   "higher_job": higher, "stop_reason": stop_reason}
            try:
                record(row)
            except Exception as exc:  # Intention: a diagnostic write must not change a scheduling decision; its failure is said.
                noted("warp2/room/odd_jobs.py:look.record", exc)
        return result

    if now is None:
        # Intention (BUILD_LOG 2409): with nothing running, every job that has a run to settle settles it - its
        # need moves to what that run took, or halfway down towards it. This is the only place a need comes down.
        needs.ended()
    # Intention (BUILD_LOG 2459): a job that cannot be started now does not decide anything - whether it blocks
    # another, and whether the running job is stopped for it. A job that sizes itself to the room always fits.
    def fits(job) -> bool:
        return True if getattr(job, "adapts", False) else spare >= needs.of(job.name)

    # Intention: the job running is not asked whether it has work - it is working. Only the others are asked, as
    # they were when the list was walked from the top (BUILD_LOG 2311).
    waiting = [job for job in jobs
               if (now is None or job.name != now["name"]) and job.waits(state)]
    # Intention (BUILD_LOG 2459): THE JOBS TAKE TURNS. The one that has gone longest without a turn goes first,
    # among those that have work. The strict list (2316) starved the jobs at the bottom for days: the pieces book
    # has work nearly always, so dig_the_lab and dig_the_compression never ran at all.
    in_turn = sorted(waiting, key=lambda job: -turns.waited(job.name))
    if now is not None:
        needs.saw(now["name"], taken(now["pid"]))
        # Intention (BUILD_LOG 2311, 2459): the running job is asked to stop when the machine is short, or when a
        # job that fits has waited longer than this one has been running - so a long job cannot hold the slot past
        # another's turn, and a job that could not be started anyway never takes the slot from the one working.
        ran_for = max(0.0, time.time() - float(now.get("since") or time.time()))
        ahead = next((job.name for job in in_turn if fits(job) and turns.waited(job.name) > ran_for), None)
        why_stop = ("its turn and memory" if ahead and short > 0 else
                    "its turn" if ahead else "memory" if short > 0 else None)
        if (short > 0 or ahead) and slot.ask_stop():
            return said("asked to stop", now["name"], why_stop, first=ahead, higher=ahead, stop_reason=why_stop)
        return said("running", now["name"], "unread memory" if not known else "already running",
                    first=ahead, higher=ahead, stop_reason=why_stop)
    if spare > 0:
        for job in in_turn:
            # Intention: adapting jobs never consult this threshold; telemetry must not add that read.
            need = None if job.adapts else needs.of(job.name)
            measured_need = need if job.name in needs.known else None
            if fits(job):
                slot_pid = start(state, job)
                slot.take(job.name, slot_pid)
                turns.took(job.name)
                return said("started", job.name, "the waiting job whose turn it is and that fits",
                            first=in_turn[0].name, need=measured_need, adapts=job.adapts)
        # Intention (BUILD_LOG 2316, kept): with every waiting job needing more room than is spare, the one whose
        # turn it is waits for the room rather than a job below it being run in its place - that is what stopped
        # the old vault being started and stopped 99 times behind the transfer's 9 GB.
        if in_turn:
            first = in_turn[0]
            return said("waiting for room", first.name, "every waiting job needs more room than is spare",
                        first=first.name, need=None if first.adapts else needs.of(first.name),
                        adapts=first.adapts)
    return said("nothing", None, "unread memory" if not known else "no spare room" if spare <= 0 else "no waiting job")


def _child_say(line, **_print_options) -> None:
    """Intention: a line from the odd job's child into its log, timed and flushed at once; print's own options
    (flush, end) that a job's work passes are taken and the line is still flushed."""
    print(time.strftime("%H:%M:%S"), line, flush=True)


def run(state, name: str, jobs=JOBS, say=None) -> None:
    """Intention: the child's body - the named job's work, until it is done or the stop file is there."""
    # Intention (BUILD_LOG 2321; seen 2026-11-27: dig_the_mine stopped 45 times on its first line because the mine
    # says its lines with flush=True): the child's voice takes what print takes, and always flushes.
    say = say or _child_say
    slot = Slot(state)
    job = {j.name: j for j in jobs}[name]
    say(f"odd job {name}: started in spare memory")
    job.work(Path(state), slot.stop_asked, say)
    # Intention: priority preemption uses the same flag as memory pressure;
    # the flag proves a stop was requested, not which condition requested it.
    say(f"odd job {name}: " + ("stopped - stop requested" if slot.stop_asked() else "nothing left to do now"))


def main(args: list) -> None:
    """Intention: by hand or as the child - `look <state>` or `run <state> <job name>`."""
    if args[0] == "run":
        run(Path(args[1]), args[2])
    else:
        print(look(Path(args[1])), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
