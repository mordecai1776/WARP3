# WARP3/warp2/train/weigher.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/weigher.py
#  Used by   : warp2/ask/visual.py (what each reference is worth before it is
#              trained on, checked against the memory floor before each reading;
#              BUILD_LOG 302 —
#              trained on), and anything else that has to decide how much one
#              piece of training data should count;
#              warp2/train/learned_weight.py (code training rounds; it
#              passes its state folder, so the part is kept in the WARP's
#              Eye on disk — BUILD_LOG 318);
#              warp2/train/tests/test_weigher.py.
#  Uses      : projects/behemoth_eye/pairs/fronts.py (VECTOR); readings go to
#              the Eye as tag-tokens;
#              projects/behemoth_eye/eye/warp_eye.py (EyeBook — worth is a part
#              of the WARP's one Eye); torch; (stdlib) math, pathlib, time.
#              warp2/tags/media/pictures.py (open_picture - a picture is opened
#              from its small form first; BUILD_LOG 1591c);
#              warp2/tags/media/pictures.py (is_there, bytes_of - asked of the small form; BUILD_LOG 1596c);
#  Description:
#    A trained model that decides how much one piece of training data counts,
#    from everything of the same type the machine has ever tried, how the part
#    asking is doing, and how similar attempts have gone.
#  User intention (Andrew, 2026-09-13):
#    "The data should take in all data it can find that is of the same type
#    weighted in such a way it gives the most affect. This should be done by a
#    model that is trained for the task and takes in how the current part is
#    doing and how others have done on similar task. For the creation of an
#    image as an example it would have been trained on all of the times that
#    anything has tried to create an image and what it scored and its form type
#    and size. It would also take in all of the connected tag data such as the
#    confidence of the images from all the image capable models and other
#    connected data."
#
#    WHAT WAS THERE, AND WHY IT WAS THE FAULT. `warp2/ask/reference.py` and
#    `warp2/train/weights.py` both decide what a training item is worth, and
#    both do it with FOUR HAND-WRITTEN READINGS multiplied together — a lift
#    for the reader's score, a half-life for age, a bump for new data, a decay
#    for how often it has been taught. I wrote those numbers. Nothing measured
#    them, nothing learns them, and nothing about them changes when the machine
#    finds out they were wrong. It is the same fault as the meta pair that
#    proposed `1.05 if avg_score > 0.8 else 0.95` beside a network it never
#    asked: arithmetic wearing the shape of a model.
#
#    MEASURED, 2026-09-12, which is what says it matters. The painter trained
#    on one reference reaches a spread of 0.252 and a loss of 0.006 — it learns
#    the picture. Trained on eight different references of one subject, all at
#    roughly equal weight, it lands within 0.067 of their PLAIN AVERAGE, spread
#    0.112. The reader called the result "a nearly uniform, light-toned field".
#    Flat weighting is what turns forty cats into a white square, and flat is
#    what four multiplied constants amount to when none of them knows anything
#    about this machine.
#
#    SO THE WEIGHER IS A PAIR, AND IT IS TRAINED. One `NetworkPair` — the Eye's
#    own unit, so it can go into a population like anything else. It is shown
#    an item and answers with its gate: how much this should count. What it is
#    shown is what Andrew listed — the item's own form and size and score, the
#    confidence every reader gave it, its connected tags, how the part asking
#    is currently doing, and how everything else of this type has scored. It is
#    then taught the outcome, so it gets better at the one job it has.
#
#    IT LEARNS FROM THE WHOLE RECORD, NOT FROM THIS ROUND. `learn_from` walks
#    every attempt of this type the machine has ever made and teaches the pair
#    what each one was worth — which is "all of the times that anything has
#    tried to create an image and what it scored", and it is the difference
#    between a weigher that starts knowing nothing and one that starts knowing
#    what this machine has already lived through.
#
#    IT REFUSES RATHER THAN FALLING BACK TO ARITHMETIC. If the pairs cannot be
#    imported there is no pair, and `ready` is False. A caller then keeps
#    whatever it was doing before and says so. Quietly substituting a formula
#    when the model is missing is exactly how the last one ended up pretending.
#
#    2026-09-19, ANDREW: the Eye's `NetworkPair` was never the pop network, and
#    "everywhere the eye trains or is use it should be replaced for now". The
#    weigher is now a pair of pop networks: one taught how much an item was
#    worth, one taught how much it was NOT. The worth given out is the first
#    one's; the second's is set aside for later self-training. Worth is read
#    as a spread over a few bands, so it stays smooth rather than being cut
#    into steps. Later that day: "get the eye in place of the pop network in
#    all places" — worth is now a part of the WARP's one Eye, its bands
#    concepts of the Eye (projects/behemoth_eye/eye/warp_eye.py).
# ============================================================================
"""A trained model that decides what one piece of training data is worth."""
from __future__ import annotations
from warp2.tags.media import pictures
from warp2.tags.media.pictures import open_picture

