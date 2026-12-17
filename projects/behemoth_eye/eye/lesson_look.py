# WARP3/projects/behemoth_eye/eye/lesson_look.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/lesson_look.py
#  Used by   : projects/behemoth_eye/eye/conversation_look.py (look_many - a response in its conversation),
#              projects/behemoth_eye/eye/warp_eye.py (EyeBook.look, EyeBook.answer; WarpEye.train_pending - the
#              master's look at a kept example), warp2/work/side/media_lessons.py (pictures, sounds, videos),
#              warp2/work/side/eye_from_models.py (what the models did), projects/behemoth_eye/eye/tests/
#              test_a_lesson_is_a_look_that_makes_concepts.py.
#  Uses      : projects/behemoth_eye/eye/node_fit.py (NodeFit - the label's node fitted with its pair, BUILD_LOG 2945);
#              projects/behemoth_eye/eye/sides_read_once.py (open_here - sides built once per look, BUILD_LOG 2706),
#              projects/behemoth_eye/eye/divide_out.py (LessonRows - a labelled look's rows kept for the turn's
#              growth round), projects/behemoth_eye/eye/master_practice.py (is_check), projects/behemoth_eye/eye/training/
#              stages.py (pooled_conclusion, teach_master), projects/behemoth_eye/eye/eye.py (Eye.see, Eye.teach,
#              Eye.named), projects/behemoth_eye/eye/warp_eye.py (WarpEye.piece, master_practice, used_by_master,
#              answer_with_actions).
#  Description:
#    A lesson taken the way the Eye learns: as one whole look by the whole Eye, with the lesson's label put on the
#    piece as a person's tag before it looks. The look is the Eye's own system, not a list of classes: a label it
#    has no concept for becomes a synthetic concept, taught where it was given; what no concept explains is grouped
#    into hidden concepts; concepts that fire together make hidden concepts on top of them; relations are made; the
#    master reads what settled and is taught it. A label concept the Eye already has is taught this piece as what it
#    is, and the other labels of the same lesson that fired on it are taught it is not them - only the ones that
#    fired, so nothing is set and nothing is taught that did not come up. A check row (every fifth the master keeps)
#    is looked at with no label on it and never taught, so it can measure. An answer is a quiet look: nothing is
#    made, and each label's share is how strongly its concept fired.
#  User intention (Andrew, 2026-12-05 13:18-13:42): "EVERY PART THAT TRAINS THE EYE SHOULD BREAK ITSELF DOWN INTO
#    BASIC CONCEPTS"; "The eye works of of fucking concepts not god dam classes and the concepts should feed into
#    bigger concepts. That is how it fucking works it has a entire system to create hidden concepts on top of hidden
#    concepts for this exact scenario"; "YES I WANT IT THE FUCKING WAY I DESCRIBED IT AND TOLD YOU TO FUCKING BUILD
#    IT." (2026-11-27 20:11/20:23: concepts feeding concepts, lower concepts divided out, hidden subgroups.)
# ============================================================================
"""A lesson as one whole look by the Eye, its label a person's tag on the piece."""
from __future__ import annotations


class TurnLeft:
    """Intention: what is left of the turn this lesson runs in (eye/turn_clock.py), so a look stops at the turn's
    end keeping what it did; None outside a turn."""

    @staticmethod
    def seconds():
        """Intention: the seconds left of the current turn, or None when no turn is running."""
        from .turn_clock import current
        clock = current()
        return clock.left() if clock is not None else None

    @staticmethod
    def over() -> bool:
        """Intention: whether the current turn has ended."""
        from .turn_clock import current, over
        return over(current())

    @staticmethod
    def each(items):
        """Intention (BUILD_LOG 2707): the items one by one while the turn has time - always the first, so a turn
        always teaches something."""
        for at, item in enumerate(items):
            if at and TurnLeft.over():
                return
            yield item


