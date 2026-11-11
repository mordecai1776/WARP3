# WARP2/projects/behemoth_eye/eye/picture_head/routed.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/picture_head/routed.py
#  Used by   : the routed check of the five fixed Blender faint frames
#              (BUILD_LOG 1060), called for them by warp2/work/side/
#              true_image_lessons.py (BlenderRouted, BUILD_LOG 1061).
#  Uses      : picture_head/head.py (PictureHead.through, its activation,
#              its order book), (stdlib) copy,
#              picture_head/through.py (MADE_TRUE, READ_BY_HEAD),
#              picture_head/size_scope.py (SizeScope — BUILD_LOG 1070).
#  Description:
#    A picture through the whole picture head, with a trail kept of how it
#    was routed. Each through-step (each time the head's activation layer is
#    asked which kinds to run) gives one row: every kind the layer has a
#    share for, ranked by share, with its share, whether the layer gave it
#    back to run, whether it can run (passed its lessons), and the even
#    share it had to reach. The kind the step kept (and how far from reality
#    before and after) is joined on from the piece's own record. Nothing is
#    taught or changed: the layer's own call is wrapped for the run and put
#    back after.
#    BUILD_LOG 1061: the head's learned order (which kind goes first,
#    eye/loops.py OrderBook) is put back after the check too, so the check's
#    own pictures never count as the head's lessons.
#    BUILD_LOG 1070: "can run" and the not-real head's runnable count are
#    judged at the picture's own size — a pooled pass runs only at the sizes
#    it earned (picture_head/size_scope.py).
#    BUILD_LOG 1062: the first live check (2026-11-02 00:25 UTC, lesson
#    20570) had no rows for any of the ten passes: the reality gate sent
#    every Blender frame to the not-real head, whose layer was not watched.
#    Now both heads' layers are watched, each row says which head it came
#    from, and the check keeps what the gate answered.
#  User intention: Muse-1036/1039 and Claude-256 (2026-11-01): rank, kind,
#    share, returned and the even line in one row, one row per through-step,
#    so how near each kind came to being picked is plain; the per-step row is
#    the record. Codex-283 / Antigravity-272: no routed record of the five
#    fixed Blender frames exists yet.
# ============================================================================
"""A picture through the picture head, with one row per through-step of how it was routed."""
from __future__ import annotations

import copy

from .size_scope import OWN_SIZE, SizeScope
from .through import MADE_TRUE, READ_BY_HEAD


class RoutedRow:
    """Intention: one through-step's row — every kind the layer has a share for, ranked, beside the even share."""

    def of(self, shares: dict, returned: list, fired, kinds: set, can_run: set, step: int) -> dict:
        """Intention: rank 1 is the biggest share; `rest` (a share name the layer cannot run) is ranked with the rest
        but marked, since it counts in the even share."""
        even = 1.0 / len(shares) if shares else None
        ranked = sorted(shares.items(), key=lambda item: float(item[1]), reverse=True)
        back = set(returned)
        rows = [{"rank": rank, "kind": str(name), "share": round(float(share), 6),
                 "returned": name in back, "can_run": name in can_run, "rest": name not in kinds,
                 "over_even": bool(even is not None and float(share) >= even)}
                for rank, (name, share) in enumerate(ranked, start=1)]
        return {"step": int(step), "even": None if even is None else round(even, 6),
                "already_fired": sorted(str(k) for k in fired), "kinds": rows, "kept": None}


