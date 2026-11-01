# WARP2/warp2/work/side/true_image_lessons.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/true_image_lessons.py
#  Used by   : warp2/work/side/turns.py (ORDER);
#              warp2/work/side/tests/test_true_image_lessons.py.
#  Uses      : warp2/work/side/step.py, warp2/work/side/true_image_choice.py
#              (which kind this turn teaches — worst times front, BUILD_LOG
#              903), warp2/work/side/pass_evidence.py (pass / set aside /
#              going, from every lesson of a step — BUILD_LOG 945),
#              warp2/work/side/size_that_fits.py (the rung this machine can
#              train at — the ladder's top for now, BUILD_LOG 954),
#              warp2/ask/depth_frames.py
#              (HypersimFrames: rendered frames, no lens — reality),
#              warp2/ask/thread.py (image_feed), warp2/ask/media.py
#              (record_image_catalog), projects/behemoth_eye/eye/errors
#              (lesson_well: the well in order, every kind; error_concept: one
#              concept pair per kind; unexplained: Suspects); numpy, torch,
#              PIL; (stdlib) json, time, pathlib, collections,
#              statistics.
#  Description:
#    Stage 1, the true image, running in the warp: on every turn this step
#    is given, the next true frames (Hypersim renders, which have no lens),
#    each made into the well's next lesson (every kind of error in the order
#    light travels — lens bending first, compression last — the picture at
#    its own size first, the strongest strength first, both ways —
#    BUILD_LOG 723) and taught
#    to that kind's own concept pair: its positive learns the true picture,
#    its negative the error itself (BUILD_LOG 714). Before each lesson the concept
#    corrects the frame it has not learned yet, and how far the shown picture
#    and its corrected one are from the truth is kept (a temperature).
#    THE KIND EACH TURN TEACHES IS CHOSEN BY WORST TIMES FRONT (Andrew,
#    2026-10-29; BUILD_LOG 903; true_image_choice.py): every kind is a
#    candidate every turn, an unproven kind is tried, and each kind keeps its
#    own place in the ladder below — the ladder orders sizes and strengths
#    WITHIN a kind and never gates the kinds behind it.
#    Within a kind, the well moves to its next step when the concept's corrected picture
#    was nearer the truth than what it was shown on PASS_STREAK frames in a
#    row (it fixes the error better than leaving it; a lesson whose error
#    barely showed, by the step's own recent lessons, is left out of the row
#    — BUILD_LOG 845, eye/errors/nothing_to_see.py). Each turn first teaches
#    one lesson again from a step already passed (the well's recheck), so
#    nothing slips; that lesson is measured and kept too. Every PREVIEW_EVERY
#    lessons, the frame kept apart is shown, corrected and true, side by side
#    in the Pictures tab. The concept is saved after every turn (kept,
#    retrained, never rebuilt) at state/models/eye/errors/<kind>.pt, and the
#    well's place and what was measured at
#    state/visual_learning/true_image/progress.json, so a restart goes on.
#    It is "untrained" while the kind it is on still has steps to pass, so
#    its lessons lead the round and its turns are long (BUILD_LOG 671, 754).
#    What each lesson leaves wrong is offered to Suspects (eye/errors/
#    unexplained.py); a kind of leftover that keeps coming back without
#    shrinking is a suspected new error, told once in the image feed and
#    kept in the progress file — the start of finding errors no concept
#    names yet. A concept kept the old way (708's origin field) is kept
#    beside as <kind>.before_true_split.pt and a new one started.
#    Lessons grow in size as it gets better (eye/errors/training_size.py,
#    BUILD_LOG 716): each step starts on the frame made 1/8 of its own size
#    (the small frame is the truth), and each time the streak is reached it
#    goes up a size (1/4, 1/2, full); a step passes only at full size, and
#    the next step starts small again. The size is kept as "rung" in
#    progress.json; the pictures in the Pictures tab are at that size.
#    While untrained a turn teaches UNTRAINED_TURN_SECONDS (10 minutes), not
#    TURN_SECONDS, and suspects come only from rechecks of steps already
#    passed (BUILD_LOG 719).
#    The pictures come from every dataset in turn (warp2/ask/all_pictures.py,
#    BUILD_LOG 726): Hypersim, the Blender renders, the reference, pulled,
#    curated and NYU pictures — the errors are simulated, so any picture can
#    be the truth. The held-apart picture is still Hypersim's.
#    LookAhead (BUILD_LOG 810): the turn's coming frames are read unbent
#    before teaching, from one frozen snapshot of the place, and again at the
#    preview — taught vs "read, not reached". A reading only.
#    A turn is saved part-way (BUILD_LOG 830): every CHECKPOINT_SECONDS the
#    head and progress.json are written with the turn marked open, so a turn
#    cut off by a restart loses at most that much and the next turn goes on
#    from what was saved. A turn found still open is filed as a cut turn
#    (CutTurn): its own marker row, never folded into a finished one; N is
#    the lessons that reached disk, and "started, save unknown" is its own
#    count beside it (Muse-721, Muse-724).
#    Each preview also carries a true-nought reading (BUILD_LOG 795;
#    Muse-698/701): the concept shown frames with no bend — this turn's
#    taught frames and the never-taught ones side by side — and how far it
#    moves them. A reading only; it never changes teaching or a pass.
#    Each held-apart picture also gets a second pair of numbers beside the
#    headline (BUILD_LOG 735): shown and corrected measured only on the true
#    pixels the shown picture holds at all (FixablePart). At a strong barrel
#    bend the outer band of the truth is not in the shown picture, so no fix
#    can bring it back; the headline keeps it in (comparable to the old
#    line), the fixable pair leaves it out — same picture, same run.
#    The faint reading (BUILD_LOG 848, 855) also measures a fixed set of
#    BLENDER_FAINT_FRAMES never-taught Blender pictures (one per shape, held
#    out of teaching; warp2/ask/blender_held_apart.py), labelled by source.
#    Beside the named held-apart frame, BESIDE_FRAMES more never-taught
#    frames (a fixed set: the first frame of each of the next validation
#    scenes, never the named one) are measured the same way at the same
#    time; each frame's own numbers are filed with their average, never in
#    place of the named line, and a disagreement in sign is said plainly
#    (BUILD_LOG 746; Muse-657, Muse-659).
#  User intention (Andrew, 2026-10-26): "We have to start at true point of
#    view, and the only way to get true point of view is to map out
#    distortion ... start with image to image through distortion as
#    training"; "You could mine from that well." "In order."; "We need to
#    split from visual acuity to reality"; and (2026-10-25) "just get it
#    training on the simplest things and making pictures I can see in the
#    picture tab"; "I said it should be trained like that and we need to
#    cover all error types and we need to be able to sus out more"; "then
#    lets do that and have a system to keep training with the larger things
#    as it gets better"; "yes" (more time while untrained, suspects only from
#    passed steps). BUILD_LOG 708, 714, 716, 719.
# ============================================================================
"""Stage 1 in the warp: the lens-bending error concept taught from the well, its pictures in the Pictures tab."""
from __future__ import annotations

import json
import time
from collections import Counter
from pathlib import Path
from statistics import median

import numpy as np

from warp2.work.side.pass_evidence import PASS, SET_ASIDE, PassEvidence
from warp2.work.side.size_that_fits import SizeThatFits
from warp2.work.side.step import Step

# Intention: how long one turn teaches (a full-size lesson is a few seconds), and how often a picture is shown.
TURN_SECONDS = 120.0
# Intention (Andrew: "yes" to more training time while untrained; BUILD_LOG 719): it gets one turn a loop
# round (a round is 15-20 minutes of other work), so while untrained it uses that turn for longer.
UNTRAINED_TURN_SECONDS = 600.0
PREVIEW_EVERY = 20
# Intention: frames in a row the corrected picture must beat what was shown before the next size, or (at full size) the
# well's next step. BUILD_LOG 945: the bar this streak sets (one in 2**PASS_STREAK by chance) is now applied to every
# lesson of the step as a gradient (pass_evidence.py); a run of PASS_STREAK still passes at once.
PASS_STREAK = 10
# Intention: pixels taught per lesson (the whole frame is still corrected and measured).
MOST_PIXELS = 4096
# Intention: lessons measured and kept in progress.json (the newest).
KEEP_RESULTS = 1000
# Intention (BUILD_LOG 746): how many other never-taught frames are measured beside the named one.
BESIDE_FRAMES = 3
# Intention (Muse-743/746; settled by Claude by protocol, BUILD_LOG 855): how many fixed never-taught Blender pictures the
# faint reading measures beside the Hypersim word, labelled by source (warp2/ask/blender_held_apart.py COUNT).
BLENDER_FAINT_FRAMES = 5
# Intention (Muse-698/701; BUILD_LOG 795): how many of this turn's newest taught frames the true-nought reading
# also shows unbent (the never-taught ones are the held-apart frame and the beside frames).
NOUGHT_TAUGHT = 3
# Intention (Muse-705/710; BUILD_LOG 810): how many of the coming frames are read unbent BEFORE the turn teaches them and
# again at the preview — matched to NOUGHT_TAUGHT, so if one changes the other changes with it.
LOOK_AHEAD = NOUGHT_TAUGHT
# Intention (Muse-713/714; settled by Claude by protocol, BUILD_LOG 817): the look-ahead's control frames — CONTROL_FRAMES
# frames read from the same frozen snapshot, starting CONTROL_GAP frames from the turn's start in the very order the
# turn teaches from: a fixed gap well past any turn (about 87 lessons a turn now), so they stay untouched that turn.
CONTROL_GAP = 200
CONTROL_FRAMES = LOOK_AHEAD
# Intention: the error kind this step teaches first (the well's first kind).
KIND = "lens bending"
# Intention (BUILD_LOG 830): how often a turn writes what it has learned so far, so a cut turn is not lost whole.
CHECKPOINT_SECONDS = 120.0
# Intention (BUILD_LOG 830): how many cut-turn marker rows progress.json keeps (the newest).
KEEP_CUT_TURNS = 200


def true_frame(path) -> np.ndarray:
    """Intention: a photo as the truth — full size, full colour, channels first, 0..1."""
    from PIL import Image
    with Image.open(path) as image:
        return np.asarray(image.convert("RGB"), dtype=np.float64).transpose(2, 0, 1) / 255.0


def _design_of(concept) -> str:
    """Intention (BUILD_LOG 720): the design note of the model that scored a row. A concept is only ever
    loaded when its design is the current one (ConceptFile.load), so the note is that design's; read
    without copying the pair (kept() would copy every weight on every lesson)."""
    from projects.behemoth_eye.eye.errors.error_concept import DESIGN, ErrorConcept
    return DESIGN if isinstance(concept, ErrorConcept) else str(getattr(concept, "design", ""))


