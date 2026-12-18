# WARP3/projects/behemoth_eye/eye/warp_pictures.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/warp_pictures.py
#  Used by   : warp2/ask/media.py (get_or_load_eye_model), warp2/ask/visual.py
#              (through media), warp2/ask/picture_round.py (train_example with
#              side=False, then teach_side), projects/centering_image/experiment.py;
#              eye/tests.
#  Uses      : eye/warp_eye.py (WarpEye), eye/painter.py (through WarpEye;
#              looks_by_level for how many looks a lesson teaches),
#              eye/whole_lessons.py (a picture taught as its subject, its made
#              pieces and as not every other subject, weighed by mistake),
#              eye/concept_blocks.py (a round's pictures as weighted blocks),
#              eye/picture_codes.py (each picture's own code beside the words),
#              eye/augment.py (pictures made again for the concept blocks),
#              heads (PictureReader), pairs/pop_pair.py (a held painter put
#              back); numpy, torch, PIL; (stdlib) io, json, os, pathlib, time.
#              eye/picture_files.py (is_there, bytes_of, digest_of - asked of the
#              warp's small form; BUILD_LOG 1596c);
#  Description:
#    Pictures through the WARP's one Eye, in place of the stand-in picture
#    pairs, answering every call the WARP makes of an image model:
#      * a subject is a concept of the Eye by its own name ("cat"), so it is
#        the same concept whichever head it came in by;
#      * a picture taught is read by the picture head at its own size, taught
#        to the subject's concept (is, or is not), kept for the subject's
#        tensegrity round, and taught to the painter;
#      * a picture of its subject is also taught through pictures made from
#        it and as not every other subject, each part weighed by how wrong
#        the Eye is on it; picture concepts read through one running scale
#        and weigh "is" and "is not" the same (build log 243); a round's
#        pictures are also taught as one weighted block per subject (250);
#      * the painter is taught a round's pictures together, each under its
#        own subject (Painter.learn_many, build log 252);
#      * drawing is the painter's: coarse to fine by looks; the finished
#        picture is read back by the subject's concept, so whoever looks can
#        see how sure the Eye is;
#      * the painter is always taught with what it is asked to draw by (the
#        master's answer for the words), and how far its drawings are from
#        the subject's pictures can be measured, held and put back, so a
#        round that made drawing worse can be undone;
#      * any size: a picture asked for at a size is drawn at exactly that
#        size, and taught and measured at it (Andrew, 2026-10-03);
#      * the painter is the pop pair (Andrew, 2026-10-05: "it should just be
#        the pair and the master"); what draws is a copy of the best drawing
#        so far, kept apart while the painter goes on learning (build log 242).
#  User intention (Andrew, 2026-09-19): "get the eye in place of the pop
#    network in all places"; pictures drawn "coarse to fine by looks".
# ============================================================================
"""Pictures through the WARP's Eye."""
from __future__ import annotations

import io
import hashlib
import json
import os
import time
from pathlib import Path

import numpy as np
import torch

from . import picture_files
from .painter import looks_by_level
from .picture_codes import drawn_from, with_code
from .whole_lessons import whole_lesson
from .warp_eye import EVERYTHING, WarpEye
import logging

DRAWN = 64
SHOWN = 256
PICTURES = "pictures"
# The painter shares one network over canvas looks. Keep a small ladder of
# sizes so a model does not learn only the 64px default, while the adaptive
# batch limiter still controls the memory cost of the larger rungs.
SIZE_SWEEP = (32, 48, 64, 96, 128)

# Intention (Andrew, 2026-10-03: "it should be training on pictures at full
# resolution and color"; 2026-10-25: "it should be being trained with full
# size color pictures"; BUILD_LOG 640): a painter lesson's picture is the file
# at its own full size and every colour — never shrunk. The size a picture is
# DRAWN and measured at is still the one asked for (or scheduled).
FULL = -1

# Intention (BUILD_LOG 640, measured on the VM): full-size painter lessons
# taught together cost about half a gigabyte per 768x576 picture, so a
# round's ~50 at once would run the machine out of memory. They are taught in
# groups of at most this many pixels (two such pictures), one group after
# another — still full size, never shrunk.
GROUP_PIXELS = 900_000


class FrozenRead:
    """The frozen evaluation snapshots this process actually read (or made), each by digest and path.

    Intention (2026-11-23, BUILD_LOG 2204, Codex 574 via Muse 2232): a practice receipt names the frozen snapshot
    it really read - its sha256 and the path in this state folder - so a test passing (2202) and a live round
    recovering are told apart. Only snapshots whose bytes were checked against their digest are listed.
    """

    def __init__(self) -> None:
        """Intention: nothing read yet in this process."""
        self.items: list = []

    def add(self, subject, digest, path, how: str) -> None:
        """Intention: one snapshot, checked by its bytes, as read ("read") or written new ("made"); each once."""
        item = {"subject": str(subject), "digest": str(digest), "path": str(path), "how": how}
        if item not in self.items:
            self.items.append(item)

    def taken(self) -> list:
        """Intention: what was read since the last call, handed to the receipt, and the list started again."""
        items, self.items = self.items, []
        return items


FROZEN_READ = FrozenRead()


