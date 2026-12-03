# WARP3/warp2/record/receipts.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/receipts.py
#  Used by   : warp2/record/resume.py (asks what has already been done),
#              warp2/record/pathway.py (records intent and effect around every
#              mutation).
#  Uses      : warp2/record/journal.py (its own lane), warp2/record/evidence.py
#              (holds returned values), warp2/record/stamp.py (version drift),
#              warp2/util.py (sha256_hex, canonical).
#  Description:
#    What was ABOUT to be done, and what actually came of it. A separate lane
#    from the action journal, because "we reached this line" and "the file was
#    written" are different claims and only the second one can be relied on.
#  User intention (Andrew, 2026-08-27):
#    The durable-execution literature calls the mistake this file avoids the
#    checkpoint illusion: a checkpoint says where execution WAS, never whether
#    the effect happened outside the process. So a mutation writes its intent
#    first and its receipt after, and the receipt carries evidence of the effect
#    — a digest, a size, an id — not merely the word "ok".
#    The key includes the versions in force, so a completed step from before the
#    code, model or clauses changed cannot silently satisfy a request made after.
# ============================================================================
from __future__ import annotations

import json

from pathlib import Path

from warp2.record.evidence import Evidence
from warp2.record.journal import Journal
from warp2.record.stamp import COMPARABLE_FIELDS
from warp2.util import canonical, sha256_hex

# The two kinds of line this lane holds. Named constants because a reader
# filtering on a misspelt string finds nothing and concludes, wrongly, that
# nothing happened.
INTENT = "intent"
RECEIPT = "receipt"
# Intention: THE THIRD ANSWER, BECAUSE "UNKNOWN FOR EVER" IS NOT ONE. An intent
# with no receipt is a step whose effect is unknown — true, and only useful the
# first time it is said. Nothing ever closed one: `unconfirmed()` popped a key
# only when a receipt appeared under it, and a receipt is written by the same
# `act()` call that wrote the intent, in a process that is gone. So the list
# only grew, and every run opened by reading out the same pile.
#
# MEASURED on Andrew's tree 2026-09-11: 27 of them, reported at the top of run
# after run, every one a repeatable loop step (`do_work`, `index_tree` — see
# `sources.OWN_STEPS`). The one that mattered — the `do_work` his 16:54 run
# hung inside and never came back from — was in there with twenty-six others
# and looked exactly like them.
ABANDONED = "abandoned"


# Intention: the idempotency key — the name under which a step is remembered.
# It is derived, never chosen, so that the same work asked for twice produces
# the same key and the same work under different conditions does not. The
# version fields are in the digest on purpose: that is what stops a result
# produced by last week's clause set from being replayed as if the new clauses
# had accepted it.
def key_for(verb: str, target: str, payload: object = None, stamp: dict | None = None) -> str:
    versions = {field: (stamp or {}).get(field, "") for field in COMPARABLE_FIELDS}
    material = canonical([verb, target, payload, versions])
    return sha256_hex(material.encode("utf-8"))[:32]