class HeldApartBeside:
    """Intention: (BUILD_LOG 746; Muse-657/659) the fixed set of other never-taught frames, each measured as the named
    one is (same step, size, model, same moment), each frame's numbers kept with their average beside the named line —
    never in its place — and whether the average agrees with the named line, said plainly."""

    PAIRS = ("off_shown", "off_corrected", "off_shown_fixable", "off_corrected_fixable")

    def measured(self, concept, well, place, frames, rung: int, named: dict, chosen=None) -> dict:
        """Intention: every beside frame's numbers (or why it could not be had), their average, and the agreement.
        `chosen` (BUILD_LOG 855): other fixed frames to measure the same way (the Blender faint set) instead."""
        from projects.behemoth_eye.eye.errors.error_concept import to_size
        from projects.behemoth_eye.eye.errors.training_size import TrainingSize
        rows = []
        for photo, _, name in (frames.held_apart_beside(BESIDE_FRAMES) if chosen is None else chosen):
            if photo is None:
                rows.append({"frame": str(name), "had": False})
                continue
            truth = TrainingSize().truth(true_frame(photo), rung)
            lesson = well.lesson(place, truth, str(name))
            _, high, wide = truth.shape
            shown_big, corrected = to_size(lesson.shown, high, wide), concept.correct(lesson.shown, high, wide)
            fixable = FixablePart().mask(lesson.kind, lesson.strength, high, wide)
            rows.append({"frame": str(name), "had": True,
                         "off_shown": round(float(np.abs(shown_big - truth).mean()), 4),
                         "off_corrected": round(float(np.abs(corrected - truth).mean()), 4),
                         "off_shown_fixable": FixablePart().off(shown_big, truth, fixable),
                         "off_corrected_fixable": FixablePart().off(corrected, truth, fixable)})
        return self.summed(rows, named)

    def summed(self, rows: list, named: dict) -> dict:
        """Intention: the average of the frames had (labelled with them), and whether its gain has the named line's sign."""
        had = [r for r in rows if r.get("had")]
        out = {"frames": rows, "averaged_over": [r["frame"] for r in had]}
        if not had:
            out["agrees"] = None
            out["said"] = "no beside frame could be had; the named line stands alone this time"
            return out
        for key in self.PAIRS:
            out[f"avg_{key}"] = round(float(np.mean([r[key] for r in had])), 4)
        named_gain = named["off_corrected"] < named["off_shown"]
        beside_gain = out["avg_off_corrected"] < out["avg_off_shown"]
        out["agrees"] = named_gain == beside_gain
        out["said"] = (f"the {len(had)} other frames agree with the named frame" if out["agrees"] else
                       f"DISAGREE: the named frame says the correction {'helps' if named_gain else 'does not help'}, "
                       f"the average of {len(had)} other frames says it {'helps' if beside_gain else 'does not help'}")
        out["said"] += BesideWords().said(had, named, out)
        return out


class BesideWords:
    """Intention (Muse-661; BUILD_LOG 750): each beside frame's own gain said in plain words next to the average,
    every time, even when the average agrees in sign, so a split (smaller gain elsewhere, or one frame worse)
    is seen at first read and not only by digging into the row. Words only: nothing here changes training
    or the pass rule."""

    def gain(self, shown: float, corrected: float) -> float:
        """Intention: how much nearer the truth the correction is, as a share of how far the shown picture was."""
        return (shown - corrected) / shown if shown else 0.0

    def word(self, gain: float) -> str:
        """Intention: one gain as plain words."""
        return f"better by {gain:.0%}" if gain > 0 else ("no change" if gain == 0 else f"worse by {-gain:.0%}")

    def said(self, had: list, named: dict, out: dict) -> str:
        """Intention: '; named: better by 12%; ai_004_003: better by 21% ...' plus the smaller-gain or split finding."""
        named_gain = self.gain(named["off_shown"], named["off_corrected"])
        avg_gain = self.gain(out["avg_off_shown"], out["avg_off_corrected"])
        parts = [f"named {self.word(named_gain)}"] + [
            f"{str(r['frame']).split(' (')[0]} {self.word(self.gain(r['off_shown'], r['off_corrected']))}" for r in had]
        words = "; " + ", ".join(parts) + f", average {self.word(avg_gain)}"
        signs = {self.gain(r["off_shown"], r["off_corrected"]) > 0 for r in had}
        if len(signs) > 1:
            words += "; SPLIT: the other frames do not all go the same way"
        if out["agrees"] and named_gain > 0 and 0 < avg_gain < named_gain / 2:
            words += "; SMALLER GAIN ELSEWHERE: the other frames gain less than half what the named frame gains"
        return words


class TrueNought:
    """Intention: (Muse-698/701; BUILD_LOG 795) a reading only, never a teaching change and never a bar: the concept is
    shown frames with NO bend and how far it moves them from the truth is kept. Both sets side by side — frames it was
    taught bent this turn (does the bend live in the concept?) and frames never taught (does it spread?). Each row
    also keeps how far off that same frame was when it was shown bent, so the nought move can later be split by size
    (an unbent frame is 0 off itself, so bands by its own shown error would all be one band)."""

    def row(self, concept, name: str, truth: np.ndarray, taught: bool, bent_off_shown,
            activation=None, kind=KIND) -> dict:
        """Intention: one unbent frame corrected; how far the concept moved it off the truth."""
        _, high, wide = truth.shape
        moved = concept.correct(truth, high, wide)
        out = {"frame": str(name), "taught_bent": bool(taught),
                "moved": round(float(np.abs(moved - truth).mean()), 4),
                "bent_off_shown": None if bent_off_shown is None else round(float(bent_off_shown), 4)}
        # Intention (Codex-194): record delivered clean-image error beside direct movement; inference only,
        # never a lesson, activation update or pass rule. No layer means unmeasured, not an empty fired list.
        if activation is not None:
            ran = activation.cascade(truth, {kind: concept})
            out["activation"] = {"fired": list(ran["fired"]), "settled": bool(ran["settled"]),
                                 "off_after": round(float(np.abs(ran["picture"] - truth).mean()), 4)}
        return out

    def summed(self, rows: list, size=None) -> dict:
        """Intention: the two sets' averages side by side, each labelled with its frames, said plainly. (Muse-701/703;
        BUILD_LOG 798) the preview's size is kept so the nought move can be split by size across previews, and each set
        also keeps its average move per unit of its own bent error, so taught and never-taught can be set side by side
        at matched bend size (memory of the taught frames, or just the kind of frame). Still a reading only."""
        out = {"frames": rows, "size": size}
        for key, taught in (("taught_bent", True), ("never_taught", False)):
            had = [r for r in rows if r["taught_bent"] is taught]
            out[f"avg_moved_{key}"] = round(float(np.mean([r["moved"] for r in had])), 4) if had else None
            out[f"{key}_frames"] = [r["frame"] for r in had]
            per = [r["moved"] / r["bent_off_shown"] for r in had if r.get("bent_off_shown")]
            out[f"moved_per_bent_{key}"] = round(float(np.mean(per)), 4) if per else None
        said = []
        for key, words in (("taught_bent", "frames it was taught bent"), ("never_taught", "frames never taught")):
            value = out[f"avg_moved_{key}"]
            said.append(f"{words}: none had" if value is None else
                        f"{words} ({len(out[key + '_frames'])}) moved {value} on average")
        out["said"] = "shown with no bend, " + "; ".join(said)
        return out


class PooledChange:
    """Intention (Muse-716/717; settled by Claude by protocol, BUILD_LOG 827): a reading only, no cut-off. For one
    group of look-ahead rows (taught, read-not-reached, or control) the pooled change is the sum of the changes over
    the sum of the befores, worked from the UNROUNDED values taken when they were measured, so every later reader
    gets the same number. Filed on the group beside the raw mean, never on a row and never instead of the rows."""

    def of(self, pairs: list):
        """Intention: pairs are (before, after) unrounded; None when the group is empty or its befores sum to 0."""
        totals = self.inputs(pairs)
        if not totals["n"] or totals["sum_before"] <= 0:
            return None
        return round(totals["sum_change"] / totals["sum_before"], 4)

    def inputs(self, pairs: list) -> dict:
        """Intention (Codex-204): keep the exact operands used by the pooled reading in the same preview write.
        A legacy before lacking before_raw may be filed precision; these are the calculation's inputs, not a claim
        that missing original precision was recovered. No teaching, weighting or pass decision uses them."""
        return {"n": len(pairs), "sum_before": sum(b for b, _ in pairs),
                "sum_change": sum(a - b for b, a in pairs),
                "precision": "calculation inputs; legacy before may use filed precision"}