class WholeTag:
    """Intention: the lesson's label as a person's tag over the whole data side of a piece."""

    BY = "lesson"

    @classmethod
    def of(cls, label: str, taken) -> tuple:
        """Intention: (name, side, center, span, strength, by) naming the whole data side, in its own point units -
        the same way the Eye's picture side names a subject (warp_pictures._subject_tag)."""
        size = tuple(int(n) for n in taken.data.shape[1:])
        center = tuple((n - 1) / 2.0 for n in size)
        return (str(label), "data", center, tuple(float(n) for n in size), 1.0, cls.BY)


class Fired:
    """Intention: how strongly each named concept fired in a look - the strongest of its tags."""

    @staticmethod
    def of(seen, names, whole=None) -> dict:
        """Intention: {name: strongest strength} for the names that fired in `seen`; names that did not fire are
        left out (no share is made up for them).

        Intention (BUILD_LOG 2947): with `whole` - the size of the piece's data side - a name's strength is how
        strongly it fired ON THE WHOLE DATA SIDE, the place a lesson's label is given (WholeTag): a label taught as
        the whole piece is answered there, not by a part of the piece or by its metadata, where it was never
        taught to tell one piece from another. When none of the names fired on the whole data side (a piece with
        no one look of all of it), the strongest firing anywhere stands, as before.
        """
        wanted = set(names)
        out: dict = {}
        there: dict = {}
        for tag in getattr(seen, "tags", None) or ():
            name = tag.get("name") if isinstance(tag, dict) else getattr(tag, "name", None)
            if name in wanted:
                strength = float(tag.get("strength", 0.0) if isinstance(tag, dict) else tag.strength)
                out[name] = max(out.get(name, 0.0), strength)
                if whole is not None and Fired.on_whole(tag, whole):
                    there[name] = max(there.get(name, 0.0), strength)
        return there or out

    @staticmethod
    def on_whole(tag, whole) -> bool:
        """Intention: whether a tag sits on the whole data side - on that side, and its span no smaller than the
        side on any axis."""
        side = tag.get("side") if isinstance(tag, dict) else getattr(tag, "side", None)
        span = tag.get("span") if isinstance(tag, dict) else getattr(tag, "span", None)
        if side != "data" or span is None or len(span) != len(whole):
            return False
        return all(float(s) >= float(n) for s, n in zip(span, whole))


class LabelTaught:
    """Intention: after a look, the label concept taught this piece is it, and the labels that fired wrongly taught
    it is not them - through the Eye's own `teach`."""

    def __init__(self, eye) -> None:
        """Intention: the Eye whose concepts are taught."""
        self.eye = eye

    def teach(self, taken, name: str, had: bool, seen, siblings) -> dict:
        """Intention: `had` says the label's concept was there before the look (a new one was already taught where
        it was given, by the look itself). Siblings taught "not" are only those that fired on this piece."""
        said = {"it": None, "not": []}
        # Intention (BUILD_LOG 2707; Andrew 2026-12-05 13:53: "a system to find more base concepts of things"): the
        # look's rows kept for the turn's growth round, where a part of this concept is divided out
        # (eye/divide_out.py). The lesson is the label's words before its last ": ".
        from .divide_out import LessonRows
        LessonRows.keep(self.eye, name.rsplit(": ", 1)[0], name, taken)
        if had and name in self.eye.concepts.pairs:
            said["it"] = bool(self.eye.teach(name, taken, True, holdable=True))
        others = [self.eye.named(s) for s in siblings]
        for other in Fired.of(seen, [o for o in others if o != name and o in self.eye.concepts.pairs]):
            self.eye.teach(other, taken, False, holdable=True)
            said["not"].append(other)
        return said


