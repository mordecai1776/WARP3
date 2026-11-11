# WARP2/projects/behemoth_eye/eye/picture_head/through.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/picture_head/through.py
#  Used by   : picture_head/head.py (PictureHead.through), eye/eye.py (see,
#              lesson).
#  Uses      : picture_head/firing.py, picture_head/metadata_numbers.py,
#              picture_head/size_scope.py (a pooled pass fixes only at the
#              sizes it earned — BUILD_LOG 1070), heads (Origin); numpy.
#  Description:
#    A picture through the head, in a loop: each round the head's activation
#    layer chooses kinds (of those that have passed their lessons), each is
#    tried on the picture as it now is, and the try nearest reality — the
#    one the head's concepts say least was done to — is kept if it is nearer
#    than before; the next round starts from it, each kind once, until no
#    try is nearer (BUILD_LOG 821). What
#    comes out is a new piece derived from the one taken (that one is never
#    changed); its record says which concepts fixed it, how strongly each
#    fired and what each read was done, so it is traced back to how it was
#    made. With `reality` (when the Eye looks at a piece), the head also
#    reads it — each kind's numbers, the depth and the temperature, each
#    known or unknown — into its record. Nothing learns here.
#  User intention (Andrew, 2026-10-27): "these pre concept models that
#    correct images should also be able to feed into each other like the
#    others do"; "these should act as the picture head". BUILD_LOG 816.
# ============================================================================
"""A picture through the head: the concepts that fire fix it, each fed what the one before made."""
from __future__ import annotations

import copy

import numpy as np

from ..heads import Origin
from .firing import HeadFiring
from .size_scope import SizeScope

# Intention (BUILD_LOG 891): a kind run again must bring the picture nearer by this share of how far it still is.
RERUN_CUT = 0.02
# Intention (BUILD_LOG 891): the fewest pixels a side a picture needs for the head to read it.
SMALLEST = 3
# Intention: where in a piece's record what the head did is written (under its origin).
MADE_TRUE = "made true by the picture head"


# Intention (BUILD_LOG 820): where in a piece's record what the head read of it is written — each kind's numbers, the
# depth and the temperature, each known or unknown.
READ_BY_HEAD = "read by the picture head"


