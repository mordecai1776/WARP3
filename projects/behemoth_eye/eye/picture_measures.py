# WARP3/projects/behemoth_eye/eye/picture_measures.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/picture_measures.py
#  Used by   : eye/warp_eye.py (EyePart.learn, for every part; the changed
#              copies only for a picture part).
#  Uses      : eye/concept_cycle.py (sides, looks, rows), eye/space.py
#              (names_vector), eye/adapters.py; numpy, torch.
#  Description:
#    Three ways of teaching a picture so the Eye uses both of its reads
#    (the flower and the square), each switched on or off by what it does
#    to the part's held-back examples - training falls to what is best:
#      * shown   - the picture is also kept turned, smaller, bigger and
#                  shifted, with the same label, so a read that breaks
#                  under those cannot carry the answer alone;
#      * own     - each read's adapter is taught, on its own, to land the
#                  picture where its class is in the shared space;
#      * agree   - the turned, resized, shifted and recoloured copies are
#                  taught to land at that same place too, through both
#                  reads: the same thing looks the same from every angle;
#      * neutral - the other classes are left at nought in that place,
#                  not taught as its opposite (Andrew, SPOT v17: "one solid
#                  is never the opposite of another");
#      * graded  - the other classes are placed by how alike the Eye
#                  already reads them to this picture, nearest nearly
#                  nought, farthest at -1 (SPOT's graded-negative arm,
#                  never run there);
#      * balance - each class weighs the same in the part's fit, however
#                  many examples it has (a part that calls nearly everything
#                  one class - text 0.14 / 0.94 - is what this is for).
#      * helps   - each kept example weighs as much as one step on it would
#                  lower the class's held-back guide rows' loss (Ren 2018,
#                  "learning to reweight"; In-Run Data Shapley 2024): an
#                  example that would raise it weighs nothing. Measured here:
#                  the one-step estimate matches the real step's effect
#                  (correlation 1.000 over 5 seeds). The guide rows are half
#                  the held-back rows; the chooser judges on the other half,
#                  so the measure is never judged on what it was steered by.
#    Every part gets own, neutral, graded, balance and helps; a part gets
#    shown and agree too. (BUILD_LOG 1376: what helped the pictures is tried
#    on the rest of the Eye, each kept only while it works there.)
#  User intention (Andrew, 2026-11-08 08:05): "do all of them ... training
#    should always fall to what is best". (07:48, the original input design:
#    "the same image, that looks the same in every angle ... enough internal
#    knowledge over those 8 images that you got one equal out to a deeper
#    view".)
# ============================================================================
"""Teaching a picture so both reads are used, each measure kept only while it helps."""
from __future__ import annotations

import math

import numpy as np
import torch
from torch.nn import functional as F

from .concept_cycle import first_looks, line_of, sides_of
from .space import names_vector

PICTURE_MEASURES = ("shown", "own", "agree", "neutral", "graded", "balance", "helps")
OTHER_MEASURES = ("own", "neutral", "graded", "balance", "helps")
MEASURES = PICTURE_MEASURES
STATE_VERSION = 4


def measures_for(kind: str) -> tuple:
    """Intention: the measures a part of this kind can be taught by - the changed copies only make sense for pictures."""
    from ..pairs.fronts import IMAGE
    return PICTURE_MEASURES if str(kind) == str(IMAGE) else OTHER_MEASURES


