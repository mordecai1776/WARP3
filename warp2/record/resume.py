# WARP3/warp2/record/resume.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/resume.py
#  Used by   : warp2/record/pathway.py (wraps every step that must not be paid
#              for twice).
#  Uses      : warp2/record/receipts.py (what has already been done),
#              warp2/record/processes.py (who is writing the intent),
#              warp2/record/intent_now.py (the running step's key, BUILD_LOG 2878).
#  Description:
#    The policy that turns receipts into recovery: a step whose receipt says it
#    completed is not run again — its recorded result is handed back instead.
#  User intention (Andrew, 2026-08-27):
#    Answering the measured cost of WARP's kills: the last run ended by ALL_STOP
#    mid-generation and everything it had done that hour was paid for again from
#    the start. A kill should cost the current step, not the run.
#    Kept as its own file because the RECORD of what happened and the POLICY of
#    what to skip are different responsibilities, and only the second one is a
#    judgement call that might change.
# ============================================================================
from __future__ import annotations

from warp2.record.receipts import Receipts, key_for
from warp2.record.intent_now import within



# Intention: this process's identity — its pid and the moment it started
# (warp2/record/processes.py `identity`) — worked out once per process, since
# on Windows it costs a PowerShell call.
_THIS: dict = {}


def this_process() -> dict:
    """Intention: {"pid", "started"} for the process writing the record, or {}."""
    import os
    from warp2.record.processes import identity
    pid = os.getpid()
    if pid not in _THIS:
        found = identity(pid) or {}
        _THIS[pid] = {"pid": pid, "started": found.get("started", "")} if found else {}
    return _THIS[pid]

class Resume:
    """Run a step, or hand back the one already recorded as done.

    Intention: the caller writes the same line whether this is the first
    attempt or the fifth. Anything that has to be remembered to make that true
    lives here, not in the caller.
    """

    def __init__(self, receipts: Receipts, stamp: dict | None = None, enabled: bool = True) -> None:
        """Intention: keep the receipts, the stamp of this run, and whether resuming is switched on."""
        self.receipts = receipts
        self.stamp = stamp or {}
        # Intention: a switch, because resuming is a claim about the world being
        # unchanged since the last attempt, and there are runs where a person
        # wants everything done again from nothing. Off means "record as usual,
        # skip nothing" — never "record nothing".
        self.enabled = enabled

    # Intention: the key for a step, derived from what the step IS and the
    # versions in force. Exposed so a caller can ask about a step without
    # running it.
    def key(self, verb: str, target: str, payload: object = None) -> str:
        return key_for(verb, target, payload, self.stamp)

    def step(self, verb: str, target: str, fn, payload: object = None,
             effect_of=None, ok_if=None) -> dict:
        """Do this once, ever, for these versions.

        Intention: intent first, then the work, then the receipt with evidence
        of what it actually did — in that order, because a crash between the
        first two must look different from a crash between the last two.
        `effect_of` is how the caller says what to record as proof: given the
        returned value, it produces the small dict that shows the effect landed.
        `ok_if` is how the caller says what SUCCESS means for this step, because
        a body can return normally and still not have done the thing — a
        cancelled or refused run comes back as an ordinary value. Only a step
        that satisfies it is remembered as done.
        """
        key = self.key(verb, target, payload)
        if self.enabled:
            done = self.receipts.completed(key)
            if done:
                return {
                    "outcome": "already_done", "key": key,
                    "value": self.receipts.value_of(done),
                    "effect": done.get("effect", {}),
                }
        # Intention: WHO WROTE THE INTENT, so a pathway opened by another
        # process can tell a step still running from one whose process died.
        self.receipts.intent(key, verb, target, {"payload_kind": type(payload).__name__,
                                                 "by": this_process()})
        try:
            # Intention (BUILD_LOG 2878, Codex 869): while the body runs, its
            # intent key is the current one (intent_now.py), so work deep in
            # the step - a Giver settlement in do_work - names its step exactly.
            with within(key, verb):
                value = fn()
        except BaseException as exc:
            self.receipts.receipt(key, verb, target, "error", effect={"error": repr(exc)})
            raise
        succeeded = ok_if(value) if ok_if else True
        effect = effect_of(value) if effect_of else {}
        try:
            self.receipts.receipt(key, verb, target, "ok" if succeeded else "incomplete",
                                  effect=effect, value=value if succeeded else None)
        except ValueError as exc:
            # Intention (2026-11-20, BUILD_LOG 2143): a value that cannot be kept exactly (a tuple, a non-string key)
            # is THIS STEP's error, not the runner's end. 11:47 UTC the whole warp stopped because one side step's
            # answer held a tuple. The receipt is written as an error with the reason, nothing is remembered as
            # done, and the caller is told why ("unkept") so it records the step as failed and goes on.
            why = f"its answer could not be kept exactly: {exc}"
            self.receipts.receipt(key, verb, target, "error", effect={**effect, "error": why})
            return {"outcome": "unkept", "key": key, "value": value, "effect": effect, "error": why}
        return {"outcome": "ok" if succeeded else "incomplete", "key": key,
                "value": value, "effect": effect}