class LookAhead:
    """Intention (Muse-705/707/710; settled by Claude by protocol, BUILD_LOG 810): a reading only, never a teaching
    change and never a bar. At the start of a turn the next LOOK_AHEAD frames are taken from ONE frozen snapshot of the
    saved place (it moves with every lesson, so a later read would key other frames) and each is shown to the concept
    with NO bend: how far it moves it ("before"). At the preview the same frozen truths are shown again ("after").
    Keyed by frame, turn (the lesson count at the turn's start) and size. Only frames really taught this turn count as
    taught; the rest are marked "read, not reached". So the true-nought move can be read before and after teaching on
    the very same frames, not only after."""

    def read(self, concept, frames, rung: int, turn: int) -> dict:
        """Intention: the frozen look-ahead — each coming frame's truth at this turn's size and its unbent move now."""
        from projects.behemoth_eye.eye.errors.training_size import TrainingSize
        held = {"turn": int(turn), "rows": []}
        for photo, _, name in frames.peek(LOOK_AHEAD):
            frame = true_frame(photo)
            truth = TrainingSize().truth(frame, int(rung))
            held["size"] = f"1/{TrainingSize().factor(int(rung), *frame.shape[1:])}"
            raw = self.timed(held, concept, truth, str(name), "look-ahead")
            held["rows"].append({"frame": str(name), "truth": truth, "before": round(raw, 4), "before_raw": raw})
        held["controls"] = []
        try:
            for photo, _, name in frames.peek(CONTROL_FRAMES, skip=CONTROL_GAP):
                truth = TrainingSize().truth(true_frame(photo), int(rung))
                raw = self.timed(held, concept, truth, str(name), "control")
                held["controls"].append({"frame": str(name), "truth": truth, "before": round(raw, 4),
                                         "before_raw": raw})
        except Exception as error:  # noqa: BLE001 — the controls are a reading; the look-ahead stands without them
            held["control_error"] = f"{type(error).__name__}: {error}"
        return held

    def timed(self, held: dict, concept, truth: np.ndarray, name: str, part: str) -> float:
        """Intention (Muse-851/853 condition 1; BUILD_LOG 953): one frame's unbent move, with how long that one frame
        took through the concept's correct, its size and its material (the frame's name) filed beside it in
        held["timed"]. A measured number per frame replaces the inferred 4-5 minutes; it changes no reading."""
        clock = time.monotonic()
        raw = self.raw(concept, truth)
        held.setdefault("timed", []).append({"frame": name, "part": part, "shape": "x".join(map(str, truth.shape)),
                                             "seconds": round(time.monotonic() - clock, 3)})
        return raw

    def moved(self, concept, truth: np.ndarray) -> float:
        """Intention: how far the concept moves an unbent truth off itself (rounded, as filed on each row)."""
        return round(self.raw(concept, truth), 4)

    def raw(self, concept, truth: np.ndarray) -> float:
        """Intention (BUILD_LOG 827): the same move unrounded, kept so the pooled change is not worked from rounding."""
        _, high, wide = truth.shape
        return float(np.abs(concept.correct(truth, high, wide) - truth).mean())

    @staticmethod
    def pair(row: dict, after_raw: float) -> tuple:
        """Intention: (before, after) unrounded; a row kept without before_raw falls back to its filed before."""
        return (float(row.get("before_raw", row["before"])), float(after_raw))

    def joined(self, concept, held, taught_names) -> dict:
        """Intention: the same frozen frames read again now; each row says taught or "read, not reached"."""
        if not held or not held.get("rows"):
            return {"rows": [], "said": "look-ahead: none had"}
        rows, pairs = [], {}
        for row in held["rows"]:
            after_raw = self.raw(concept, row["truth"])
            after = round(after_raw, 4)
            taught = row["frame"] in taught_names
            pairs.setdefault("taught" if taught else "not_reached", []).append(self.pair(row, after_raw))
            rows.append({"frame": row["frame"], "turn": held["turn"], "size": held.get("size"),
                         "state": "taught" if taught else "read, not reached",
                         "before": row["before"], "after": after, "change": round(after - row["before"], 4)})
        out = {"rows": rows, "turn": held["turn"], "size": held.get("size")}
        said = []
        for key, state in (("taught", "taught"), ("not_reached", "read, not reached")):
            had = [r["change"] for r in rows if r["state"] == state]
            out[f"avg_change_{key}"] = round(float(np.mean(had)), 4) if had else None
            out[f"pooled_change_{key}"] = PooledChange().of(pairs.get(key, []))
            out[f"pooled_inputs_{key}"] = PooledChange().inputs(pairs.get(key, []))
            said.append(f"{state} ({len(had)}): " + ("none" if not had else f"moved {out[f'avg_change_{key}']:+g} "
                                                                             "from before teaching"))
        out.update(self.controls(concept, held, taught_names))
        if out["controls"] or out.get("control_error"):
            said.append(out["control_said"])
        out["said"] = "look-ahead, same frames unbent before and after: " + "; ".join(said)
        return out

    def controls(self, concept, held, taught_names) -> dict:
        """Intention (Muse-713/714; BUILD_LOG 817): the control frames, past the gap, read again now. Each is
        "control, not reached" — or re-marked "taught" if the turn did reach and teach it, and then
        `control_reached` says so plainly: that the turn ran longer than the gap is itself the finding."""
        rows, clean_pairs = [], []
        for row in held.get("controls") or []:
            after_raw = self.raw(concept, row["truth"])
            after = round(after_raw, 4)
            if row["frame"] not in taught_names:
                clean_pairs.append(self.pair(row, after_raw))
            rows.append({"frame": row["frame"], "turn": held["turn"], "size": held.get("size"),
                         "state": "taught" if row["frame"] in taught_names else "control, not reached",
                         "before": row["before"], "after": after, "change": round(after - row["before"], 4)})
        clean = [r["change"] for r in rows if r["state"] != "taught"]
        out = {"controls": rows, "control_gap": CONTROL_GAP,
               "control_reached": any(r["state"] == "taught" for r in rows),
               "avg_change_control": round(float(np.mean(clean)), 4) if clean else None,
               "pooled_change_control": PooledChange().of(clean_pairs),
               "pooled_inputs_control": PooledChange().inputs(clean_pairs)}
        if held.get("control_error"):
            out["control_error"] = held["control_error"]
        words = f"control, not reached ({len(clean)}, {CONTROL_GAP} frames on)"
        out["control_said"] = (f"{words}: none" if not clean else
                               f"{words}: moved {out['avg_change_control']:+g} over the turn")
        if out["control_reached"]:
            out["control_said"] += "; a control was reached and taught — the turn ran past the gap"
        return out


class CutTurn:
    """Intention (Muse-721/724; settled by Claude by protocol, BUILD_LOG 830): a reading only, no bar. A turn is marked
    open in progress.json when it starts and at each part-way save, and the mark is taken off only by the turn's own
    last write. A turn found still open at the next start was cut. Its marker row says so, with N = the lessons that
    reached disk (read straight off the saved lesson count, so a reader can check it against the saved state) and,
    as its own count beside N, the lessons it started whose save is unknown (never folded into N, never dropped).
    The started count is kept in its own small file, written as each lesson starts."""

    def __init__(self, home: Path) -> None:
        """Intention: the small file the started count is kept in, beside progress.json."""
        self.file = Path(home) / "turn_started.json"

    def open(self, progress: dict) -> None:
        """Intention: this turn marked open, at the lesson count it starts from."""
        progress["turn_open"] = {"turn": int(progress["lessons"]), "opened": time.time(), "saved_at": None}
        self.started(int(progress["lessons"]), int(progress["lessons"]))

    def started(self, turn: int, count: int) -> None:
        """Intention: how many lessons in all were started by now (written whole through a temporary file)."""
        temporary = self.file.with_suffix(".part")
        self.file.parent.mkdir(parents=True, exist_ok=True)
        temporary.write_text(json.dumps({"turn": int(turn), "started": int(count)}), encoding="utf-8")
        temporary.replace(self.file)

    def found(self, progress: dict):
        """Intention: the marker row of a turn left open (cut), taken off the progress; None when the last turn ended."""
        mark = progress.pop("turn_open", None)
        if not mark:
            return None
        turn, saved = int(mark["turn"]), int(progress["lessons"])
        started = saved
        try:
            kept = json.loads(self.file.read_text(encoding="utf-8"))
            if int(kept.get("turn", -1)) == turn:
                started = max(saved, int(kept.get("started", saved)))
        except (OSError, ValueError):
            started = None
        return {"turn": turn, "state": "cut, no after read", "lessons_saved": saved - turn,
                "started_save_unknown": None if started is None else started - saved,
                "opened": mark.get("opened"), "last_saved": mark.get("saved_at"), "found_at": time.time()}

    @staticmethod
    def said(marker: dict) -> str:
        """Intention: the plain words for the first finished turn after a cut."""
        unknown = marker.get("started_save_unknown")
        return (f"the concept had already moved by the cut turn's {marker['lessons_saved']} saved lessons "
                f"(turn {marker['turn']}; started, save unknown: {'unknown' if unknown is None else unknown})")


class MeasuredHead:
    """Intention (Muse-775; BUILD_LOG 884): which head a preview measured, and what the measured frame's source says it
    is (real, not real, unknown), so the streak and the named-frame score can be read per head."""

    def of(self, head_concepts, concept, frame: str) -> dict:
        """Intention: "not real" when the concept is one of the not-real head's own pairs, else "real" (the real head
        also holds every kind whose source is not known); the frame's reality from its source's name. If the head
        cannot be looked at, "unknown" and why."""
        from projects.behemoth_eye.eye.picture_head.reality_gate import source_reality
        reality = source_reality(frame)
        said = {"frame_reality": {True: "real", False: "not real"}.get(reality, "unknown")}
        try:
            other = head_concepts.eye().picture_head.__dict__.get("_other")
            mine = other is not None and any(part is concept for part in other.parts.values())
            said["head"] = "not real" if mine else "real"
        except Exception as error:  # a record only: the preview goes on without it
            said["head"], said["head_error"] = "unknown", f"{type(error).__name__}: {error}"
        return said


class LensShape:
    """Intention (Muse-781; BUILD_LOG 895): which lens shape bent a lens-bending picture — "real" (a real lens's second
    term) or "wide" (the wide spread from before 835) — by the same draw the lens maker uses (errors/makers.py,
    BUILD_LOG 886), so the shown row names what made its input."""

    def of(self, kind, strength) -> dict:
        """Intention: {"lens_shape": "real" | "wide"} for a lens-bending lesson, nothing for any other kind; "unknown"
        and why if it cannot be read (a record only: the preview goes on without it)."""
        if kind != KIND:
            return {}
        try:
            import zlib
            from projects.behemoth_eye.eye.errors import makers
            k1 = float(strength)
            takes_real = np.random.default_rng(
                zlib.crc32(f"lens shape|{k1:.9f}".encode("utf-8"))).random() < makers.REAL_SHARE
            real = makers.RealLenses.shapes()
            has_near = real is not None and bool(np.any(np.sign(real[:, 0]) == np.sign(k1)))
            return {"lens_shape": "real" if (k1 and takes_real and has_near) else "wide"}
        except Exception as error:  # noqa: BLE001 — a record only
            return {"lens_shape": "unknown", "lens_shape_error": f"{type(error).__name__}: {error}"}


class FixablePart:
    """Intention (BUILD_LOG 735): which true pixels the shown picture holds at all — one whose point of origin is
    outside the shown frame, or that no radius reaches, can never be fixed (the outer band at a strong barrel bend)."""

    def mask(self, kind: str, strength: float, high: int, wide: int) -> np.ndarray:
        """Intention: (high, wide), True where the true pixel is somewhere in the shown picture; all True for a kind that moves no pixel."""
        if kind != KIND or not strength:
            return np.ones((high, wide), dtype=bool)
        from projects.behemoth_eye.eye.errors.error_concept import Origin
        origin = Origin(strength)
        half = 0.5 * float(np.hypot(high - 1, wide - 1))
        yy, xx = np.mgrid[0:high, 0:wide].astype(np.float64)
        wanted = np.hypot((yy - (high - 1) / 2.0) / half, (xx - (wide - 1) / 2.0) / half)
        r = origin.radius(wanted)
        reached = np.abs(r * (1.0 + origin.strength * r * r) - wanted) < 1e-3
        field = origin.field(high, wide)
        rows, cols = yy + field[0], xx + field[1]
        inside = (rows >= 0) & (rows <= high - 1) & (cols >= 0) & (cols <= wide - 1)
        return inside & reached

    def off(self, picture: np.ndarray, truth: np.ndarray, mask: np.ndarray) -> float:
        """Intention: how far a (channels, high, wide) picture is from the truth on the masked pixels only."""
        if not mask.any():
            return 0.0
        return round(float(np.abs(picture - truth).mean(axis=0)[mask].mean()), 4)


class HeldApartWord:
    """Intention (Muse-654; settled by Claude by protocol, BUILD_LOG 740): a pass is filed at once, with a plain
    word on what the newest held-apart check at that size said, so neither number hides the other. The word
    never blocks or delays the pass: the pass rule stays on the training streak.
    Intention (Codex-174; BUILD_LOG 743): the word only speaks of a held-apart row taken under the same
    conditions as the pass — same size, and, when given, the same strength, shrink and model design (and
    kind, when the row kept one) — and carries that row's frame, strength and model with it, so the word can
    never summarize a row from other conditions."""

    MATCHED = ("strength", "smaller_by", "design", "kind")
    CARRIED = ("lessons", "frame", "strength", "smaller_by", "design", "steps", "off_shown", "off_corrected",
               "off_shown_fixable", "off_corrected_fixable", "faint")

    def of(self, shown: list, size: str, **same) -> dict:
        """Intention: the newest held-apart row at this size and these conditions and whether it beat what it was shown; if none, say so."""
        wanted = {key: value for key, value in same.items() if key in self.MATCHED and value is not None}
        for row in reversed(shown or []):
            if row.get("size") == size and self._same(row, wanted):
                beat = row["off_corrected"] < row["off_shown"]
                said = {key: row[key] for key in self.CARRIED if key in row}
                said.update(size=size, word="confirmed on held-apart" if beat
                            else "passed on training, not confirmed on held-apart")
                return said
        return {"size": size, "word": "passed on training, held-apart not yet checked at this size"}

    @staticmethod
    def _same(row: dict, wanted: dict) -> bool:
        """Intention: a row matches when every condition asked for agrees; kind is only compared on rows that kept it."""
        for key, value in wanted.items():
            if key == "kind" and "kind" not in row:
                continue
            if key not in row or row[key] != value:
                return False
        return True


