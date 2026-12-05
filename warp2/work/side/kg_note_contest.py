# WARP3/warp2/work/side/kg_note_contest.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/kg_note_contest.py
#  Used by   : warp2/work/side/turns.py (ORDER); tests.
#  Uses      : warp2/work/side/step.py (Step); warp2/store/note_contest.py (the contest's own rules);
#              warp2/store/notes.py; warp2/make/judges.py (Judges, PASS - every model a judge);
#              warp2/make/ledger.py (make_ledger); warp2/work/side/kg_notes.py (ASKING, one_piece, read_four,
#              out_of_turn - how a model is asked for a note); warp2/work/side/kg_own_layers.py (say_waiting,
#              waiting_said); warp2/tags/grounding.py (ONE_MODEL); warp2/record/kept_file.py.
#  Description:
#    THE TURN THAT JUDGES THE NOTES, ROUND AFTER ROUND. A round goes once over every piece of data that has
#    notes. For each: every contender is put before every model as a judge; each judge's reading and tags are
#    written on the note (note_contest.keep_verdict); the note its judges score highest is set to stand; and each
#    judge that scored the standing note at or under the pass mark is asked to write its own note on the data,
#    which stands beside the others as a new contender and is judged in the next round. When a round ends the
#    next begins, so the notes go on being judged; nothing is taken out.
#    The turn ends when its clock says so and keeps where the round stands (state/work/kg_note_contest.json).
#    BUILD_LOG 2618: a judge's own note asked for after the turn's clock has run out is OWED, not asked then -
#    kept in the same file and asked first next turn, so one slow panel does not hold the runner for a second
#    stretch of asking (seen 2026-12-04: the first piece's panel took 40 min, granite-4.1-3b ~32 min an answer).
#    BUILD_LOG 2629: each judge heard leaves a receipt in the turn's result ("judge_receipts"): the seconds its
#    panel took, how many of those were the model's own asks and how many asks, the house request ids of those
#    asks (to join state/house/residency lines by id), and the seconds spent keeping its readings in the store -
#    so a long turn is read ask by ask, not as one answer (Codex 782's question, carried by Muse 3093).
#  User intention (Andrew, 2026-12-03 23:49): every note kept, dehydrated; "they should compete to stay"; judged
#    "and continue to be judged by the eye or a model as it goes and if it thinks it is not better than what it
#    can to it make another submission of the note". BUILD_LOG 2607.
# ============================================================================
"""The turn that puts the notes on each piece of data before the judges and has an unhappy judge write its own."""
from __future__ import annotations

import time
from pathlib import Path

from warp2.work.side.step import Step

KEPT = ("work", "kg_note_contest.json")


class OneJudge:
    """Intention (BUILD_LOG 2619): the fleet seen as one model - so a panel asks that judge alone. Everything but
    the names is the fleet's own."""

    def __init__(self, fleet, name: str) -> None:
        """Intention: the whole fleet, and the one judge to be heard; its asks counted and timed (BUILD_LOG 2629)."""
        self._fleet, self._name = fleet, str(name)
        self.asks, self.seconds, self.request_ids = 0, 0.0, []

    def names(self) -> list:
        """Intention: only the one judge, when the fleet has it."""
        return [n for n in self._fleet.names() if str(n) == self._name]

    def _timed(self, asking, name: str, prompt: str):
        """Intention (BUILD_LOG 2629): one model ask (the fleet's ask or chance) passed on as it is; its seconds
        and a changed house request id are kept whether it answered or raised. An unchanged id belongs to an
        earlier ask, not this one (BUILD_LOG 2666); the count and time still include an ask without a new id."""
        sent = getattr(self._fleet, "request_id_of", None)
        before = str(sent(name) or "") if callable(sent) else ""
        began = time.monotonic()
        try:
            return asking(name, prompt)
        finally:
            self.asks += 1
            self.seconds += time.monotonic() - began
            rid = str(sent(name) or "") if callable(sent) else ""
            if rid and rid != before:
                self.request_ids.append(rid)

    def receipt(self) -> dict:
        """Intention: what this judge's asks cost, to be read beside the house's own lines."""
        return {"model_asks": self.asks, "model_seconds": round(self.seconds, 3), "request_ids": list(self.request_ids)}

    def __getattr__(self, what):
        """Intention: everything goes to the fleet as it is; its ask and chance (when the fleet has them) are timed
        on the way (BUILD_LOG 2629), so a fleet without chances still has none here."""
        found = getattr(self._fleet, what)
        if what in ("ask", "chance") and callable(found):
            return lambda name, prompt: self._timed(found, name, prompt)
        return found