class MasterTaught:
    """Intention: the master taught what the whole Eye concluded on a look, the way the master's pass teaches it."""

    def __init__(self, warp) -> None:
        """Intention: the WARP's Eye, which holds the master's practice and what the master used."""
        self.warp = warp

    def check_next(self) -> bool:
        """Intention: whether the next kept row is a check row - asked BEFORE the look, so a check row is looked at
        with no label on it."""
        from .master_practice import is_check
        return is_check(len(getattr(self.warp.master_practice, "inputs", None) or []))

    def teach(self, seen, label: str) -> bool:
        """Intention: the look kept for the master; taught when it is not a check row; every network the master was
        taught on is owed a retrain; the Eye's actions answered with rest (the WARP did none of them). Whether it
        was taught."""
        from .training.stages import pooled_conclusion, teach_master
        checked = self.warp.master_practice.add(seen.master_input, pooled_conclusion(seen), str(label))
        if not checked:
            teach_master(self.warp.eye, seen)
        fired = self.warp.used_by_master.saw(seen)
        # Intention (BUILD_LOG 2813; Muse 3375): each used pair with no birth rows keeps its own looks to be retrained on.
        looks = getattr(self.warp.eye, "use_looks", None)
        if looks is not None:
            looks.keep_used(seen.piece, fired)
        self.warp.answer_with_actions(seen, "")
        return not checked


class FitUntilStill:
    """Intention (BUILD_LOG 2763; Andrew 2026-12-06 16:24: "you can learn from as little as one example you just
    overfit faster", 20:58: "what it takes for a single node to learn a concept"): ONE STEP IS NOT A LESSON. A look
    taught a label's concept one step, and nothing taught it again - so a label had about three steps after 25
    pictures, while the lab's single nodes need many passes over their examples. After a look, the label's concept is
    fitted on everything of this lesson kept this turn - its own pieces as "is", the other labels' pieces as "is not" -
    by the Eye's own weighted block (concept_blocks.fitted_block, 2026-10-03): each piece weighted by how wrong the
    concept is on it, both sides weighing the same, stepped again while the mean mistake still falls, the
    concept's subnetwork held still, stopping at the turn's end. No count of steps is set here."""

    @staticmethod
    def block_of(kept: list, name: str) -> list:
        """Intention: the kept rows ([(label, rows)]) as a block of (reading, is it) - a reading is what Eye.lesson
        gives, of which a block uses the rows and how many looks they are."""
        return [({"inputs": rows, "looks": int(rows.shape[0])}, label == name) for label, rows in kept]

    @classmethod
    def lesson(cls, eye, task: str, name: str) -> dict | None:
        """Intention: the label's concept fitted on this lesson's rows kept this turn (divide_out.LessonRows), or
        None when it has no pair yet or nothing is kept."""
        import torch
        from .concept_blocks import fitted_block
        from .divide_out import LessonRows
        pair = eye.concepts.pairs.get(name)
        kept = (getattr(eye, LessonRows.ATTR, None) or {}).get(str(task)) or []
        if pair is None or not kept:
            return None
        device = next(iter(pair.pair.normal.model.parameters())).device
        rows = [(label, r.to(device=device, dtype=torch.float32)) for label, r in kept]
        said = fitted_block(eye, name, cls.block_of(rows, name))
        out = {k: said.get(k) for k in ("steps", "right_before", "right_after", "why") if k in said}
        # Intention (BUILD_LOG 2945): the pair is run in a look only when its activation node says yes - so the node
        # is fitted on the same kept pieces, or what the pair learned is never asked for.
        from .node_fit import NodeFit
        out["node"] = NodeFit.lesson(eye, task, name)
        return out


