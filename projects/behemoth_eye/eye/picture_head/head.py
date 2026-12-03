# WARP3/projects/behemoth_eye/eye/picture_head/head.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/picture_head/head.py
#  Used by   : eye/eye.py (Eye.picture_head), eye/warp_eye.py (kept beside
#              the Eye, picture_head.pt), warp2/work/side/true_image_lessons.py.
#  Uses      : picture_head/book.py (HeadBook — the concepts), picture_head/
#              firing.py, picture_head/through.py, eye/errors/error_concept.py
#              (ErrorConcept — the reading and true-picture pairs), eye/errors/
#              error_activation.py (ErrorActivation — the Eye's activation
#              layer for the head), picture_head/known.py, picture_head/
#              reality.py.
#  Description:
#    The picture head, part of the Eye. For each kind of thing done to a
#    picture (the lens now; camera, compression and every error to come):
#      * a concept in the head's book — the Eye's concept pair, is / is-not,
#        defined, or found hidden from data and named later;
#      * beside it, its reading pair (what was done, in numbers) and its
#        true-picture pair (positive the true picture, negative the point of
#        origin) — eye/errors/error_concept.py;
#    and one activation layer (the Eye's ActivationLayer) that chooses which
#    kinds run on a picture, until it settles. Beside them, what it reads of
#    the real world — the depth (the Eye's depth pair) and the temperature of
#    the materials (its own pair) — each said known or unknown, and what it
#    could not tell kept to learn from (picture_head/known.py, reality.py). Which kinds have passed their
#    lessons (only those fix the pictures the Eye sees), for a pooled pass the
#    sizes it earned (it fixes only there — picture_head/size_scope.py,
#    BUILD_LOG 1070), and whether anything changed since it was last
#    written, are kept too.
#  User intention (Andrew, 2026-10-27): "it should all use concept pairs for
#    all of these and these should act as the picture head"; "have it be able
#    to create its own when needed from data. In a similar way we get hidden
#    networks"; "just get it done". BUILD_LOG 816.
# ============================================================================
"""The picture head: its concepts, each with its reading and true-picture pairs, and the activation layer over them."""
from __future__ import annotations

from ..errors.error_activation import ErrorActivation
from ..errors.error_concept import ErrorConcept
from .book import HeadBook
from .faint import LensPool, too_faint
from .reality_gate import RealityGate
from .head_readings import HeadReadings
from ..loops import OrderBook
from .firing import HeadFiring
from .known import Unknowns, halves, said
from .reality import DepthReality, TemperatureReality
from .through import HeadThrough

# Intention: what each kind the head knows is, as its concept is defined.
DEFINED = {
    "lens bending": "a picture bent by a lens: straight lines curve, barrel or pincushion, off-centre or tilted",
    # Intention (Andrew, 2026-10-28: "We need to add light sources and halos"; BUILD_LOG 893).
    "light halo": "a picture whose light sources glow round their own shape: a tight halo of their colour",
    # Intention (Andrew, 2026-10-27: "We also need something for scaling resolution"; BUILD_LOG 821).
    "nearest resize": "a picture made smaller and back by the nearest pixel: jagged steps, dropped lines",
    "bilinear resize": "a picture made smaller and back by straight-line blending: blur and a little aliasing",
    "bicubic resize": "a picture made smaller and back by bicubic blending: blur and thin halos",
    "lanczos resize": "a picture made smaller and back by Lanczos: sharp, with ringing at edges",
    "upscaled nearest": "a small picture made bigger by the nearest pixel: blocks where detail should be",
    "upscaled bilinear": "a small picture made bigger by straight-line blending: soft guessed detail",
    "upscaled bicubic": "a small picture made bigger by bicubic blending: soft guessed detail with halos",
    "upscaled lanczos": "a small picture made bigger by Lanczos: sharp guessed detail with ringing",
    "colour resolution": "a picture whose colour was kept at less resolution than its brightness: colour bleeds at edges",
    "sub-pixel shift": "a picture moved a fraction of a pixel and resampled: soft edges",
    "resize chain": "a picture resized twice with different filters: mixed patterns",
    # Intention (Andrew, 2026-10-27: "We need to get that in there as well"; BUILD_LOG 822): the media going wrong.
    "broken data": "a picture whose file had bits flipped: everything after decodes wrong, blocks moved, colour off",
    "cut-off file": "a picture whose file stopped partway: grey below, nothing there to know",
    "lost blocks": "a picture with blocks lost in passing, filled from what was near them and dragged",
    "row slip": "a picture read with the wrong row step: each row slipped further sideways, leaning",
    "channel mixup": "a picture with its colours read in the wrong order",
    "dead areas": "a picture with blocks gone bad: solid colour or noise",
    "wrong width": "a picture read at the wrong width: diagonal stripes",
}
# Intention: who defines the head's kinds.
BY = "the picture head (Andrew, 2026-10-27)"