class StepMisses:
    """Intention (Muse-684; settled by Claude by protocol, BUILD_LOG 773): each pass carries a plain tally of the
    lessons it was taught under the same conditions that did not beat what they were shown — how many, on how
    many frames, the most on any one frame, and how far off those shown pictures were next to the ones it beat —
    so whether misses cluster on one frame or spread across frames is read from the rows, not guessed. A reading
    beside the pass only: it never holds or undoes the move (no bars). It reads only the kept rows (the newest
    KEEP_RESULTS), says how many it read, and beside every tally says how many rows were kept and the most that
    are ever kept (BUILD_LOG 776, Codex-186), so a cut-off window is never read as the whole history. A row is matched on the rung it was taught at (a small frame is
    taught smaller than the rung's own size); a row kept before rungs were written is matched on its size."""

    MATCHED = ("kind", "strength", "smaller_by")

    def of(self, results: list, size: str, rung: int, **same) -> dict:
        """Intention: the miss tally over the kept lesson rows at this rung and these conditions."""
        wanted = {key: value for key, value in same.items() if key in self.MATCHED and value is not None}
        rows = [row for row in results or [] if row.get("why") == "lesson" and self._at(row, size, rung)
                and all(row.get(key) == value for key, value in wanted.items())]
        missed = [row for row in rows if not row["off_corrected"] < row["off_shown"]]
        beat = [row for row in rows if row["off_corrected"] < row["off_shown"]]
        frames = Counter(str(row.get("frame")) for row in missed)
        worst = frames.most_common(1)
        return {"size": size, "lessons_read": len(rows), "missed": len(missed), "frames_missed": len(frames),
                "most_on_one_frame": worst[0][1] if worst else 0, "frame_most_missed": worst[0][0] if worst else "",
                "median_off_shown_missed": self._median(missed), "median_off_shown_beat": self._median(beat),
                "kept_rows": len(results or []), "kept_rows_cap": KEEP_RESULTS,
                "window_full": len(results or []) >= KEEP_RESULTS,
                # Intention (Muse-690/692, BUILD_LOG 786): beside the old counts, how many rows were already clean.
                "already_clean": AlreadyClean().of(rows),
                # Intention (Muse-698, BUILD_LOG 790): the rows split into four bands by how far off the shown
                # picture was, so whether making it worse stops above some small error is read from the rows.
                "by_size": MissesBySize().of(rows)}

    @staticmethod
    def _at(row: dict, size: str, rung: int) -> bool:
        """Intention: a row is at this rung when it says so; an older row without a rung, when its size matches."""
        return row["rung"] == rung if "rung" in row else row.get("size") == size

    @staticmethod
    def _median(rows: list):
        """Intention: the middle shown-off of these rows, or None when there are none."""
        return round(float(median(row["off_shown"] for row in rows)), 6) if rows else None