class EyePictures:
    """The image model the WARP calls, built on its one Eye."""

    model_id = "picture-eye-v1"

    def __init__(self, state_dir, longest: int = DRAWN, device: str = "") -> None:
        """Intention: the one Eye for this state folder."""
        self.state = Path(state_dir)
        self.warp = WarpEye.for_state(self.state, device)
        self.longest = int(longest)
        self.updates = 0
        self.seen: dict = {}
        self.frozen_eval: dict[str, list[str]] = {}
        self.size_trials: dict[str, int] = {}
        self.size_errors: dict[str, float] = {}
        self._last_training_size = 0
        self._organic_scheduler = None
        self._taxonomy = None
        self._balancer = None

    @property
    def taxonomy(self):
        """Intention: reuse the subject taxonomy, loading its saved record only when needed."""
        if getattr(self, "_taxonomy", None) is None:
            from .taxonomy import ConceptTaxonomy
            self._taxonomy = ConceptTaxonomy(getattr(self, "state", None))
        return self._taxonomy

    @property
    def balancer(self):
        """Intention: reuse the measured concept-ability balancer for the current state."""
        if getattr(self, "_balancer", None) is None:
            from .taxonomy import AbilityBalancer
            self._balancer = AbilityBalancer.current(getattr(self, "state", None))
        return self._balancer

    @property
    def eye(self):
        """Intention: the one Eye."""
        return self.warp.eye

    @staticmethod
    def subject_of(tag) -> str:
        """Intention: the subject a formed tag names, lowered and trimmed."""
        name = (tag or {}).get("name") if isinstance(tag, dict) else tag
        return " ".join(str(name or "").lower().split()) or "unnamed"

    def _concept(self, subject: str) -> str:
        """Intention: the subject's concept, defined the first time — a subject named by the WARP's requests."""
        if subject not in self.eye.concepts.pairs:
            self.eye.define(subject, f"pictures of {subject}", "the WARP's picture requests")
        # Intention (build log 243): a picture concept reads through the shared
        # picture scale and weighs its "is" and "is not" lessons the same.
        self.eye.concepts.measured(subject)
        parts = self.warp.parts.setdefault(PICTURES, {"classes": [], "kind": "image"})
        if subject not in parts["classes"]:
            parts["classes"].append(subject)
        return subject

    def _drawn_taken(self, pixels):
        """A drawing (rows, columns, 3 bytes) as the Eye takes it, to read how sure the subject's concept is.

        Intention (BUILD_LOG 3036): the warp's Eye refuses the raw picture head (Andrew 2026-12-03: the Eye must
        "TAKE IN AND GIVE DEHYDRATED FORMS"), so every drawing ended in "a piece of 'picture' is refused" AFTER it
        was drawn and its draw lesson given - the practice count was never kept and the same subject was drawn
        again and again. The drawing is read as its exact change form then, as a photo is (depth_lessons.take_photo).
        """
        from .heads import Metadata, Origin
        origin = Origin(maker="the Eye itself", how="generated")
        if "picture" not in getattr(self.eye.heads, "refused", ()):
            return self.eye.heads.take("picture", np.asarray(pixels).transpose(2, 0, 1).copy(),
                                       Metadata("picture", origin=origin))
        from .heads.picture_changes_reader import PICTURE_CHANGES
        from .made_of.picture_changes import PictureForm
        form = PictureForm.write(np.asarray(pixels, dtype=np.uint8))
        return self.eye.heads.take(PICTURE_CHANGES, *self.eye.heads.readers[PICTURE_CHANGES].read(form, origin))

    def _drawn_reading(self, subject: str, pixels) -> dict:
        """How sure the subject's concept is of a drawing already made and saved.

        Intention (BUILD_LOG 3042): a drawing whose change form is not smaller than its pixels is not a dehydrated
        form, and the Eye must not be given it (Andrew 2026-12-03: "TAKE IN AND GIVE DEHYDRATED FORMS"; the size
        guard stays). Before this, that refusal ended the whole practice step AFTER the drawing was drawn, saved
        and its draw lesson given, so the practice count was never kept (Codex audit 1021). Now the reading alone
        is left out, by name, and the drawing step finishes.
        """
        from .made_of.size_check import NotSmallerThanRaw
        try:
            taken = self._drawn_taken(pixels)
        except NotSmallerThanRaw as refused:
            return {"not read": f"{type(refused).__name__}: {refused}"}
        strength = self.eye.readings(taken, [subject])[0][subject]
        return {subject: (strength + 1.0) / 2.0, f"not {subject}": (1.0 - strength) / 2.0}

    def _picture(self, path, longest: int = 0) -> tuple:
        """Intention: a picture file as the picture head reads it, and as 0..1 RGB for the painter."""
        from PIL import Image
        data, meta = self.eye.heads.readers["picture"].read(path)
        with _open_picture(path) as image:
            rgb = np.asarray(image.convert("RGB").resize(self._drawn(image.size, longest)), dtype=np.float64) / 255.0
        return self.eye.heads.take("picture", data, meta), rgb.transpose(2, 0, 1)

    def _paint_lesson(self, subject: str, rgb, **lesson) -> None:
        """Intention: one painter lesson, given to the pop pair painter."""
        for painter in self.warp.painters.values():
            painter.learn(subject, rgb, most=self.most_looks(), **lesson)

    def _paint_many(self, items: list) -> None:
        """Intention: many painter lessons taught together (Painter.learn_many) to the pop pair painter."""
        if not items:
            return
        from .painter_training import balanced
        items = balanced(items)
        for group in _groups_by_pixels(items, GROUP_PIXELS):
            for painter in self.warp.painters.values():
                painter.learn_many(group, most=self.most_looks())

    def most_looks(self) -> int:
        """How many looks of one level a lesson teaches: as many as the finest level has at the model's own size.

        Intention (Andrew, 2026-10-03: "it should be able to make images of
        any size requested"): a picture taught at a large size has levels of
        thousands of looks; each lesson teaches an even spread this many of a
        level's looks (all of a smaller level), so a lesson costs about what
        one at the model's own size does, whatever size it is taught at
        (eye/painter.py _lessons). At the model's own size nothing is left out.
        """
        side = max(1, int(self.longest))
        return len(looks_by_level((side, side))[-1])

    def _next_training_size(self, requested: int = 0, round_no: int = 0) -> int:
        """Choose the next canvas rung, respecting an explicitly requested size or using organic multi-scale scheduling."""
        if requested:
            return int(requested)
        if getattr(self, "longest", DRAWN) != DRAWN:
            return int(self.longest)
        trials = getattr(self, "size_trials", {})
        errors = getattr(self, "size_errors", {})
        missing = [s for s in SIZE_SWEEP if str(s) not in trials]
        if missing:
            return int(min(missing))
        # Directly following initial sweep, return the rung with highest error (preserves baseline check)
        if sum(trials.values()) == len(SIZE_SWEEP):
            return int(max(SIZE_SWEEP, key=lambda s: errors.get(str(s), 0.0)))

        from .organic_scale import OrganicScaleScheduler
        scheduler = getattr(self, "_organic_scheduler", None)
        if scheduler is None:
            scheduler = OrganicScaleScheduler()
            self._organic_scheduler = scheduler

        health = None
        try:
            from .reactive_policy import ReactivePolicy
            policy = ReactivePolicy.current()
            health = getattr(policy, "last_health", None)
        except Exception as exc:
            logging.getLogger(__name__).warning("EyePictures._next_training_size: %s: %s", type(exc).__name__, exc)

        step = round_no if round_no > 0 else sum(trials.values())
        allow_extended = bool(round_no > 0)
        # User intention (Andrew, 2026-10-05):
        # "and have it go all the way up to normal resolutions."
        # Progressively allow scaling up through normal resolutions (192, 224, 256, 320, 384, 448, 512)
        allow_normal = bool(round_no >= 3 or sum(trials.values()) >= 10)
        return scheduler.choose_size(
            trials=trials,
            errors=errors,
            step=step,
            health=health,
            allow_extended=allow_extended,
            allow_normal=allow_normal,
        )

    def prepare_practice(self, paths, round_no=0, longest=0, subject="") -> dict:
        """Pin this round's canvas, rotating validation, and never-trained corpus."""
        from .painter_training import frozen_paths, validation_paths
        side = self._next_training_size(longest, round_no=round_no)
        self._last_training_size = side
        subject = self.subject_of(subject) if subject else "unnamed"
        known = [path for values in self.seen.values() for path in values]
        frozen = self.frozen_eval.get(subject)
        if frozen is None:
            sources = frozen_paths(paths, known)
            frozen = []
            if sources:
                from warp2.util import atomic_write_bytes
                root = self.state / "transactions" / "painter-eval"
                for source in sources:
                    # Intention (BUILD_LOG 1596c): the picture's own bytes, asked of the small form.
                    raw = picture_files.bytes_of(source)
                    if raw is None:
                        raise ValueError(f"frozen painter evaluation picture is not there: {source}")
                    digest = hashlib.sha256(raw).hexdigest()
                    snapshot = root / f"{digest}.image"
                    if snapshot.exists():
                        if hashlib.sha256(snapshot.read_bytes()).hexdigest() != digest:
                            raise ValueError(f"frozen painter evaluation snapshot is corrupt: {snapshot}")
                    else:
                        atomic_write_bytes(snapshot, raw)
                    frozen.append(str(snapshot))
                    FROZEN_READ.add(subject, digest, snapshot, "made")
                self.frozen_eval[subject] = frozen
        else:
            # The checkpoint stores private content-addressed snapshots. Never
            # replace a missing or damaged member with new content silently.
            for snapshot in frozen:
                file = Path(snapshot)
                expected = file.stem
                if not file.is_file() or hashlib.sha256(file.read_bytes()).hexdigest() != expected:
                    raise ValueError(f"frozen painter evaluation snapshot is missing or corrupt: {file}")
                FROZEN_READ.add(subject, expected, file, "read")
        frozen_digests = {Path(path).stem for path in frozen}
        available = [path for path in paths
                     if picture_files.digest_of(path) not in (frozen_digests | {None})]
        return {"training_size": side,
                "validation_paths": validation_paths(available, round_no),
                "frozen_paths": list(frozen)}

    def record_size_error(self, size: int, error) -> None:
        """One observation per completed round; measurements alone never advance training."""
        if error is None or not np.isfinite(error):
            return
        key = str(int(size))
        self.size_trials[key] = int(self.size_trials.get(key, 0)) + 1
        old = self.size_errors.get(key)
        self.size_errors[key] = float(error) if old is None else round(0.7 * old + 0.3 * error, 6)

    def _drawn(self, size: tuple, longest: int = 0) -> tuple:
        """Intention: a picture's size scaled so its longest side is the drawing size (for the painter only)."""
        wide, high = size
        if int(longest) == FULL:
            return int(wide), int(high)
        limit = longest or self.longest
        scale = limit / max(wide, high)
        return max(1, round(wide * scale)), max(1, round(high * scale))

    def _prompt_piece(self, tag, subject: str):
        """Intention: the words a picture is asked for by, as the Eye reads words — the same piece when learning and when drawing."""
        from .heads import Origin
        from .heads.web import WEB
        from .heads import words_as_trees
        tag_name = tag.get("name", subject) if isinstance(tag, dict) else str(tag or subject)
        held, said = [], []
        if isinstance(tag, dict):
            for k in ("parts", "tags", "concept_tags", "description", "details"):
                v = tag.get(k)
                if isinstance(v, list):
                    held.extend(str(item) for item in v if item)
                elif isinstance(v, str) and v.strip():
                    said.append(v.strip())
        if WEB in self.eye.heads.readers:
            # Intention (Andrew, 2026-11-13: "everything should run from dehydrated forms"; BUILD_LOG 1601c): THE WORDS
            # A PICTURE IS ASKED BY REACH THE EYE AS A TAG, NOT AS A LINE OF TEXT. The tag was flattened to one string
            # ("cat whiskers fur a small animal") and read as text - each word a token of kind "word". It is now
            # handed over as what it is: the tag, holding its parts as tags, and what is said of it as a tag tree
            # (heads/words_as_trees.py) - the door every other formed tag in the warp comes through (BUILD_LOG 1598c).
            # The same piece when learning and when drawing, as before; what was learned from the text form of a
            # prompt is learned again from this one as the lessons go on.
            formed = [{"name": tag_name, "weight": 1.0, "says": " ".join(dict.fromkeys(said)),
                       "holds": [{"name": name, "weight": 1.0, "holds": []}
                                 for name in dict.fromkeys(held) if name != tag_name]}]
            data, meta = self.eye.heads.readers[WEB].read(
                words_as_trees.tree_formed(formed), origin=Origin(maker="the WARP", how="prompt"))
            return self.eye.heads.take(WEB, data, meta)
        prompt_text = " ".join(dict.fromkeys([tag_name, *held, *said]))
        data, meta = self.eye.heads.readers["text"].read(
            prompt_text.encode("utf-8"), origin=Origin(maker="the WARP", how="prompt"))
        return self.eye.heads.take("text", data, meta)

    @staticmethod
    def _subject_tag(subject: str, taken, strength: float = 1.0, by: str = "subject") -> tuple:
        """Intention: name the whole data side in its own point units, for pictures and words alike."""
        size = tuple(int(n) for n in taken.data.shape[1:])
        center = tuple((n - 1) / 2.0 for n in size)
        return (subject, "data", center, tuple(float(n) for n in size), float(strength), by)

    def _see_words(self, tag, subject: str):
        """Intention: the Eye looks at the words (quietly — nothing is made), with the subject named on them."""
        prompt = self._prompt_piece(tag, subject)
        # Intention (2026-11-07): seen WITH the subject, or the error is raised - it used to retry without the subject
        # tag on any error, which is the wrong lesson answered quietly.
        return self.eye.see(prompt, quiet=True, person_tags=[self._subject_tag(subject, prompt)])

    def _asked_by(self, tag, subject: str, concept_scores: dict) -> dict:
        """The words this picture would be asked by: its tag, with the picture's own concepts as its parts.

        Intention (2026-10-09, fix 4.2): the painter must listen to what it is
        asked. It was taught every picture of a subject under the words of the
        subject alone, so "cat, pointy ears" and "cat, round ears" asked for
        the same thing it had learned — and drew identical pixels once its
        refinement passes rose to two. Each picture is now taught under the
        words that name what is in it (its concepts scored over 0.25, as they
        are taught), the same words a person asks by.
        """
        shaped = dict(tag) if isinstance(tag, dict) else {"name": str(tag or subject)}
        own = [self._concept(c) for c, score in (concept_scores or {}).items() if float(score) > 0.25]
        parts = list(shaped.get("parts") or []) + [c for c in own if c != subject]
        if parts:
            shaped["parts"] = list(dict.fromkeys(parts))
        return shaped

    def _draw_condition(self, tag, subject: str):
        """The master's answer for the words a picture is asked by — what the painter is given when it draws.

        Intention (2026-10-02, Andrew: "we need to make sure that everything
        does steady improvements"): the painter was taught with the master's
        answer for the PICTURE and then asked to draw with its answer for the
        WORDS, which it had never been given — measured on the live painter
        2026-10-02, a drawing asked that way was flat grey (spread 0.02 of
        the range). It is now taught with the answer it will be asked with.
        An error seeing the words is raised (2026-11-07): the caller used to fall back to the picture's own code,
        which is the flat-grey drawing this method exists to prevent.
        """
        return self._see_words(tag, subject).master.detach().cpu().numpy()

    def _master_learns_the_words(self, tag, subject: str, picture_seen, weight: float) -> dict:
        """The master learns the picture's conclusion, from the picture AND from the words.

        Intention (Andrew, 2026-10-01): the master "should train and work on
        the problem as well". The target is the Eye's own conclusion for the
        picture (`pooled_conclusion`: every tag by name, the subject among
        them), the same target `training/stages.teach_master` uses — so a cat
        picture and the word "cat" are taught to land in the same place, and
        a tree somewhere else. Measured 2026-10-01 before this: the master's
        answer was the SAME vector for every picture and every word (cosine
        1.0), so the draw action had nothing to tell subjects apart by.
        """
        from .training.stages import pooled_conclusion
        words = self._see_words(tag, subject)
        wanted = pooled_conclusion(picture_seen).detach().float().reshape(1, -1)
        inputs = torch.stack([picture_seen.master_input.detach().reshape(-1).float(),
                              words.master_input.detach().reshape(-1).float()])
        practice = self.warp.master_practice
        # Intention (2026-10-09, fix 4.4, check C4): a row the practice keeps
        # as a check row is never taught — not here, not in practice — so the
        # master's measure is on rows it never learned.
        taught = [i for i in range(2) if not practice.add(inputs[i], wanted[0], subject)]
        if not taught:
            return {"held back": 2}
        weights = torch.full((len(taught),), max(0.0, float(weight)))
        return self.eye.master.learn(inputs[taught], wanted.repeat(len(taught), 1), weights,
                                     holdable=[False] * len(taught))

    def train_example(self, example, weight: float = 1.0, longest: int = 0, side: bool = True,
                      paint: bool = True, whole: bool | None = None) -> dict:
        """Teach one picture to its subject.

        Intention: a score above nought teaches it as the subject (and
        teaches the painter the picture); nought or below (a picture the
        person turned down) as not the subject. The weight is how many
        trains it stands for. It is kept for the subject's tensegrity round.
        With `side` False the picture's other concepts are not taught here
        but handed back in "side" (concept, weight), heaviest first, to be
        taught one at a time with `teach_side` (warp2/ask/picture_round.py
        does this in its own short parts). With `paint` False the painter is
        not taught here: the picture is handed back in "paint later" (path,
        weight, gap) for `practice(fresh=...)` to teach after the master has
        practised. With `whole` False the picture is taught only to its
        subject, without its random pictures and "not" lessons — for a caller
        that teaches them as a block (EyePictures.block_lesson, build log 252).
        """
        path = (example or {}).get("image_path")
        if not path or not picture_files.is_there(path):
            return {"trained": 0, "why": "nothing to read in this example"}
        if whole is None:
            if "whole" in (example or {}):
                whole = bool(example["whole"])
            elif (example or {}).get("kind") == "reference":
                whole = False
            else:
                whole = True
        subject = self._concept(self.subject_of((example or {}).get("tag")))
        yes = float((example or {}).get("score", 1.0)) > 0.0
        weight = max(0.0, float(weight))
        if weight <= 0.0:
            return {"trained": 0, "why": "a weight of nought teaches nothing"}
        # Intention (2026-10-02): HOW LONG EACH STEP TOOK comes back with the
        # result, so a slow teach says where its time went instead of being
        # guessed at (a guess at the painter's passes was wrong by 40 times).
        took, clock = {}, time.monotonic()

        def lap(step: str) -> None:
            """Intention: record the elapsed host time of the named teaching stage."""
            nonlocal clock
            now = time.monotonic()
            took[step] = round(took.get(step, 0.0) + now - clock, 2)
            clock = now

        taken, rgb = self._picture(path, FULL)
        lap("read")
        # Train primary subject. Intention (Andrew, 2026-10-03: "It should use
        # everything for training", "add randomly generated images", "weight
        # the negative and random"; measured, build log 243): a picture that
        # is its subject is also taught through pictures made from it (a void
        # and a near miss as not it) and as not every other subject the Eye
        # draws, each part at the weight times how wrong the Eye is on it.
        if yes and whole:
            whole_lesson(self.eye, subject, taken, weight, [o for o in self.seen if o != subject])
        elif yes:
            self.eye.teach(subject, taken, True, rate=weight)
        else:
            self.eye.teach(subject, taken, yes, rate=weight)
        lap("teach")
        self.warp.keep(PICTURES, taken.data, "picture", subject if yes else f"not {subject}", weight)
        self.warp.keep(f"{EVERYTHING}: picture", taken.data, "picture",
                       f"{PICTURES}: {subject}" if yes else f"{PICTURES}: not {subject}", weight)
        # Taxonomy is demand-driven.  An ordinary positive example must not
        # instantiate every possible subtype/part network: doing that turned
        # one cat into dozens of pending lessons and repeatedly widened the
        # Eye.  Explicit concept_scores below are the evidence boundary.
        balancer = getattr(self, "balancer", None)

        # Train all detected concepts with their confidence scores and dataset attachments
        concept_scores = dict((example or {}).get("concept_scores") or {})
        attached_datasets = (example or {}).get("attached_datasets") or []
        preemptive_concepts = (example or {}).get("preemptive_concepts") or []

        all_tags = (example or {}).get("tags") or []
        asked = self._asked_by((example or {}).get("tag") or subject, subject, concept_scores)
        # Intention (2026-10-09, fix 4.2): a tag that names one of the
        # subject's known kinds or parts is evidence for that concept, at the
        # example's own score — it gets its network and is taught below.
        if yes:
            for named in self.taxonomy.named_in(subject, [t for t in all_tags if isinstance(t, str)]):
                concept_scores.setdefault(named, float((example or {}).get("score", 1.0)))
        # A name merely appearing as a substring of another label is not
        # evidence for a taxonomy node (``pointy_ears`` must not silently
        # create ``cat ears``).  Dataset adapters or readers promote a
        # taxonomy concept by supplying it in concept_scores with confidence.
        # A negative subject example is likewise not evidence about every possible
        # subtype or anatomical part.  Contrastive secondary lessons are
        # accepted only when the caller supplies them explicitly.

        # Collect tags from example to attach as person_tags for eye.see
        person_tags = [self._subject_tag(subject, taken)]
        # Intention (2026-10-04, review): a tag on a picture is a name the Eye
        # sees on it; a concept pair is made only for a concept that is taught
        # (score over 0.25, below). Making one for every word made about 350
        # full pairs on the graphics card, most never taught.
        for t in all_tags:
            if isinstance(t, str) and t.strip():
                person_tags.append(self._subject_tag(self.eye.named(t), taken, by="example_tag"))
        for c_name, c_score in concept_scores.items():
            if float(c_score) > 0.25:
                clean_c = self._concept(c_name)
                person_tags.append(self._subject_tag(clean_c, taken, float(c_score), "concept_score"))

        # Intention: the painter lesson left for later (paint=False), if any.
        later = None
        if yes:
            lap("other")
            seen = self.eye.see(taken, quiet=True, person_tags=person_tags)
            lap("see")
            subject_gap = (example or {}).get("gap")
            if subject_gap is None:
                last_score = (example or {}).get("last_score")
                if last_score is not None:
                    sc = float(last_score)
                    if not 0.0 <= sc <= 1.0:
                        # Intention (2026-11-07): a score is a share; one outside 0..1 is not a share and is refused, not
                        # guessed to be a percent.
                        raise ValueError(f"last_score {sc!r} is not a share (0..1) for {self.subject_of((example or {}).get('tag'))!r}")
                    subject_gap = 1.0 - sc
            if paint:
                cond = self._draw_condition(asked, subject)
                # Intention (2026-10-04): with the picture's own code (eye/picture_codes.py).
                self._paint_lesson(subject, rgb, rate=weight, conditioning=with_code(cond, path), gap=subject_gap)
            else:
                later = [str(path), weight, subject_gap]
            lap("paint")
            self._master_learns_the_words(asked, subject, seen, weight)
            lap("master")
            kept = self.seen.setdefault(subject, [])
            if str(path) not in kept:
                kept.append(str(path))

        pool_to_equalize = [self._concept(c_name) for c_name, c_score in concept_scores.items() if float(c_score) > 0.25]
        equal_mults = balancer.equalize_weights(pool_to_equalize) if balancer else {}

        pending = []
        for c_name, c_score in concept_scores.items():
            if float(c_score) > 0.25:
                clean_c = self._concept(c_name)
                eq_mult = float(equal_mults.get(clean_c, 1.0))
                effective_weight = weight * float(c_score) * eq_mult
                pending.append((clean_c, effective_weight, float(c_score)))
                if balancer:
                    balancer.record_ability(clean_c, float(c_score))
        pending = [(c, w, score) for c, w, score in pending if c != subject]
        trained_secondary = []
        if side:
            ready = self.eye.lesson(taken) if pending else None
            for clean_c, c_weight, c_score in pending:
                self._teach_side_on(taken, clean_c, c_weight, ready)
                trained_secondary.append({"concept": clean_c, "confidence": c_score, "weight": round(c_weight, 4)})
            lap("side")

        self.updates += 1
        if self.updates % 25 == 0:
            try:
                from warp2.work.gpu_cache import release
                release()
            except Exception:  # Intention: freeing GPU memory is a best-effort tidy-up; it runs again in 25 updates and the eye works without warp2.
                pass
        return {
            "trained": 1,
            "paint later": later,
            "subject": subject,
            "weight": weight,
            "trained_secondary": trained_secondary,
            "seconds": took,
            "side": [] if side else [(c, round(w, 6)) for c, w, _ in sorted(pending, key=lambda item: -item[1])],
            "attached_datasets": attached_datasets,
            "preemptive_concepts": preemptive_concepts,
            "concept_scores": concept_scores,
        }

    def block_lesson(self, pictures: dict, longest: int = 0, kin: dict | None = None) -> list:
        """Each subject's concept taught a weighted block of the round's pictures; what each block did.

        Intention (Andrew, 2026-10-03: "Then lets get it all in"; measured,
        build log 250): `pictures` is {subject: [paths]} — the round's
        pictures by their label. For each subject the block is its own
        pictures as what it is, every other subject's pictures in the round
        and three random pictures made from each of its own as what it is
        not; taught together, each weighted by its mistake, until the mistake
        stops falling (eye/concept_blocks.py). Every picture is read once.
        """
        from .concept_blocks import fitted_block
        from .random_pictures import random_pieces
        read = {}
        for paths in pictures.values():
            for path in paths:
                if path not in read and path and picture_files.is_there(path):
                    read[path] = self.eye.lesson(self._picture(path, longest)[0])
        # Intention (Andrew, 2026-10-04: "we need augmentation for the
        # training. The standard size change with background and rotation and
        # problaly a resolution varance as well"): each picture also made once
        # again a little differently (eye/augment.py), taught with its
        # picture's label. Measured that day (8 subjects, 6 rounds, 4 seeds):
        # held-out cat 0.69 -> 0.76 on average, better on all 4 seeds; mean
        # over subjects 0.604 -> 0.622. Not given to the painter: there the
        # drawing came out further from its pictures (0.0075 -> 0.0123).
        rng = np.random.default_rng(int(self.updates))
        copies = {path: self.eye.lesson(self._made_copy(path, longest, rng)) for path in read}
        done = []
        for subject, paths in pictures.items():
            mine = [p for p in paths if p in read]
            if not mine:
                continue
            name = self._concept(subject)
            block = [(read[p], True) for p in mine] + [(copies[p], True) for p in mine]
            # Intention (BUILD_LOG 637): `kin` names labels that are never this
            # one's "is not" — a subject and its sub-concepts (an abyssinian is
            # a cat; a cat picture holds its ears).
            near = set((kin or {}).get(subject, ())) | {subject}
            block += [(read[p], False) for other, ps in pictures.items() if other not in near for p in ps if p in read]
            block += [(copies[p], False) for other, ps in pictures.items() if other not in near for p in ps if p in read]
            for p in mine:
                taken = self._picture(p, longest)[0]
                block += [(self.eye.lesson(piece), False) for piece in random_pieces(self.eye, taken)]
            done.append(fitted_block(self.eye, name, block))
        try:
            from warp2.work.gpu_cache import release
            release()
        except Exception:  # Intention: freeing GPU memory is a best-effort tidy-up after the blocks are fitted; the eye works without warp2.
            pass
        return done

    def _made_copy(self, path, longest: int, rng):
        """A picture made again a little differently (eye/augment.py), as the picture head reads it.

        Intention (2026-10-04): made from the picture at the size it is
        taught at, and read the way a drawn picture is read (as `generate`
        reads its own), so the copy is seen like any picture.
        """
        from .augment import made
        from .heads import Metadata, Origin
        _, rgb = self._picture(path, longest)
        copy, how = made(rgb.transpose(1, 2, 0), rng)
        pixels = (np.clip(copy, 0, 1) * 255).astype("uint8")
        return self.eye.heads.take("picture", pixels.transpose(2, 0, 1).copy(),
                                   Metadata("picture", origin=Origin(maker="the Eye itself", how=f"made again {how}")))

    def _teach_side_on(self, taken, concept: str, weight: float, ready: dict | None = None) -> None:
        """Intention: one of a picture's other concepts taught on it, and kept for that concept's rounds; `ready` is the picture's one reading (Eye.lesson), shared by all its concepts."""
        self.eye.teach(concept, taken, True, rate=weight, ready=ready)
        self.warp.keep(PICTURES, taken.data, "picture", concept, weight)
        self.warp.keep(f"{EVERYTHING}: picture", taken.data, "picture", f"{PICTURES}: {concept}", weight)

    def teach_side(self, path: str, concept: str, weight: float, longest: int = 0) -> dict:
        """Teach one of a picture's other concepts on it — the work `train_example(side=False)` handed back.

        Intention: the picture is read once — opened, and looked at by the Eye
        once (Andrew, 2026-10-02: "one would be enough") — and held only
        while the same picture is asked for again (the side concepts of one
        picture come one after another); a new picture replaces it, so
        nothing old piles up.
        """
        if not path or not picture_files.is_there(path):
            return {"trained": 0, "why": "nothing to read in this example"}
        key = (str(path), int(longest))
        if getattr(self, "_side_picture", (None,))[0] != key:
            taken = self._picture(path, longest)[0]
            self._side_picture = (key, taken, self.eye.lesson(taken))
        _, taken, ready = self._side_picture
        self._teach_side_on(taken, self._concept(concept), max(0.0, float(weight)), ready)
        return {"trained": 1, "concept": concept}

    def practice(self, subject: str = "", seconds: float = 0.0, longest: int = 0, fresh=None,
                 validation=None, frozen=None, sources=None, round_no: int = 0) -> dict:
        """The master practises everything it was taught, then the draw action goes over the subject's pictures again.

        Intention (Andrew, 2026-10-01): the shared draw action reads the
        master's answer, and the master's answer moves as it practises — so
        after the master has practised, the draw action is taught the
        subject's kept pictures again with the answers the master gives NOW.
        Without this the draw pair keeps what it learned from answers the
        master no longer gives. Every subject's pictures get their turn: the
        asked subject's all, then one of each other subject, round the set.
        `longest` is the size the asked subject's pictures are gone over at
        (a size asked for); the others go at the model's own.

        `fresh` (2026-10-03, measured): [path, weight, gap] of the pictures
        taught this round, whose painter lessons were left until now. Taught
        before the master practised, the painter learned with answers the
        master then moved away from: rounds 25 and 26 on the live run left the
        drawing worse than they found it (0.0228 -> 0.0369, 0.0248 -> 0.0297)
        and were put back. Now they are taught here, fully (passes by the
        gap), with the answer the master gives after practising — the one the
        round then draws and is judged with; then the rest one pass each.
        """
        # An explicit requested size is authoritative. Otherwise oscillate the
        # training canvas organically to fit multi-scale macro and micro learning.
        longest = self._next_training_size(longest, round_no=round_no)
        self._last_training_size = int(longest)
        held = set(map(str, validation or []))
        frozen_digests = {Path(path).stem for path in (frozen or [])}

        def is_frozen(path):
            """Intention: exclude held evaluation pictures by their recorded path or content digest."""
            return str(path) in held or (bool(frozen_digests)
                                         and picture_files.digest_of(path) in frozen_digests)

        sources = sources or {}
        said = {"master": self.warp.master_practice.practice(self.eye.master, seconds=seconds)}
        conds: dict = {}

        def condition(name: str, taken):
            """Intention: the master's answer for a subject's words, asked once per subject here (it is the same for all its pictures)."""
            if name not in conds:
                conds[name] = self._draw_condition(name, name)
            if conds[name] is None:
                return self.eye.see(taken, quiet=True, person_tags=[self._subject_tag(name, taken)]).master.detach().cpu().numpy()
            return conds[name]

        # Intention (build log 252): every picture is painted under its own
        # subject (a dog pulled beside the cat is a dog lesson), and the
        # pictures are taught together, a level a step (Painter.learn_many).
        def named(path):
            return next((s for s, ps in self.seen.items() if path in ps), subject)

        # Equalize only concepts that already have evidence.  Taxonomy lookup
        # is descriptive; it must not allocate networks during painter replay.
        balancer = getattr(self, "balancer", None)
        all_pool = [subject] + list(self.seen.keys())
        equal_weights = balancer.equalize_weights(all_pool) if balancer else {}

        taught_fresh, items = [], []
        for path, weight, gap in (fresh or []):
            if is_frozen(path) or not picture_files.is_there(path):
                continue
            name = named(str(path))
            taken, rgb = self._picture(path, FULL)
            # Intention (2026-10-04): each picture with its own code beside the
            # words (eye/picture_codes.py) — the painter learns each cat, not
            # the average of all of them.
            eq_mult = float(equal_weights.get(name, 1.0))
            items.append({"subject": name, "picture": rgb, "rate": float(weight) * eq_mult,
                          "conditioning": with_code(condition(name, taken), path), "gap": gap,
                          "source": sources.get(str(path), "unknown")})
            taught_fresh.append(str(path))
        self._paint_many(items)
        # Intention (performance & rapid round iterations): bound the replay pass
        # to the most recent/relevant samples (up to 32) rather than backpropping
        # through thousands of historical pictures on every round, which previously
        # caused 20+ minute turn freezes. The full corpus is fitted via block lessons.
        practice_bound = int(os.environ.get("WARP3_PRACTICE_SAMPLE", "32"))
        seen_subject = [p for p in self.seen.get(subject, []) if p not in taught_fresh]
        chosen = seen_subject[-practice_bound:] if subject else []
        turn = self.updates
        for other, paths in self.seen.items():
            if other != subject and paths:
                chosen.append(paths[turn % len(paths)])
        again = []
        for path in chosen:
            if is_frozen(path) or str(path) in taught_fresh or not picture_files.is_there(path):
                continue
            name = named(path)
            taken, rgb = self._picture(path, FULL)
            # Intention (2026-10-02): taught with what it draws by — see _draw_condition.
            eq_w = float(equal_weights.get(name, 1.0))
            passes = 2 if eq_w > 1.3 else 1
            again.append({"subject": name, "picture": rgb, "conditioning": with_code(condition(name, taken), path),
                          "passes": passes, "source": sources.get(str(path), "unknown")})
        self._paint_many(again)
        said["painted fresh"] = len(taught_fresh)
        said["drawn again"] = len(again)
        said["training_size"] = int(longest)
        said["validation_count"] = len(held)
        sched = getattr(self, "_organic_scheduler", None)
        if sched and getattr(sched, "last_reason", None):
            said["scale_reason"] = sched.last_reason
        if balancer:
            said["mean_ability"] = balancer.mean_ability(all_pool)
            said["lagging_concepts"] = balancer.prioritize_underperforming(all_pool, 3)
        try:
            from warp2.work.gpu_cache import release
            release()
        except Exception:  # Intention: freeing GPU memory is a best-effort tidy-up after the round; the eye works without warp2.
            pass
        return said

    def loss_example(self, example) -> float:
        """Intention: how far the subject's concept is from calling this picture what it would be taught as."""
        path = (example or {}).get("image_path")
        if not path or not picture_files.is_there(path):
            return float("nan")
        subject = self._concept(self.subject_of((example or {}).get("tag")))
        yes = float((example or {}).get("score", 1.0)) > 0.0
        taken, _ = self._picture(path)
        strength = self.eye.readings(taken, [subject])[0][subject]
        said = (strength + 1.0) / 2.0 if yes else (1.0 - strength) / 2.0
        return float(-np.log(max(1e-9, said)))

    def paint(self, tag, wide: int = 0, high: int = 0, seed: int = 0, conditioning=None) -> np.ndarray:
        """Intention: the painter draws the subject, coarse to fine: (high, wide, 3) in 0..1."""
        subject = self.subject_of(tag)
        chosen = int(wide or high or getattr(self, "_last_training_size", 0) or self.longest)
        return self.warp.painter.paint(subject, int(high or chosen), int(wide or chosen),
                                       seed=seed, conditioning=conditioning)

    def generate(self, tag, destination, seed=0, exploration: float = 0.0, *,
                 wide: int = 0, high: int = 0, conditioning=None,
                 reference_code=None, practice: bool = False, **rest) -> dict:
        """Draw it, write it enlarged so a person can see it, and say how sure the subject's concept is.

        Intention (BUILD_LOG 3022): `practice` - drawn by the warp's own practice (no person asked); the draw lesson
        is marked so, and counted apart in answers.json ("practice_did").

        Intention: `exploration` is taken for callers that pass it; a
        different `seed` is what gives a different picture. A picture asked
        for at a size (`wide`, `high`) is drawn and written at exactly that
        size; with none, it is drawn at the model's own and enlarged so a
        person can see it.
        """
        from PIL import Image
        subject = self.subject_of(tag)
        if conditioning is None:
            conditioning = self._draw_condition(tag, subject)
        # Intention (2026-10-04): the seed picks which of the subject's pictures'
        # codes it draws by (eye/picture_codes.py).
        code_path = reference_code or drawn_from(self.seen.get(subject, []), seed)
        conditioning = with_code(conditioning, code_path)
        made = self.paint(tag, wide, high, seed=int(seed), conditioning=conditioning)
        # Intention (Andrew 2026-11-22 16:50: "we need to get the action side fixed"): the WARP drew this subject, so
        # the Eye's draw action is answered and taught that drawing was right for it, the subject read as words.
        teach = getattr(self.warp, "answer_an_ask", None)
        if callable(teach):
            try:
                if practice:
                    teach(str(subject), "draw", practice=True)
                else:
                    teach(str(subject), "draw")
                # Intention (BUILD_LOG 2966): the lesson written at once, as the depth lessons are (Muse 2200, BUILD_LOG
                # 2195). A round's draw part has no checkpoint after it and the Eye's paced save is held back, so the
                # child ended with the draw lessons unwritten: answers.json showed draw "did" 0 after 13 drawn rounds.
                keep = getattr(self.warp, "save_actions", None)
                if callable(keep):
                    keep()
            except Exception as exc:  # noqa: BLE001 - a lesson that cannot be given never stops the drawing
                logging.getLogger(__name__).warning("EyePictures.generate: draw action not taught: %s: %s",
                                                    type(exc).__name__, exc)
        health = {}
        try:
            from .diagnostics import measure_canvas_health
            from .reactive_policy import ReactivePolicy
            health = measure_canvas_health(made)
            ReactivePolicy.current().adapt(health)
        except Exception as exc:
            logging.getLogger(__name__).warning("EyePictures.generate: %s: %s", type(exc).__name__, exc)
        pixels = (np.clip(made, 0, 1) * 255).astype("uint8")
        picture = Image.fromarray(pixels)
        # Intention (Andrew, 2026-10-05): Visual action network refinement.
        # Run action networks (sharpen, contour trace, ambient contrast) to ensure
        # high-frequency edges and contours are actively formed.
        try:
            from projects.centering_image.action_population import ActionPopulation
            from projects.centering_image.visual_operations import VisualOperationsAnalyzer
            v_ops = VisualOperationsAnalyzer.analyze(picture, subject)
            pop = ActionPopulation()
            targets = pop.determine_action_targets(v_ops)
            if targets:
                steps = [{"action": k, "choice": v} for k, v in targets.items()]
                picture = pop.execute_visual_actions(picture, steps, visual_ops=v_ops)
                if picture.mode != "RGB":
                    picture = picture.convert("RGB")
                pixels = np.array(picture)
                made = np.clip(pixels.astype(np.float32) / 255.0, 0.0, 1.0)
        except Exception as exc:
            logging.getLogger(__name__).warning("EyePictures.generate: %s: %s", type(exc).__name__, exc)
        # User intention (Andrew, 2026-10-05):
        # "we need the picture it shows be the resolution of what it makes and have it go all the way up to normal resolutions."
        # The picture saved and shown strictly matches the native resolution of what was made.
        Path(destination).parent.mkdir(parents=True, exist_ok=True)
        picture.save(destination)
        reading = {}
        if subject in self.eye.concepts.pairs:
            reading = self._drawn_reading(subject, pixels)
        return {"pixels": made.flatten().tolist(), "wide": made.shape[1], "high": made.shape[0],
                "subject": subject, "reading": reading, "seed": int(seed), "model_id": self.model_id,
                "canvas_health": health}

    def draw_errors(self, tag, paths: list, seeds=(1, 2, 3), size=None) -> dict:
        """Intention: drawing error for the pop pair painter (and best if kept)."""
        names = list(self.warp.painters) + (["best"] if getattr(self.warp, "best", None) is not None else [])
        return {name: self.draw_error(tag, paths, seeds, size, painter=name) for name in names}

    def choose_painter(self, errors: dict) -> str:
        """The painter with the lowest drawing error draws from now on; its name.

        Intention (Andrew, 2026-10-05: "it should just be the pair and the
        master"): the pop pair is the painter. When its error is lower than
        the best drawing so far, the best is updated; otherwise the best stays.
        """
        known = {name: err for name, err in errors.items() if err is not None}
        learners = {name: err for name, err in known.items() if name in self.warp.painters}
        if not learners:
            return self.warp.drawing
        closest = min(learners, key=learners.get)
        if not hasattr(self.warp, "keep_best"):
            self.warp.choose_painter(closest)
        elif "best" not in known or learners[closest] < known["best"]:
            self.warp.keep_best(closest, learners[closest])
        else:
            self.warp.best_error = known["best"]
        return self.warp.drawing

    def assess_painters(self, tag, paths: list, seeds=(1, 2, 3), size=None) -> dict:
        """Compare current learners and kept best on the same finished drawings.

        Shape/color error is primary. The Eye's subject reader contributes a
        bounded 0.02 penalty as weak semantic guidance, never as a training
        target. External readers still judge the final output in the read part.
        References are streamed to bound memory even for larger canvases.
        """
        from PIL import Image
        from .heads import Metadata, Origin
        from .painter_training import image_errors
        wide, high = map(int, size or [self.longest, self.longest])
        subject = self.subject_of(tag)
        cond = self._draw_condition(tag, subject)
        seeds = tuple(int(seed) for seed in seeds)
        drawers = dict(self.warp.painters)
        if getattr(self.warp, "best", None) is not None:
            drawers["best"] = self.warp.best
        scores, self.quality_metrics = {}, {}
        for name, drawer in drawers.items():
            drawings = [drawer.paint(subject, high, wide, seed=int(seed),
                         conditioning=with_code(cond, drawn_from(self.seen.get(subject, []), seed)))
                        for seed in seeds]
            nearest = [None] * len(drawings)
            nearest_refs = [None] * len(drawings)
            references = []
            for path in paths:
                if not path or not Path(path).is_file():
                    continue
                # Bind the reference identity to the very bytes decoded for this measure.
                raw = Path(path).read_bytes()
                reference_id = {"path": str(path), "sha256": hashlib.sha256(raw).hexdigest()}
                references.append(reference_id)
                with Image.open(io.BytesIO(raw)) as image:
                    reference = np.asarray(image.convert("RGB").resize((wide, high)), dtype=np.float32) / 255.0
                for index, drawing in enumerate(drawings):
                    errors = image_errors(drawing, reference)
                    errors["structure"] = errors["pixel"] + 0.25 * (errors["edge"] + errors["coarse"])
                    if nearest[index] is None or errors["structure"] < nearest[index]["structure"]:
                        nearest[index] = errors
                        nearest_refs[index] = reference_id
            if not drawings or any(e is None for e in nearest):
                scores[name] = None
                continue
            metric = {key: float(np.mean([e[key] for e in nearest])) for key in nearest[0]}
            readings = []
            if subject in self.eye.concepts.pairs:
                for drawing in drawings:
                    pixels = (np.clip(drawing, 0, 1) * 255).astype("uint8")
                    taken = self.eye.heads.take("picture", pixels.transpose(2, 0, 1).copy(),
                              Metadata("picture", origin=Origin(maker="the Eye itself", how="validation")))
                    strength = self.eye.readings(taken, [subject])[0][subject]
                    if np.isfinite(strength):
                        readings.append(float(np.clip((strength + 1.0) / 2.0, 0, 1)))
            metric["reader"] = float(np.mean(readings)) if readings else None
            metric["score"] = metric["structure"] + (0.02 * (1 - metric["reader"]) if readings else 0.0)
            metric["size"] = [wide, high]
            metric["evaluation"] = {
                "record_kind": "painter_diagnostic", "evaluation_split": "unspecified",
                "seeds": list(seeds), "references": references,
                "per_seed": [{"seed": seed, "reference": dict(reference_id), "errors": dict(errors)}
                             for seed, reference_id, errors in zip(seeds, nearest_refs, nearest)]}
            self.quality_metrics[name] = metric
            scores[name] = round(metric["score"], 6)
        return scores

    def draw_error(self, tag, paths: list, seeds=(1, 2, 3), size=None, painter: str = ""):
        """How far the painter's drawings of a subject are from its pictures: lower is better; None when there is nothing to compare.

        Intention (2026-10-02, Andrew: "we need to make sure that everything
        does steady improvements"): the vision reader's score moved between
        0.2 and 0.3 for flat grey pictures, so it could not show whether the
        drawing got better. This is measured: the subject is drawn as it is
        asked for (the same words, a few fixed seeds), and each drawing is
        compared with the subject's picture it is closest to (mean squared
        difference, 0..1 per pixel). The same painter always gives the same
        number. `size` [width, height] measures at a size asked for; none
        measures at the model's own (square). `painter` names which painter
        draws (the one drawing now when not given; "best" the best drawing so
        far, kept apart).
        """
        from PIL import Image
        if size:
            wide, high = int(size[0]), int(size[1])
        else:
            measured = int(self._last_training_size or self.longest)
            wide, high = measured, measured
        pictures = []
        for path in paths:
            if path and picture_files.is_there(path):
                with _open_picture(path) as image:
                    pictures.append(np.asarray(image.convert("RGB").resize((wide, high)), dtype=np.float64) / 255.0)
        if not pictures:
            return None
        subject = self.subject_of(tag)
        cond = self._draw_condition(tag, subject)
        errors = []
        drawer = (self.warp.best if painter == "best" else self.warp.painters.get(painter)) if painter else self.warp.painter
        for seed in seeds:
            # Intention (2026-10-04): drawn as `generate` draws — the seed's picture's code.
            drawn = drawer.paint(subject, int(high), int(wide), seed=int(seed),
                                 conditioning=with_code(cond, drawn_from(self.seen.get(subject, []), seed)))
            try:
                from .diagnostics import measure_canvas_health
                from .reactive_policy import ReactivePolicy
                health = measure_canvas_health(drawn)
                ReactivePolicy.current().adapt(health)
            except Exception:  # Intention: health tuning is an extra on each seed in this loop; the error score below is the real measure and does not need it.
                pass
            errors.append(min(float(np.mean((drawn - picture) ** 2)) for picture in pictures))
        result = round(sum(errors) / len(errors), 6)
        return result

    def hold_painter(self) -> bytes:
        """Intention: every painter as it is now, whole (its networks and their learning state), to put back if a round made it worse."""
        buffer = io.BytesIO()
        torch.save({name: painter.pair.kept() for name, painter in self.warp.painters.items()}, buffer)
        return buffer.getvalue()

    def put_back_painter(self, held: bytes, only: str = "") -> None:
        """Intention: the painters returned to what `hold_painter` held — all of them, or the one named."""
        from .painter import pair_back
        kept = torch.load(io.BytesIO(held), weights_only=False, map_location="cpu")
        for name, one in kept.items():
            if name in self.warp.painters and (not only or name == only):
                self.warp.painters[name].pair = pair_back(one, self.warp.device)

    def save(self, destination) -> None:
        """Intention: the Eye saved, then a small note where the image checkpoint stood, so every caller that names it keeps working."""
        self.warp.save()
        note = {"model_id": self.model_id, "longest": self.longest, "updates": self.updates,
                "seen": self.seen, "frozen_eval": self.frozen_eval, "size_trials": self.size_trials,
                "size_errors": self.size_errors, "state": str(self.state),
                "painter_training_version": 2}
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_suffix(".tmp")
        temporary.write_text(json.dumps(note), encoding="utf-8")
        os.replace(temporary, destination)

    @classmethod
    def load(cls, source) -> "EyePictures":
        """Intention: the note read back; the Eye is the state folder's own."""
        source = Path(source)
        note = json.loads(source.read_text(encoding="utf-8"))
        if note.get("model_id") != cls.model_id:
            raise ValueError(f"{source} holds {note.get('model_id')}, not {cls.model_id}")
        # Intention (2026-11-23, Andrew: "so you left out shit"; measured that night): THE EYE IS THE STATE FOLDER'S
        # OWN - the one the note is in (<state>/models/picture_eye.json). The note also kept the folder it was saved
        # from, as a full path, and that was read first: after the move to WARP3 it still said WARP2\state, so every
        # picture step since 2026-11-22 04:07 (depth lessons, drawing) taught a new, near-empty Eye made in WARP2's
        # folder, and WARP3's own Eye never got those lessons (its depth action stayed at did 0). The kept path is
        # now only used to move the pictures it names to this folder.
        home = source.parent.parent
        made = cls(home, longest=int(note.get("longest", DRAWN)))
        made.updates = int(note.get("updates", 0))
        made.seen = {str(k): [_moved_here(p, note.get("state"), home) for p in v]
                     for k, v in dict(note.get("seen", {})).items()}
        # Intention (2026-11-23, BUILD_LOG 2202): a frozen evaluation picture is this state folder's own copy, named by
        # its bytes. After the move the note still named WARP2's copy, which is gone, so every practice round of that
        # subject stopped ("snapshot is missing or corrupt", 11:36 UTC) though WARP3 holds the same file.
        made.frozen_eval = {str(k): [_own_snapshot(p, home) for p in v]
                            for k, v in dict(note.get("frozen_eval", {})).items()}
        # Earlier errors were pixel-only and sometimes measured at different
        # sizes before/after. Recalibrate curriculum statistics, retaining all
        # learned networks and reference history.
        if note.get("painter_training_version") in (1, 2):
            made.size_trials = {str(k): int(v) for k, v in dict(note.get("size_trials", {})).items()}
            made.size_errors = {str(k): float(v) for k, v in dict(note.get("size_errors", {})).items()}
        return made