import math
import time
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

# How coarsely a number is read into a named feature. A lane holds one weight
# per name, so a score of 0.61 and one of 0.62 must land on the same name or
# every item teaches the pair about a name it will never meet again.
STEPS = 10

# How many of an item's connected tags are shown. The common ones carry the
# signal; a long tail of one-offs is a name per item, which is the same problem
# as an unbucketed number.
TAGS = 8

# What an unweighed item counts, and the most any single item may count. The
# pair's gate is 0..1 and an item at the undecided midpoint should count one,
# so the gate is doubled — and bounded, because one item at forty times the
# rest is not a weighting, it is a different corpus.
MIDDLE = 2.0
MOST = 4.0

# How many worth bands the pair answers in. A worth between two bands is
# taught as a share of each, so nothing is rounded into a step.
BANDS = 5
_FORM_AND_SIZE_CACHE: dict[tuple[str, str], tuple[str, str]] = {}

# How many items are taught in one batch when the whole record is replayed.
# One at a time costs a batch each; the record can be hundreds long.
REPLAY_BATCH = 16


def _bands() -> list:
    """Intention: the class names the pair answers in, lowest worth first."""
    return [f"worth {i} of {BANDS - 1}" for i in range(BANDS)]


def _spread(goal: float):
    """A worth between 0 and 1 as a share of the two bands either side of it.

    Intention: 0.6 with five bands is 0.4 of band two and 0.6 of band three —
    smooth, never a step.
    """
    import torch
    at = max(0.0, min(1.0, float(goal))) * (BANDS - 1)
    low = int(math.floor(at))
    high = min(BANDS - 1, low + 1)
    out = torch.zeros(BANDS)
    out[low] += 1.0 - (at - low)
    out[high] += at - low
    return out


def _step(value, steps: int = STEPS) -> str:
    """A number as one of a few names."""
    try:
        one = float(value)
    except (TypeError, ValueError):
        return "none"
    if not math.isfinite(one):
        return "none"
    at = max(0, min(int(steps), int(round(one * steps))))
    return f"{at}of{int(steps)}"


def _age(when, now: float = 0.0) -> str:
    """How old something is, in names a lane can hold."""
    try:
        then = float(when)
    except (TypeError, ValueError):
        return "unknown"
    if then <= 0:
        return "unknown"
    hours = max(0.0, ((now or time.time()) - then) / 3600.0)
    for edge, name in ((1, "hour"), (6, "today"), (24, "day"),
                       (72, "days"), (336, "weeks")):
        if hours < edge:
            return name
    return "old"


