# WARP3/projects/behemoth_eye/eye/master_practice.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/master_practice.py
#  Used by   : eye/warp_eye.py (kept with the Eye; practised every training
#              turn), eye/warp_pictures.py (each picture and its words added).
#  Uses      : eye/space_pair.py (the master's learn/read); eye/keep_if_better.py (the best state kept); pairs/pop_pair.py
#              (HOLD_EVERY); torch;
#              (stdlib) math, random, time.
#  Description:
#    The master's practice. Every time the master is taught (what it read ->
#    the conclusion the Eye reached), the pair is kept here. Each training
#    turn the master goes over what it has kept, again and again, until its
#    answers for different things have come apart and stop coming further
#    apart — measured, not counted. While it has been taught only one thing,
#    there is nothing to tell apart, so it is measured by how close its
#    answers are to what it was taught (the fit) instead. Every fifth row is
#    a check row, never taught; the master is measured on those (2026-10-09).
#  User intention (Andrew, 2026-10-01): "all of that should plug into the
#    master and that should train and work on the problem as well."
#    (2026-09-23) "training and centering practice must not be able to stop
#    until they pass". (2026-07-10) mastery first — repeat until mastered.
# ============================================================================
"""The master goes over what it has been taught until its answers come apart."""
from __future__ import annotations

import math
import random
import time

import torch

# Intention: MEASURED 2026-10-01. One teaching step per piece is all the
# master ever got (the live master: 402 steps in its whole life), and after
# 15 rounds of six cats, three trees and three spheres its answers were still
# 0.99 alike between subjects, so the draw action could not tell them apart.
# Going over the same 24 pieces 100+ times took cat-vs-tree from 1.0 to 0.38
# and cat-vs-sphere from 1.0 to 0.00. The practice is that going-over.


def _cos(a: torch.Tensor, b: torch.Tensor) -> torch.Tensor:
    """Intention: cosine between every row of a and every row of b."""
    a = a / a.norm(dim=1, keepdim=True).clamp(min=1e-12)
    b = b / b.norm(dim=1, keepdim=True).clamp(min=1e-12)
    return a @ b.T


def apart(answers: torch.Tensor, labels: list) -> float:
    """How far apart the master keeps different things: same-label likeness minus other-label likeness.

    Intention: 0 when every answer is the same (the collapse); up to 2 when
    things of one label agree and things of different labels are opposite.
    With one label only there is nothing to tell apart, so it says 0.
    """
    if len(set(labels)) < 2:
        return 0.0
    sims = _cos(answers.float(), answers.float())
    # Intention (2026-10-09, fix 4.11): every pair at once — the pair-by-pair
    # loop over all kept rows is where the live picture child was found, over
    # and over. Same numbers (eye/tests/test_apart_is_one_step.py).
    names = {label: i for i, label in enumerate(dict.fromkeys(labels))}
    index = torch.tensor([names[label] for label in labels], device=sims.device)
    upper = torch.triu(torch.ones_like(sims, dtype=torch.bool), diagonal=1)
    alike = index.unsqueeze(0) == index.unsqueeze(1)
    same, other = sims[upper & alike], sims[upper & ~alike]
    if other.numel() == 0:
        return 0.0
    mean_same = float(same.mean()) if same.numel() else 1.0
    return mean_same - float(other.mean())


def fit(answers: torch.Tensor, wanted: torch.Tensor) -> float:
    """How close the master's answers are to what it was taught: their mean cosine, -1..1.

    Intention (2026-10-02): with one label `apart` is always 0, so every
    practice stopped after `patience` rounds whatever it learned (the live
    reports: "master apart 0.0 after 10 rounds", round after round). The
    fit is what the practice can still improve then.
    """
    return float(torch.nn.functional.cosine_similarity(answers.float(), wanted.float(), dim=1).mean())


# Intention (2026-10-09, fix 4.4): which kept rows are the master's check
# rows — every fifth by count, as the pairs hold theirs back (pairs/pop_pair.py),
# so a row's place decides it and nothing new needs saving.
from ..pairs.pop_pair import HOLD_EVERY  # noqa: E402


def is_check(place: int) -> bool:
    """Whether the kept row at this place is a check row, never taught."""
    return int(place) % HOLD_EVERY == HOLD_EVERY - 1


