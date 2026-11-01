# WARP2/warp2/train/outputs.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/outputs.py
#  Used by   : warp2/models/fleet.py (Fleet.ask — every answer any model
#              gives is kept here), warp2/train/candidate_check.py
#              (SingleModel.ask — the trained model under check),
#              warp2/work/loop.py (the gate's verdict on a write grades what
#              the model wrote for it), warp2/make/judges.py (the judges'
#              competence-weighted score grades the answer they judged),
#              warp2/train/evaluator.py and warp2/train/held_out.py (a
#              check's verdict grades each answer), warp2/train/
#              outputs_web.py (puts it all into the training web),
#              warp2/train/outputs_backfill.py (what was kept before this).
#  Uses      : warp2/record/evidence.py (the prompt and answer bytes, kept
#              once by digest), warp2/store/store.py (store_home — where the
#              evidence lives), warp2/util.py; stdlib hashlib, json, pathlib.
#  Description:
#    The record of everything every model does. Each answer is kept the
#    moment it is given — who gave it, for what, the prompt and the answer —
#    and graded later by whatever judged it: the gate (passed or not, and
#    every fault it named), the judges (a score from every other model,
#    weighted by each one's competence at that kind of work), or a check.
#    Nothing is left out for being a failure; how much and in what way it
#    failed is the part kept most carefully. Each kept answer also carries
#    "repeats": how much of it says again what it already said (a loop).
#  User intention (Andrew, 2026-09-25):
#    "Everything every model does should be kept as training the fails can be
#    just as important as the pass. How much did it fail and in what way all
#    of that should be looked at when breaking down training." "there should
#    be nothing ever just thrown away everything the warp dose should go to
#    the kg in one web or another for training or example or other use."
#    "it should be training with the previous confidence scores to give a
#    sort of temp of how good or bad it has done according to all other
#    models who's output should be weighted by their competence in said
#    thing."
# ============================================================================
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from warp2.util import now_iso

# Intention: the two kinds of line the record holds.
KEPT, GRADED = "kept", "graded"


def output_id(model: str, answer: str) -> str:
    """Intention: one name for one answer from one model — the same answer twice is the same output, with or without the spaces round it."""
    return hashlib.sha256(f"{model}\n{str(answer or '').strip()}".encode("utf-8", "replace")).hexdigest()[:24]


# Intention: where one piece of an answer ends — a line break, or the end of a sentence.
_PIECE_END = re.compile(r"\n|(?<=[.!?])\s+")


def repeated_share(answer: str) -> float | None:
    """How much of an answer repeats itself: the share of its non-empty pieces that say again a piece said before.

    Intention: A LOOP IS A TEMPERATURE, NOT A VERDICT (relay muse-24, Andrew's
    "slopes, not verdicts"). The trained qwen3 adapters write one line or one
    sentence again and again; this measures how much, on every answer kept,
    so the loop rate of each adapter can be followed round to round apart
    from any judge's score. None when the answer has fewer than two pieces.
    """
    pieces = [piece.strip() for piece in _PIECE_END.split(str(answer or "")) if piece.strip()]
    if len(pieces) < 2:
        return None
    return round(1.0 - len(set(pieces)) / len(pieces), 4)