class Kin:
    """How everything else of the same type has done.

    Intention: Andrew's "how others have done on similar task". Held as its own
    small thing because it is a reading over the WHOLE record, not a property
    of the item in front of you — and mixing the two is how a weigher ends up
    only ever seeing one item at a time, which is the flat weighting this
    exists to end.
    """

    def __init__(self, scores: Iterable = ()) -> None:
        """Intention: keep only the scores that are numbers, as floats."""
        self.scores = [float(one) for one in scores
                       if isinstance(one, (int, float))]

    def __len__(self) -> int:
        """Intention: how many kin scores there are."""
        return len(self.scores)

    @property
    def best(self) -> float:
        """Intention: the highest kin score, or 0 when there are none."""
        return max(self.scores) if self.scores else 0.0

    @property
    def typical(self) -> float:
        """Intention: the median kin score, or 0 when there are none, so one odd score does not move it much."""
        if not self.scores:
            return 0.0
        kept = sorted(self.scores)
        middle = len(kept) // 2
        return (kept[middle] if len(kept) % 2
                else (kept[middle - 1] + kept[middle]) / 2.0)

    def standing_of(self, score) -> float:
        """Where one score sits among all of them, 0..1.

        Intention: THIS IS THE READING THAT MAKES WEIGHTING RELATIVE. An item
        that scored 0.7 is worth everything when nothing else has beaten 0.3
        and worth little when the rest are at 0.9 — and a lift written as a
        constant cannot know which machine it is on.
        """
        if not self.scores:
            return 0.5
        try:
            one = float(score)
        except (TypeError, ValueError):
            return 0.5
        under = sum(1 for other in self.scores if other < one)
        same = sum(1 for other in self.scores if other == one)
        return (under + same / 2.0) / len(self.scores)

    def readings(self) -> dict:
        """What the pair is told about the field this item is competing in."""
        return {f"kin_best:{_step(self.best)}": 1.0,
                f"kin_typical:{_step(self.typical)}": 1.0,
                f"kin_seen:{_step(min(1.0, len(self.scores) / 50.0))}": 1.0}