class AlreadyClean:
    """Intention (Muse-690/692; settled by Claude by protocol, BUILD_LOG 786): a third count beside beats and
    misses. A lesson row was already clean when the picture it was shown was already near the truth — its
    before-lesson error (off_shown) at or under a cut — AND the lesson did not make it worse (off_corrected not
    above off_shown). The cuts are the 5th, 10th and 20th percentile of off_shown over the same rows (same window,
    same conditions), so no bar is set by hand. A row the lesson made worse stays a miss however small both numbers
    are. A reading only: the old beat and miss counts and the pass rule are not changed by it."""

    CUTS = (5, 10, 20)

    def of(self, rows: list) -> dict:
        """Intention: for each cut, the cut itself, how many rows were already clean, and how many of those the
        old tally counted as misses (after equal to before) and as beats."""
        shown = sorted(float(row["off_shown"]) for row in rows)
        said = {}
        for percent in self.CUTS:
            cut = self._cut(shown, percent)
            clean = [row for row in rows if cut is not None and row["off_shown"] <= cut
                     and not row["off_corrected"] > row["off_shown"]]
            beat = sum(1 for row in clean if row["off_corrected"] < row["off_shown"])
            said[f"p{percent}"] = {"cut": None if cut is None else round(cut, 6), "already_clean": len(clean),
                                   "of_them_missed": len(clean) - beat, "of_them_beat": beat}
        return said

    @staticmethod
    def _cut(shown: list, percent: int):
        """Intention: the nearest-rank percentile of the sorted shown errors, or None when there are none."""
        if not shown:
            return None
        rank = max(1, -(-percent * len(shown) // 100))
        return shown[rank - 1]


class MissesBySize:
    """Intention (Muse-698; settled by Claude by protocol, BUILD_LOG 790): the same rows as the miss tally, split
    into four bands by their before-lesson error (off_shown), cut at its own 25th, 50th and 75th percentile over
    those rows, so no bar is set by hand. For each band: its edges, how many rows, how many beat, how many missed,
    and how many of the misses the lesson made worse (after above before). Read band by band, it shows whether
    the worsening stays on the near-clean pictures and stops above some small error. A reading only: the old
    counts and the pass rule are not changed by it."""

    CUTS = (25, 50, 75)

    def of(self, rows: list) -> list:
        """Intention: one entry per band, smallest shown error first; empty when there are no rows."""
        shown = sorted(float(row["off_shown"]) for row in rows)
        if not shown:
            return []
        edges = [AlreadyClean._cut(shown, percent) for percent in self.CUTS]
        bands = [[] for _ in range(len(edges) + 1)]
        for row in rows:
            bands[sum(1 for edge in edges if row["off_shown"] > edge)].append(row)
        lows = [shown[0]] + edges
        highs = edges + [shown[-1]]
        return [self._band(band, low, high) for band, low, high in zip(bands, lows, highs)]

    @staticmethod
    def _band(rows: list, low: float, high: float) -> dict:
        """Intention: the counts of one band and its edges."""
        beat = sum(1 for row in rows if row["off_corrected"] < row["off_shown"])
        worse = sum(1 for row in rows if row["off_corrected"] > row["off_shown"])
        return {"from": round(float(low), 6), "to": round(float(high), 6), "rows": len(rows), "beat": beat,
                "missed": len(rows) - beat, "made_worse": worse}


class WellPlace:
    """Intention: the well's place and its streak, kept on disk so a restart goes on where it was."""

    def __init__(self, file: Path) -> None:
        """Intention: the file the well's place and streak are kept in."""
        self.file = Path(file)

    def read(self) -> dict:
        """Intention: the kept progress; a fresh start (first step, nothing taught) when none is kept."""
        try:
            return json.loads(self.file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {"place": {"kind": 0, "size": 0, "strength": 0, "frames": 0, "passed": []},
                    "streak": 0, "lessons": 0, "shown_at": -1, "results": [], "steps_passed": []}

    def write(self, progress: dict) -> None:
        """Intention: written whole through a temporary file, so a cut-off write never leaves half a file — and
        through warp2.util's writer, which retries a replace that a scanner briefly blocks (BUILD_LOG 871: one
        learn_true_image step was lost to "Access is denied" on progress.json, 2026-10-28 21:04 UTC)."""
        from warp2.util import atomic_write_bytes
        atomic_write_bytes(self.file, json.dumps(progress).encode("utf-8"))

    @staticmethod
    def place_of(kept: dict):
        """Intention: the well's Place from what was kept (passed steps back as tuples)."""
        from projects.behemoth_eye.eye.errors.lesson_well import Place
        return Place(kind=int(kept["kind"]), size=int(kept["size"]), strength=int(kept["strength"]),
                     frames=int(kept.get("frames", 0)), passed=[tuple(p) for p in kept.get("passed", [])])

    @staticmethod
    def kept_of(place) -> dict:
        """Intention: a Place as plain numbers for the file."""
        return {"kind": place.kind, "size": place.size, "strength": place.strength,
                "frames": place.frames, "passed": [list(p) for p in place.passed]}


class ActivationFile:
    """Intention (Andrew: "make it just like the one for the other concept pairs ... get it in and running"; BUILD_LOG 748):
    the error pairs' activation layer, loaded from its file (kept and retrained) or made new the first time."""

    def __init__(self, state: Path) -> None:
        """Intention: the layer's file beside the error concepts."""
        self.file = Path(state) / "models" / "eye" / "errors" / "activation.pt"

    def load(self):
        """Intention: the kept layer, or a new one."""
        import torch
        from projects.behemoth_eye.eye.errors.error_activation import ErrorActivation
        if self.file.is_file():
            return ErrorActivation.restore(torch.load(self.file, map_location="cpu", weights_only=False))
        return ErrorActivation()

    def save(self, activation) -> None:
        """Intention: written whole through a temporary file, then put in place."""
        import torch
        self.file.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.file.with_suffix(".part")
        torch.save(activation.kept(), temporary)
        temporary.replace(self.file)


class ConceptFile:
    """Intention: the error concept loaded from its file (kept and retrained), or made new the first time."""

    def __init__(self, state: Path, kind: str = KIND) -> None:
        """Intention: the kind's own file, state/models/eye/errors/<kind>.pt."""
        self.kind = kind
        self.file = Path(state) / "models" / "eye" / "errors" / f"{kind.replace(' ', '_')}.pt"

    def load(self):
        """Intention: the kept concept, or a new one when none is kept yet.

        Intention (BUILD_LOG 714): a concept kept from before the pair was
        split (positive the true picture, negative the error) learned the
        origin field instead; it is kept beside, never thrown away, and a new
        one is started the way Andrew set out.
        """
        import torch
        from projects.behemoth_eye.eye.errors.error_concept import ErrorConcept
        if self.file.is_file():
            kept = torch.load(self.file, map_location="cpu", weights_only=False)
            if ErrorConcept.same_design(kept):
                return ErrorConcept.restore(kept)
            self.file.replace(self._beside(kept))
            # Intention (BUILD_LOG 803): what still reads the same (the colour pair) is carried on; the older file stays beside.
            return ErrorConcept.carried_from(kept if isinstance(kept, dict) else {"kind": self.kind})
        return ErrorConcept(self.kind)

    def _beside(self, kept) -> Path:
        """Intention (BUILD_LOG 715): where an older concept is kept — <kind>.before_true_split.pt for the 708 one
        (it has no design note), else the first free <kind>.design_<n>.pt; never over one already kept."""
        if not (isinstance(kept, dict) and kept.get("design")):
            named = self.file.with_name(self.file.stem + ".before_true_split.pt")
            if not named.exists():
                return named
        number = 1
        while self.file.with_name(f"{self.file.stem}.design_{number}.pt").exists():
            number += 1
        return self.file.with_name(f"{self.file.stem}.design_{number}.pt")

    def save(self, concept) -> None:
        """Intention: written whole through a temporary file, then put in place."""
        import torch
        self.file.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.file.with_suffix(".part")
        torch.save(concept.kept(), temporary)
        temporary.replace(self.file)


class HeadConcepts:
    """Intention (Andrew, 2026-10-27: "it should all use concept pairs for all of these and these should act as the
    picture head"; BUILD_LOG 816): each kind's concept is the Eye's own, in its picture head — the WARP's one Eye for this
    state folder. A kind the head does not have yet is carried in from the file its lessons kept before (nothing learned
    is lost; that file is left as it is), else made new."""

    def __init__(self, state: Path) -> None:
        """Intention: the state folder whose Eye holds the head."""
        self.state = Path(state)

    def eye(self):
        """Intention: the one Eye for this state folder (opened once in this process)."""
        from projects.behemoth_eye.eye.warp_eye import WarpEye
        return WarpEye.for_state(self.state).eye

    def activation(self):
        """Intention: the head's activation layer — carried in from the file its lessons kept before (BUILD_LOG 748) the
        first time (that file is left as it is)."""
        head = self.eye().picture_head
        if head.activation.layer.pair is None and ActivationFile(self.state).file.is_file():
            head.activation = ActivationFile(self.state).load()
        return head.activation

    def part(self, kind: str, real=None):
        """Intention: the kind's reading and true-picture pairs, its concept made in the head first if it is not yet.
        Intention (BUILD_LOG 878): a lesson from a source that is not real goes to the not-real head, with its own
        kinds made from its own lessons (nothing carried in)."""
        self.activation()
        head = self.eye().picture_head.head_for(real)
        if kind not in head.parts:
            file = ConceptFile(self.state, kind)
            carried = file.load() if head.real and file.file.is_file() else None
            head.join(kind, parts=carried)
        return head.parts[kind]

    def teach(self, lesson, helps: bool = True, learn: str = "all") -> dict:
        """Intention: the kind's is / is-not concept and the head's activation layer taught with this lesson (the layer
        to run the kind only where its pair helps — BUILD_LOG 821), in the head its source belongs to; and the reality
        gate taught the lesson's pictures when its source says whether it is real (BUILD_LOG 878).
        `learn` (BUILD_LOG 907) says which head part takes the lesson — see PictureHead.teach; the reality gate (the
        head's shared reading) learns in any head learner's turn, never in a kind concept's."""
        from projects.behemoth_eye.eye.picture_head.reality_gate import source_reality
        head = self.eye().picture_head
        real = source_reality(lesson.frame)
        said = head.head_for(real).teach(lesson, helps=helps, learn=learn)
        if real is not None and learn != "none":
            said["reality"] = head.gate.teach(lesson.truth, real)
        return said

    def mark_passed(self, kinds) -> None:
        """Intention: the kinds that have passed every step — only those fix the pictures the Eye sees."""
        self.eye().picture_head.mark_passed(kinds)

    def save(self) -> bool:
        """Intention: the head written now, beside the Eye (its file and its kinds' concept pairs)."""
        from projects.behemoth_eye.eye.warp_eye import WarpEye
        return WarpEye.for_state(self.state).save_picture_head()


class TrueImagePreview:
    """Intention: one picture for the Pictures tab — what was shown | the concept's corrected picture | the truth."""

    def made(self, shown_big: np.ndarray, corrected: np.ndarray, truth: np.ndarray, destination: Path) -> Path:
        """Intention: the three side by side, written as one PNG."""
        from PIL import Image
        joined = np.concatenate([shown_big, corrected, truth], axis=2)
        destination.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray((np.clip(joined, 0.0, 1.0) * 255.0).astype(np.uint8).transpose(1, 2, 0)).save(destination)
        return destination


class TrueImageLessonsStep(Step):
    """Intention: teach the lens-bending error concept the well's lessons, in order, from true frames; now and then show it."""

    verb = "learn_true_image"
    target = "eye:true_image"
    produced = ("state:visual_learning",)
    learning = True

    def _home(self) -> Path:
        """Intention: where the well's place and the measured lessons are kept."""
        return Path(self.shared.state) / "visual_learning" / "true_image"

    def untrained(self) -> bool:
        """Intention: untrained while the kind of error it is on still has steps to pass (so its lessons lead the round
        and its turns are long until then). Each new kind starts unpassed, so this lasts until the well's last step.

        Intention (Andrew, 2026-10-27: "Then do it"; BUILD_LOG 754): before, it was untrained only until its first
        step passed — after 1 of lens bending's 40 steps it lost its place at the front and its turns went from ten
        minutes to two, and other work held it back for over an hour.
        """
        from projects.behemoth_eye.eye.errors.lesson_well import LessonWell
        progress = WellPlace(self._home() / "progress.json").read()
        passed = progress.get("steps_passed") or []
        if not passed:
            return True
        steps = LessonWell().steps
        place = WellPlace.place_of(progress["place"])
        kind = steps.kinds[min(place.kind, len(steps.kinds) - 1)]
        of_kind = {(p.get("smaller_by"), p.get("strength")) for p in passed if p.get("kind") == kind}
        return len(of_kind) < len(steps.by_kind[kind]) * len(steps.shown_at)

    def progress(self, value) -> float | None:
        """The share of this turn's lessons the concept fixed better than leaving them, 0 to 1, or None.

        Intention (BUILD_LOG 901): this step had no measure of its own, so a turn that ended well counted as nothing
        measured and its record kept only the one turn that failed (score 0) — the step that is being built showed no
        progress at all for hours. A share of lessons helped is a temperature, read the same way every turn.
        """
        if not isinstance(value, dict):
            return None
        taught, helped = value.get("taught"), value.get("helped")
        # Intention (Andrew, 2026-11-01: "If there is no improvement from training there is a problem"; BUILD_LOG 845,
        # 907): the turn is measured on the lessons it was JUDGED on — the same ones the streak counts. A lesson with
        # nothing to see, or one another learner took, neither adds to nor breaks the streak, so it neither raises nor
        # lowers the turn's measure. Measured 2026-11-01: light halo 0.8 at 1/2, 32 of 44 lessons nothing to see were
        # counted as misses. A turn with no judged count (older answers) is measured as before.
        if isinstance(value.get("judged"), int) and not isinstance(value.get("judged"), bool) \
                and isinstance(value.get("judged_helped"), int) and not isinstance(value.get("judged_helped"), bool):
            if value["judged"] <= 0:
                return None
            taught, helped = value["judged"], value["judged_helped"]
        if isinstance(taught, bool) or isinstance(helped, bool):
            return None
        if not isinstance(taught, int) or not isinstance(helped, int) or taught <= 0:
            return None
        return max(0.0, min(1.0, helped / taught))

    def competence(self) -> float | None:
        """Intention (BUILD_LOG 903): how good this step is at its job for the side turns' worst-times-front pick —
        1 - the mean error left by the kinds measured (true_image_choice.py); None until one kind is measured."""
        from projects.behemoth_eye.eye.errors.lesson_well import LessonWell
        from warp2.work.side.true_image_choice import KindChoice
        progress = WellPlace(self._home() / "progress.json").read()
        return KindChoice(LessonWell().steps.kinds).competence(progress)

    def turn_seconds(self) -> float:
        """Intention: how long this turn teaches — longer while untrained (BUILD_LOG 719)."""
        return UNTRAINED_TURN_SECONDS if self.untrained() else TURN_SECONDS

    def child(self):
        """The turn as a child process can run it: the root and the state (its time is its own, read from disk).

        Intention (Andrew, 2026-11-01, "fix everything that is wrong"; Step.child, 2026-10-08 "go on with 3"): the
        lessons teach the Eye's picture head. Run in the runner, a turn left it at ~5.9 GB (measured 2026-11-01). In a
        child of its own (warp2/work/side/picture_child.py) that memory ends with the child. A stand-in with no state,
        or WARP2_TRUE_IMAGE_INLINE=1, runs it here instead.
        """
        import os
        if os.environ.get("WARP2_TRUE_IMAGE_INLINE") == "1" or getattr(self.shared, "state", None) is None:
            return None
        from warp2.work.side.picture_child import TrueImageInChild
        return TrueImageInChild(self.shared.root, self.shared.state)

    def before_child(self) -> None:
        """Intention: the runner's Eye saved and let go, so the child's Eye has the card and reads the latest work."""
        from warp2.work.side.asked_child import put_down_picture_work
        put_down_picture_work()

    def after_child(self, value) -> None:
        """Intention: the runner's copies dropped (not saved: the child's save is the newer one), and what the Eye
        learned written into the warp's KG through the runner's own store (BUILD_LOG 794) — the child had none."""
        from warp2.work.side.asked_child import put_down_picture_work
        from warp2.work.side.picture_child import write_true_image_facts
        put_down_picture_work(save=False)
        write_true_image_facts(value, self.shared.state, getattr(getattr(self.shared, "loop", None), "store", None))

    def _frames(self):
        """Intention: every picture source in turn (BUILD_LOG 726) — Hypersim with this step's own place in it (the depth step keeps its own), then the local datasets."""
        from warp2.ask.all_pictures import AllPictures
        from warp2.ask.depth_frames import HypersimFrames
        frames = HypersimFrames(self.shared.state)
        frames.place_file = self._home() / "frames_place.json"
        # Intention (BUILD_LOG 783): the clean high-resolution hub photos (DIV2K) take their turn too.
        from warp2.ask.all_pictures import HUB_SOURCES, HubSource
        hubs = [HubSource(self.shared.state, self._home(), *source) for source in HUB_SOURCES]
        return AllPictures(self.shared.state, self._home(), frames, hubs=hubs)

    def body(self) -> dict:
        """Intention: one recheck lesson, then lessons for this turn's time (at least one); a picture when due; the concept saved."""
        from projects.behemoth_eye.eye.errors.lesson_well import LessonWell, Place
        well, kept = LessonWell(), WellPlace(self._home() / "progress.json")
        progress = kept.read()
        # Intention (BUILD_LOG 714): one concept pair for each kind of error, loaded when its lessons come.
        # Intention (BUILD_LOG 816): each kind's concept is the Eye's own, in its picture head.
        concepts = {}
        self._head = HeadConcepts(self.shared.state)
        # Intention (BUILD_LOG 748, PH): the activation layer — now the picture head's — for this turn's cascades.
        self._activation = self._head.activation()

        def concept_for(kind: str):
            """Intention: each kind's concept, from the Eye's picture head, once this turn."""
            if kind not in concepts:
                concepts[kind] = self._head.part(kind)
            return concepts[kind]
        from projects.behemoth_eye.eye.errors.training_size import TrainingSize
        from projects.behemoth_eye.eye.errors.nothing_to_see import NothingToSee
        size = TrainingSize()
        # Intention (Andrew, 2026-10-29; BUILD_LOG 903): the kind this turn teaches is chosen by worst times front
        # (warp2/work/side/true_image_choice.py), not by the ladder's place — every kind is a candidate, an unproven
        # one is tried, and each kind keeps its own place in the ladder.
        from warp2.work.side.true_image_choice import KindChoice
        self._choice = KindChoice(well.steps.kinds)
        # Intention (Andrew, 2026-10-29: "the head should run and learn the same as the concept pair system"; BUILD_LOG
        # 904): the learner may be a kind's concept, a kind's head concept or the activation layer; the lessons come
        # from the learner's kind. One learns; the others are measured and held still (`_teach`).
        self._learner = self._choice.choose(progress)
        chosen_kind = self._choice.kind_for(self._learner, progress)
        frames, place = self._frames(), self._choice.place_for(progress, chosen_kind, kept)
        started, taught, rechecked, limit = time.monotonic(), [], None, self.turn_seconds()
        # Intention (Muse-721/724; BUILD_LOG 830): a turn left open was cut — filed as its own marker row; this turn is
        # marked open and written at once, so a cut from here on is found and its saved lessons are kept.
        cut = CutTurn(self._home())
        self._after_cut = cut.found(progress)
        if self._after_cut:
            progress["cut_turns"] = (progress.get("cut_turns", []) + [self._after_cut])[-KEEP_CUT_TURNS:]
        cut.open(progress)
        kept.write(progress)
        self._saved_at = time.monotonic()
        # Intention (Muse-705/710; BUILD_LOG 810): the coming frames read unbent before any is taught, from one frozen
        # snapshot of the place. A reading only: if it cannot be had the turn teaches exactly as without it.
        self._taught_names, self._look_ahead = set(), None
        # Intention (BUILD_LOG 954; Andrew, 2026-10-29: "We need to work with what we have here ... we have to deal
        # with what we have until we can fit it in"): the rung this turn works at is the biggest the machine can
        # train at, by the lessons' own measured cost — the saved rung lowered to one that fits (size_that_fits.py).
        # The readings and the lessons alike are at this rung; full size is the top only when it fits too.
        # Intention (BUILD_LOG 956): the saved rung and the rung this turn works at are both kept for the turn record.
        self._rung_saved = int(progress.get("rung", 0))
        progress["rung"] = self._fits().rung_for(progress["results"], self._rung_saved,
                                                 len(size.factors) - 1, float(getattr(self, "_read_seconds", 0.0) or 0.0))
        self._rung_taught = int(progress["rung"])
        try:
            self._look_ahead = LookAhead().read(concept_for(well.steps.at(place)[0]), frames,
                                                int(progress.get("rung", 0)), int(progress["lessons"]))
        except Exception as error:  # noqa: BLE001 — a reading never stops a lesson
            self._look_ahead = {"rows": [], "error": f"{type(error).__name__}: {error}"}
        earlier = well.recheck(place)
        if earlier:
            again = earlier[int(progress["lessons"]) % len(earlier)]
            photo, _, name = frames.next()
            frame = true_frame(photo)
            shown_by = self._shown_factor(size, well, again, int(progress.get("rung", 0)), frame, name)
            lesson = well.lesson(again, size.truth_at(frame, shown_by), str(name), between=True)
            cut.started(progress["turn_open"]["turn"], progress["lessons"] + 1)
            from projects.behemoth_eye.eye.picture_head.reality_gate import source_reality
            again_real = source_reality(str(name))
            rechecked = self._teach(self._head.part(lesson.kind, again_real) if again_real is False
                                    else concept_for(lesson.kind), lesson, progress, "recheck")
            rechecked["head"] = "not real" if again_real is False else "real"
        # Intention (BUILD_LOG 949): the turn's teaching time is counted from HERE, after the look-ahead reading and the
        # recheck. A reading never changes the teaching (BUILD_LOG 810), but at full size the look-ahead's six frames
        # took 27 minutes (turn 16283, 2026-10-30) and the clock started before it left the turn ONE lesson.
        # How long the readings took is kept beside the turn.
        self._read_seconds = round(time.monotonic() - started, 3)
        started = time.monotonic()
        while not taught or time.monotonic() - started < limit:
            # Intention (Andrew, 2026-10-27: "yes"; BUILD_LOG 801): how long each part of a lesson takes, kept in its row.
            clock = time.monotonic()
            photo, _, name = frames.next()
            got_at = time.monotonic()
            frame = true_frame(photo)
            rung = int(progress.get("rung", 0))
            opened_at = time.monotonic()
            # Intention (BUILD_LOG 783): the strength drawn anywhere between this step and the next fainter one.
            # Intention (Andrew, 2026-10-28: "then lets do all of them"; BUILD_LOG 876): at a size where the bend still
            # moves pixels by SHOWS_PX — bigger than the rung's own size for a faint bend on a small picture.
            shown_by = self._shown_factor(size, well, place, rung, frame, name)
            lesson = well.lesson(place, size.truth_at(frame, shown_by), str(name), between=True)
            made_at = time.monotonic()
            cut.started(progress["turn_open"]["turn"], progress["lessons"] + 1)
            # Intention (BUILD_LOG 878): a lesson on a picture that is not real is the not-real head's: taught there, kept,
            # and it neither adds to nor breaks this head's streak.
            from projects.behemoth_eye.eye.picture_head.reality_gate import source_reality
            real = source_reality(str(name))
            said = self._teach(self._head.part(lesson.kind, real) if real is False else concept_for(lesson.kind),
                               lesson, progress, "lesson")
            said["head"] = "not real" if real is False else "real"
            said.setdefault("seconds", {}).update(picture=round(got_at - clock, 3), open=round(opened_at - got_at, 3),
                                                  make=round(made_at - opened_at, 3))
            said["size"] = f"1/{shown_by}"
            # Intention (BUILD_LOG 773): the rung this lesson was taught at, so a pass's miss tally finds its rows.
            said["rung"] = rung
            taught.append(said)
            place.frames += 1
            # Intention (Andrew, 2026-10-28 03:16, plan step 2; BUILD_LOG 845): a lesson whose error barely changed its
            # picture, by the step's own recent lessons (eye/errors/nothing_to_see.py), is taught and kept but neither
            # adds to nor breaks the streak — nothing to see is not a lesson failed. Every other lesson as before.
            said["nothing_to_see"] = NothingToSee().of(progress["results"], said)
            # Intention (BUILD_LOG 876): a bend that moves no pixel by SHOWS_PX even at full size cannot be seen —
            # nothing to see too (the floor: below it the head says unknown).
            from projects.behemoth_eye.eye.errors.makers import BY_NAME
            from projects.behemoth_eye.eye.errors.training_size import SHOWS_PX
            moved = BY_NAME[lesson.kind].moves_px(lesson.strength, *lesson.truth.shape[1:]) if lesson.kind in BY_NAME else None
            if moved is not None:
                said["moves_px"] = round(float(moved), 2)
                said["nothing_to_see"] = bool(said["nothing_to_see"] or moved < SHOWS_PX)
            # Intention (BUILD_LOG 907): the streak is the concept's; a lesson another learner took leaves it as it was.
            if not said["nothing_to_see"] and said["head"] == "real" and said.get("learned", True):
                progress["streak"] = progress["streak"] + 1 if said["off_corrected"] < said["off_shown"] else 0
            # Intention (BUILD_LOG 945): the pass is judged on EVERY lesson of the step at this size, against the same
            # bar the streak set, as a gradient (warp2/work/side/pass_evidence.py) — a streak of PASS_STREAK still
            # passes at once; a step that beats what was shown more often than not over many lessons passes where a
            # run never came; a step the pair does not help (beats below chance, shown) is set aside and the well
            # moves on, the step coming back after the kind's other steps. Measured: lens bending sat 2,000 lessons at
            # its faintest strength (271 of 719 beats) and the well never moved.
            verdict = PASS if progress["streak"] >= PASS_STREAK else self._verdict(progress, well, place, rung)
            said["verdict"] = verdict
            # Intention (BUILD_LOG 954): "full size" is not the bar — the top of the ladder is the biggest rung the
            # machine can train at now; a pass there is the step's pass, and the rung climbs only while the next fits.
            at_top = self._fits().is_top(progress["results"], rung, len(size.factors) - 1,
                                         float(getattr(self, "_read_seconds", 0.0) or 0.0))
            if verdict == PASS and not at_top:
                # Intention (BUILD_LOG 716): better at this size — the next lessons are bigger.
                # Intention (BUILD_LOG 738): the size passed is the rung's own size, not the last frame's.
                # Intention (BUILD_LOG 740): filed at once, with what the held-apart check at this size said.
                passed_size = f"1/{size.nominal(rung)}"
                # Intention (BUILD_LOG 743): the word is matched to this step's strength, shrink and model.
                kind, smaller_by, strength = well.steps.at(place)
                # Intention (Muse-674/676, BUILD_LOG 765): the held-apart frame is measured at the passed size
                # just before the rung moves up, so every size gets its own reading. A reading beside the
                # pass only: it never holds or undoes the move (no bars).
                # The word is looked up at the size the frame was really taught at (a small frame waits at its smallest).
                checked = self._show(concept_for(kind), well, place, frames, progress)
                progress.setdefault("sizes_passed", []).append({
                    "size": passed_size, "lessons": progress["lessons"], "at": time.time(),
                    "held_apart": HeldApartWord().of(
                        progress.get("shown"), checked["size"], kind=kind, strength=strength,
                        smaller_by=smaller_by, design=_design_of(concept_for(kind))),
                    # Intention (Muse-684, BUILD_LOG 773): the misses at this size, tallied by frame, beside the pass.
                    "misses": StepMisses().of(progress["results"], passed_size, rung, kind=kind,
                                              strength=strength, smaller_by=smaller_by)})
                progress["rung"], progress["streak"] = rung + 1, 0
            elif verdict == SET_ASIDE:
                place = self._set_aside(progress, well, place, rung)
            elif verdict == PASS:
                kind, smaller_by, strength = well.steps.at(place)
                # Intention (Muse-681; BUILD_LOG 770): the full-size pass gets its own held-apart reading too,
                # measured at the pass itself just before the step moves on, the same way as each smaller size
                # (BUILD_LOG 765). A reading beside the pass only: it never holds or undoes the move (no bars).
                self._show(concept_for(kind), well, place, frames, progress)
                progress["steps_passed"].append({"kind": kind, "smaller_by": smaller_by, "strength": strength,
                                                 "lessons": progress["lessons"], "at": time.time(),
                                                 # Intention (BUILD_LOG 954): the size the step passed at — the top that
                                                 # fits this machine, not always 1/1.
                                                 "size": f"1/{size.nominal(rung)}",
                                                 "held_apart": HeldApartWord().of(
                                                     progress.get("shown"), f"1/{size.nominal(rung)}", kind=kind,
                                                     strength=strength, smaller_by=smaller_by,
                                                     design=_design_of(concept_for(kind))),
                                                 # Intention (Muse-684, BUILD_LOG 773): the misses at the passed size, by frame.
                                                 "misses": StepMisses().of(progress["results"], f"1/{size.nominal(rung)}",
                                                                           rung, kind=kind, strength=strength,
                                                                           smaller_by=smaller_by)})
                after = well.steps.after(place)
                # Intention (Andrew, 2026-10-29; BUILD_LOG 903): a pass moves on WITHIN THIS KIND only — the kinds
                # are chosen each turn by worst times front (true_image_choice.py), so the ladder never gates the
                # kinds behind it. A kind that has passed every step keeps its last step (filed as passed) and
                # keeps training: "It should constantly train everything." The turn no longer ends on a pass.
                if after is None or after.kind != place.kind:
                    after = Place(place.kind, place.size, place.strength, 0,
                                  place.passed + [(place.kind, place.size, place.strength)])
                place, progress["streak"], progress["rung"] = after, 0, 0
            # Intention (BUILD_LOG 830): what is learned so far written part-way, so a cut loses at most this much.
            if time.monotonic() - self._saved_at >= CHECKPOINT_SECONDS:
                self._part_way(kept, progress, place)
        # Intention (BUILD_LOG 816): the kinds that passed every step fix the pictures the Eye sees; the head written now.
        self._head.mark_passed(self._passed_kinds(progress, well))
        self._head.save()
        self._choice.keep(progress, place, kept)
        kind, smaller_by, strength = well.steps.at(place)
        out = {"taught": len(taught), "lessons_in_all": progress["lessons"], "kind": kind,
               # Intention (BUILD_LOG 949): how long the readings before teaching took (look-ahead and recheck).
               "read_seconds": self._read_seconds,
               # Intention (BUILD_LOG 953): each read frame's own seconds, size and material, measured in place.
               "read_frames": list((self._look_ahead or {}).get("timed", [])),
               # Intention (BUILD_LOG 956; Muse-856, Codex-247): the rung this turn was taught at and the saved rung it
               # came from (lower when the saved one did not fit this machine, BUILD_LOG 954). "rung" below is the
               # NEXT turn's rung, after any climb or step pass — not what was taught.
               "rung_saved": int(getattr(self, "_rung_saved", 0)), "rung_taught": int(getattr(self, "_rung_taught", 0)),
               # Intention (BUILD_LOG 903): why this kind — each kind's weight this turn, a reading.
               "chosen": {"learner": self._learner, "kind": chosen_kind,
                          "weights": {k: round(float(w), 4) for k, w in self._choice.weights(progress).items()}},
               "smaller_by": smaller_by, "strength": strength, "streak": progress["streak"],
               "steps_passed": len(progress["steps_passed"]), "rung": int(progress.get("rung", 0)),
               "size": taught[-1].get("size", "1/1"),
               "off_shown": round(float(np.mean([t["off_shown"] for t in taught])), 6),
               "off_corrected": round(float(np.mean([t["off_corrected"] for t in taught])), 6),
               "rechecked": rechecked,
               # Intention (BUILD_LOG 901): how many of this turn's lessons the concept's corrected picture was nearer
               # the truth than what it was shown — the turn's own measure of progress (`progress` below).
               "helped": sum(1 for t in taught if t["off_corrected"] < t["off_shown"])}
        # Intention (BUILD_LOG 845, 907; Andrew, 2026-11-01): the lessons this turn was judged on — the streak's own
        # rule — and how many of them the concept helped; `progress` reads these.
        judged = [t for t in taught if not t.get("nothing_to_see") and t.get("head") == "real" and t.get("learned", True)]
        out["judged"] = len(judged)
        out["judged_helped"] = sum(1 for t in judged if t["off_corrected"] < t["off_shown"])
        if progress["shown_at"] < 0 or progress["lessons"] - progress["shown_at"] >= PREVIEW_EVERY:
            out["shown"] = self._show(concept_for(kind), well, place, frames, progress, look_ahead=True)
        out["suspected"] = self._suspected(progress)
        # Intention (Andrew, 2026-10-28: "wiring the dataset generation system to this part of the eye"; "go on and
        # do so"; BUILD_LOG 863): when the step keeps losing, its kind asks the dataset generation system for the
        # pictures it shows best in; they join the sources the lessons take pictures from. Asking never stops a turn.
        from warp2.work.side.picture_needs import PictureNeeds
        needs = PictureNeeds(self.shared.root, self.shared.state)
        topic = needs.due(progress, kind, strength)
        if topic is not None:
            try:
                out["asked_for_pictures"] = needs.ask(progress, kind, topic)
            except Exception as error:  # noqa: BLE001 — a turn's lessons are kept whatever the asking does
                out["asked_for_pictures"] = {"kind": kind, "topic": topic, "error": f"{type(error).__name__}: {error}"}
        if self._after_cut:
            out["after_cut"] = dict(self._after_cut, said=CutTurn.said(self._after_cut))
        # Intention (BUILD_LOG 830): the turn's own last write takes its open mark off — it ended, it was not cut.
        progress.pop("turn_open", None)
        kept.write(progress)
        # Intention (BUILD_LOG 794): what the Eye learned written into the warp's KG, through its own writer.
        from warp2.work.side.eye_facts import TrueImageFacts
        out["facts_written"] = TrueImageFacts().write(getattr(getattr(self.shared, "loop", None), "store", None), progress)
        return out

    @staticmethod
    def _shown_factor(size, well, place, rung: int, frame: np.ndarray, name) -> int:
        """Intention (BUILD_LOG 876): how many times smaller this frame is shown at this rung so the step's error (at
        the strength drawn for this frame) still moves pixels by SHOWS_PX (training_size.TrainingSize.showing)."""
        from projects.behemoth_eye.eye.errors.makers import BY_NAME
        kind, _, strength = well.steps.at(place)
        maker = BY_NAME.get(kind)
        _, high, wide = frame.shape
        if maker is None:
            return size.factor(rung, high, wide)
        drawn = well.steps.drawn(kind, strength, str(name))
        return size.showing(rung, high, wide, lambda f: maker.moves_px(drawn, max(1, high // f), max(1, wide // f)))

    def _part_way(self, kept, progress: dict, place) -> None:
        """Intention (BUILD_LOG 830): the head (the concepts, kept and retrained) and the progress written now, the turn
        still marked open — the head first, so the saved lesson count never runs ahead of what the concepts learned."""
        self._head.save()
        self._choice.keep(progress, place, kept)
        progress["turn_open"]["saved_at"] = time.time()
        kept.write(progress)
        self._saved_at = time.monotonic()

    def _teach(self, concept, lesson, progress: dict, why: str) -> dict:
        """Intention: one lesson taught; what it measured kept with where in the well it came from."""
        teach_from = time.monotonic()
        # Intention (BUILD_LOG 907): the concept learns only when it is the turn's learner; else it is measured only.
        learner = getattr(self, "_learner", None) or lesson.kind
        from warp2.work.side.true_image_choice import KindChoice
        said = concept.teach(lesson, most=MOST_PIXELS, seed=int(progress["lessons"]),
                             learn=KindChoice.concept_learns(learner))
        said["learner"] = str(learner)
        said["seconds"] = {"pair": round(time.monotonic() - teach_from, 3)}
        # Intention (BUILD_LOG 783): a row is filed under its step's strength (what a step's tallies read by); the
        # strength drawn between the steps is kept beside it.
        if getattr(lesson, "step_strength", None) is not None:
            said["strength_drawn"], said["strength"] = said.get("strength"), float(lesson.step_strength)
        progress["lessons"] += 1
        said.update(frame=lesson.frame, kind=lesson.kind, why=why, at=time.time())
        # Intention (BUILD_LOG 810): every frame taught this turn (lesson or recheck), for the look-ahead's join.
        self._taught_names = getattr(self, "_taught_names", set()) | {str(lesson.frame)}
        # Intention (Codex-167, Muse-638; BUILD_LOG 720): which model scored this row and its own step
        # count, written in the same row at scoring time (never joined on later), so a new model's
        # first rows are never read as part of an older model's curve.
        said.update(design=_design_of(concept), steps=int(concept.pair.normal.batches))
        # Intention (Andrew: "we need to be able to sus out more"; BUILD_LOG 714): what
        # the concept left wrong joins the running groups of leftovers — only from a
        # step it already passed (a recheck; BUILD_LOG 719). While it is still learning
        # a step, what it leaves is just that error not learned yet, not a new one.
        if why == "recheck":
            from projects.behemoth_eye.eye.errors.unexplained import Suspects
            suspects = Suspects(progress.get("suspects"))
            suspects.offer(said["leftover"], lesson.kind, lesson.frame)
            progress["suspects"] = suspects.kept()
        # Intention (BUILD_LOG 748): the activation taught with the same lesson — the picture as shown (at the
        # truth's size, so size never gives it away) is the kind, the true picture is not.
        # Intention (BUILD_LOG 816): as the Eye's own concept of the kind in its picture head, taught through the Eye
        # (its is / is-not pair, and the Eye's activation layer, as every concept is).
        head = getattr(self, "_head", None)
        if head is not None:
            activation_from = time.monotonic()
            # Intention (Andrew: "give it the right activations"; BUILD_LOG 821): measured on this lesson before it
            # was taught — did running the pair bring the picture nearer the truth?
            told = head.teach(lesson, helps=bool(said["off_corrected"] < said["off_shown"]),
                              learn=KindChoice.head_learn(learner))
            said["seconds"]["activation"] = round(time.monotonic() - activation_from, 3)
            layer, concept = told["activation"], told["concept"]
            if "reality" in told:
                said["reality"] = told["reality"]
            # Intention (BUILD_LOG 907): each part's row says whether it learned this lesson or only measured it.
            said["activation"] = {"right_shown": bool(layer["right_shown"]), "right_truth": bool(layer["right_truth"]),
                                  "steps": int(layer.get("steps", 1)), "learned": bool(layer.get("learned", True))}
            said["head_concept"] = {"right_shown": bool(concept["right_shown"]),
                                    "right_truth": bool(concept["right_truth"]), "on_shown": concept["on_shown"],
                                    "on_truth": concept["on_truth"], "steps": concept["steps"],
                                    "learned": bool(concept.get("learned", True))}
        # Intention (BUILD_LOG 795): this turn's newest taught truths kept (in memory only) for the true-nought reading.
        if why == "lesson":
            self._taught_truths = (getattr(self, "_taught_truths", []) +
                                   [(lesson.frame, lesson.truth, said.get("off_shown"))])[-NOUGHT_TAUGHT:]
        progress["results"] = (progress["results"] + [said])[-KEEP_RESULTS:]
        return said

    def _fits(self):
        """Intention (BUILD_LOG 954): the judge of which rungs this machine can train at — the turn's own teaching
        time and the lessons the pass bar asks for; no number of its own."""
        return SizeThatFits(self.turn_seconds(), PASS_STREAK)

    def _verdict(self, progress: dict, well, place, rung: int) -> str:
        """Intention (BUILD_LOG 945): pass / set aside / going for the step at this rung, from its kept lesson rows
        since it last came back (progress["set_aside"])."""
        kind, smaller_by, strength = well.steps.at(place)
        since = max((float(r.get("at", 0.0)) for r in progress.get("set_aside", [])
                     if r.get("kind") == kind and r.get("smaller_by") == smaller_by and int(r.get("rung", 0)) == int(rung)
                     and abs(float(r.get("strength", 0.0)) - float(strength)) <= 1e-9), default=0.0)
        beats, lessons = PassEvidence.counted(progress["results"], kind, strength, smaller_by, rung, since)
        return PassEvidence(PASS_STREAK).verdict(beats, lessons)

    def _set_aside(self, progress: dict, well, place, rung: int):
        """Intention (BUILD_LOG 945): the step is written down as set aside — the pair does not help it now — and the
        well moves on within the kind; at the kind's end the kind's oldest set-aside step comes back (round and round,
        each return measured afresh); a kind whose every step is set aside keeps its place. Nothing learned is lost."""
        from projects.behemoth_eye.eye.errors.lesson_well import Place
        kind, smaller_by, strength = well.steps.at(place)
        beats, lessons = PassEvidence.counted(progress["results"], kind, strength, smaller_by, rung)
        progress.setdefault("set_aside", []).append({
            "kind": kind, "smaller_by": smaller_by, "strength": strength, "rung": int(rung), "at": time.time(),
            "beats": int(beats), "lessons": int(lessons), "lessons_in_all": progress["lessons"],
            "place": [place.kind, place.size, place.strength]})
        after = well.steps.after(place)
        if after is None or after.kind != place.kind:
            # Intention: the kind's steps are used up — the oldest set-aside step of this kind, not this one, comes back.
            returns = [r for r in progress["set_aside"] if r.get("kind") == kind
                       and list(r.get("place") or []) != [place.kind, place.size, place.strength]]
            if returns:
                oldest = min(returns, key=lambda r: float(r.get("at", 0.0)))
                k, sz, st = (int(v) for v in oldest["place"])
                after = Place(k, sz, st, 0, place.passed)
            else:
                after = Place(place.kind, place.size, place.strength, 0, place.passed)
        progress["streak"], progress["rung"] = 0, 0
        return after

    @staticmethod
    def _passed_kinds(progress: dict, well) -> list:
        """Intention (BUILD_LOG 816): the kinds whose every step has passed at every size it is shown at."""
        passed = progress.get("steps_passed") or []
        steps = well.steps
        out = []
        for kind in steps.kinds:
            of_kind = {(p.get("smaller_by"), p.get("strength")) for p in passed if p.get("kind") == kind}
            if len(of_kind) >= len(steps.by_kind[kind]) * len(steps.shown_at):
                out.append(kind)
        return out

    def _suspected(self, progress: dict) -> list:
        """Intention: leftovers that keep coming back without shrinking — each told once in the Pictures feed as a suspected new error."""
        from projects.behemoth_eye.eye.errors.unexplained import Suspects
        from warp2.ask.thread import WARP, image_feed
        told = progress.setdefault("suspects_told", [])
        new = []
        for suspect in Suspects(progress.get("suspects")).suspected():
            key = [round(float(v), 3) for v in suspect["signature"]]
            if any(max(abs(a - b) for a, b in zip(key, k)) < 1e-3 for k in told):
                continue
            told.append(key)
            new.append(suspect)
            image_feed(self.shared.state).add(
                WARP, f"Suspected new error: a leftover came back {suspect['seen']} times and is not shrinking "
                      f"(about {suspect['size']} off; with {', '.join(suspect['kinds'])}). Signature: {key}.",
                subject="true image")
        progress.setdefault("suspected", []).extend(new)
        return new

    def _show(self, concept, well, place, frames, progress: dict, look_ahead: bool = False) -> dict:
        """Intention: the frame kept apart, bent at the current step, corrected by the concept, beside the truth, in the Pictures tab.
        `look_ahead` (BUILD_LOG 810): only the turn's end-of-turn preview joins the look-ahead read at the turn's start."""
        from projects.behemoth_eye.eye.errors.error_concept import to_size
        from warp2.ask.media import record_image_catalog
        from warp2.ask.thread import WARP, image_feed
        from projects.behemoth_eye.eye.errors.training_size import TrainingSize
        photo, _, name = frames.held_apart()
        frame = true_frame(photo)
        factor = TrainingSize().factor(int(progress.get("rung", 0)), *frame.shape[1:])
        truth = TrainingSize().truth(frame, int(progress.get("rung", 0)))
        lesson = well.lesson(place, truth, str(name))
        _, high, wide = truth.shape
        shown_big = to_size(lesson.shown, high, wide)
        corrected = concept.correct(lesson.shown, high, wide)
        off_shown = round(float(np.abs(shown_big - truth).mean()), 4)
        off_corrected = round(float(np.abs(corrected - truth).mean()), 4)
        # Intention (BUILD_LOG 735): the same picture measured again with the band no fix can reach left out.
        fixable = FixablePart().mask(lesson.kind, lesson.strength, high, wide)
        off_shown_fixable = FixablePart().off(shown_big, truth, fixable)
        off_corrected_fixable = FixablePart().off(corrected, truth, fixable)
        where = self._home() / "previews" / f"true_image_{progress['lessons']:06d}.png"
        TrueImagePreview().made(shown_big, corrected, truth, where)
        measured = {"lessons": progress["lessons"], "off_shown": off_shown, "off_corrected": off_corrected,
                    "strength": lesson.strength, "smaller_by": lesson.smaller_by, "frame": str(name),
                    "kind": lesson.kind,
                    "size": f"1/{factor}",
                    "off_shown_fixable": off_shown_fixable, "off_corrected_fixable": off_corrected_fixable,
                    "fixable_share": round(float(fixable.mean()), 4),
                    "steps": int(concept.pair.normal.batches), "design": _design_of(concept), "image": str(where)}
        # Intention (Muse-775; BUILD_LOG 884): the head actually measured named on the row, beside what the measured
        # frame's own source says it is, so the scores can be read per head. A record only: nothing is taught or judged by it.
        measured.update(MeasuredHead().of(getattr(self, "_head", None), concept, str(name)))
        # Intention (Muse-781; BUILD_LOG 895): which of the two lens shapes (BUILD_LOG 886) bent this picture, named on the
        # row, so a reader never pools two different inputs as one gain. A record only: nothing is taught or judged by it.
        measured.update(LensShape().of(lesson.kind, lesson.strength))
        # Intention (BUILD_LOG 748): the activation layer's cascade on the same picture — which pairs it runs, each
        # once, looking again until it settles — and how far what it ends with is from the truth.
        activation = getattr(self, "_activation", None)
        if activation is not None:
            ran = activation.cascade(shown_big, {lesson.kind: concept})
            measured["activation"] = {"fired": ran["fired"], "settled": bool(ran["settled"]),
                                      "off_after": round(float(np.abs(ran["picture"] - truth).mean()), 4)}
        # Intention (BUILD_LOG 746): the fixed set of other never-taught frames, measured now, filed beside.
        beside = HeldApartBeside().measured(concept, well, place, frames, int(progress.get("rung", 0)), measured)
        measured["beside"] = beside
        # Intention (Muse-740; BUILD_LOG 848): whether the held-apart judge sees any frame that is faint for this step
        # (under the same quarter mark "nothing to see" uses), and how the step's own faint lessons fared. A reading
        # beside the word, carried onto the pass row — never a bar; if it cannot be read, why is kept instead.
        try:
            from projects.behemoth_eye.eye.errors.faint_held_apart import FaintHeldApart
            measured["faint"] = FaintHeldApart().reading(
                progress.get("results"), {"kind": lesson.kind, "strength": lesson.strength,
                                          "smaller_by": lesson.smaller_by, "rung": int(progress.get("rung", 0))},
                measured, beside)
        except Exception as error:  # a reading only: the check goes on without it
            measured["faint"] = {"error": f"{type(error).__name__}: {error}"}
        # Intention (Muse-743/746; BUILD_LOG 855): the fixed never-taught Blender pictures measured the same way, each
        # frame's own numbers beside their average, flagged faint under the same mark, labelled by source. A reading only.
        if hasattr(frames, "held_apart_blender"):
            try:
                from projects.behemoth_eye.eye.errors.faint_held_apart import FaintHeldApart
                chosen = frames.held_apart_blender(BLENDER_FAINT_FRAMES)
                if chosen:
                    blender = HeldApartBeside().measured(concept, well, place, frames, int(progress.get("rung", 0)),
                                                         measured, chosen=chosen)
                    measured["faint"]["blender"] = FaintHeldApart().of_source(
                        "blender", blender, measured["faint"].get("mark"))
            except Exception as error:  # a reading only: the check goes on without it
                measured.setdefault("faint", {})["blender"] = {"error": f"{type(error).__name__}: {error}"}
        # Intention (Muse-698/701; BUILD_LOG 795): the true-nought reading — the same concept shown frames with no bend,
        # taught-bent frames and never-taught frames side by side. A reading only; one frame that cannot be had is skipped.
        nought, bent = [TrueNought().row(concept, str(name), truth, False, off_shown, activation, lesson.kind)], {
            r["frame"]: r.get("off_shown") for r in beside["frames"] if r.get("had")}
        for photo_b, _, name_b in frames.held_apart_beside(BESIDE_FRAMES):
            if photo_b is not None:
                truth_b = TrainingSize().truth(true_frame(photo_b), int(progress.get("rung", 0)))
                nought.append(TrueNought().row(concept, str(name_b), truth_b, False, bent.get(str(name_b)),
                                               activation, lesson.kind))
        for name_t, truth_t, off_t in getattr(self, "_taught_truths", []):
            nought.append(TrueNought().row(concept, name_t, truth_t, True, off_t, activation, lesson.kind))
        measured["true_nought"] = TrueNought().summed(nought, measured.get("size"))
        if look_ahead:
            held = getattr(self, "_look_ahead", None)
            measured["look_ahead"] = LookAhead().joined(concept, held, getattr(self, "_taught_names", set()))
            if held and held.get("error"):
                measured["look_ahead"]["error"] = held["error"]
            # Intention (Muse-721/724; BUILD_LOG 830): the first finished turn after a cut says the concept had moved.
            if getattr(self, "_after_cut", None):
                measured["look_ahead"]["after_cut"] = dict(self._after_cut)
                measured["look_ahead"]["said"] += "; " + CutTurn.said(self._after_cut)
        progress.setdefault("shown", []).append(measured)
        progress["shown_at"] = progress["lessons"]
        record_image_catalog(self.shared.state, {
            "id": where.stem, "subject": "true image", "image_path": str(where), "kind": "true_image_preview",
            "lessons": progress["lessons"], "off_shown": off_shown, "off_corrected": off_corrected, "time": time.time()})
        image_feed(self.shared.state).add(
            WARP, f"True image after {progress['lessons']} lessons ({lesson.kind} {lesson.strength:+g}, shown "
                  f"1/{lesson.smaller_by} size, taught at 1/{factor} of the frame): shown | the Eye's correction | the truth. Shown is off by "
                  f"{off_shown}; corrected is off by {off_corrected}. On the {fixable.mean():.0%} of the truth "
                  f"the shown picture holds: shown {off_shown_fixable}, corrected {off_corrected_fixable}. "
                  f"Beside it ({', '.join(beside['averaged_over']) or 'none had'}): "
                  + (f"shown {beside['avg_off_shown']}, corrected {beside['avg_off_corrected']} on average; "
                     if 'avg_off_shown' in beside else "") + f"{beside['said']}."
                  + (f" Activation: ran {', '.join(measured['activation']['fired']) or 'nothing'}, off by "
                     f"{measured['activation']['off_after']} after." if "activation" in measured else "")
                  + f" True nought: {measured['true_nought']['said']}.",
            image=str(where), subject="true image")
        return measured