class Outputs:
    """Every model answer, kept once, and every grade it has been given."""

    # Intention: one record per state folder in a process, so the models'
    # answers since the last verdict are known to the one that grades them.
    _open: dict = {}

    @classmethod
    def for_state(cls, state_dir) -> "Outputs":
        """Intention: the one record for this state folder, made the first time it is asked for."""
        key = str(Path(state_dir).resolve())
        if key not in cls._open:
            cls._open[key] = cls(state_dir)
        return cls._open[key]

    def __init__(self, state_dir) -> None:
        """Intention: the record's file, and the evidence store the bytes go into."""
        from warp2.record.evidence import Evidence
        from warp2.store.store import store_home
        self.state_dir = Path(state_dir)
        self.path = self.state_dir / "training" / "outputs.jsonl"
        self.evidence = Evidence(store_home(self.state_dir) / "evidence")
        # Intention: each model's answers not graded yet in this process, oldest first.
        self.pending: dict = {}
        # Intention (BUILD_LOG 929): the ids kept, read from the file once and added to by `keep` — `has` parsed
        # the whole record (3 MB and growing) on every call, and it is called once per judge per verdict.
        self._kept_ids: set | None = None
        self._kept_size = -1

    def _add(self, row: dict) -> None:
        """Intention: one line appended, never rewritten."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps({**row, "at": now_iso()}, default=str) + "\n")

    def keep(self, model: str, prompt: str, answer: str, kind: str = "", about: str = "") -> str:
        """Keep one answer the moment it is given; its id.

        Intention: THE BYTES ONCE, THE RECORD SMALL. The prompt and the answer
        go into the evidence store by digest, so a prompt sent to nine judges
        is stored once; the line only names them.
        """
        answer = str(answer or "")
        oid = output_id(str(model), answer)
        self._add({"e": KEPT, "id": oid, "model": str(model), "kind": str(kind), "about": str(about),
                   "prompt": self.evidence.put(str(prompt or "")), "answer": self.evidence.put(answer),
                   "chars": len(answer), **self._repeats(answer)})
        self.pending.setdefault(str(model), []).append(oid)
        if self._kept_ids is not None:
            self._kept_ids.add(oid)
            try:
                self._kept_size = self.path.stat().st_size
            except OSError:
                pass
        return oid

    @staticmethod
    def _repeats(answer: str) -> dict:
        """Intention: the answer's repeated share as a field of its kept line, left out when it cannot be measured."""
        share = repeated_share(answer)
        return {} if share is None else {"repeats": share}

    def graded(self, oid: str, passed: bool | None = None, score: float | None = None,
               faults=(), by: dict | None = None, how: str = "", kind: str = "", about: str = "",
               readings: dict | None = None, target: str = "") -> None:
        """Write down how one answer did.

        Intention: EVERY WAY IT FAILED, not only that it did — the faults as
        named, and the score as the other models gave it. `how` says what
        graded it (the gate, the judges, a check). `readings` keeps every way
        one judge's verdict was read ({"options": chance, "text": score}),
        so the two paths can be compared on the same calls (relay muse-23).
        `target` carries the file or item id the work was for, so a panel's
        vote can be joined to the later gate or test reality outcome on the
        same target (relay claude-31..33 / muse-53..55). Items whose confidence
        sits near the middle (0.35..0.65) or where judges disagree sharply
        (spread >= 0.35) are marked `near_miss: True` (muse-82).
        """
        row = {"e": GRADED, "id": str(oid), "how": str(how)}
        if passed is not None:
            row["passed"] = bool(passed)
        if score is not None:
            row["score"] = round(float(score), 4)
        if faults:
            row["faults"] = [str(f) for f in faults]
        spread = None
        if by:
            clean_by = {str(k): round(float(v), 4) for k, v in by.items() if type(v) in (int, float)}
            row["by"] = {str(k): (round(float(v), 4) if type(v) in (int, float) else v) for k, v in by.items()}
            if len(clean_by) >= 2:
                vals = list(clean_by.values())
                spread = round(max(vals) - min(vals), 4)
                row["spread"] = spread
        mid_score = score is not None and 0.35 <= float(score) <= 0.65
        sharp_split = spread is not None and spread >= 0.35
        if mid_score or sharp_split:
            row["near_miss"] = True
        if kind:
            row["kind"] = str(kind)
        if about:
            row["about"] = str(about)
        if target:
            row["target"] = str(target)
        if readings:
            row["readings"] = {str(k): round(float(v), 4) for k, v in readings.items()}
        self._add(row)
        for ids in self.pending.values():
            if oid in ids:
                ids.remove(oid)

    def near_misses(self) -> list:
        """Return all graded rows that sit in the confidence boundary band (0.35..0.65) or have sharp peer disagreement (spread >= 0.35).

        Intention (muse-82): the confidence temperature system susses out near
        scores — items where confidence sits near the middle, or where parties
        disagree sharply on the same item. Those ARE the near-misses.
        """
        out = []
        for row in self.rows(GRADED):
            if row.get("near_miss"):
                out.append(row)
                continue
            sc = row.get("score")
            by = row.get("by") or {}
            vals = [float(v) for v in by.values() if type(v) in (int, float)]
            sp = (max(vals) - min(vals)) if len(vals) >= 2 else 0.0
            if (type(sc) in (int, float) and 0.35 <= float(sc) <= 0.65) or sp >= 0.35:
                out.append({**row, "near_miss": True, "spread": round(sp, 4) if len(vals) >= 2 else None})
        return out

    def graded_answer(self, model: str, answer: str, **grade) -> str:
        """Intention: grade an answer by its text, keeping it first if it was never kept."""
        oid = output_id(str(model), str(answer or ""))
        if oid not in self.pending.get(str(model), []) and not self.has(oid):
            self.keep(model, "", answer, kind=grade.get("kind", ""), about=grade.get("about", ""))
        self.graded(oid, **grade)
        return oid

    def graded_pending(self, model: str, **grade) -> list:
        """Grade every answer this model gave since its last verdict; their ids.

        Intention: A FILE IS BUILT FROM MANY ANSWERS. The worker asks for a
        file in parts, and the gate's verdict on the file is the verdict on
        every part that went into it — the answers this model gave since its
        work was last judged, in this process.
        """
        ids = list(self.pending.get(str(model), []))
        for oid in ids:
            self.graded(oid, **grade)
        return ids

    def graded_count(self) -> int:
        """Intention: how many grades the record holds, counted in the bytes without reading every line as JSON."""
        try:
            return self.path.read_bytes().count(b'"e": "graded"')
        except OSError:
            return 0

    def has(self, oid: str) -> bool:
        """Intention: whether an answer is in the record — the kept ids, read from the file once in this process
        (BUILD_LOG 929) and kept up by `keep`; a miss re-reads once, in case another process wrote it."""
        if self._kept_ids is None:
            self._read_kept_ids()
        if str(oid) in self._kept_ids:
            return True
        # Intention: a miss re-reads only when the file grew since it was read (another process may have written).
        try:
            size = self.path.stat().st_size
        except OSError:
            size = 0
        if size != self._kept_size:
            self._read_kept_ids()
        return str(oid) in self._kept_ids

    def _read_kept_ids(self) -> None:
        """Intention: the kept ids and the file's size as read, together."""
        try:
            self._kept_size = self.path.stat().st_size
        except OSError:
            self._kept_size = 0
        self._kept_ids = {str(row.get("id")) for row in self.rows(KEPT)}

    def rows(self, event: str = "") -> list:
        """Intention: every line, or every line of one kind; a torn line is skipped."""
        if not self.path.is_file():
            return []
        out = []
        for line in self.path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if not event or row.get("e") == event:
                out.append(row)
        return out