def _own_snapshot(path: str, home: Path) -> str:
    """Intention (2026-11-23, BUILD_LOG 2202): a frozen evaluation snapshot named as this state folder's own copy
    (<home>/transactions/painter-eval/<sha256>.image) when that copy is here; else the path as it was, so a missing
    one still stops the round (it is checked by its bytes before use, never made again)."""
    name = str(path).replace("\\", "/").rsplit("/", 1)[-1]
    here = Path(home) / "transactions" / "painter-eval" / name
    return str(here) if here.is_file() else str(path)


def _moved_here(path: str, was, home: Path) -> str:
    """Intention (2026-11-23): a picture kept under the state folder the note was saved from, named under this one
    when it is here; any other path as it was.

    (BUILD_LOG 2203) Also a picture named under ANOTHER warp's state folder (WARP2's, before the move): the same place
    after the last "state" folder in its path. Seen live: the note was saved again from WARP3, so its "state" said
    WARP3 while all 75 "seen" pictures still named WARP2's folder - none matched, and all were kept by the old name,
    which is nowhere. And "here" is asked of the small form (picture_files.is_there), not the disk: those pictures
    went to deep storage, so the file is not there though the picture is."""
    text = str(path)
    rest = None
    if was:
        try:
            rest = Path(text).relative_to(Path(str(was)))
        except ValueError:
            old = str(was).rstrip("\\/")
            if text.lower().startswith(old.lower()):
                rest = Path(*[part for part in text[len(old):].replace("\\", "/").split("/") if part])
    if rest is None:
        parts = [part for part in text.replace("\\", "/").split("/") if part]
        lowered = [part.lower() for part in parts]
        if "state" not in lowered[:-1]:
            return text
        at = len(lowered) - 1 - lowered[::-1].index("state")
        rest = Path(*parts[at + 1:])
    here = Path(home) / rest
    return str(here) if picture_files.is_there(here) else text


def _groups_by_pixels(items: list, most: int) -> list:
    """Intention: the lessons in order, split into groups of at most `most` pixels (a bigger picture is a group alone)."""
    groups, group, size = [], [], 0
    for item in items:
        picture = item.get("picture")
        pixels = int(picture.shape[-1] * picture.shape[-2]) if hasattr(picture, "shape") else 0
        if group and size + pixels > most:
            groups.append(group)
            group, size = [], 0
        group.append(item)
        size += pixels
    if group:
        groups.append(group)
    return groups


def _open_picture(source):
    """Intention (Andrew, 2026-11-13: "everything should run from dehydrated forms"; BUILD_LOG 1592c): a picture is
    opened from its small form first when the warp is beside this code (warp2/tags/media/pictures.py); the project on
    its own, with no warp beside it, opens the file as before. Looked up at each call, so the order things are loaded
    in cannot leave this reading files for good."""
    try:
        from warp2.tags.media.pictures import open_picture
    except ImportError:  # fault: ok - the project alone, with no warp beside it, opens the file itself
        from PIL import Image
        return Image.open(source)
    return open_picture(source)