class LessonLook:
    """Intention: a lesson looked at by the whole Eye with its label on it; an answer read by a quiet look."""

    def __init__(self, warp) -> None:
        """Intention: the WARP's Eye (WarpEye) - its door, its Eye and its master."""
        self.warp = warp

    def look(self, array, modality: str, label: str, siblings=(), not_dehydrated: bool = False) -> dict:
        """Intention: one piece through the door, looked at whole with its label as a person's tag (none on a check
        row), the label concept and the labels that fired taught, the master taught. What was made is said."""
        taken = self.warp.piece(array, modality, not_dehydrated=not_dehydrated)
        return self.look_at(taken, label, siblings)

    def look_at(self, taken, label: str, siblings=()) -> dict:
        """Intention: the same for a piece already through the door."""
        eye = self.warp.eye
        master = MasterTaught(self.warp)
        check = master.check_next()
        name = eye.named(label)
        had = name in eye.concepts.pairs
        # Intention (BUILD_LOG 2706): the look's growth trials score every held piece before and after each change,
        # and each score built every held piece's sides (ladder and levels) again - measured 2026-12-06 00:13-00:50
        # UTC: a 37-minute picture turn that taught one window, 13 of 16 stack samples in growth trial -> score ->
        # sides_of -> Levels. Inside one look the pieces do not change, so their sides are built once and handed out
        # again (eye/sides_read_once.py, within its room). Andrew 2026-10-02: "one would be enough".
        from .sides_read_once import open_here
        with open_here():
            with eye.within(TurnLeft.seconds()):
                seen = eye.see(taken, person_tags=[] if check else [WholeTag.of(name, taken)])
            taught = {"it": None, "not": []} if check else LabelTaught(eye).teach(taken, name, had, seen, siblings)
            # Intention (BUILD_LOG 2763): then the label's concept is fitted on the lesson's kept rows until it stops
            # rising - a look's one step is not a lesson.
            fitted = None if check else FitUntilStill.lesson(eye, name.rsplit(": ", 1)[0], name)
            master_taught = master.teach(seen, name)
        return {"label": name, "check": check, "new": (not had) and name in eye.concepts.pairs,
                "made": list(seen.made), "taught": taught, "fitted": fitted, "master_taught": master_taught, "seen": seen}

    def look_many(self, taken, labels, continuing: bool = False, alongside: dict = None) -> dict:
        """Intention (BUILD_LOG 2707): one piece that is several things at once (an answer the models agreed carries
        several tags) - looked at once with every label on it as a person's tag; each label concept already there
        taught the piece; the master taught. A check row is looked at bare and nothing taught. With `continuing`
        and `alongside` (BUILD_LOG 2710) the look is part of an instance already open - a response in its
        conversation, with the turn before beside it (eye/conversation_look.py)."""
        eye = self.warp.eye
        master = MasterTaught(self.warp)
        check = master.check_next()
        names = sorted({eye.named(label) for label in labels})
        had = {n for n in names if n in eye.concepts.pairs}
        with eye.within(TurnLeft.seconds()):
            seen = eye.see(taken, person_tags=[] if check else [WholeTag.of(n, taken) for n in names],
                           continuing=continuing, alongside=alongside)
        if not check:
            for name in names:
                LabelTaught(eye).teach(taken, name, name in had, seen, ())
        master.teach(seen, ", ".join(names))
        return {"labels": names, "check": check, "new": [n for n in names if n not in had and n in eye.concepts.pairs],
                "made": list(seen.made)}

    def answer(self, array, modality: str, labels, not_dehydrated: bool = False) -> dict:
        """Intention: a quiet look - nothing made, nothing taught - and each label's share is how strongly its
        concept fired."""
        taken = self.warp.piece(array, modality, not_dehydrated=not_dehydrated)
        eye = self.warp.eye
        names = {eye.named(label): str(label) for label in labels}
        with eye.within(TurnLeft.seconds()):
            seen = eye.see(taken, quiet=True)
        # Intention (BUILD_LOG 2947): read where a lesson's label is given - the whole data side.
        whole = tuple(int(n) for n in taken.data.shape[1:])
        return {names[n]: s for n, s in Fired.of(seen, list(names), whole=whole).items()}


class PairsSay:
    """Intention (BUILD_LOG 2760; Andrew 2026-12-06 16:24: "a steady line of improvement. That is our goal post"): how
    sure each label's OWN concept pair is that a piece is it - read straight from the pair, not from whether the
    activation nodes happened to fire it in a quiet look. A quiet look's answer (`LessonLook.answer`) says what the
    whole Eye does; this says what the label concepts have learned. Both are measures; neither teaches."""

    def __init__(self, warp) -> None:
        """Intention: the WARP's Eye."""
        self.warp = warp

    def answer(self, array, modality: str, labels, not_dehydrated: bool = False) -> dict:
        """Intention: {label: how much more its concept says "is" than "is not" over the piece's looks, -1..1 (the
        concept's own strength, read to measure only)}; a label with no concept yet is left out (no share is made up
        for it)."""
        eye = self.warp.eye
        taken = self.warp.piece(array, modality, not_dehydrated=not_dehydrated)
        read = eye.lesson(taken)
        out = {}
        for label in labels:
            concept = eye.concepts.pairs.get(eye.named(label))
            if concept is None:
                continue
            out[str(label)] = float(concept.strength(read["inputs"], aside=False).mean())
        return out


