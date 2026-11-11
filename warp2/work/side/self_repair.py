# WARP2/warp2/work/side/self_repair.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/self_repair.py
#  Used by   : warp2/work/side/turns.py (SideTurns._run, after a side step fails).
#  Uses      : warp2/work/queue.py (WorkQueue.offer, Refused), the loop's store
#              (assert_fact), warp2/work/side/shared.py (tell),
#              warp2/improve/route.py (a warp part, governing or not, is
#              offered as improve work), warp2/work/side/repair_temperature.py
#              (how well a repair is holding).
#  Description:
#    When a side step breaks, the file it broke in is offered as `revise`
#    work, with the error in the sentence the fix has to meet. The same lane
#    that builds and revises everything else then tries to fix it. The more
#    times in a row the step has failed, the higher the work is ranked. A
#    repair closed as done is then read as a TEMPERATURE on every turn of its
#    step (clean finishes, measured gain and time against the step's own
#    history, the other steps as the drift candle). A break in the same file,
#    or an error stepped past in it, offers the repair again, ranked higher
#    the colder it ran (open item b, 2026-10-17; it replaces the 7.8 check).
#  User intention (Andrew, 2026-09-23):
#    "try to correct its own problem." Until now a side step that broke only
#    left an error line in the journal. Nothing turned it into work, so
#    `train_chat` failed the same way nine times and nothing tried to fix it.
# ============================================================================
from __future__ import annotations
import json

from warp2.record.swallowed import noted
from warp2.work.side.repair_temperature import RepairTemperature