class Weigher:
    """A pair trained to say how much one piece of training data counts."""

    def __init__(self, kind: str, learning_rate: float = 0.2, fresh: bool = True,
                 state_dir=None) -> None:
        """Intention: `learning_rate` is kept for callers; the pop pair uses its tested rate. `fresh` False keeps what the part already learned (see `had`).

        `state_dir` (2026-10-17, BUILD_LOG 318): the state folder whose Eye
        the part lives in. With none, the part lives in an Eye kept in memory
        only — nothing it learns outlives the process.
        """
        self.kind = str(kind or "thing")
        self.state_dir = state_dir
        self.pair = self._pair(fresh)
        # Intention: a kept part counts the lessons it already had, so it is
        # not mistaken for an untaught one (which answers one for everything).
        self.taught = 0 if fresh else int(self.had().get("count", 0) or 0)

    def had(self) -> dict:
        """Intention: which lessons the kept part was already taught — {"count", "digest"}, saved with the Eye's parts so the two never disagree."""
        if not self.ready:
            return {}
        return dict(self.pair.warp.parts.get(self.pair.name, {}).get("lessons") or {})

    def mark(self, count: int, digest: str, **more) -> None:
        """Intention: the lessons the part has now been taught (and anything kept with them), written beside the part itself."""
        if self.ready:
            self.pair.warp.parts[self.pair.name]["lessons"] = {"count": int(count), "digest": str(digest), **more}

    def keep(self) -> list:
        """The Eye the part lives in, saved when its save is due; the names of its parts.

        Intention (2026-10-17, BUILD_LOG 318): WHAT IT LEARNED OUTLIVES THE
        PROCESS. Measured on the live run: every code round said "it had 0
        already" and taught all 5,316, then 6,157 lessons again (5,093 s in
        one round), because the part lived in an Eye kept in memory only and
        the runner restarts between rounds. The save is the Eye's own paced
        one (eye/save_pace.py): when it is not yet due, the Eye is marked
        unsaved and written on the next due save, when it is let go, or when
        the process ends. An Eye kept in memory has nowhere to go and is left.
        """
        if not self.ready or getattr(self.pair.warp, "home", None) is None:
            return []
        return self.pair.warp.save()

    def _pair(self, fresh: bool = True):
        """Worth's part of the WARP's Eye, or nothing.

        Intention: nothing is substituted when the pairs are missing. A caller
        that finds `ready` False keeps whatever it was doing and says so.
        """
        try:
            from projects.behemoth_eye.eye.warp_eye import EyeBook
            from projects.behemoth_eye.pairs.fronts import VECTOR
        except Exception:
            return None
        # Intention: worth is a part of the WARP's one Eye (Andrew,
        # 2026-09-19: "the master is the entire eye and all the rest are just
        # parts"); its bands are concepts of the Eye. FRESH, as the pair it
        # replaced was: a weigher is taught from the record it is given
        # (`learn_from`), so each one starts from its bands' first state.
        # (2026-10-02) `fresh` False for a caller that teaches only the
        # lessons the kept part has not had (learned_weight.py).
        # (2026-10-17, BUILD_LOG 318) In the Eye of `state_dir` when given —
        # the WARP's one Eye, which the runner already holds open — so a
        # kept part is kept on disk with the rest of the Eye.
        return EyeBook(self.state_dir).pair(f"worth: {self.kind}", _bands(), VECTOR, fresh=bool(fresh))

    @property
    def ready(self) -> bool:
        """Whether there is a model here at all."""
        return self.pair is not None

    # -- what the pair is shown ----------------------------------------------

    def readings(self, item: Mapping[str, Any], doing: float = 0.5,
                 kin: Kin | None = None, now: float = 0.0) -> dict:
        """Everything Andrew listed about one item, as named features.

        Intention: every one of these comes off the record the machine already
        keeps — the reader's score and verdict, whether a person confirmed it,
        the file's own form and size, how old it is, how often it has been
        taught, its connected tags, how the part asking is doing, and where it
        sits among everything else of this type. Nothing here is invented for
        the pair's benefit; if a field is missing it says so as a name rather
        than being filled in with a guess.
        """
        kin = kin or Kin()
        score = item.get("reader_score", item.get("score"))
        said = {
            f"type:{self.kind}": 1.0,
            f"scored:{_step(score)}": 1.0,
            f"verdict:{item.get('reader_verdict') or 'none'}": 1.0,
            f"status:{item.get('status') or 'none'}": 1.0,
            f"by:{item.get('confirmed_by') or 'nobody'}": 1.0,
            f"age:{_age(item.get('found_at') or item.get('time'), now)}": 1.0,
            f"taught:{_age(item.get('trained_at'), now)}": 1.0,
            f"round:{_step(min(1.0, float(item.get('round') or 0) / 6.0))}": 1.0,
            f"doing:{_step(doing)}": 1.0,
            f"among:{_step(kin.standing_of(score))}": 1.0,
        }
        said.update(kin.readings())
        form, size = self._form_and_size(item)
        said[f"form:{form}"] = 1.0
        said[f"size:{size}"] = 1.0
        for tag in sorted(str(one) for one in (item.get("tags") or ()))[:TAGS]:
            said[f"tag:{tag}"] = 1.0
        for reader in (item.get("readers") or ()):
            if isinstance(reader, Mapping) and reader.get("name"):
                said[f"read:{reader['name']}:{_step(reader.get('score'))}"] = 1.0
        return said

    def _form_and_size(self, item: Mapping[str, Any]) -> tuple:
        """The item's form type and size, off the file itself.

        Intention: Andrew named both, and the record keeps neither — a
        reference row holds a path and a digest and nothing about the picture.
        Read from the file rather than added to the record, so every reference
        already stored can be weighed without a migration. A file that has gone
        says so rather than defaulting to something plausible. Byte-bound rows
        (`digest` present) cache their form and size step in memory so a
        15,000-reference pass does not re-open the same image headers on every
        round.
        """
        path = item.get("form"), item.get("size")
        if path[0] and path[1]:
            return str(path[0]), _step(path[1])
        where = item.get("path") or item.get("image_path")
        if not where or not pictures.is_there(where):
            return "none", "none"
        digest = str(item.get("digest") or "")
        cache_key = (str(where), digest) if digest else None
        if cache_key is not None and cache_key in _FORM_AND_SIZE_CACHE:
            return _FORM_AND_SIZE_CACHE[cache_key]
        form = Path(where).suffix.lstrip(".").lower() or "none"
        try:
            from PIL import Image
            with open_picture(where) as picture:
                biggest = max(picture.size)
        except Exception:
            return form, "none"
        out = (form, _step(min(1.0, biggest / 2048.0)))
        if cache_key is not None:
            _FORM_AND_SIZE_CACHE[cache_key] = out
        return out

    # -- weighing ------------------------------------------------------------

    def weigh(self, item: Mapping[str, Any], doing: float = 0.5,
              kin: Kin | None = None, now: float = 0.0) -> float:
        """How much this item should count.

        Intention: the worth the pair reads, doubled, and bounded above
        because one item at forty times the rest is a different corpus rather
        than a weighting. An untaught weigher counts every item as one: a
        fresh network's answers are its starting values, not knowledge.
        """
        if not self.ready or not self.taught:
            return 1.0
        return max(0.0, min(MOST, self.worth(item, doing, kin, now) * MIDDLE))

    def worth(self, item: Mapping[str, Any], doing: float = 0.5,
              kin: Kin | None = None, now: float = 0.0) -> float:
        """What the pair reads this item as worth, 0..1: the middle of its spread over the bands.

        Intention: the pair's output is its normal network. The inverse
        network's reading is set aside by the pair for later self-training,
        never mixed in here (Andrew, 2026-09-19).
        """
        said = self.pair.read([dict(self.readings(item, doing, kin, now))])[0]
        return sum(p * i / (BANDS - 1) for i, p in enumerate(said.values()))

    def over(self, items: Sequence[Mapping[str, Any]], doing: float = 0.5,
             kin: Kin | None = None, now: float = 0.0, before_each=None) -> list:
        """What every item is worth, normalised so the average still counts one.

        Intention: THE SAME NORMALISATION THE HAND-WRITTEN ONE HAD, and for the
        same reason — scaling a loss scales the gradient, so a corpus whose
        weights average three is a corpus trained at three times the learning
        rate, which is a different experiment from the one being run.
        `before_each`, when given, is called before each item is read — the
        picture side passes the machine's memory floor (warp2/work/
        memory_floor.py), so a long list of Eye readings can stop cleanly
        between two readings instead of crashing inside one (BUILD_LOG 302).
        Items that share the exact same quantized `readings(...)` feature dict
        within one `over()` pass reuse that reading's weight (BUILD_LOG 341:
        15,765 cat references collapse to 218 distinct feature dicts instead of
        15,765 redundant Eye forward passes).
        """
        weights = []
        custom_weigh = (type(self).weigh is not Weigher.weigh
                        or type(self).worth is not Weigher.worth)
        seen_weights: dict[tuple[tuple[str, float], ...], float] = {}
        for one in items:
            if before_each is not None:
                before_each()
            if custom_weigh:
                weights.append(self.weigh(one, doing, kin, now))
                continue
            if not self.ready or not self.taught:
                weights.append(1.0)
                continue
            features = dict(self.readings(one, doing, kin, now))
            key = tuple(sorted((str(k), float(v)) for k, v in features.items()))
            if key not in seen_weights:
                said = self.pair.read([features])[0]
                worth = sum(p * i / (BANDS - 1) for i, p in enumerate(said.values()))
                seen_weights[key] = max(0.0, min(MOST, worth * MIDDLE))
            weights.append(seen_weights[key])
        total = sum(weights)
        if not weights or total <= 0.0:
            return [{"item": one, "weight": 1.0} for one in items]
        mean = total / len(weights)
        return [{"item": one, "weight": weight / mean}
                for one, weight in zip(items, weights)]

    # -- being trained -------------------------------------------------------

    def learn(self, item: Mapping[str, Any], worth: float, doing: float = 0.5,
              kin: Kin | None = None, now: float = 0.0) -> dict:
        """Teach the pair what one item turned out to be worth.

        Intention: `worth` is 0..1 and it is an OUTCOME, not an opinion — what
        the readers said of the picture this item helped make, or whether the
        round it was in improved. A weigher told only what it already believed
        would learn nothing.
        """
        if not self.ready:
            return {"taught": False, "why": "there is no model here"}
        goal = max(0.0, min(1.0, float(worth)))
        self._teach([self.readings(item, doing, kin, now)], [goal])
        return {"taught": True, "worth": goal, "times": self.taught}

    def learn_many(self, lessons: list, doing: float = 0.5) -> dict:
        """Teach (item, worth) lessons in batches of REPLAY_BATCH, in order.

        Intention (2026-10-03, measured on the live round ledger): taught one
        at a time, every lesson went over the whole kept set again, so 800
        lessons took 267 s and the full 5,316 would take hours; taught 16 at a
        time, 800 took 59 s and read the held-out lessons exactly as well
        (both no better than chance — see BUILD_LOG 227).
        """
        if not self.ready:
            return {"taught": 0, "why": "there is no model here"}
        # Intention (2026-10-03): each batch is READ before it is taught, so
        # "scored" holds readings the weigher gave lessons it had not yet
        # learned from — held out, for warp2/train/ranks.py.
        scored = []
        for start in range(0, len(lessons), REPLAY_BATCH):
            chunk = lessons[start:start + REPLAY_BATCH]
            scored.extend([round(self.worth(item, doing), 6), float(worth)] for item, worth in chunk)
            self._teach([self.readings(item, doing) for item, _ in chunk],
                        [max(0.0, min(1.0, float(worth))) for _, worth in chunk])
        return {"taught": len(lessons), "scored": scored}

    def _teach(self, readings: list, goals: list) -> None:
        """Intention: one batch to the pair — each reading with the worth it turned out to have."""
        import torch
        # Intention: each reading goes to the Eye as tag-tokens (tags are tokens).
        self.pair.learn_soft([dict(one) for one in readings], torch.stack([_spread(g) for g in goals]))
        self.taught += len(goals)

    def learn_from(self, record: Iterable[Mapping[str, Any]],
                   doing: float = 0.5, now: float = 0.0) -> dict:
        """Teach it from every attempt of this type the machine has made.

        Intention: "it would have been trained on all of the times that
        anything has tried to create an image and what it scored." The field an
        item competed in is worked out from the record itself, so an item that
        scored 0.7 among a field of 0.2s is taught as worth a great deal and
        the same 0.7 among 0.9s is not. Taught in batches, in record order.
        """
        rows = [one for one in record if isinstance(one, Mapping)]
        if not self.ready:
            return {"taught": 0, "why": "there is no model here"}
        kin = Kin(one.get("reader_score", one.get("score")) for one in rows)
        for start in range(0, len(rows), REPLAY_BATCH):
            chunk = rows[start:start + REPLAY_BATCH]
            self._teach([self.readings(one, doing, kin, now) for one in chunk],
                        [kin.standing_of(one.get("reader_score", one.get("score"))) for one in chunk])
        return {"taught": len(rows), "kin": len(kin),
                "best": kin.best, "typical": kin.typical}

    def says(self) -> dict:
        """Where the weigher stands, in the words a person would use."""
        return {"kind": self.kind, "ready": self.ready, "taught": self.taught,
                "updates": self.taught}


__all__ = ["BANDS", "Kin", "MIDDLE", "MOST", "STEPS", "TAGS", "Weigher"]
