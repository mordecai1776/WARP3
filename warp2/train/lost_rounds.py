# WARP2/warp2/train/lost_rounds.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/lost_rounds.py
#  Used by   : warp2/train/runner.py (TrainingRunner.finish_lost, at the start
#              of every training turn).
#  Uses      : warp2/train/round_ledger.py (RoundLedger — which starts never
#              ended), stdlib json, datetime, pathlib.
#  Description:
#    Finds a training round the warp stopped in the middle of, and what it
#    left behind: the adapter it saved and the training loss it finished on.
#    A round that left no adapter is written down as lost. A round that left
#    one is handed back to the runner, which checks it and finishes it.
#  User intention (Andrew):
#    2026-09-25: "then change it make it right and I will run it".
#    2026-09-12: "if it promotes something it should use it."
#    Measured 2026-09-24: round 28 trained to loss 1.2488 at 17:01, its check
#    scored 1 of 3 fixed jobs against 0 of 3 for where it started, and the
#    warp stopped before the round was written down. Rounds 27 and 28 were
#    each started three times; every restart threw away what the last made.
# ============================================================================
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from warp2.train.round_ledger import RoundLedger

# Intention: the trainer names each saved adapter by the time it was saved,
# in nanoseconds (warp2/train/finetune.py: "adapter-" + time.time_ns()).
ADAPTER = "adapter-"


def seconds_of(at: str) -> float:
    """Intention: an ISO time from the ledger as seconds since 1970, or 0 when it cannot be read."""
    text = str(at or "")
    # Intention: older Pythons read only six-digit fractions ("43.9" fails on
    # 3.10), so a shorter or longer fraction is padded or cut to six first.
    if "." in text:
        head, tail = text.split(".", 1)
        digits = len(tail) - len(tail.lstrip("0123456789"))
        text = f"{head}.{(tail[:digits] + '000000')[:6]}{tail[digits:]}"
    try:
        when = datetime.fromisoformat(text)
    except (TypeError, ValueError):
        return 0.0
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return when.timestamp()


def saved_at(adapter: Path) -> float:
    """Intention: when an adapter was saved, read from its own name, or 0 when the name is not one."""
    name = adapter.name
    if not name.startswith(ADAPTER):
        return 0.0
    try:
        return int(name[len(ADAPTER):]) / 1e9
    except ValueError:
        return 0.0


class LostRounds:
    """The rounds of one skill that started and never ended, and what each left."""

    def __init__(self, state_dir) -> None:
        """Intention: one state folder; the ledger, the checkpoints and the progress file are all under it."""
        self.state_dir = Path(state_dir)
        self.ledger = RoundLedger(self.state_dir)

    def until(self, row: dict) -> float:
        """The end of a start's window: the next start of any round, or now.

        Intention: an adapter saved inside this window can only have been made
        by this start — one training round runs at a time.
        """
        mine = seconds_of(row.get("at"))
        later = [seconds_of(one.get("at")) for one in self.ledger._rows()
                 if one.get("event") == "started" and seconds_of(one.get("at")) > mine]
        return min(later) if later else datetime.now(timezone.utc).timestamp()

    def adapter_of(self, row: dict) -> str:
        """The adapter this start saved, or "" when it saved none."""
        home = self.state_dir / "checkpoints" / str(row.get("model") or "")
        if not home.is_dir():
            return ""
        began, ended = seconds_of(row.get("at")), self.until(row)
        made = [one for one in home.iterdir()
                if one.is_dir() and began < saved_at(one) <= ended]
        return str(max(made, key=saved_at)) if made else ""

    def loss_of(self, adapter: str, row: dict | None = None):
        """The training loss the run finished on when it saved `adapter`, or None.

        Intention: the trainer writes "finished" with its final loss to
        state/training/progress.jsonl as it saves the adapter — the two times
        are a fraction of a second apart and either can come first (measured
        on 09-24: saved 17:01:43.70, finished 17:01:43.96). So the finished
        line nearest the save, inside this start's window, is the one.
        """
        path = self.state_dir / "training" / "progress.jsonl"
        if not path.is_file():
            return None
        saved = saved_at(Path(adapter))
        began = seconds_of(row.get("at")) if row else 0.0
        ended = self.until(row) if row else float("inf")
        best, loss = None, None
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                one = json.loads(line)
            except ValueError:
                continue
            when = seconds_of(one.get("at"))
            if one.get("stage") != "finished" or not began < when <= ended:
                continue
            if best is None or abs(when - saved) < best:
                best, loss = abs(when - saved), one.get("final_train_loss")
        return loss

    def next_to_finish(self, skill: str) -> dict | None:
        """The newest unfinished start that left an adapter; every other unfinished start is written down as lost.

        Intention: THE NEWEST ONE ONLY. It was trained last, on the latest
        corpus and weights, and it started from where training still stands;
        an older one is superseded by it. A check takes the card for many
        minutes, so one is paid for, not one per start. Every start that is
        not finished is written down as lost with the reason, never dropped.
        """
        chosen = None
        for row in reversed(self.ledger.unfinished(skill)):
            adapter = "" if chosen else self.adapter_of(row)
            if adapter:
                chosen = {"row": row, "adapter": adapter, "loss": self.loss_of(adapter, row)}
                continue
            why = ("a newer unfinished round was finished instead" if chosen else
                   "the warp stopped before this round saved an adapter")
            self.ledger.lost(skill, int(row.get("round") or 0), str(row.get("at") or ""), why)
        return chosen