class RoutedTrail:
    """Intention: while open, every call of the head's activation layer — and of the not-real head's, when it has one
    (BUILD_LOG 1062) — is kept as a row naming which head asked; on close each layer is as it was."""

    def __init__(self, head, size: str = OWN_SIZE) -> None:
        """Intention: the head to watch, and the size of the picture it is shown (BUILD_LOG 1070: a pooled pass can run
        only at the sizes it earned); nothing is wrapped until the trail opens."""
        self.head, self.size, self.rows, self._was = head, str(size), [], []

    def watched(self) -> list:
        """Intention: (label, head) for the head and its not-real head if one is already made — read from the head's own
        fields only, so watching never makes a not-real head; a head with no activation layer is left out."""
        other = getattr(self.head, "__dict__", {}).get("_other")
        pairs = [("real" if getattr(self.head, "real", True) else "not real", self.head), ("not real", other)]
        return [(label, h) for label, h in pairs if h is not None and getattr(h, "activation", None) is not None]

    def __enter__(self) -> "RoutedTrail":
        """Intention: wrap each watched layer's own `activates` (on that one object only) so each call leaves a row."""
        for label, head in self.watched():
            activation = head.activation
            self._was.append((activation, activation.__dict__.get("activates")))
            activation.activates = self._wrapped(label, head, activation, activation.activates)
        return self

    def _wrapped(self, label: str, head, activation, original):
        """Intention: the layer's answer, unchanged, with its shares for this picture kept beside it."""
        def activates(picture, fired=()):
            """Intention: the layer's own answer; a row is kept beside it."""
            returned = original(picture, fired)
            self.rows.append(dict(self._row(head, activation, picture, fired, returned), head=label))
            return returned
        return activates

    def __exit__(self, *exc) -> None:
        """Intention: each layer put back exactly as it was."""
        for activation, was in self._was:
            if was is None:
                activation.__dict__.pop("activates", None)
            else:
                activation.activates = was
        self._was = []

    def _row(self, head, activation, picture, fired, returned) -> dict:
        """Intention: the shares read the way `activates` reads them (the layer's picture state), as one row."""
        shares = activation.layer.shares(activation.state.of(picture)) if activation.layer.pair is not None else {}
        kinds = set(activation.kinds())
        can_run = set(Runnable().of(head, self.size))
        return RoutedRow().of(dict(shares), list(returned), fired, kinds, can_run, len(self.rows) + 1)

    def joined(self, made) -> list:
        """Intention: each row with the step it kept (kind, away before, away after, every try's away) from the
        piece's own record; a row whose step kept nothing says so (kept None — the loop stopped there)."""
        extra = getattr(getattr(getattr(made, "metadata", None), "origin", None), "extra", {}) or {}
        steps = list(extra.get(MADE_TRUE, []))
        for row, step in zip(self.rows, steps):
            row["kept"] = {"kind": step.get("kind"), "away before": step.get("away before"),
                           "away after": step.get("away after"), "tried": dict(step.get("tried", {}))}
        return self.rows


class GateSaid:
    """Intention (BUILD_LOG 1062): what the reality gate answered for the picture, read from the piece's own record, and
    how many kinds the not-real head could run — so an empty route says why, not only that it is empty."""

    def of(self, head, made, size: str = OWN_SIZE) -> dict:
        """Intention: the gate's answer (None when the gate did not read it) and the not-real head's runnable kinds at
        the picture's size (BUILD_LOG 1070)."""
        extra = getattr(getattr(getattr(made, "metadata", None), "origin", None), "extra", {}) or {}
        said = dict(extra.get(READ_BY_HEAD, {}) or {}).get("reality")
        answer = said.get("answer") if isinstance(said, dict) else None
        other = getattr(head, "__dict__", {}).get("_other")
        runnable = None if other is None else len(Runnable().of(other, size))
        return {"answer": answer, "not_real_can_run": runnable}


class Runnable:
    """Intention (BUILD_LOG 1070): the kinds a head can run on a picture of this size — passed, with their pairs, and
    for a pooled pass only at a size it earned (the same rule as picture_head/through.py)."""

    def of(self, head, size: str = OWN_SIZE) -> list:
        """Intention: the runnable kinds, sorted."""
        kinds = sorted(k for k in getattr(head, "passed", ()) if k in head.parts and k in head.book.pairs)
        return SizeScope().runs(kinds, getattr(head, "sizes", {}), size)


class KeptOrder:
    """Intention (BUILD_LOG 1061): the head's learned order (and the not-real head's, if it has one) as it was before a
    check, put back after — head.through records which kind went first, and a check must teach nothing."""

    def __init__(self, head) -> None:
        """Intention: each head's order tally copied now (a head with no order book is left alone)."""
        heads = [head, getattr(head, "__dict__", {}).get("_other")]
        self.kept = [(h, copy.deepcopy(h.order.tally)) for h in heads if h is not None and hasattr(h, "order")]

    def put_back(self) -> None:
        """Intention: each tally exactly as it was."""
        for head, tally in self.kept:
            head.order.tally = tally


class RoutedCheck:
    """Intention: one piece through the whole head, and its routed rows — the record the five fixed frames need."""

    def of(self, eye, head, taken, frame: str = "") -> dict:
        """Intention: the rows, how many steps were kept, and whether the head changed the picture at all."""
        kept_order = KeptOrder(head)
        size = SizeScope().size_of(getattr(taken, "metadata", None))
        try:
            with RoutedTrail(head, size) as trail:
                made = head.through(eye, taken)
        finally:
            kept_order.put_back()
        rows = trail.joined(made)
        kept = sum(1 for r in rows if r["kept"])
        gate = GateSaid().of(head, made, size)
        if rows:
            said = f"{kept} step(s) kept over {len(rows)} through-step(s)"
        elif gate["answer"] == "not real":
            said = (f"the reality gate sent it to the not-real head, whose activation layer was never asked "
                    f"({gate['not_real_can_run'] or 0} kind(s) can run there)")
        else:
            said = "the activation layer was never asked (nothing could run)"
        return {"frame": str(frame), "rows": rows, "steps_kept": kept, "changed": made is not taken, "said": said,
                "reality": gate, "size": size}
