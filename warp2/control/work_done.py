# WARP3/warp2/control/work_done.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/control/work_done.py
#  Used by   : warp2/control/supervisor.py (RunnerSupervisor.observe - every look at a healthy runner); tests.
#  Uses      : psutil (processor time of the warp's own processes and of the whole machine);
#              warp2/record/kept_file.py (the least share a whole step ever did, kept across restarts).
#  Description:
#    HOW MUCH WORK THE STEP IN FLIGHT IS ACTUALLY DOING, AND WHAT THAT SAYS OF A STEP PAST ITS TIME.
#    Time alone does not say a step is broken (Andrew, 2026-09-11: "take away the deadlines and have it more
#    reactive" - steps were being ended for running long while still working). So time is only the trigger. For
#    the step in flight the processor time of the warp's own processes (each registered one and everything under
#    it) is read at every look:
#      * A step that ends inside its time leaves the share of a processor it used over its whole run. The LEAST
#        such share any whole step has shown is kept - what "doing work" has never been less than on this machine.
#      * A step past its time is watched from the moment it is first seen past it. Over as many looks as the
#        supervisor already asks for before it acts, the share it used since then is set against that least:
#          under it  -> STUCK: past its time and doing less than any step that ever finished;
#          at or over -> SLOW: past its time and working - and the share of the machine OTHER programs took in
#                        the same stretch is said beside it, so "starved" can be told from "broken".
#        With no finished step to compare with yet, it can only be called slow.
#    Nothing is set here: the least share is measured, and the count of looks is the supervisor's own.
#    THE GRAPHICS CARD (BUILD_LOG 2614): a step working on the card shows little processor work. Before a step is
#    called stuck, the card's own tool is asked whether any of the warp's processes holds it; if one does, the
#    step is slow, not stuck. How much of the card it uses is not measured - only that it holds it.
#  User intention (Andrew, 2026-12-04 00:25): "there should be a system that allocate time and compute to task
#    and uses that to check weather it is not working properly". BUILD_LOG 2611.
# ============================================================================
"""Whether the step in flight is working, slow or stuck - by the processor time its processes really use."""
from __future__ import annotations

from pathlib import Path

KEPT = "work_shares.json"
STUCK, SLOW = "stuck", "slow"


def family_seconds(pids) -> float:
    """Intention: the processor seconds used so far by these processes and everything under them; a process
    that has gone, or will not answer, adds nothing."""
    import psutil
    total, seen = 0.0, set()
    for pid in pids:
        try:
            top = psutil.Process(int(pid))
            family = [top] + top.children(recursive=True)
        except (psutil.Error, OSError, ValueError):  # fault: ok a process that is gone has no time to add
            continue
        for one in family:
            if one.pid in seen:
                continue
            seen.add(one.pid)
            try:
                times = one.cpu_times()
                total += float(times.user) + float(times.system)
            except (psutil.Error, OSError):  # fault: ok it ended between the listing and the reading
                continue
    return total


def family_pids(pids) -> set:
    """Intention: these processes and everything under them, by number."""
    import psutil
    found = set()
    for pid in pids:
        try:
            top = psutil.Process(int(pid))
            found.update([top.pid] + [one.pid for one in top.children(recursive=True)])
        except (psutil.Error, OSError, ValueError):  # fault: ok a process that is gone holds nothing
            continue
    return found


def card_held(pids):
    """Intention (BUILD_LOG 2614): whether any of the warp's own processes holds the graphics card now - asked of
    the card's own tool, by process number. None when it cannot be asked (no card, no tool, no answer in time):
    then only processor time speaks."""
    import subprocess
    try:
        said = subprocess.run(["nvidia-smi", "--query-compute-apps=pid", "--format=csv,noheader"],
                              capture_output=True, text=True, timeout=10.0)   # fault: ok ten seconds for a tool that answers in under one; past that it is no answer
    except (OSError, subprocess.SubprocessError):  # fault: ok no card or no tool is no answer - then only processor time speaks
        return None
    if said.returncode != 0:
        return None
    holding = {int(line) for line in said.stdout.split() if line.strip().isdigit()}
    return bool(holding & family_pids(pids))


def machine_seconds() -> float:
    """Intention: the processor seconds the whole machine has spent working (not idle) since it started."""
    import psutil
    times = psutil.cpu_times()
    return float(times.user) + float(times.system)


class LeastShare:
    """Intention: the least share of a processor any whole step has used while ending inside its time - kept."""

    def __init__(self, folder) -> None:
        """Intention: read from the kept file beside the supervisor's own record; none yet reads as none."""
        from warp2.record.kept_file import read_kept
        self.path = Path(folder) / KEPT
        self.said = dict(read_kept(self.path, dict))

    def least(self):
        """Intention: the least share measured, or None when no whole step has been measured yet."""
        held = self.said.get("least")
        if isinstance(held, bool) or not isinstance(held, (int, float)):
            return None
        return float(held)

    def learn(self, share: float, verb: str) -> None:
        """Intention: one whole step's share taken in; the least is kept with the step that showed it."""
        from warp2.record.kept_file import write_kept
        steps = int(self.said.get("steps") or 0) + 1
        now = self.least()
        if now is None or share < now:
            self.said = {"least": float(share), "of": str(verb), "steps": steps}
        else:
            self.said["steps"] = steps
        write_kept(self.path, self.said)