class Circumstances:
    """The changed copies of a picture: the circumstances the front rig measured the reads under.

    Intention: the same changes the rig scored every front under (BUILD_LOG 1370),
    so what the Eye is shown is what the rig showed breaks one read or the other:
    a quarter turn and a small turn (break the square read), smaller and bigger
    (break the square read), a shift (breaks the flower read); and the colours
    swapped round (SPOT v9: colour moved the score 7-27 times more than any shape,
    until each picture was taught in two colours).
    """

    # fault: ok the rig's measured circumstances (BUILD_LOG 1370): quarter turn, 15 degrees, 3/4 and 3/2 size, quarter shift
    SMALL_TURN, SMALLER, BIGGER, SHIFT = 15.0, 0.75, 1.5, 0.25

    def copies(self, array: np.ndarray) -> list:
        """Intention: (name, changed picture) for each circumstance; the picture's own layout (channels first or last) is kept."""
        picture = np.asarray(array)
        if picture.ndim < 2:
            return []
        first = picture.ndim == 3 and picture.shape[0] <= 4 and picture.shape[-1] > 4
        chw = picture if picture.ndim == 3 and first else (picture[None] if picture.ndim == 2 else picture.transpose(2, 0, 1))
        out = [("quarter_turn", np.ascontiguousarray(np.rot90(chw, 1, axes=(1, 2)))),
               ("small_turn", self._turn(chw, math.radians(self.SMALL_TURN))),
               ("smaller", self._resize(chw, self.SMALLER)),
               ("bigger", self._resize(chw, self.BIGGER)),
               ("shift", np.roll(chw, (int(round(self.SHIFT * chw.shape[1])), int(round(self.SHIFT * chw.shape[2]))), (1, 2)))]
        if chw.shape[0] >= 3:
            out.append(("colour", np.ascontiguousarray(np.concatenate([chw[[2, 0, 1]], chw[3:]], 0))))
        back = (lambda c: c) if (picture.ndim == 3 and first) else ((lambda c: c[0]) if picture.ndim == 2 else (lambda c: c.transpose(1, 2, 0)))
        return [(name, np.ascontiguousarray(back(c)).astype(picture.dtype)) for name, c in out]

    @staticmethod
    def _resize(chw: np.ndarray, share: float) -> np.ndarray:
        h, w = chw.shape[1:]
        size = (max(2, int(round(h * share))), max(2, int(round(w * share))))
        t = torch.from_numpy(chw.astype(np.float32))[None]
        return F.interpolate(t, size=size, mode="bilinear", align_corners=False)[0].round().clamp(0, 255).numpy()

    @staticmethod
    def _turn(chw: np.ndarray, angle: float) -> np.ndarray:
        c, s = math.cos(angle), math.sin(angle)
        t = torch.from_numpy(chw.astype(np.float32))[None]
        theta = torch.tensor([[[c, -s, 0.0], [s, c, 0.0]]])
        grid = F.affine_grid(theta, list(t.shape), align_corners=False)
        return F.grid_sample(t, grid, mode="bilinear", padding_mode="border", align_corners=False)[0].round().clamp(0, 255).numpy()