class MasterPractice:
    """Kept (what the master read, the conclusion, the label) and the practice over them."""

    def __init__(self) -> None:
        """Intention: empty until the master is first taught; the reading of how apart it is starts unknown."""
        self.inputs: list = []
        self.wanted: list = []
        self.labels: list = []
        self.carry_contexts: list = []
        self.best_apart = -math.inf
        self.rounds = 0

    def add(self, master_input: torch.Tensor, wanted: torch.Tensor, label: str,
            carry_context: dict | None = None) -> bool:
        """One teaching kept, half-size (float16), on the CPU so it never holds the GPU; whether it is a check row.

        Intention (2026-10-09, fix 4.4): the caller teaches the master a row
        only when it is not a check row, so a check row is never learned.
        """
        self.inputs.append(master_input.detach().reshape(-1).to("cpu", torch.float16))
        self.wanted.append(wanted.detach().reshape(-1).to("cpu", torch.float16))
        self.labels.append(str(label))
        if isinstance(carry_context, dict) and carry_context.get("candidates"):
            self.carry_contexts.append({
                "settled": carry_context["settled"].detach().to("cpu", torch.float16),
                "base_pooled": carry_context["base_pooled"].detach().to("cpu", torch.float16),
                "candidates": list(carry_context["candidates"]),
            })
        else:
            self.carry_contexts.append(None)
        return is_check(len(self.inputs) - 1)

    def _split(self, upto=None) -> tuple:
        """Intention: (rows practice teaches, check rows it never teaches) — of the first `upto` kept, or all."""
        rows = range(len(self.inputs) if upto is None else min(int(upto), len(self.inputs)))
        return [i for i in rows if not is_check(i)], [i for i in rows if is_check(i)]

    def _measured_on(self, upto=None) -> tuple:
        """Intention: the check rows when they can be measured the same way as everything (two rows, and two labels when "apart"); else every row, said so.

        Intention (2026-11-01, measured on the 20:39 turn: vector's pass was rolled back and its master put back
        exactly, yet the score read 0.1975 against 0.2115 before it — the pass had added check rows, so after was
        read on other rows than before): `upto` reads the rows kept before a pass, so before and after are one set.
        """
        n = len(self.inputs) if upto is None else min(int(upto), len(self.inputs))
        _, checks = self._split(n)
        by = self.by(n)
        enough = len(checks) >= 2 and (by == "fit" or len({self.labels[i] for i in checks}) >= 2)
        return (checks, True) if enough else (list(range(n)), False)

    def _rows(self, places: list, device) -> tuple:
        """Intention: the kept rows at these places, as float on the master's device."""
        x = torch.stack([self.inputs[i] for i in places]).float().to(device)
        y = torch.stack([self.wanted[i] for i in places]).float().to(device)
        return x, y

    def by(self, upto=None) -> str:
        """Intention: what the practice is measured by — "apart" once two different things are kept, else "fit"."""
        labels = self.labels if upto is None else self.labels[:int(upto)]
        return "apart" if len(set(labels)) >= 2 else "fit"

    def measure(self, master, upto=None) -> float:
        """Intention: how apart the master keeps the kept things right now (or, with one thing kept, how well it fits it); on the first `upto` kept rows when given."""
        n = len(self.inputs) if upto is None else min(int(upto), len(self.inputs))
        if n < 2:
            return 0.0
        device = master.pair.normal.device
        places, _ = self._measured_on(n)
        x, y = self._rows(places, device)
        with torch.no_grad():
            answers = master.read(x).cpu()
        labels = [self.labels[i] for i in places]
        return apart(answers, labels) if self.by(n) == "apart" else fit(answers, y.cpu())

    def forget_after(self, n: int) -> int:
        """Intention (2026-11-01): a pass that was put back takes its kept rows with it — else practice would teach
        them again and the pass would come back by another door; how many rows went."""
        n = max(0, int(n))
        gone = max(0, len(self.inputs) - n)
        del self.inputs[n:], self.wanted[n:], self.labels[n:], self.carry_contexts[n:]
        return gone

    def practice(self, master, seconds: float = 0.0, batch: int = 64, patience: int = 10,
                 carry_gate=None) -> dict:
        """Go over everything kept, round after round, until the answers stop coming further apart.

        Intention: a round is one pass over all that is kept, in a shuffled
        order, a batch at a time. After each round the master is measured.
        It stops when `patience` rounds in a row have not beaten the best this
        practice has reached — the plateau — or, when `seconds` is given, when
        the turn's time is used (it carries on next turn from where it is).
        The best is this practice's own: the master is also taught between
        practices, so a best from an earlier turn is not a fair bar (measured
        2026-10-01: held to it, every practice stopped after three rounds).
        `patience` is how many rounds without gain count as a plateau, not a
        limit on training; a round is cheap (about 0.05 s for 24 pieces).
        """
        if len(self.inputs) < 2:
            return {"rounds": 0, "apart": 0.0, "kept": len(self.inputs)}
        device = master.pair.normal.device
        began = time.monotonic()
        before = self.measure(master)
        flat, rounds, now, best = 0, 0, before, before
        # Intention (2026-10-09, fix 4.4, check C4): practice goes over every
        # row but the check rows, and teaches with none held back inside the
        # pair — the held-back rows are these check rows, kept apart here.
        order, _ = self._split()
        # Intention (Andrew, 2026-11-01; eye/keep_if_better.py): measured on the check rows (never taught), the
        # practice keeps its best state; if it ends below that best by more than the round-to-round noise it measured
        # itself, the best goes back. Measured on taught rows only (too few check rows), nothing is put back.
        from .keep_if_better import restore, snapshot, worse
        held = self._measured_on()[1]
        best_state = snapshot(master.pair) if held else None
        steps, step_mean, step_square, last = 0, 0.0, 0.0, before
        while flat < patience and order:
            random.shuffle(order)
            for start in range(0, len(order), max(1, int(batch))):
                x, y = self._rows(order[start:start + batch], device)
                master.learn(x, y, holdable=[False] * len(x))
                # Intention (2026-10-04, found live: one practice ran over
                # three hours): the time is read between batches, not only
                # between rounds — a round goes over everything ever kept,
                # and that only grows. The next practice starts a new shuffle.
                if seconds and time.monotonic() - began >= float(seconds):
                    break
            rounds += 1
            now = self.measure(master)
            steps += 1
            change = now - last
            last = now
            delta = change - step_mean
            step_mean += delta / steps
            step_square += delta * (change - step_mean)
            if now > best + 1e-4:
                best, flat = now, 0
                if held:
                    best_state = snapshot(master.pair)
            else:
                flat += 1
            self.best_apart = max(self.best_apart, now)
            if seconds and time.monotonic() - began >= float(seconds):
                break
        noise = math.sqrt(step_square / (steps - 1)) if steps >= 2 else None
        gate, tried = ("unmeasured" if not held or noise is None else "kept"), None
        if held and worse(best, now, noise):
            if restore(master.pair, best_state):
                gate, tried, now = "kept_best", now, self.measure(master)
            else:
                gate = "kept (could not restore)"
        carry_taught = 0
        if carry_gate is not None and self.carry_contexts:
            for idx in order:
                if seconds and time.monotonic() - began >= float(seconds):
                    break
                if idx >= len(self.carry_contexts):
                    continue
                ctx = self.carry_contexts[idx]
                if not ctx:
                    continue
                res = carry_gate.learn_from_master(
                    master,
                    ctx["settled"].float().to(device),
                    ctx["base_pooled"].float().to(device),
                    ctx["candidates"],
                    self.wanted[idx].float().to(device),
                )
                carry_taught += int(res["taught"])
        self.rounds += rounds
        # Intention: the measure named by what it is ("apart" or "fit"), so a
        # report never calls a fit "apart".
        by = self.by()
        return {"rounds": rounds, "by": by, f"{by} before": round(before, 4), by: round(now, 4),
                "best": round(self.best_apart, 4), "kept": len(self.inputs),
                "held back": self._measured_on()[1],
                "seconds": round(time.monotonic() - began, 2),
                "held_out_gate": gate, "held_out_noise": None if noise is None else round(noise, 5),
                "tried": None if tried is None else round(tried, 4),
                "carry_taught": carry_taught}

    def kept(self) -> dict:
        """Intention: everything needed to carry the practice over a restart."""
        return {"inputs": self.inputs, "wanted": self.wanted, "labels": self.labels,
                "carry_contexts": self.carry_contexts,
                "best_apart": self.best_apart, "rounds": self.rounds}

    @classmethod
    def restore(cls, kept: dict | None) -> "MasterPractice":
        """Intention: brought back as saved; nothing saved means a fresh practice."""
        made = cls()
        kept = kept or {}
        made.inputs = list(kept.get("inputs", []))
        made.wanted = list(kept.get("wanted", []))
        made.labels = [str(x) for x in kept.get("labels", [])]
        raw_ctx = kept.get("carry_contexts")
        made.carry_contexts = list(raw_ctx) if isinstance(raw_ctx, list) else [None] * len(made.inputs)
        made.best_apart = float(kept.get("best_apart", -math.inf))
        made.rounds = int(kept.get("rounds", 0))
        return made