class StepWork:
    """Intention: one look at a time, how much the step in flight has worked - and, past its time, what that says."""

    def __init__(self, folder, looks_needed: int, family=family_seconds, machine=machine_seconds,
                 card=card_held) -> None:
        """Intention: where the least share is kept, how many looks a verdict of stuck needs (the supervisor's own
        count), and how processor time is read (a test hands in its own)."""
        self.shares, self.needed = LeastShare(folder), int(looks_needed)
        self.family, self.machine, self.card = family, machine, card
        self.step = None      # the step being followed: its key, where its time began, whether it went past its time
        self.past = None      # from when it was first seen past its time: the readings then, and the looks since

    def look(self, step: dict, pids, now: float) -> dict:
        """Intention: the step as it is at this look; {} when no step is known. Says `verdict` only past its time."""
        if not isinstance(step, dict) or not step.get("verb"):
            return {}
        verb = step["verb"]
        key = (str(verb), step.get("since"))
        used = float(self.family(pids))
        if self.step is None or self.step["key"] != key:
            self._ended(now)
            self.step = {"key": key, "began": now, "used": used, "last": now, "last_used": used, "went_past": False}
            self.past = None
        self.step["last"], self.step["last_used"] = now, used
        if not step.get("overdue"):
            return {"verb": key[0]}
        self.step["went_past"] = True
        if self.past is None:
            self.past = {"at": now, "used": used, "machine": float(self.machine()), "looks": 0}
            return {"verb": key[0], "verdict": SLOW, "why": "just seen past its time"}
        self.past["looks"] += 1
        wall = now - self.past["at"]
        if wall <= 0:
            return {"verb": key[0], "verdict": SLOW, "why": "no time has passed since it was seen past its time"}
        if used <= self.past["used"]:
            # Intention (BUILD_LOG 2645; seen live 2026-12-04 18:56: derive_work read as "share of a processor 0.0" for
            # 310 s while its own stack showed it decoding the KG's book and the runner's beat was fresh; it was
            # called STUCK and the warp was restarted - which cut a working step and sent the tree through the
            # start gate): NO PROCESSOR TIME AT ALL, WITH A FRESH BEAT, IS A READING THAT FAILED. A live runner's
            # beating thread alone uses some. The same rule a whole step already has (`_ended`); the look is not
            # counted toward stuck.
            self.past["looks"] -= 1
            return {"verb": key[0], "verdict": SLOW, "share_of_a_processor": None,
                    "why": "its processor time could not be read (none at all, while the runner's beat is fresh)"}
        share = max(0.0, used - self.past["used"]) / wall
        others = max(0.0, (float(self.machine()) - self.past["machine"]) / wall - share)
        least = self.shares.least()
        said = {"verb": key[0], "share_of_a_processor": round(share, 4), "others_share": round(others, 4),
                "least_a_whole_step_ever_used": least, "looks": self.past["looks"]}
        if least is None:
            return {**said, "verdict": SLOW, "why": "no whole step has been measured yet to compare it with"}
        if share < least and self.past["looks"] >= self.needed:
            # Intention (BUILD_LOG 2614): work on the graphics card shows little processor time. Before a step is
            # called stuck the card is asked whether the warp's own processes hold it; if they do it is slow.
            if self.card(pids):
                return {**said, "verdict": SLOW, "graphics_card": "held by the warp's processes",
                        "why": "past its time with little processor work, but its processes hold the graphics card"}
            return {**said, "verdict": STUCK, "why": "past its time and doing less work than any step that ever finished"}
        return {**said, "verdict": SLOW, "why": "past its time and working" if share >= least
                else "past its time and doing little - looked at too few times to say stuck"}

    def _ended(self, now: float) -> None:
        """Intention: the step that was being followed has ended - if it ended inside its time, the share of a
        processor it used over its whole run is taken in."""
        held = self.step
        if held is None or held["went_past"]:
            return
        wall, used = held["last"] - held["began"], held["last_used"] - held["used"]
        # Intention (seen live 2026-12-04 01:08: "least 0.0 of reopen_learned" after two steps): A WHOLE STEP THAT
        # READS AS NO PROCESSOR TIME AT ALL IS A READING THAT FAILED, NOT A MEASURE. Any step that ran used some.
        # Taken in, a nought makes "less than the least" impossible and nothing could ever be called stuck.
        if wall > 0 and used > 0:
            self.shares.learn(used / wall, held["key"][0])