class SelfRepair:
    """Turns one side-step failure into one unit of revise work.

    Intention: one unit per FILE, not per failure. The id is the file's, so a
    step that keeps breaking in the same place raises the same unit again
    with a higher rank, rather than piling up copies of it.
    """

    def __init__(self, loop, shared) -> None:
        """Intention: the loop's own queue and store, so the work lands in the same ledger."""
        self.loop = loop
        self.shared = shared

    @staticmethod
    def rank(weight: float) -> float:
        """How urgent the fix is, from how much the step has failed.

        Intention: weight over one plus weight. One failure is 0.5, three are
        0.75, nine are 0.9 — it rises smoothly and never reaches 1.0, so a
        person's request still outranks it.
        """
        weight = max(0.0, float(weight))
        return weight / (1.0 + weight)

    def offer(self, verb: str, broke_at: dict, error: str, weight: float,
              before: dict | None = None) -> dict:
        """Offer the fix. Returns what happened, for the journal.

        Intention: NEVER THE THING THAT STOPS THE LOOP. A full queue, a missing
        queue or a store that will not write each end in a plain answer, and
        the pass goes on. `before` is the step's history as it was before this
        break (RepairTemperature.before), kept once per repair item.
        """
        rel = str((broke_at or {}).get("path") or "")
        if not rel:
            return {"offered": False, "why": "the error did not pass through a file in this tree"}
        line = int((broke_at or {}).get("line") or 0)
        where = f"{rel}:{line} in {broke_at.get('function') or '?'}"
        said = str(error or "").strip()[:240]
        # Intention (Andrew, 2026-09-25): "the models can improve all the parts
        # of the warp itself". A broken warp part, governing ones included, is
        # improve work: proven in a copy of the warp, swapped in at the next
        # start (warp2/improve/). Until now a governing file was only told.
        from warp2.improve.route import kind_for
        kind = kind_for("revise", rel)
        item = f"work:{kind}:{rel}"
        # Intention (2026-11-07, design/RULES_FOR_EVERY_WORKER.md): the fix is at the cause, never a try/except or a
        # default at the crash site; a revision that adds a fault of the known kinds is not proven (improve/proof.py).
        verification = (f"the side step `{verb}` runs to the end without this error: "
                        f"{said} (it broke at {where}) - fixed at the cause, where the wrong thing came from, not by "
                        f"catching the error or putting a default in its place (design/RULES_FOR_EVERY_WORKER.md); "
                        f"the file has no more faults of the known kinds than before (warp2/builders/faults.py)")
        store = getattr(self.loop, "store", None)
        if store is not None:
            try:
                store.assert_fact(rel, "has", attr="breaks_step",
                                  value=f"{verb}: {said}"[:500])
            except Exception as exc:
                noted("warp2/work/side/self_repair.py:SelfRepair.offer", exc)
        queue = getattr(self.loop, "queue", None)
        if queue is None:
            return {"offered": False, "why": "no queue in this sitting", "where": where}
        # Intention (open item b): a repair that ran cold before is pressed up.
        last = self._raw(item, "repair_temperature")
        rank = RepairTemperature.pressed_rank(
            self.rank(weight), last.get("temperature") if isinstance(last, dict) else None)
        from warp2.work.queue import Refused
        try:
            queue.offer(item_id=item, kind=kind, target=rel,
                        rank=rank, verification=verification)
        except Refused as refused:
            return {"offered": False, "why": str(refused), "where": where}
        except Exception as exc:
            return {"offered": False, "why": f"{type(exc).__name__}: {exc}", "where": where}
        self._mark(item, verb, before)
        self.shared.tell(f"{verb} broke at {where}: {said}. I have put fixing {rel} "
                         f"on my own work list.", repair=rel, step=verb)
        return {"offered": True, "item": item, "where": where, "rank": round(rank, 4)}

    def _raw(self, item: str, attr: str):
        """One attribute of a repair item, latest first; None when it has none or there is no store.

        Intention: a record written by _put comes back as the dict it was.
        """
        store = getattr(self.loop, "store", None)
        rows = store.current(subject=item, attr=attr) if store is not None else []
        got = rows[-1]["value"] if rows else None
        if isinstance(got, str) and got.startswith("{"):
            try:
                return json.loads(got)
            except ValueError:
                return got
        return got

    def _put(self, item: str, attr: str, value: dict) -> None:
        """Intention: a small record as compact JSON text, so the store keeps it whole (a dict becomes a preview)."""
        self.loop.store.assert_fact(item, "has", attr=attr,
                                    value=json.dumps(value, sort_keys=True, separators=(",", ":")))

    def _value(self, item: str, attr: str) -> str:
        """Intention: one attribute of a repair item as text; "" when it has none."""
        got = self._raw(item, attr)
        return "" if got is None else str(got)

    def _mark(self, item: str, verb: str, before: dict | None = None) -> None:
        """Which step this repair is for; a new attempt starts its after record afresh.

        Intention (open item b): THE REPAIR IS READ BY THE STEP, NOT BY ITS
        ACCEPTANCE. The before record is the step's history at the FIRST break
        and is kept; each new attempt measures its own turns.
        """
        store = getattr(self.loop, "store", None)
        if store is None:
            return
        store.assert_fact(item, "has", attr="repairs_step", value=str(verb))
        if before is not None and not isinstance(self._raw(item, "repair_before"), dict):
            self._put(item, "repair_before", dict(before))
        self._put(item, "repair_after", {})
        store.assert_fact(item, "has", attr="repair_proven", value="pending")

    def after_turn(self, verb: str, outcome: str, broke_in: str = "",
                   measure: dict | None = None) -> list:
        """What the step's turn says about the repairs closed for it; the items it read.

        Intention (open item b; Muse/Claude review: "a self-repair loop with a
        fake success signal certifies its own homework"): every turn of the
        step after a repair is closed adds to that repair's after record and
        its temperature is written ("repair_temperature"; "repair_proven" says
        "measured"). `measure` is the turn's gain, seconds, the others' mean
        gain and what it stepped past. A halt or a replay says nothing. Every
        closed repair of the step is read, those the 7.8 check called "passed"
        or "failed" too: there is no point after which a repair stops counting.
        """
        store = getattr(self.loop, "store", None)
        if store is None or outcome in ("halted", "already_done", "refused", ""):
            return []
        measure = dict(measure or {})
        past = {str(k): int(v) for k, v in (measure.get("stepped_past") or {}).items()}
        read = []
        for row in store.current(attr="repairs_step"):
            item = str(row.get("subject") or "")
            if str(row.get("value")) != str(verb) or self._value(item, "state") != "done":
                continue
            rel = item.split(":", 2)[2] if item.count(":") >= 2 else ""
            after = RepairTemperature.observe(
                self._raw(item, "repair_after") if isinstance(self._raw(item, "repair_after"), dict) else {},
                outcome == "ok", measure.get("gain"), measure.get("seconds"),
                sum(past.values()), measure.get("others"))
            before = self._raw(item, "repair_before")
            reading = RepairTemperature.reading(before if isinstance(before, dict) else {}, after)
            self._put(item, "repair_after", after)
            self._put(item, "repair_temperature", reading)
            store.assert_fact(item, "has", attr="repair_proven", value="measured")
            if outcome != "ok" and rel and broke_in == rel:
                store.assert_fact(item, "has", attr="retry_reason",
                                  value=f"the step `{verb}` still breaks in {rel} after this repair "
                                        f"(temperature {reading['temperature']})")
            hidden = [k for k in past if rel and k.startswith(rel + ":")]
            if outcome == "ok" and hidden:
                # Intention: an "ok" that stepped past an error in the very file
                # repaired is the fake the old check missed — offer it again.
                store.assert_fact(item, "has", attr="retry_reason",
                                  value=f"the step `{verb}` ended ok but stepped past {hidden[0]} "
                                        f"in the repaired file (temperature {reading['temperature']})")
                self.offer(verb, {"path": rel, "function": hidden[0].split(":", 1)[-1]},
                           f"stepped past {hidden[0]}", 1.0)
            read.append(item)
        return read
