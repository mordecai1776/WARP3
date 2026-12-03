# WARP3/projects/behemoth_eye/eye/errors/error_activation.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/errors/error_activation.py
#  Used by   : warp2/work/side/true_image_lessons.py (taught every lesson,
#              its cascade run on the picture shown each preview),
#              eye/errors/tests/test_error_activation.py.
#  Uses      : eye/activation.py (ActivationLayer, REST — the same layer the
#              Eye's concept pairs and action pairs are activated by),
#              eye/errors/unexplained.py (_blurred); numpy, torch.
#  Description:
#    The activation layer for the error pairs, made just like the one for
#    the other concept pairs: the Eye's own ActivationLayer (an adaptive
#    layer, not a concept pair, of a normal and an inverse pop network). It
#    takes in everything there is about the picture at that point and
#    activates the error pairs; it is trained to do only that. Each kind of
#    error joins it when its lessons begin; "rest" is a clean picture.
#      * PictureState: the picture as a fixed set of numbers, worked out
#        from the picture itself at any resolution — each colour's level
#        and spread, clipped light and dark, fine detail and patches from
#        the middle to the edges, light falling off to the edges, noise,
#        and edges on an 8-pixel grid (blocks).
#      * ErrorActivation: taught every lesson — the picture as shown
#        activates its kind, the true picture activates rest. Its cascade:
#        the layer says which pairs to run, each runs once (corrects the
#        picture), the corrected picture is looked at again, until the
#        layer activates nothing (it settled) or every pair has fired.
#        Kept and restored like every pair.
#  User intention (Andrew, 2026-10-26): "Is a activation system in there and
#    being trained for all of the concept models?"; "Ya make it just like the
#    one for the other concept pairs, and we should be training it to go on
#    and get it in and running". (2026-09-19) "That layer just takes in all
#    data at that point that is there and activates the networks and it is
#    trained to only do that"; (2026-09-08) "that loop should continue until
#    that layer no longer activates". BUILD_LOG 748.
# ============================================================================
"""The activation layer for the error pairs: which errors to correct, looking again until it settles."""
from __future__ import annotations

import math

import numpy as np
import torch

from ..activation import REST, ActivationLayer
from .unexplained import _blurred

# Intention: the rings a picture is read in, from the middle out, in half-diagonals.
RINGS = ((0.0, 0.4), (0.4, 0.75), (0.75, 9.0))
# Intention: how many numbers PictureState gives (the layer's width).
WIDTH = 21
# Intention: the most times one lesson is taught again while still wrong (it stops sooner once right or not moving).
SETTLE_MOST = 8
# Intention (BUILD_LOG 891): the change of a picture (a share of it) at which a pass counts half for a re-run.
PICTURE_CUT = 0.005
# Intention: the role name the layer's pair is made under ("activation:<role>").
ROLE = "true image"


class PictureState:
    """Intention: a picture as WIDTH numbers about what may be wrong with it, the same at any resolution."""

    def of(self, picture: np.ndarray) -> torch.Tensor:
        """Intention: (WIDTH,) numbers near -1..1 — levels, clipping, how detail and light change from the middle to the
        edges, noise and blocks, each worked out from the picture (as differences from the picture's own middle, so a
        network learns from them quickly: measured, raw levels near 0.5 left the layer at 52/48 after 300 lessons)."""
        p = np.clip(np.asarray(picture, dtype=np.float64), 0.0, 1.0)
        channels, high, wide = p.shape
        grey = p.mean(axis=0)
        half = 0.5 * math.hypot(high - 1, wide - 1)
        yy, xx = np.mgrid[0:high, 0:wide]
        r = np.hypot(yy - (high - 1) / 2.0, xx - (wide - 1) / 2.0) / half
        small, broad = max(1, int(half / 200)), max(2, int(half / 25))
        fine = np.abs(grey - _blurred(grey, small))
        patches = np.abs(_blurred(grey, small) - _blurred(grey, broad))
        levels = p.reshape(channels, -1)
        out = [*((levels.mean(axis=1)[:3] - levels.mean()) * 8.0), *((levels.std(axis=1)[:3] - 0.15) * 6.0),
               float((p <= 0.01).mean()) * 10.0, float((p >= 0.99).mean()) * 10.0]
        rings = [((r >= a) & (r < b)) for a, b in RINGS]
        for band in (fine, patches, grey):
            middle = float(band[rings[0]].mean()) if rings[0].any() else 0.0
            for m in rings[1:]:
                out.append(float(np.tanh(2.0 * ((float(band[m].mean()) if m.any() else middle) / (middle + 1e-3) - 1.0))))
        out.append(float(np.tanh(40.0 * np.abs(grey - _blurred(grey, 1)).mean())))
        across = np.abs(np.diff(grey, axis=1))
        on_grid = across[:, 7::8].mean() if across.shape[1] > 8 else 0.0
        out.append(float(np.tanh(on_grid / (across.mean() + 1e-6) - 1.0)))
        out.append(float(levels.mean() - 0.5) * 4.0)
        out.append(float(np.tanh(2.0 * (float(fine.mean()) * 20.0 - 1.0))))
        out = (out + [0.0] * WIDTH)[:WIDTH - 2] + [float(math.log(max(high * wide, 1)) / 7.0) - 1.5, float(wide / max(high, 1)) - 1.0]
        return torch.tensor(out, dtype=torch.float32)


