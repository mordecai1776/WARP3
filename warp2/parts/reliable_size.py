# WARP2/warp2/parts/reliable_size.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/parts/reliable_size.py
#  Used by   : warp2/models/worker.py (Worker.do — a file bigger than its
#              model's proven size is asked for in parts, not whole; the size
#              is handed to the gate's watch as `reliable_chars`),
#              warp2/models/roster.py (hands the worker one ReliableSize).
#  Uses      : the journals the loop writes (state/journals/*.jsonl — every
#              `do_work` entry keeps the model's answer and what the worker's
#              gate check said about it), warp2/record/evidence.py (Evidence),
#              warp2/models/fleet.py (Fleet.answer_room — what the roster says
#              a model can write); stdlib json, pathlib.
#  Description:
#    The size of answer each model has PROVEN it can write: measured from
#    every answer it gave, how big it was and whether it was accepted. A part
#    of a file may grow to that size; past it, a model cannot reliably write
#    it back, so it is asked for in smaller parts.
#  User intention (Andrew, 2026-09-23):
#    "there was a system to break code down to its smallest working separable
#    parts ... then there was supposed to be a limit they could grow to where
#    that limit was their proven reliable size and there should be a check for
#    this in the final common problem sweep of each file."
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path

# Intention: answers are counted in bins this many characters wide, so the
# record of sizes stays one small table however many answers there are —
# nothing old piles up. A bin is narrower than any function worth measuring.
BIN = 256

HOME = "parts"
KEPT = "reliable_size.json"


