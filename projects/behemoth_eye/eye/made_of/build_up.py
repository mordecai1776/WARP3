# WARP3/projects/behemoth_eye/eye/made_of/build_up.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/build_up.py
#  Used by   : warp2/work/side/web_tag_form.py (AsWebTags.build_up - before a clip's class is taught);
#              eye/made_of/tests/test_the_smaller_things_are_chosen_smallest_first.py;
#              warp2/work/side/tests/test_sound_lessons_are_taught_as_web_tags_through_the_door.py.
#  Uses      : eye/made_of/web_tags.py (WebBook, Form), eye/heads (WEB), eye/warp_eye.py (EyeBook - the Eye's
#              concepts, its part-link book, its kept rows), eye/turn_clock.py (current), eye/sides_read_once.py (SidesOnce),
#              warp2/capability/components.py (ComponentSearch.rows_again); (stdlib) math.
#  Description:
#    A CONCEPT BROKEN DOWN INTO SMALLER ONES AND TRAINED UP TO, ON THE DEHYDRATED FORM. The smaller things of a
#    sound or a clip are its web tags - pieces of coarse shape that come back, each holding two parts made before
#    it. Before a clip's class is taught:
#      1. THE SMALLER THINGS ARE CHOSEN from the clip's own lesson: the web tags that are in some of its windows
#         and not in others (so there is something to tell apart), the ones the Eye already has a concept for
#         first (they are the pieces that come back across clips), then the ones nearest to half the windows;
#         the whole root of how many there are, with no count set.
#      2. THEY ARE TAUGHT SMALLEST FIRST, each a concept of the Eye: "is this web tag in what is read?" - a right
#         answer that costs nothing to make, the window says it.
#      3. THE TREE IS LINKED in the Eye's part-link book: a web tag to its own two parts when they are concepts
#         too, and the clip's class to the web tags - so the class is read with its parts as company, deepest
#         first (eye/prerequisites.py), and the class's kept rows are read again with them.
#    Then the class is taught (media_lessons.py). Half of what is left of the turn goes to the smaller things,
#    shared evenly among them; a concept the time runs out on is still taught, as one weighted block.
#  User intention (Andrew, 2026-12-03 19:23): "does it still break concepts down into smaller ones and train up
#    to said concept" - (19:24) "Then get it done". (2026-11-05 17:37): "We have to build from the bottom up."
#    (19:07): "the subconcept pairs should have subconcept pairs of their own, making a true tree. The activation
#    system should be what determines whether it fires or not."
# ============================================================================
"""A clip's web tags taught smallest first as concepts, and its class linked to them, before the class is taught."""
from __future__ import annotations

import math


def concept_name(form, ref: int) -> str:
    """Intention: the Eye's name for a web tag's concept - the web tag's own name, so it is the same in every clip."""
    return f"web tag: {form.name(ref)}"


def telling(form, ref_windows: list, known=()) -> list:
    """Intention: the web tags of a lesson worth teaching - in some windows and not in others; known ones first,
    then nearest to half the windows; the whole root of them; and given back smallest first with where each is."""
    seen: dict = {}
    for at, window in enumerate(ref_windows):
        for ref in window:
            if ref >= 0:
                seen.setdefault(ref, set()).add(at)
    count = len(ref_windows)
    both = [(ref, where) for ref, where in seen.items() if 0 < len(where) < count]
    known = set(known)
    both.sort(key=lambda held: (held[0] not in known, abs(2 * len(held[1]) - count), held[0]))
    taken = both[:max(1, math.isqrt(len(both)))] if both else []
    taken.sort(key=lambda held: (form.flat[held[0]].size, held[0]))
    return [(ref, [at in where for at in range(count)]) for ref, where in taken]


def _out_of_time(exc: BaseException) -> bool:
    """Intention: the Eye's own "the turn's time ran out, the examples are kept", known by its name."""
    return any(kind.__name__ == "TrainingBudgetExpired" for kind in type(exc).__mro__)