class HeadThrough:
    """Intention: a piece through the head — fixed by the concepts that have passed and fire, and (when asked) read."""

    def __init__(self, firing: HeadFiring | None = None) -> None:
        """Intention: read and measured the head's one way."""
        self.firing = firing or HeadFiring()

    def of(self, eye, head, taken, reality: bool = False, quiet: bool = True):
        """Intention: the piece itself when it is not a picture, or nothing fires and nothing is read; else a new piece —
        the true picture, its record saying what fixed it and (with `reality`) what the head read of it, known or not.
        Unless `quiet`, what it could not tell is kept to learn from (head.unknowns)."""
        # Intention (Muse-1052; BUILD_LOG 1070): a kind passed on pooled lessons fixes only at the sizes it earned.
        scope = SizeScope()
        kinds = scope.runs([k for k in head.passed if k in head.parts and k in head.book.pairs],
                           getattr(head, "sizes", {}), scope.size_of(getattr(taken, "metadata", None)))
        gated = head.real and head.gate.taught()
        if getattr(taken, "modality", "") != "picture" or not (kinds or reality or gated):
            return taken
        from .metadata_numbers import numbers_of
        told = numbers_of(taken.metadata)
        picture, steps = as_colour(taken.data), []
        # Intention (BUILD_LOG 891): a picture too small to read (under SMALLEST pixels a side: no edges, no rings) goes
        # on as it is — reading it failed (np.gradient) and stopped the Eye's look at it.
        if min(picture.shape[1:]) < SMALLEST:
            return taken
        # Intention (Andrew, 2026-10-28: "it needs to be able to determine whether it's actually looking at something
        # real or whether it's looking at something else, and then shovel it to an alternate version of the head";
        # BUILD_LOG 878): reality first — a picture the gate knows is not real goes to the not-real head, whole.
        reality_said = head.gate.read(picture, told) if gated else None
        if reality_said is not None and reality_said.get("answer") == "not real":
            made = head.other.through(eye, taken, reality=reality, quiet=quiet)
            return self._said_reality(eye, made, reality_said)
        # Intention (Andrew, 2026-10-27: "have it loop where it get the closest to reality sent the the next part of
        # the eye"; BUILD_LOG 821): each round, every kind the activation layer chooses is tried on the picture as it
        # now is; the try the head judges nearest reality (its concepts left firing least — nothing still looks done
        # to it) is kept, if it is nearer than the picture was; the loop stops when no try is nearer. What goes on to
        # the Eye is the nearest found.
        away = self.away(head, kinds, picture, told)
        # Intention (Andrew, 2026-10-28: "rerunning if needed ... check, then run a different one, then run it again";
        # BUILD_LOG 891): a kind already run may run again once another kind has run after it (at most MOST_PASSES
        # times - held by design/tests/test_andrews_design.py line 505, Andrew's call), and a re-run counts only when
        # it brings the picture nearer by more than the soft cut (eye/loops.py). There is no round count
        # (2026-11-06): the loop stops when no try is nearer, or when the turn ends.
        from ..loops import MOST_PASSES, soft
        from ..turn_clock import over
        last, runs = {}, {}
        while kinds and not over(None):
            done = {k for k in last if last[k] == len(steps) - 1 or runs[k] >= MOST_PASSES}
            chosen = [k for k in head.activation.activates(picture, done) if k in kinds] if head.activation else kinds
            tries = {}
            for kind in [k for k in chosen if k not in done]:
                part = head.parts[kind]
                _, high, wide = picture.shape
                # Intention (BUILD_LOG 876): the floor — too faint to show at this size is left as it is, not fixed.
                from .faint import too_faint
                if too_faint(kind, float(part.read_numbers(picture, told)[0]), high, wide):
                    continue
                tried = np.clip(part.correct(picture, high, wide), 0.0, 1.0)
                tries[kind] = (self.away(head, kinds, tried, told), tried, part.read_numbers(picture, told))
            # Intention (BUILD_LOG 891): a re-run that would bring it nearer by less than the soft cut does not count.
            tries = {k: v for k, v in tries.items() if k not in last or soft(away - v[0], RERUN_CUT * away) > 0.5}
            if not tries:
                break
            kind = min(tries, key=lambda k: tries[k][0])
            nearer, tried, read = tries[kind]
            if nearer >= away:
                break
            last[kind], runs[kind] = len(steps), runs.get(kind, 0) + 1
            steps.append({"kind": kind, "away before": round(away, 4), "away after": round(nearer, 4),
                          "tried": {k: round(v[0], 4) for k, v in tries.items()},
                          "read": {n: round(float(v), 4) for n, v in zip(head.parts[kind].numbers, read)}})
            picture, away = tried, nearer
        if steps:
            head.order.record(steps[0]["kind"], len(steps))
        lens = str(dict(getattr(taken.metadata, "extra", {}) or {}).get("camera", {}).get("lens", "") or "")
        read = head.read(eye, picture, told, taken.metadata.origin.source, keep=not quiet, lens=lens) if reality else {}
        if reality_said is not None:
            read = dict(read or {}, reality=reality_said)
        if not steps and not read:
            return taken
        return self._derived(eye, taken, picture, steps, read)

    def _said_reality(self, eye, taken, said: dict):
        """Intention (BUILD_LOG 878): the piece as the not-real head gave it on, its record saying what the gate read."""
        meta = copy.deepcopy(taken.metadata)
        meta.origin.extra[READ_BY_HEAD] = dict(meta.origin.extra.get(READ_BY_HEAD, {}), reality=said)
        return eye.heads.take("picture", taken.data, meta)

    def away(self, head, kinds: list, picture: np.ndarray, told=None) -> float:
        """Intention (BUILD_LOG 821): how far from reality the head judges a picture — how much its concepts still say
        something was done to it (each one's "is" above nought, added up); nought is a picture nothing looks done to."""
        state = self.firing.state(picture, told)
        return float(sum(max(0.0, self.firing.strength(head.book.pairs[k], state)) for k in kinds))

    def _derived(self, eye, taken, picture: np.ndarray, steps: list, read: dict | None = None):
        """Intention: the piece as the head gives it on — fixed, a new piece derived from the one taken; only read, the
        same picture with what was read added to its record. The piece taken is never changed."""
        meta = copy.deepcopy(taken.metadata)
        if steps:
            source = taken.metadata.origin.source or "the picture taken"
            meta.origin = Origin(source=taken.metadata.origin.source, maker="the Eye's picture head", how="derived",
                                 derived_from=[source], extra={MADE_TRUE: copy.deepcopy(steps)})
        if read:
            meta.origin.extra[READ_BY_HEAD] = copy.deepcopy(read)
        data = np.asarray(picture, dtype=np.float32) if steps else taken.data
        return eye.heads.take("picture", data, meta)


def as_colour(data: np.ndarray) -> np.ndarray:
    """Intention: a picture as the head's pairs read it — three colours, 0..1 — from any channels and value type (grey
    taken as all three; a fourth, see-through channel left out); the data itself is not changed."""
    data = np.asarray(data)
    scale = float(np.iinfo(data.dtype).max) if np.issubdtype(data.dtype, np.integer) else 1.0
    picture = data.astype(np.float64) / scale
    if picture.shape[0] == 1:
        picture = np.repeat(picture, 3, axis=0)
    return np.clip(picture[:3], 0.0, 1.0)