class ErrorActivation:
    """Intention: the Eye's activation layer for the error pairs — taught which to run, and its cascade until it settles."""

    def __init__(self, device: str = "") -> None:
        """Intention: a layer with nothing to activate yet; kinds join it as their lessons begin."""
        self.layer = ActivationLayer(ROLE, WIDTH, device)
        self.state = PictureState()
        self.lessons = 0

    def join(self, kind: str) -> None:
        """Intention: a kind of error can now be activated (once; everything learned is kept)."""
        if self.layer.pair is None or str(kind) not in self.layer.pair.classes:
            self.layer.join(str(kind))

    def kinds(self) -> list:
        """Intention: the kinds it can activate, in the order they joined."""
        return [c for c in (self.layer.pair.classes if self.layer.pair is not None else []) if c != REST]

    def teach(self, shown: np.ndarray, truth: np.ndarray, kind: str, helps: bool = True, learn: bool = True) -> dict:
        """Intention: one lesson — the picture as shown activates its kind, the true picture activates rest; measured first.

        Intention (Andrew, 2026-10-27: "we just need a way to give it the right activations"; BUILD_LOG 821): the right
        activation is the one that brings the picture nearer reality — when running the kind's pair on the shown
        picture took it farther from the truth (`helps` False, measured by the lesson), the right answer there is rest
        too, so the layer learns to run a pair only where it helps."""
        self.join(kind)
        right = [str(kind)] if helps else []
        said = {"right_shown": self.activates(shown) == right, "right_truth": self.activates(truth) == []}
        # Intention (BUILD_LOG 907): measured only when another part is the learner — the layer holds still.
        if not learn:
            said.update(loss=0.0, lessons=self.lessons, steps=0, learned=False)
            return said
        states = torch.stack([self.state.of(shown), self.state.of(truth)])
        wanted = [str(kind) if helps else REST, REST]
        # Intention: taught again while it is still wrong and its answer still moves the right way, the way the Eye's
        # concept activation settles (eye/activation.py settle) — taught once a lesson, it took hundreds of lessons
        # to tell a clean picture from a bent one. No count is set but a ceiling (SETTLE_MOST).
        taught, steps, before = self.layer.learn(states, wanted), 1, self._rightness(states, wanted)
        while steps < SETTLE_MOST and not self._is_right(states, wanted):
            taught = self.layer.learn(states, wanted)
            steps += 1
            now = self._rightness(states, wanted)
            if now <= before:
                break
            before = now
        self.lessons += 1
        # Intention (2026-11-07): the pair's learn answers {"normal": {"loss": ..}, "inverse": ..} when it taught, {} when
        # every row was held back for the probe, {"frozen": True} when frozen. "loss 0.0" used to stand in for all three.
        learned = isinstance(taught, dict) and "normal" in taught
        said.update(loss=float(taught["normal"]["loss"]) if learned else None, learned=learned,
                    held=bool(isinstance(taught, dict) and not taught), frozen=bool(isinstance(taught, dict) and taught.get("frozen")),
                    lessons=self.lessons,
                    steps=steps)
        return said

    def _rightness(self, states: torch.Tensor, wanted: list) -> float:
        """Intention: how much share the layer gives each state's wanted answer, added up (higher is righter)."""
        return sum(float(self.layer.shares(state).get(name, 0.0)) for state, name in zip(states, wanted))

    def _is_right(self, states: torch.Tensor, wanted: list) -> bool:
        """Intention: whether every state activates just what it should (its kind, or nothing for rest)."""
        return all(self.layer.activated(state, set()) == ([] if name == REST else [name]) for state, name in zip(states, wanted))

    def activates(self, picture: np.ndarray, fired=()) -> list:
        """Intention: the pairs the layer runs now for a picture (the layer's own rule: an even share or more, not fired yet, never rest)."""
        if self.layer.pair is None:
            return []
        return self.layer.activated(self.state.of(picture), set(fired))

    def cascade(self, picture: np.ndarray, concepts: dict) -> dict:
        """Intention: run what the layer activates, each once, looking again after each round, until it settles; the picture and what fired."""
        from ..loops import Rerun
        now, fired, rounds = np.asarray(picture, dtype=np.float64), [], 0
        _, high, wide = now.shape
        # Intention (Andrew, 2026-10-28: "rerunning if needed ... check, then run a different one, then run it again";
        # BUILD_LOG 891): once it settles, it looks again with every pair free to run once more, while the pass
        # changed the picture enough (eye/loops.py: a share of the picture, PICTURE_CUT).
        # Intention (2026-11-06): no count of looks - it looks until nothing more is activated (settled) or the turn ends.
        from ..turn_clock import over
        rerun, pass_start, this_pass, settled = Rerun({"rerun_cut": PICTURE_CUT}), now, [], False
        while not over(None):
            chosen = [kind for kind in self.activates(now, this_pass) if kind in concepts]
            if not chosen:
                if this_pass and rerun.again(pass_start, now):
                    pass_start, this_pass = now, []
                    continue
                settled = True
                break
            for kind in chosen:
                now = concepts[kind].correct(now, high, wide)
                fired.append(kind)
                this_pass.append(kind)
            rounds += 1
        return {"picture": now, "fired": fired, "settled": settled, "rounds": rounds, "passes": rerun.said()}

    def kept(self) -> dict:
        """Intention: the layer's pair, what it retired and its lesson count — kept, never thrown away."""
        return {"role": ROLE, "width": WIDTH, "lessons": self.lessons, "retired": sorted(self.layer.retired),
                "pair": self.layer.pair.kept() if self.layer.pair is not None else None}

    @classmethod
    def restore(cls, kept: dict, device: str = "") -> "ErrorActivation":
        """Intention: brought back as it was kept (a different width starts a new layer, so nothing is read the wrong way)."""
        from ...pairs.pop_pair import PopPair
        activation = cls(device)
        if int(kept.get("width", -1)) != WIDTH or kept.get("pair") is None:
            return activation
        activation.layer.pair = PopPair.restore(kept["pair"], device)
        activation.layer.retired = set(kept.get("retired", []))
        activation.lessons = int(kept.get("lessons", 0))
        return activation