class GivenRow:
    """Intention: one given input as (array, modality) - an (array, head) pair as it is, anything else the dehydrated
    form (web-tag entries, text, tags)."""

    @staticmethod
    def of(row, readers) -> tuple:
        """Intention: the same rule EyePart._as_piece keeps for these inputs."""
        if isinstance(row, tuple) and len(row) == 2 and isinstance(row[1], str) and row[1] in readers:
            return row
        from .heads import WEB
        return row, WEB


class Fits:
    """What the looks' fits of a label's concept did, added up over a lesson.

    Intention (BUILD_LOG 3019): a fit says how many steps it took, how many of the kept rows the concept had right
    before and after, and why it stopped (eye/concept_blocks.fitted_block). One look's numbers say little; a lesson's
    say whether the concept is being brought to its rows at all. Nothing is set here - looks that fitted nothing
    (a check row, a label with no pair yet, a turn with nothing kept) are counted as such and leave the rest alone.

    Intention (BUILD_LOG 3020): right_before and right_after are SHARES of the block's rows (0..1), not counts - a
    fit of three rows with one right says 0.3333. They are kept as they are and given back as a mean over the looks
    that fitted; cutting them to whole numbers made every share under a half read as nothing (my own defect, found
    by measuring 2026-12-16: every look said "right 0 before, 0 after" whatever it had done).
    """

    def __init__(self) -> None:
        """Intention: nothing seen yet."""
        self.looks = 0
        self.fitted = 0
        self.steps = 0
        self.right_before = 0.0
        self.right_after = 0.0
        self.why: str = ""
        self.nodes = 0

    def saw(self, fitted) -> None:
        """Intention: one look's fit taken in; None (nothing fitted) still counts as a look."""
        self.looks += 1
        if not isinstance(fitted, dict):
            return
        self.fitted += 1
        self.steps += int(fitted.get("steps") or 0)
        self.right_before += float(fitted.get("right_before") or 0.0)
        self.right_after += float(fitted.get("right_after") or 0.0)
        if fitted.get("why"):
            self.why = str(fitted["why"])
        if isinstance(fitted.get("node"), dict):
            self.nodes += 1

    def said(self) -> dict:
        """Intention: the lesson's fits in words a receipt can carry - and how much better the concept got on the
        rows it was fitted on, which is the one number that says whether the fitting is doing anything."""
        over = float(self.fitted) if self.fitted else 1.0
        before, after = self.right_before / over, self.right_after / over
        return {"looks": self.looks, "fitted": self.fitted, "steps": self.steps,
                "right_before": round(before, 4), "right_after": round(after, 4), "rose": round(after - before, 4),
                "nodes_fitted": self.nodes, "why": self.why}