class MeasureChooser:
    """Which measures are on for a part, decided by the part's held-back examples, class by class.

    Intention (Andrew, 08:05 / 08:41: "training should always fall to what is best ...
    what works is what should happen"): one measure at a time is tried, its lessons
    alternating on and off, and each class's held-back accuracy after each lesson is
    noted with which way the measure went. A measure is kept on when the gain over
    the classes is larger than its own noise AND no class is made worse beyond its
    noise; it is turned off when the classes lose beyond the noise, or any one class
    does. (SPOT's lesson, three times over: an average hides parts with opposite
    signs.) When all are decided it starts again, because what helps changes as the
    Eye learns. Kept in the part's record, so it lasts.
    """

    def __init__(self, record: dict, measures: tuple = PICTURE_MEASURES) -> None:
        state = record.get("measures")
        if isinstance(state, dict) and state.get("version") == STATE_VERSION - 1:
            state = self._carried(state, measures)
            record["measures"] = state
        if not isinstance(state, dict) or state.get("version") != STATE_VERSION or tuple(state.get("list", ())) != tuple(measures):
            state = {"version": STATE_VERSION, "list": list(measures), "on": {m: True for m in measures},
                     "trying": measures[0], "turn": 0, "after": {"on": {}, "off": {}}, "last": None, "decided": []}
            record["measures"] = state
        self.measures = tuple(state["list"])
        self.state = state

    @staticmethod
    def _carried(state: dict, measures: tuple):
        """The last version's decisions kept, the new measure added untried.

        Intention (Andrew: "don't throw away the baby with the bathwater"): what the held-back
        examples already decided stays decided; the trial under way starts again, because the
        held-back numbers are now read on the judge rows alone and are not the same measurement.
        """
        on = {m: bool(state.get("on", {}).get(m, True)) for m in measures}
        trying = state.get("trying") if state.get("trying") in measures else measures[0]
        return {"version": STATE_VERSION, "list": list(measures), "on": on,
                "trying": trying, "turn": 0, "after": {"on": {}, "off": {}},
                "last": None, "decided": list(state.get("decided", []))}

    def settings(self) -> dict:
        """Intention: on or off for each measure this lesson - the one being tried alternates, the rest stay as decided."""
        on = dict(self.state["on"])
        on[self.state["trying"]] = self.state["turn"] % 2 == 0
        return on

    def noted(self, held: dict) -> None:
        """Intention: each class's held-back accuracy after a lesson, counted against the way the tried measure went in it."""
        held = {str(k): float(v) for k, v in held.items()}
        last = self.state["last"]
        if last is not None:
            way = "on" if self.state["turn"] % 2 == 0 else "off"
            for c, v in held.items():
                if c in last:
                    self.state["after"][way].setdefault(c, []).append(v - last[c])
        self.state["last"] = held
        self.state["turn"] += 1
        self._decide()

    @staticmethod
    def _gap(on: list, off: list) -> tuple:
        """Intention: on minus off, and the noise of that difference (its standard error)."""
        gap = float(np.mean(on) - np.mean(off))
        noise = math.sqrt(float(np.var(on, ddof=1)) / len(on) + float(np.var(off, ddof=1)) / len(off))
        return gap, noise

    def _decide(self) -> None:
        on, off = self.state["after"]["on"], self.state["after"]["off"]
        classes = [c for c in on if c in off and len(on[c]) >= 2 and len(off[c]) >= 2]
        if not classes:
            return
        per = {c: self._gap(on[c], off[c]) for c in classes}
        gap = float(np.mean([g for g, _ in per.values()]))
        noise = math.sqrt(sum(n * n for _, n in per.values())) / len(per)
        # fault: ok two standard errors - the usual line for "larger than its own noise"
        line = 2.0
        hurt = [c for c, (g, n) in per.items() if (n > 0 and g < -line * n) or (n == 0 and g < 0)]
        if hurt or (noise > 0 and gap < -line * noise) or (noise == 0 and gap < 0):
            keep = False
        elif (noise > 0 and gap > line * noise) or (noise == 0 and gap > 0):
            keep = True
        else:
            return
        trying = self.state["trying"]
        self.state["on"][trying] = keep
        self.state["decided"].append({"measure": trying, "on": keep, "gap": gap, "noise": noise, "hurt": hurt,
                                      "lessons": max(len(v) for v in on.values()) + max(len(v) for v in off.values())})
        self.state["trying"] = self.measures[(self.measures.index(trying) + 1) % len(self.measures)]
        self.state["turn"], self.state["after"] = 0, {"on": {}, "off": {}}


class HeldHalves:
    """A concept pair's held-back rows split in two: guide rows to steer by, judge rows to judge by.

    Intention (research, 2026-11-08: "with a small watched set, any method that optimizes
    against it will overfit it - keep a second holdout the planner never sees"): every
    held row - chosen by its own contents, so it stays on its side as the held rows roll over -
    steers the helps weights; the others alone say how a class is doing.
    """

    def __init__(self, net) -> None:
        xs, ts = list(getattr(net, "held_x", [])), list(getattr(net, "held_t", []))
        sides = [self.side(x) for x in xs]
        self.guide = ([x for x, s in zip(xs, sides) if s == 0], [t for t, s in zip(ts, sides) if s == 0])
        self.judge = ([x for x, s in zip(xs, sides) if s == 1], [t for t, s in zip(ts, sides) if s == 1])

    @staticmethod
    def side(row: torch.Tensor) -> int:
        """Intention: a row's half from its own contents, so it stays on its side as the held rows roll over."""
        import zlib
        return zlib.crc32(row.detach().float().cpu().contiguous().numpy().tobytes()) % 2

    @staticmethod
    def stacked(half: tuple):
        xs, ts = half
        if not xs:
            return None, None
        return torch.stack([x.float() for x in xs]), torch.stack([t.float() for t in ts])