class PictureHead:
    """Intention: the head's kinds — each a concept with its reading and true-picture pairs — and their activation layer."""

    def __init__(self, device: str = "", real: bool = True) -> None:
        """Intention: no kinds until each one's lessons come (or one is found from data). The head for real pictures
        holds the reality gate and the head for everything else (`other`, made when first needed, with its own
        concepts, errors and functions — BUILD_LOG 878)."""
        self.device = str(device)
        self.real = bool(real)
        self._other = None
        self.book = HeadBook(device)
        self.parts: dict = {}
        self.activation = ErrorActivation(device)
        self.passed: set = set()
        # Intention (Muse-1052; BUILD_LOG 1070): for a kind passed on pooled lessons, the sizes it earned its pass at
        # (it fixes only there — picture_head/size_scope.py); a kind not named here fixes at every size.
        self.sizes: dict = {}
        self.changed = False
        self.firing = HeadFiring()
        # Intention (Andrew, 2026-10-27: "Make sure things like depth and temperature are in there as well"; "There
        # should also be something for those when they are unknown"; BUILD_LOG 820): the head's reality readings, and
        # what it could not tell, kept to learn from. The depth pair is the Eye's own (given by warp_eye.py).
        self.depth = DepthReality()
        self.temperature = TemperatureReality(device)
        self.unknowns = Unknowns()
        # Intention (Andrew, 2026-10-28: "then lets do all of them"; BUILD_LOG 876): one reading per named lens.
        self.lenses = LensPool()
        self.gate = RealityGate(self)
        # Intention (Andrew, 2026-10-28: "a general data system where all the networks can feed off of it";
        # BUILD_LOG 882): the head's readings on the shared shelf, and its kinds taught to use them where they help.
        self.readings = HeadReadings(self)
        # Intention (BUILD_LOG 891): which kind goes first in the loop to reality, learned (eye/loops.py).
        self.order = OrderBook()

    @property
    def changed(self) -> bool:
        """Intention (BUILD_LOG 878): whether anything here — or in the not-real head — changed since it was written."""
        other = self.__dict__.get("_other")
        return bool(self.__dict__.get("_changed", False)) or (other is not None and other.changed)

    @changed.setter
    def changed(self, value: bool) -> None:
        """Intention: marked changed (only here), or written (here and in the not-real head)."""
        self.__dict__["_changed"] = bool(value)
        other = self.__dict__.get("_other")
        if not value and other is not None:
            other.changed = False

    @property
    def other(self) -> "PictureHead":
        """Intention (Andrew, 2026-10-28: "shovel it to an alternate version of the head that can handle that with its
        own concepts, its own errors, and its own functions"; BUILD_LOG 878): the head for pictures that are not real —
        its own book, kinds, pairs and activation layer, starting empty; its kinds come from its own lessons."""
        if not self.real:
            raise AttributeError("the not-real head has no other head")
        if self._other is None:
            self._other = PictureHead(self.device, real=False)
            self.changed = True
        return self._other

    def head_for(self, real) -> "PictureHead":
        """Intention: this head for real pictures (and for ones whose reality is not known), the other for not real."""
        return self.other if (self.real and real is False) else self
    def join(self, kind: str, parts: ErrorConcept | None = None, definition: str = "") -> ErrorConcept:
        """Intention: a kind made a concept of the head (defined), with its reading and true-picture pairs (carried in when
        given, else new), and joined to the activation layer."""
        kind = str(kind)
        if kind not in self.book.pairs:
            self.book.define(kind, definition or DEFINED.get(kind, f"a picture with {kind} done to it"), BY)
            self.changed = True
        if kind not in self.parts:
            self.parts[kind] = parts if parts is not None else ErrorConcept(kind, self.device)
            self.changed = True
        self.activation.join(kind)
        self.parts[kind].helper = self.readings.helper(kind)
        return self.parts[kind]

    def add_hidden(self, found_in: list) -> str:
        """Intention: a kind found from data, not yet named — the book's next hidden concept (numbered as the Eye numbers
        them), with pairs of its own; named later (book.name_hidden), it keeps everything it learned."""
        made = self.book.add_hidden(list(found_in))
        self.parts[made.name] = ErrorConcept(made.name, self.device)
        self.parts[made.name].helper = self.readings.helper(made.name)
        self.activation.join(made.name)
        self.changed = True
        return made.name

    def teach(self, lesson, helps: bool = True, learn: str = "all") -> dict:
        """Intention: one lesson's is / is-not and activation, at the true picture's size so size never gives it away:
        the picture as shown is the kind, the true picture is not; the shown picture activates the kind only when its
        pair brought it nearer the truth (`helps`, BUILD_LOG 821), the true picture activates rest.

        Intention (Andrew, 2026-10-29: "the head should run and learn the same as the concept pair system"; BUILD_LOG 907): `learn` says which head part takes this lesson — "all" (as before), "concept" (the kind's is / is-not
        pair only), "activation" (the layer only) or "none" (measured only, every part held still). The head's
        shared readings of reality learn in any head learner's turn. One thing trains; the rest hold still.
        """
        from ..errors.lesson_well import to_size
        self.join(lesson.kind)
        _, high, wide = lesson.truth.shape
        shown = to_size(lesson.shown, high, wide)
        learn = str(learn or "all")
        said = {"concept": self.firing.teach(self.book.pairs[lesson.kind], shown, lesson.truth,
                                             learn=learn in ("all", "concept")),
                "activation": self.activation.teach(shown, lesson.truth, lesson.kind, helps=helps,
                                                    learn=learn in ("all", "activation")),
                # Intention: the head's shared readings of reality learn in any head learner's turn (they belong to
                # no one kind), never in a kind concept's turn.
                "readings": self.readings.teach(lesson) if learn != "none" else {"learned": False},
                "learned": learn}
        self.changed = self.changed or learn != "none"
        return said

    def through(self, eye, taken, reality: bool = False, quiet: bool = True):
        """Intention: the piece through the head (picture_head/through.py) — itself, or its true picture as a new piece,
        and with `reality` what the head reads of it in its record."""
        return HeadThrough(self.firing).of(eye, self, taken, reality=reality, quiet=quiet)

    def read(self, eye, picture, told, source: str = "", keep: bool = False, lens: str = "") -> dict:
        """Intention (BUILD_LOG 820): what the head reads of a picture — each kind's numbers (known only when its reading
        pair has been taught and its halves agree), the depth and the temperature — each known or unknown; with `keep`,
        what it could not tell is kept to learn from."""
        state = self.firing.state(picture, told)
        out = {"kinds": {}}
        for kind, part in sorted(self.parts.items()):
            value, sure = halves(part.reading, state)
            numbers = {n: said(v, s, part.lessons > 0) for n, v, s in zip(part.numbers, value[0], sure[0])}
            # Intention (BUILD_LOG 876): the floor — a taught kind that, as read, would move no pixel of this picture by
            # SHOWS_PX cannot be seen at this size: unknown, whatever its halves say.
            _, high, wide = picture.shape
            faint = part.lessons > 0 and too_faint(kind, float(value[0][0]), high, wide)
            if faint:
                numbers = {n: {"known": False, "sure": one["sure"], "why": "too faint to show at this size"}
                           for n, one in numbers.items()}
            out["kinds"][kind] = {"numbers": numbers, "lessons": int(part.lessons)}
            if faint:
                out["kinds"][kind]["too faint"] = True
            # Intention (BUILD_LOG 876): pictures that name the same lens add up to one reading for it.
            if lens and kind == "lens bending":
                if keep and all(one["known"] for one in numbers.values()):
                    self.lenses.add(lens, [one["value"] for one in numbers.values()])
                pooled = self.lenses.said(lens, list(numbers))
                if pooled is not None:
                    out["kinds"][kind]["pooled"] = pooled
            if kind in self.book.pairs:
                out["kinds"][kind]["fires"] = round(self.firing.strength(self.book.pairs[kind], state), 4)
        # Intention (BUILD_LOG 882): every shared reading of the picture, for its record.
        out["readings"] = self.readings.record(picture, eye)
        if self.real:
            out["depth"] = self.depth.read(eye, picture)
            out["temperature"] = self.temperature.read(picture)
        else:
            # Intention (Andrew, 2026-10-28: "photogrammetry would not provide the trueness of an image if it's not a
            # real image to begin with"; BUILD_LOG 878): the real world's readings mean nothing for a picture that is
            # not of it.
            out["depth"] = said(0.0, 0.0, False, "not a real picture")
            out["temperature"] = said(0.0, 0.0, False, "not a real picture")
        if keep:
            for kind, got in out["kinds"].items():
                for name, one in got["numbers"].items():
                    if not one["known"]:
                        self.unknowns.offer(f"{kind}: {name}", source, one["why"])
            for name in ("depth", "temperature"):
                if not out[name]["known"]:
                    self.unknowns.offer(name, source, out[name].get("why", ""))
            self.changed = True
        return out

    def mark_passed(self, kinds, sizes: dict | None = None) -> None:
        """Intention: the kinds that have passed every lesson step — only these fix the pictures the Eye sees.
        Intention (Muse-1052; BUILD_LOG 1070): `sizes`, for kinds passed on pooled lessons, the sizes each earned its
        pass at — it fixes only there; None leaves the sizes as they were."""
        now = {str(k) for k in kinds}
        if now != self.passed:
            self.passed, self.changed = now, True
        if sizes is not None:
            scoped = {str(k): sorted(str(s) for s in v) for k, v in dict(sizes).items()}
            if scoped != self.sizes:
                self.sizes, self.changed = scoped, True

    def kept(self) -> dict:
        """Intention: everything the head holds, to be written beside the Eye."""
        other = {"other": self._other.kept()} if self.real and self._other is not None else {}
        return {**other, "real": self.real, "book": self.book.kept(), "parts": {k: p.kept() for k, p in self.parts.items()},
                "activation": self.activation.kept(), "passed": sorted(self.passed), "sizes": dict(self.sizes),
                "temperature": self.temperature.kept(), "unknowns": self.unknowns.kept(),
                "lenses": self.lenses.kept(), "readings": self.readings.kept(),
                "order": self.order.kept()}

    @classmethod
    def restore(cls, kept: dict | None, device: str = "") -> "PictureHead":
        """Intention: the head back as it was kept (nothing kept: an empty head); a kind of an older design comes back
        with what still reads the same carried on (ErrorConcept.carried_from)."""
        kept = kept or {}
        head = cls(device, real=bool(kept.get("real", True)))
        head.book = HeadBook.restore(kept.get("book"), device)
        for kind, part in dict(kept.get("parts", {})).items():
            head.parts[kind] = (ErrorConcept.restore(part, device) if ErrorConcept.same_design(part)
                                else ErrorConcept.carried_from(part, device))
        if kept.get("activation"):
            head.activation = ErrorActivation.restore(kept["activation"], device)
        head.passed = set(kept.get("passed", []))
        head.sizes = {str(k): list(v) for k, v in dict(kept.get("sizes", {})).items()}
        head.temperature = TemperatureReality.restore(kept.get("temperature"), device)
        head.unknowns = Unknowns(kept.get("unknowns"))
        head.lenses = LensPool(kept.get("lenses"))
        head.readings = HeadReadings(head, kept.get("readings"))
        head.order = OrderBook(kept.get("order"))
        for kind, part in head.parts.items():
            part.helper = head.readings.helper(kind)
        if head.real and kept.get("other"):
            head._other = cls.restore(kept["other"], device)
        return head