class LessonSet:
    """Intention: a task's lesson - its inputs (a clip's windows, an answer's windows) each looked at with
    "<task>: <label>" on it - and a task's answer read by quiet looks, added into one."""

    def __init__(self, warp) -> None:
        """Intention: the WARP's Eye."""
        self.warp = warp
        self.lesson = LessonLook(warp)

    @staticmethod
    def name(task: str, label: str) -> str:
        """Intention: a label's concept name - the task in front, so labels of different tasks never share one."""
        return f"{task}: {label}"

    def look(self, task: str, inputs, label: str, classes=()) -> dict:
        """Intention: every input looked at (at least one; the rest while the turn has time); what was made said -
        the new concepts and every hidden one made under them, AND WHAT THE FITS DID (BUILD_LOG 3019).

        Intention (BUILD_LOG 3018, 3019): every look fits the label's concept on the lesson's kept rows
        (FitUntilStill, 2763) and says how many steps that took and how many rows it had right before and after -
        and all of it was thrown away here, so nothing on a turn's receipt, in the journal or in the GUI said whether
        a label's concept had been fitted at all, in any modality. Measured 2026-12-16: a scratch Eye answered 1 of 4
        held shapes with shares that moved by less than 0.0002, and there was no way to tell from the outside whether
        its pairs had been stepped once or a thousand times. The fits are now added up and handed back."""
        readers = self.warp.eye.heads.readers
        siblings = [self.name(task, c) for c in classes]
        made, new, looked, checks = [], 0, 0, 0
        fits = Fits()
        # Intention (BUILD_LOG 2706): one span over every input, so the held pieces' sides built for the first look
        # are handed to the looks after it.
        from .sides_read_once import open_here
        with open_here():
            for row in inputs:
                if looked and TurnLeft.over():
                    break
                array, modality = GivenRow.of(row, readers)
                said = self.lesson.look(array, modality, self.name(task, label), siblings)
                fits.saw(said.get("fitted"))
                made += said["made"]
                new += int(said["new"])
                checks += int(said["check"])
                looked += 1
        return {"looked": looked, "of": len(inputs), "check_rows": checks, "new_concepts": new, "made": made,
                "fits": fits.said()}

    def right(self, task: str, lessons: list, classes):
        """Intention (BUILD_LOG 2707): the share of lessons ((inputs, wanted class)) whose wanted class's concept
        fired strongest in quiet looks; None for no lessons. Nothing is made or taught by it."""
        if not lessons:
            return None
        right = 0
        for inputs, wanted in lessons:
            shares = self.answer(task, inputs, classes)
            right += int(bool(shares) and max(shares, key=shares.get) == wanted)
        return right / len(lessons)

    def strength(self, name: str, inputs) -> float:
        """Intention (BUILD_LOG 2707): how strongly one concept fires on its own inputs in quiet looks, as a mean -
        0 for an input it did not fire on. For a lesson with one concept and no fellows (a person's raw example)."""
        readers = self.warp.eye.heads.readers
        total = 0.0
        for row in inputs:
            array, modality = GivenRow.of(row, readers)
            total += float(self.lesson.answer(array, modality, [name]).get(name, 0.0))
        return total / len(inputs) if inputs else 0.0

    def answer(self, task: str, inputs, classes) -> dict:
        """Intention: each class's share - how strongly its concept fired - added over the inputs."""
        readers = self.warp.eye.heads.readers
        names = {self.name(task, c): str(c) for c in classes}
        total: dict = {}
        # Intention (BUILD_LOG 2713): read while the turn has time - always the first input. A held clip was read
        # whole (every window a look) after the turn had already ended.
        for row in TurnLeft.each(list(inputs)):
            array, modality = GivenRow.of(row, readers)
            for name, share in self.lesson.answer(array, modality, list(names)).items():
                total[names[name]] = total.get(names[name], 0.0) + float(share)
        return total


class LessonGrowth:
    """Intention: after a turn's looks, the Eye's own growth round with what is left of the turn - base concepts
    divided out of the concepts taught (eye/divide_out.py, the round's first step), and the merging and
    dropping it already had (growth/retire.py merge and retire, growth/close.py merge_close, the gaps folded,
    tag-tokens merged into the concepts they converged into, synthetic holders trained from their tokens), each
    tried through the creation cycle and kept only when the Eye does at least as well."""

    def __init__(self, eye) -> None:
        """Intention: the Eye that grows."""
        self.eye = eye

    def round(self) -> list:
        """Intention: one growth round inside what is left of the turn (none when the turn is over); the decisions
        taken, as the growth receipts say them."""
        left = TurnLeft.seconds()
        if left is not None and left <= 0.0:
            return []
        return [r.get("decision") for r in self.eye.grow(seconds=float(left) if left is not None else 0.0)]