class BuildUp:
    """Intention: one clip's smaller things taught and linked under its class, in the one Eye."""

    def __init__(self, eye_book, web_book) -> None:
        """Intention: the Eye's book (its concepts, links and kept rows) and the arrays' web-tag book."""
        self.eye_book = eye_book
        self.web_book = web_book

    def _known(self, form, ref_windows: list) -> set:
        """Intention: the web tags of this lesson the Eye already holds a concept for."""
        eye = self.eye_book.warp.eye
        return {ref for window in ref_windows for ref in window
                if ref >= 0 and eye.named(concept_name(form, ref)) in eye.concepts.pairs}

    def _seconds(self, how_many: int) -> float | None:
        """Intention: each smaller thing's time - half of what is left of the turn, shared evenly; None when no
        turn is open (a test: no limit); nought when the turn's time is out (BUILD_LOG 2617: before, nought here
        meant no limit to train_set, so every smaller thing after the turn's end trained with no deadline)."""
        from ..turn_clock import current
        clock = current()
        left = clock.left() if clock is not None else None
        if left is None:
            return None
        return float(left) / 2.0 / max(1, how_many)

    def _taught(self, name: str, form, ref: int, rows: list, seconds: float | None) -> str:
        """Intention: one web tag's concept made the first time with what it is, and taught on the windows; when
        the turn's time is already out (`seconds` nought), taught as one weighted block, as the design says."""
        eye = self.eye_book.warp.eye
        if eye.named(name) not in eye.concepts.pairs:
            eye.concepts.define(name, f"A piece of coarse shape that comes back ({form.key}, "
                                      f"{int(form.flat[ref].size)} values) is in what is read.", "the arrays' web-tag book")
        if seconds is not None and seconds <= 0.0:
            eye.block_set(name, rows)
            return "block"
        try:
            eye.train_set(name, rows, limit=1, seconds=seconds or 0.0)
            return "map"
        except Exception as exc:  # noqa: BLE001 - only the Eye's out-of-time is caught; anything else goes on up
            if not _out_of_time(exc):
                raise
            eye.block_set(name, rows)
            return "block"

    def teach(self, written: dict, ref_windows: list, given: list, whole: str) -> dict:
        """Intention: the smaller things of one clip taught smallest first and linked under `whole` (the class's
        concept name); what was done, said."""
        from warp2.capability.components import ComponentSearch
        from ..heads import WEB
        warp = self.eye_book.warp
        eye = warp.eye
        form = self.web_book.forms[written["form"]]
        chosen = telling(form, ref_windows, self._known(form, ref_windows))
        if not chosen:
            return {"smaller": 0, "why": "no web tag is in some of the windows and not in others"}
        from ..sides_read_once import SidesOnce
        pieces = [warp.piece(window, WEB) for window in given]
        names, how = {}, {}
        each = self._seconds(len(chosen))
        # Intention (BUILD_LOG 2617): every smaller thing is taught on the same pieces - their sides built once.
        with SidesOnce() as once:
            for ref, present in chosen:
                name = concept_name(form, ref)
                taught_as = self._taught(name, form, ref, list(zip(pieces, present)), each)
                names[ref] = eye.named(name)
                how[taught_as] = how.get(taught_as, 0) + 1
        under_links = 0
        for ref, name in names.items():
            under = [eye.named(concept_name(form, part)) for part in form.parts[ref] if part >= 0]
            under = [held for held in under if held in eye.concepts.pairs]
            if under:
                under_links += len(eye.prerequisites.link(name, under))
        linked = eye.prerequisites.link(whole, list(names.values()))
        warp.save_prerequisites()
        ComponentSearch.rows_again(self.eye_book, whole)
        return {"smaller": len(chosen), "taught_as": how, "linked_under_the_class": len(linked),
                "linked_under_web_tags": under_links, "parts_of_the_class_now": len(eye.prerequisites.of(whole)),
                "smallest": int(form.flat[chosen[0][0]].size), "largest": int(form.flat[chosen[-1][0]].size),
                "sides_built": once.built, "sides_read_again": once.handed,
                "sides_not_kept": once.not_kept}