class Receipts:
    """The intent-and-effect lane, and the memory of what has already been done.

    Intention: one owner of the question "has this exact step already
    completed, and what did it produce". Kept apart from the action journal so
    the two can be retained differently — actions age out, receipts are what
    makes a run resumable and are kept.
    """

    def __init__(self, path: Path, evidence: Evidence | None = None) -> None:
        """Intention: open the receipts lane and build the in-memory index of done and started work once."""
        self.evidence = evidence
        self.journal = Journal(Path(path), evidence)
        # Intention: the index is built once from the lane and kept in memory
        # for the life of the run. Rebuilding it per lookup would make resuming
        # cost more than repeating — which is how a recovery feature ends up
        # switched off.
        self._done: dict[str, dict] = {}
        self._started: dict[str, dict] = {}
        self._load()

    def _load(self) -> None:
        """Intention: read the lane once: work with an ok receipt is done; an intent with no receipt yet is started."""
        for entry in self.journal.entries():
            key = str(entry.get("key") or "")
            if not key:
                continue
            if entry.get("kind") == INTENT:
                self._started[key] = entry
            elif entry.get("kind") in (RECEIPT, ABANDONED):
                self._started.pop(key, None)
                if entry.get("kind") == RECEIPT and entry.get("outcome") == "ok":
                    self._done[key] = entry

    # Intention: say what is about to happen BEFORE it happens. If the process
    # dies between here and the receipt, the record shows a step that was
    # started and never confirmed — which is precisely the state a recovery has
    # to treat as unknown rather than as done.
    def intent(self, key: str, verb: str, target: str, details: dict | None = None) -> dict:
        entry = self.journal.append({
            "kind": INTENT, "key": key, "verb": verb, "target": target,
            "details": details or {},
        })
        self._started[str(key)] = entry
        return entry

    # Intention: say what actually came of it, with evidence of the effect. A
    # receipt whose `effect` is empty is a receipt that proves nothing, so the
    # caller is expected to pass what it observed — a digest of the file it
    # wrote, the id it was given, the rows it changed.
    def receipt(self, key: str, verb: str, target: str, outcome: str,
                effect: dict | None = None, value: object = None) -> dict:
        record = {
            "kind": RECEIPT, "key": key, "verb": verb, "target": target,
            "outcome": outcome, "effect": effect or {},
        }
        if value is not None and self.evidence is not None:
            # Intention: the returned value is preserved so a replay can hand
            # back exactly what the first run produced rather than re-running to
            # find out.
            record["value"] = self.evidence.reference(value)
        entry = self.journal.append(record)
        self._started.pop(str(key), None)
        if outcome == "ok":
            self._done[key] = entry
        return entry

    # Intention: the one question resume asks. Only a receipt with outcome "ok"
    # counts — a started step, a failed step and a cancelled step are all
    # "not done", and treating any of them as done is how a half-finished
    # mutation gets skipped on the second attempt.
    def completed(self, key: str) -> dict | None:
        return self._done.get(key)

    # Intention: hand back what the completed step produced. Returns the exact
    # bytes preserved at the time, decoded the way they were stored, or None if
    # the step produced no value.
    def value_of(self, entry: dict):
        reference = (entry or {}).get("value")
        if not reference or self.evidence is None:
            return None
        if reference.get("shape") == "bytes":
            return self.evidence.get(reference["evidence"])
        text = self.evidence.text(reference["evidence"])
        if reference.get("shape") == "text":
            return text
        # Intention: older receipts carry no shape. Trying to read them as JSON
        # and falling back to the text is how a record written before this rule
        # stays readable after it — the record is the thing that must not break.
        try:
            return json.loads(text)
        except ValueError:
            return text

    # Intention: steps that were begun and never confirmed. This is the list a
    # recovery must look at first, because each one is an effect that may or may
    # not have landed in the world.
    def unconfirmed(self) -> list[dict]:
        """Steps that were begun and never resolved, either way.

        Intention: a key leaves this list when a receipt says what came of it
        OR when something states that nothing ever will. Without the second
        kind the answer is cumulative rather than current, which is the same
        error as a queue that never drops what it cannot do.
        """
        return list(self._started.values())

    def abandon(self, entries, reason: str) -> int:
        """State that these steps will never be resolved, and why.

        Intention: NOT A DELETION. The intent stays in the lane exactly as it
        was written, and a line is added beside it saying nothing more is
        coming — so "what was this machine in the middle of when it stopped"
        is still answerable afterwards, and asking it next week does not hand
        back everything it was ever in the middle of.
        """
        said = 0
        for entry in entries:
            key = str(entry.get("key") or "")
            if not key:
                continue
            self.journal.append({
                "kind": ABANDONED, "key": key,
                "verb": entry.get("verb"), "target": entry.get("target"),
                "reason": str(reason),
            })
            self._started.pop(key, None)
            said += 1
        return said

    def verify(self) -> dict:
        """Intention: check the receipts lane's chain is intact."""
        return self.journal.verify()