class KgNoteContestStep(Step):
    """Intention: one stretch of the round a turn - contenders judged, the best set to stand, new ones asked for."""

    verb = "judge_the_notes"
    sizes_itself = True
    target = "state:store"
    produced = ("state:store",)

    def behind(self) -> bool:
        """Intention: behind while notes are known to be waiting for their judges (new notes say so too)."""
        from warp2.work.side.kg_own_layers import waiting_said
        return waiting_said(self.shared.state, self.verb)

    def body(self) -> dict:
        """Intention: the next pieces of data of the round, each judged, while the turn has time."""
        from warp2.record.kept_file import read_kept, write_kept
        from warp2.store import note_contest
        from warp2.work.side.kg_notes import out_of_turn
        from warp2.work.side.kg_own_layers import say_waiting
        loop = getattr(self.shared, "loop", None)
        store = getattr(loop, "store", None)
        if store is None:
            return {"judged": 0, "why": "no store on the loop"}
        judges = self.judges()
        if not judges:
            return {"judged": 0, "why": "no model is here to judge"}
        self._receipts = []
        place = Path(self.shared.state).joinpath(*KEPT)
        kept = dict(read_kept(place, dict))
        left = list(kept.get("left") or [])
        rounds = int(kept.get("rounds") or 0)
        # Intention (BUILD_LOG 2618): the judges' own notes owed from the last turn are asked first.
        paid, owed = self.pay_owed(store, judges, [list(one) for one in kept.get("owed") or []])
        if not left:
            left, rounds = self.with_notes(store), rounds + 1
        # Intention (BUILD_LOG 2619; measured 2026-12-04 03:10-04:08: one piece's panel of three models held the
        # runner 3,514 s inside a 30 s turn): THE PANEL IS HEARD ONE JUDGE AT A TIME, OVER TURNS. A turn asks the
        # judges not yet heard on the piece while it has time (the first ask of a turn always goes); who was heard
        # is kept, each judge's readings are already in the store, and the piece is settled - the best set to
        # stand, the unhappy judges asked - only when every judge has been heard. Nothing is asked twice.
        panel = dict(kept.get("panel") or {})
        judged, readings, stood, asked_for, at, heard_now = 0, 0, 0, paid, 0, 0
        for at, data in enumerate(left):
            if (judged or paid) and out_of_turn():
                break
            before = list(panel.get("heard") or []) if panel.get("data") == data else []
            said = self.one(store, data, judges, before, asked=bool(judged or paid))
            readings += said["readings"]
            heard_now += len(said["heard"]) - len(before)
            if said["unfinished"]:
                panel = {"data": data, "heard": said["heard"]}
                break
            panel = {}
            judged += 1
            stood += int(bool(said["standing"]))
            asked_for += said["new_notes"]
            owed += said["owed"]
        else:
            at = len(left)
        write_kept(place, {"left": left[at:], "rounds": rounds, "owed": owed, "panel": panel})
        # Intention: a round that ended has the next one waiting - the notes go on being judged.
        say_waiting(self.shared.state, self.verb, len(left) - at or 1)
        self.close()
        if judged or heard_now:
            self.shared.tell(f"The notes: {judged} pieces of data judged, {readings} readings kept, "
                             f"{asked_for} new notes asked for; {len(left) - at} left in round {rounds}")
        return {"judged": judged, "readings": readings, "standing_set": stood, "new_notes": asked_for,
                "left_in_round": len(left) - at, "round": rounds, "judges": len(judges),
                "owed_paid": paid, "owed_left": len(owed), "judges_heard": heard_now,
                "judges_waiting_on_the_piece": len(judges) - len(panel.get("heard") or []) if panel else 0,
                "judge_receipts": list(self._receipts)}

    def pay_owed(self, store, judges: list, owed: list) -> tuple:
        """Intention (BUILD_LOG 2618): the notes owed from a turn that ran out, asked while this turn has time -
        the first always, so they are never stuck behind a clock that is out. Gives (asked, still owed)."""
        from warp2.work.side.kg_notes import one_piece, out_of_turn
        paid = 0
        for at, (data, judge) in enumerate(owed):
            if at and out_of_turn():
                return paid, owed[at:]
            if judge in judges and self.submit(store, data, judge, one_piece(store, data)):
                paid += 1
        return paid, []

    def one(self, store, data: str, judges: list, heard=(), asked: bool = False) -> dict:
        """Intention: one piece of data - its contenders read by each judge not yet heard on it, while the turn
        has time (BUILD_LOG 2619); when every judge has been heard, the best is set to stand and each judge that
        thinks it can do better is asked for its own note. `heard` is who read it in earlier turns; `asked` says
        something was already asked this turn, so the first ask is not forced."""
        from warp2.store import note_contest
        from warp2.work.side.kg_notes import one_piece, out_of_turn
        heard = list(heard)
        found = note_contest.contenders(store, data)
        if not found:
            return {"readings": 0, "standing": "", "new_notes": 0, "owed": [], "heard": heard, "unfinished": False}
        batch = [(one["note"], one["by"], note_contest.line_of(one)) for one in found]
        piece = one_piece(store, data)
        answer = "\n".join(f"{at}. {line}" for at, (_n, _by, line) in enumerate(batch, start=1))
        kept = 0
        for judge in judges:
            if judge in heard:
                continue
            if asked and out_of_turn():
                return {"readings": kept, "standing": "", "new_notes": 0, "owed": [], "heard": heard,
                        "unfinished": True}
            kept += self.hear(store, data, batch, piece, answer, judge)
            heard.append(judge)
            asked = True
        stands = note_contest.stand(store, data)
        new, owed = 0, []
        if stands["standing"]:
            for judge in note_contest.thinks_it_can_do_better(store, stands["standing"], self.pass_mark()):
                if judge not in judges:
                    continue
                # Intention (BUILD_LOG 2618): the turn is out - the judge's note is owed, asked first next turn.
                if out_of_turn():
                    owed.append([data, judge])
                elif self.submit(store, data, judge, piece):
                    new += 1
        return {"readings": kept, "standing": stands["standing"], "new_notes": new, "owed": owed, "heard": heard,
                "unfinished": False}

    def hear(self, store, data: str, batch: list, piece: str, answer: str, judge: str) -> int:
        """Intention (BUILD_LOG 2629): one judge's reading of the piece kept, and its receipt written - the panel's
        seconds, the model's own asks within them, their request ids, and the seconds keeping the readings."""
        from warp2.store import note_contest
        self._asked_by = None
        began = time.monotonic()
        verdict = self.panel(piece, answer, only=judge)
        panel_seconds = time.monotonic() - began
        began = time.monotonic()
        got = note_contest.keep_verdict(store, batch, note_contest.just(verdict, judge))
        keeping = time.monotonic() - began
        asked = self._asked_by.receipt() if self._asked_by is not None else {}
        receipts = getattr(self, "_receipts", None)
        if receipts is not None:
            receipts.append({"data": data, "judge": judge, "readings": got, "panel_seconds": round(panel_seconds, 3),
                             "keeping_seconds": round(keeping, 3), **asked})
        return got

    def submit(self, store, data: str, judge: str, piece: str) -> bool:
        """Intention: a judge's own note on the data, written beside the others - whether it said anything."""
        from warp2.store import notes
        from warp2.tags import grounding
        from warp2.work.side.kg_notes import ASKING, read_four
        said = read_four(self.ask(judge, ASKING % piece))
        if not said["says"]:
            return False
        notes.write(store, data, judge, level=int(grounding.ONE_MODEL), **said)
        return True

    def with_notes(self, store) -> list:
        """Intention: every piece of data that has a contender, in order - one round's work. Found from the notes'
        own `by` lines, note by note, not by reading every link of the kind in the store."""
        from warp2.store import checks, notes
        found = set()
        for row in store.current(attr=notes.BY):
            note = str(row.get("subject") or "")
            if not note.startswith(notes.HOME + ":") or str(row.get("value")) in checks.PASSES:
                continue
            found.update(under for under in notes.about(store, note) if not str(under).startswith(notes.HOME + ":"))
        return sorted(found)

    def judges(self) -> list:
        """Intention: the models that judge - every model the fleet has; a test hands in its own."""
        fleet = getattr(getattr(self.shared, "loop", None), "fleet", None)
        return list(fleet.names()) if fleet is not None else []

    def pass_mark(self) -> float:
        """Intention: the judges' own pass mark, so "not good enough" means here what it means everywhere."""
        from warp2.make.judges import PASS
        return float(PASS)

    def panel(self, piece: str, answer: str, only: str = "") -> dict:
        """Intention: the verdict on the numbered notes, against the data they are about - every model's, or
        (BUILD_LOG 2619) only the one named, so a turn can hear one judge and stop."""
        from warp2.make.judges import Judges
        from warp2.make.ledger import make_ledger
        from warp2.store import note_contest
        if getattr(self, "_ledger", None) is None:
            self._ledger = make_ledger(self.shared.state)
        fleet = self.shared.loop.fleet
        if only:
            fleet = self._asked_by = OneJudge(fleet, only)
        return Judges(fleet, self._ledger, state_dir=self.shared.state).judge(
            "note", f"notes on this piece of data, each a numbered line:\n{piece}", answer,
            list(note_contest.CHECKS), everyone=True)

    def ask(self, judge: str, prompt: str) -> str:
        """Intention: one named model asked once - the judge that is to write its own note."""
        return str(self.shared.loop.fleet.ask(judge, prompt) or "")

    def close(self) -> None:
        """Intention: what the judges earned this turn is kept."""
        ledger = getattr(self, "_ledger", None)
        if ledger is not None:
            ledger.save()
            self._ledger = None