class SizeRecord:
    """Every answer's size and verdict, per model, kept as a small table read on from where it stopped."""

    def __init__(self, state_dir, evidence=None) -> None:
        """Intention: keep the state folder, the evidence record and the path of the kept size table."""
        from warp2.record.evidence import Evidence
        self.state_dir = Path(state_dir)
        self.evidence = evidence or Evidence(self.state_dir / "evidence")
        self.path = self.state_dir / HOME / KEPT

    def _load(self) -> dict:
        """Intention: the table and where each journal was read to; empty when there is none yet."""
        try:
            kept = json.loads(self.path.read_text(encoding="utf-8"))
            return {"read": dict(kept.get("read") or {}), "bins": dict(kept.get("bins") or {})}
        except (OSError, ValueError):
            return {"read": {}, "bins": {}}

    def table(self) -> dict:
        """{model: {bin: [answered, accepted]}}, brought up to date with what was written since.

        Intention: READ ON, NOT READ AGAIN. Only the bytes each journal gained
        since last time are read; a journal that got shorter was rotated and
        is read from its start.
        """
        kept = self._load()
        moved = False
        for journal in sorted((self.state_dir / "journals").glob("*.jsonl")):
            try:
                size = journal.stat().st_size
            except OSError:
                continue
            start = int(kept["read"].get(journal.name, 0))
            start = 0 if start > size else start
            if start == size:
                continue
            with journal.open("rb") as handle:
                handle.seek(start)
                for raw in handle:
                    if not raw.endswith(b"\n"):
                        break
                    start += len(raw)
                    if b'"do_work"' in raw:
                        self._count(raw.decode("utf-8", "replace"), kept["bins"])
            kept["read"][journal.name] = start
            moved = True
        if moved:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(kept), encoding="utf-8")
        return kept["bins"]

    def _count(self, line: str, bins: dict) -> None:
        """Intention: one answer's files into its model's bins — answered, and accepted when the check found nothing."""
        try:
            entry = json.loads(line)
        except ValueError:
            return
        if entry.get("verb") != "do_work":
            return
        answer = entry.get("value")
        if isinstance(answer, dict) and answer.get("evidence") and "preview" in answer:
            try:
                answer = json.loads(self.evidence.text(str(answer["evidence"])))
            except (KeyError, ValueError, OSError):
                return
        if not isinstance(answer, dict) or not isinstance(answer.get("files"), dict) or "issues" not in answer:
            return
        model = str(answer.get("model") or "")
        if not model:
            return
        accepted = not answer.get("issues")
        mine = bins.setdefault(model, {})
        for content in answer["files"].values():
            at = str(len(str(content)) // BIN)
            cell = mine.setdefault(at, [0, 0])
            cell[0] += 1
            cell[1] += int(accepted)


# Intention: HOW SURE "PROVEN" HAS TO BE. The usual 95% confidence level of
# statistics (z = 1.96): a size counts as proven by the lower edge of what its
# acceptance rate could be, so one lucky answer proves little and many good
# ones prove a lot. Measured 2026-09-23: with the plain rate, one accepted
# 48,000-character answer among twelve made that model's "proven" size
# 48,000 characters.
CONFIDENCE_Z = 1.96


def surely(accepted: int, answered: int, z: float = CONFIDENCE_Z) -> float:
    """The lower edge of the acceptance rate this record can be sure of (the Wilson score bound)."""
    if answered <= 0:
        return 0.0
    rate = accepted / answered
    spread = z * z / answered
    centre = rate + spread / 2
    margin = z * ((rate * (1 - rate) + spread / 4) / answered) ** 0.5
    return max(0.0, (centre - margin) / (1 + spread))


def blocks(cells: dict) -> list:
    """The record as runs of sizes with one acceptance rate each, never rising as sizes grow.

    Intention: A BIGGER ANSWER IS NEVER EASIER. So a bigger size that did
    better than a smaller one is not evidence it is better — it is too few
    answers to tell, and the two are read together (pool adjacent violators,
    the standard way to fit a rate that may only fall). One lucky big answer
    is pooled with the failures around it instead of standing alone.
    Each block is [first bin, answered, accepted].
    """
    out: list = []
    for at, (n, ok) in sorted((int(a), (int(c[0]), int(c[1]))) for a, c in cells.items()):
        out.append([at, n, ok])
        while len(out) > 1 and out[-1][2] * out[-2][1] > out[-2][2] * out[-1][1]:
            last = out.pop()
            out[-1][1] += last[1]
            out[-1][2] += last[2]
    return out


def proven(cells: dict) -> int:
    """The proven size from one table of {bin: [answered, accepted]}: 0 when nothing was ever accepted.

    Intention: THE SIZE THAT DELIVERS THE MOST, BY THE RECORD'S OWN NUMBERS,
    not a picked cut-off. Each run of sizes (see `blocks`) is worth its
    smallest size times how surely answers in it are accepted — the size the
    record can vouch for, not the biggest one it happened to see. The run
    worth the most is where the proven reliable size ends.
    """
    best, best_worth = 0, 0.0
    for at, answered, accepted in blocks(cells):
        size = (at + 1) * BIN
        worth = size * surely(accepted, answered)
        if worth > best_worth:
            best, best_worth = size, worth
    return best


class ReliableSize:
    """How many characters a model can be trusted to write back in one answer."""

    def __init__(self, state_dir, fleet=None, record=None) -> None:
        """Intention: keep the size record to read from and the fleet of models it is about."""
        self.record = record or SizeRecord(state_dir)
        self.fleet = fleet

    def chars(self, model: str) -> int:
        """The model's proven size; 0 when nothing is known.

        Intention: MEASURED BEATS DECLARED. A model's own record decides its
        size. One with no accepted answers of its own is judged by the
        crowd's — every model's answers together — but never past what the
        roster says it can write, because the crowd's record is not its own.
        """
        table = self.record.table()
        own = proven(table.get(str(model)) or {})
        if own:
            return own
        crowd: dict = {}
        for cells in table.values():
            for at, (n, ok) in cells.items():
                cell = crowd.setdefault(at, [0, 0])
                cell[0] += n
                cell[1] += ok
        size = proven(crowd)
        declared = int(self.fleet.answer_room(model)) if self.fleet is not None and hasattr(self.fleet, "answer_room") else 0
        if declared and size:
            return min(size, declared)
        return size or declared