class AlignedWeights:
    """Each kept row's weight from how much one step on it would lower its classes' guide rows' loss.

    Intention (Andrew, 2026-11-08 14:55/15:03: train more on what actually improves things,
    "use the best of everything"): the one-step effect of a row on the guide rows is the
    optimizer's own step on it, simulated exactly (Ren 2018 "learning to reweight"; exact
    lookahead as the research advised at our scale). Summed over the part's classes; a row
    whose step would raise the guide loss weighs nothing; the total weight is kept.
    """

    def __init__(self, part) -> None:
        self.part = part

    def factors(self, rows: torch.Tensor, labels: list) -> list:
        """Intention: one multiplier per row (mean one); all ones when nothing can be measured."""
        from ..pairs import targets
        total = torch.zeros(rows.size(0))
        measured = False
        for c in self.part.classes:
            concept = self.part.eye.concepts.pairs[self.part.concept(c)]
            pair = concept.pair
            net = pair.normal
            gx, gt = HeldHalves.stacked(HeldHalves(net).guide)
            if gx is None or gx.size(0) < 2:
                continue
            seen = concept.seen(rows).to(net.device)
            from .concepts import IS, IS_NOT
            where = torch.tensor([pair.index(IS if str(l) == str(c) else IS_NOT) for l in labels])
            spreads = targets.normal(where, len(pair.classes)).to(net.device)
            total += self._alignment(net, seen, spreads, gx.to(net.device), gt.to(net.device)).cpu()
            measured = True
        if not measured:
            return [1.0] * rows.size(0)
        kept = total.clamp(min=0.0)
        if float(kept.sum()) <= 0.0:
            return [1.0] * rows.size(0)
        return (kept * rows.size(0) / kept.sum()).tolist()

    @staticmethod
    def _alignment(net, rows, spreads, guide_x, guide_t) -> torch.Tensor:
        """For each row, how much more one optimizer step on it alone lowers the guide loss than a step on nothing.

        Intention: the step is simulated exactly - the optimizer's own Adam(W) update from its
        own moments - on a copy of the weights, so nothing is changed; measured, a first-order
        estimate ranked single examples at 0.6 against the real step while the simulated step
        is the real step. The step on nothing (momentum and decay alone) is taken away, so
        what is left is what the row itself adds.
        """
        from torch.func import functional_call
        from ..pairs import targets
        model = net.model
        names = [k for k, v in model.named_parameters() if v.requires_grad]
        params = dict(model.named_parameters())
        group = net.optimizer.param_groups[0]
        lr, eps, wd = float(group["lr"]), float(group.get("eps", 1e-8)), float(group.get("weight_decay", 0.0))
        b1, b2 = (float(b) for b in group.get("betas", (0.9, 0.999)))
        decoupled = isinstance(net.optimizer, torch.optim.AdamW)
        moments = {}
        for k in names:
            st = net.optimizer.state.get(params[k], {})
            moments[k] = (st.get("exp_avg"), st.get("exp_avg_sq"), float(st.get("step", 0) or 0))

        def stepped(grads: dict) -> dict:
            out = {}
            for k in names:
                p = params[k].detach()
                g = grads[k]
                m, v, s = moments[k]
                m = torch.zeros_like(p) if m is None else m
                v = torch.zeros_like(p) if v is None else v
                if wd and not decoupled:
                    g = g + wd * p
                s = s + 1.0
                m = b1 * m + (1.0 - b1) * g
                v = b2 * v + (1.0 - b2) * g * g
                base = p * (1.0 - lr * wd) if (wd and decoupled) else p
                denom = (v / (1.0 - b2 ** s)).sqrt() + eps
                out[k] = base - (lr / (1.0 - b1 ** s)) * m / denom
            return out

        def guide_loss(weights: dict) -> float:
            with torch.no_grad():
                return float(targets.soft_loss(functional_call(model, weights, (guide_x,)).float(), guide_t))

        def one_row(i: int) -> float:
            loss = targets.soft_loss(model(rows[i:i + 1]).float(), spreads[i:i + 1])
            grads = torch.autograd.grad(loss, [params[k] for k in names], allow_unused=True)
            grads = {k: (g.detach() if g is not None else torch.zeros_like(params[k])) for k, g in zip(names, grads)}
            return guide_loss(stepped(grads))

        def many_rows(chunk: torch.Tensor, chunk_spreads: torch.Tensor) -> torch.Tensor:
            """Intention: the same step for many rows at once (torch.func.vmap) - the same numbers, faster."""
            from torch.func import grad, vmap
            fixed = {k: v.detach() for k, v in params.items()}

            def row_loss(weights, x, s):
                return targets.soft_loss(functional_call(model, {**fixed, **weights}, (x[None],)).float(), s[None])

            def after(x, s):
                g = grad(row_loss)({k: fixed[k] for k in names}, x, s)
                stepped_weights = stepped(g)
                return targets.soft_loss(functional_call(model, {**fixed, **stepped_weights}, (guide_x,)).float(), guide_t)

            return vmap(after)(chunk, chunk_spreads).detach()

        was = model.training
        model.eval()
        try:
            nothing = guide_loss(stepped({k: torch.zeros_like(params[k]) for k in names}))
            out = torch.zeros(rows.size(0))
            chunk = max(1, 4096 // max(1, guide_x.size(0)))
            try:
                for start in range(0, rows.size(0), chunk):
                    end = min(rows.size(0), start + chunk)
                    out[start:end] = nothing - many_rows(rows[start:end], spreads[start:end]).cpu()
            except Exception:  # fault: ok - a model vmap cannot carry is stepped one row at a time
                for i in range(rows.size(0)):
                    out[i] = nothing - one_row(i)
            return out
        finally:
            model.train(was)


class PictureMeasures:
    """The measures applied to one lesson of a part (a picture part's, with the changed copies)."""

    def __init__(self, part) -> None:
        self.part, self.circumstances = part, Circumstances()

    def chooser(self) -> MeasureChooser:
        """Intention: the part's chooser, over the measures its kind can use."""
        return MeasureChooser(self.part.warp.parts[self.part.name], measures_for(getattr(self.part, "kind", "")))

    def weighted(self, per_row: list, rows: torch.Tensor) -> list:
        """(label, weight) per row: balance, then helps, each when on.

        Intention: the fit's weights pass through the measures that set them, in one place.
        """
        per_row = self.balanced(per_row)
        if not self.chooser().settings().get("helps"):
            return per_row
        factors = AlignedWeights(self.part).factors(rows, [label for label, _ in per_row])
        return [(label, w * f) for (label, w), f in zip(per_row, factors)]

    def balanced(self, per_row: list) -> list:
        """(label, weight) per row, each weight scaled so every class weighs the same in the fit, when balance is on.

        Intention: a class with few kept examples is not drowned by one with many;
        the total weight is kept, only its share across classes changes.
        """
        if not self.chooser().settings().get("balance"):
            return per_row
        counts = {}
        for label, _ in per_row:
            counts[label] = counts.get(label, 0) + 1
        rows, classes = len(per_row), len(counts)
        return [(label, w * rows / (classes * counts[label])) for label, w in per_row]

    def others(self, label: str, on: dict, taken=None) -> dict:
        """How the part's other classes are placed beside this picture's class.

        Intention: graded - by how alike the Eye already reads each to this picture
        (the most alike near nought, the least at -1); neutral - at nought; otherwise
        at -1, each the opposite of the class (as align_heads first had it).
        """
        rest = [c for c in self.part.classes if c != str(label)]
        if on.get("graded") and taken is not None and rest:
            names = [self.part.concept(c) for c in rest]
            strengths, _ = self.part.eye.readings(taken, names, part=self.part.name)
            lifted = {c: (float(strengths.get(n, -1.0)) + 1.0) / 2.0 for c, n in zip(rest, names)}
            top = max(lifted.values())
            if top > 0:
                return {c: v / top - 1.0 for c, v in lifted.items()}
        if on.get("neutral"):
            return {c: 0.0 for c in rest}
        return {c: -1.0 for c in rest}

    def place_of(self, label: str, others: dict) -> torch.Tensor:
        """Intention: where a class is in the shared space - its concept at +1, the other classes as `others` says."""
        weights = {self.part.concept(c): float(v) for c, v in others.items()}
        weights[self.part.concept(str(label))] = 1.0
        return torch.tanh(names_vector(weights))

    def _align(self, array: np.ndarray, modality: str, label: str, on: dict) -> dict:
        """Intention: both reads of a picture's first looks taught, each on its own, to land where its class is."""
        # Intention (BUILD_LOG 2512): one of the Eye's own kept examples, read back in the form it was taken in.
        taken = self.part.warp.piece(array, modality, not_dehydrated=True)
        sides = sides_of(taken)
        side = sides["data"]
        rows = [line_of(side, look) for look in first_looks(sides) if look.side == "data"]
        if not rows:
            return {}
        where = self.place_of(label, self.others(label, on, taken))
        return self.part.eye.adapters.align(side.modality, side.kind, side.shape, rows, where)

    def lesson(self, array: np.ndarray, modality: str, label: str, weight: float) -> dict:
        """One picture lesson's extra teaching, by the measures that are on; returns what was done.

        Intention: shown keeps the copies as examples of the label (never held back -
        they are the same picture); own teaches each read's adapter on the picture;
        agree teaches the copies to land at the same place through both reads. When
        an adapter moved, the part's kept rows are marked to be read again.
        """
        on = self.chooser().settings()
        copies = self.circumstances.copies(array) if (on.get("shown") or on.get("agree")) else []
        said = {"on": on, "shown": 0, "aligned": 0}
        if on.get("shown"):
            for name, copy in copies:
                self.part.warp.keep(self.part.name, copy, modality, str(label), weight, None)
                said["shown"] += 1
        if on.get("own"):
            self._align(array, modality, label, on)
            said["aligned"] += 1
        if on.get("agree"):
            for name, copy in copies:
                self._align(copy, modality, label, on)
                said["aligned"] += 1
        if said["aligned"]:
            kept = self.part.warp.pending.get(self.part.name, [])
            for i, k in enumerate(kept):
                kept[i] = k[:4] + (None,)
        return said

    def held_by_class(self) -> dict:
        """Each class's held-back accuracy on its judge rows (its concept pair's normal network) - never only their average.

        Intention: the judge half of the held rows, never the guide half the helps measure steers by;
        with no judge rows yet, the pair's own check.
        """
        out = {}
        for c in self.part.classes:
            pair = self.part.eye.concepts.pairs[self.part.concept(c)].pair
            jx, jt = HeldHalves.stacked(HeldHalves(pair.normal).judge)
            if jx is None:
                out[c] = float(pair.check()["normal"]["accuracy"])
                continue
            with torch.no_grad():
                said = pair.normal.logits(jx.to(pair.normal.device)).argmax(1).cpu()
            out[c] = float((said == jt.argmax(1)).float().mean())
        return out

    def noted(self) -> None:
        """Intention: each class's held-back accuracy after the lesson, given to the part's chooser."""
        self.chooser().noted(self.held_by_class())
