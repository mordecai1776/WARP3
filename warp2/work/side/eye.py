# WARP3/warp2/work/side/eye.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/eye.py
#  Used by   : warp2/work/side/turns.py, warp2/work/side/progress.py
#              (EyeStep.progress).
#  Uses      : projects/behemoth_eye/eye/warp_eye.py (WarpEye — the WARP's one
#              Eye), warp2/ask/visual.py (VisualLearning.references — the
#              pictures a person confirmed), warp2/work/side/step.py,
#              warp2/work/side/shared.py, warp2/work/side/eye_needs.py,
#              warp2/work/side/eye_names.py, warp2/work/side/picture_child.py
#              (EyeInChild - the turn in a child process), projects/behemoth_eye/eye/owed_held.py
#              (OwedHeld - the owed held pairs paid, BUILD_LOG 2798), warp2/work/side/
#              asked_child.py (put_down_picture_work), projects/behemoth_eye/
#              pairs/kept_once.py (examples held once in memory - their count
#              in the watch line); (stdlib) json, pathlib, time.
#  Description:
#    One turn of the WARP training its Eye:
#      1. raw concept training — the next picture a person confirmed as a
#         subject and not yet learned raw is learned as one raw example plus
#         synthetic data (variations, void, near misses) by tensegrity
#         training; which were learned is kept, so each is learned once;
#      2. every part's kept examples (decisions, worth, blocks, pictures)
#         are trained by tensegrity training, with synthetic data, for as
#         long as the rest of the machine has run since this step last
#         finished — the parts that are measurably learning get that time
#         first, and a big set is worked through over turns (#121);
#      3. one round of the Eye's growth (synthetics trained from their
#         tokens for whatever time is left of the turn's, self-training,
#         retire, merge, token merges, meta);
#      4. the Eye's needs are asked of a person, and an action is made on
#         their yes (eye_needs.py);
#      5. the models and the web are asked to name what the Eye found;
#         agreement graduates it (eye_names.py);
#      6. the Eye is saved, with its maps (maps.json) and how often its own
#         actions matched what the WARP did (answers.json);
#      7. its size and the turn's time are kept a line a turn (watch.jsonl)
#         and said.
#    BUILD_LOG 2707: a raw example's windows are each looked at by the whole Eye with the person's name on them
#    first (projects/behemoth_eye/eye/lesson_look.py), so hidden concepts are made under it; then tensegrity.
#    2026-11-22: a raw concept the master used is learned again from its own
#    confirmed picture (WarpEye.owed_raw, VisualLearning.first_reference
#    subjects=), and its retrain debt paid.
#  User intention (Andrew, 2026-09-19):
#    "The eye will be trained by the warp and tensegrity training will be the
#    system to use small inputs." "Now lets get that on all the parts that
#    train and use synthetic data ... Then we need to add the raw concept
#    training to the warp itself."
# ============================================================================
from __future__ import annotations

import json
import time
from pathlib import Path

from warp2.work.side.step import Step


class RawFromWebTags:
    """Intention (BUILD_LOG 2636): raw concept training from one confirmed picture, in the dehydrated form.

    The picture is written against the web-tag book (warp2/work/side/web_tag_form.py) and each of its windows is
    given to the Eye as a piece of web tags through the warp's door. The concept is then trained on those pieces
    with made ones (void, near misses) by tensegrity training, exactly as Eye.learn_raw does for one piece; out of
    time, as one weighted block. A name the Eye has no concept for becomes a synthetic pair first, as there.
    """

    def __init__(self, state, warp, eye) -> None:
        """Intention: the state folder (where the web-tag book is kept), the warp's door to the Eye, and the Eye."""
        self.state, self.warp, self.eye = state, warp, eye

    def pieces(self, path) -> list:
        """Intention: the picture's windows of web tags, each a piece through the door."""
        from projects.behemoth_eye.eye.heads import WEB
        from warp2.work.side.web_tag_form import AsWebTags
        data, _meta = self.eye.heads.readers["picture"].read(path)
        form = AsWebTags(self.state)
        made = [self.warp.piece(window, WEB) for window in form.lessons(data)]
        form.keep()
        return made

    def learn(self, name: str, path, by: str, seconds: float = 0.0) -> dict:
        """Intention: the concept taught from the picture's pieces; what the round found, as learn_raw says it."""
        from projects.behemoth_eye.eye.eye import RAW_MADE
        from projects.behemoth_eye.eye.tensegrity.trainable import TrainingBudgetExpired
        eye = self.eye
        name = eye.named(name)
        if name not in eye.concepts.pairs:
            pair = eye.concepts.add_synthetic(name, by)
            eye.concept_activation.join(pair.name)
            eye.growth.record("synthetic", pair.name, f"raw example given by {by} with no concept")
        pieces = self.pieces(path)
        # Intention (BUILD_LOG 2707; Andrew 2026-12-05: "EVERY PART THAT TRAINS THE EYE SHOULD BREAK ITSELF DOWN INTO
        # BASIC CONCEPTS"): each window of the picture is first looked at by the whole Eye with the person's name on
        # it (WarpEye.look_many, eye/lesson_look.py), so the Eye makes its own hidden concepts under the name and the
        # master is taught;
        # then the concept is trained by tensegrity training with synthetic data in what is left, as the raw
        # training was designed (Andrew 2026-09-19: "tensegrity training will be the system to use small inputs").
        from projects.behemoth_eye.eye.lesson_look import TurnLeft
        looked = [self.warp.look_many(piece, [name]) for piece in TurnLeft.each(pieces)]
        given = [(piece, True) for piece in pieces]
        try:
            knowledge = eye.train_set(name, given, made=RAW_MADE, seconds=seconds)
        except TrainingBudgetExpired:
            knowledge = eye.block_set(name, given, made=RAW_MADE)
        return {**knowledge, "looked": len(looked), "made_by_looks": sum(len(one["made"]) for one in looked)}


class EyeStep(Step):
    """One turn of training the WARP's Eye.

    Intention: it is training, so its share follows competence like the rest.
    """

    verb = "train_eye"
    target = "component:eye"
    produced = ("state:models",)
    learning = True
    # Intention (Andrew, 2026-11-01: "If there is no improvement from training there is a problem. It means we need
    # better training"): the step opens its own turn clock once the Eye is in memory (`_body`), so the seconds it
    # earned are spent training, not reading the Eye from disk. The side turns (turns.py `_turn_of`) open none for it.
    # Measured 2026-10-29..11-01: every picture child lets the runner's Eye go, so each train_eye turn read ~170 MB
    # first on a clock that had already started, while the turn's own earned seconds were counted from after the
    # read — two clocks that disagreed. In those turns the part sets mostly ended "a weighted block (out of time)" on
    # 2-4 examples, the raw concept at 0 rounds on some, the master 1 piece.
    opens_its_turn = True
    # Intention (Andrew, 2026-11-01, "if you see a problem fix a problem"; Step.child): the turn runs in a child
    # process of its own (warp2/work/side/picture_child.py EyeInChild). Measured 2026-11-01: run in the runner, the
    # 10:15 turn took runner 1836 from 3.0 GB (09:45) through 9.5 GB (10:26) to 16.4 GB private (10:43), and kept it
    # (13.6 GB the turn before). In a child that memory ends with the child. `given` is the turn's seconds the runner
    # measured (`_earned`) and handed over; `in_child` leaves asking a person and naming to the runner, which has the
    # question door, the store and the fleet (`after_child`).
    given = None
    in_child = False

    def __init__(self, shared) -> None:
        """Intention: from here, the machine's own clock — what it spends between this step's turns."""
        super().__init__(shared)
        self._since = time.monotonic()

    def progress(self, value) -> float | None:
        """How fast the Eye is getting better on pieces it was never trained on — or, with none read, the old rise.

        Intention (Andrew, 2026-11-01: "If there is no improvement from training there is a problem. It means we
        need better training"; the area held_out_delta): the step's score is the SLOPE of its held-out right share —
        each concept's share right on its held-back pieces now, against its last reading (against its reading before
        this turn's training the first time) — a temperature read the same way each turn, not a bar. A fall reads
        as nothing gained (the record is kept 0 to 1); the signed slope is said in the answer. With no held-back
        piece read this turn, the score is the old one below (`within_turn_rise`, kept beside it in the answer).
        """
        held = (value or {}).get("held_out") if isinstance(value, dict) else None
        if isinstance(held, dict) and isinstance(held.get("slope"), (int, float)) \
                and not isinstance(held.get("slope"), bool):
            return max(0.0, float(held["slope"]))
        return self._within_turn_rise(value)

    def level(self, value) -> float | None:
        """Intention (Andrew, 2026-11-01): the Eye's level is its held-out right share this turn, or None unread."""
        held = (value or {}).get("held_out") if isinstance(value, dict) else None
        right = held.get("right") if isinstance(held, dict) else None
        return float(right) if isinstance(right, (int, float)) and not isinstance(right, bool) else None

    @staticmethod
    def _within_turn_rise(value) -> float | None:
        """The mean rise in right answers over the part sets trained this turn, or None with none trained.

        Intention (2026-10-09, fix 6.1): each part set says how much of it was
        right before and after its training (warp_eye.train_pending); that
        rise is what the turn learned. A drop counts as no rise; a row with no
        before and after (the master's) is not a set and is not counted.
        """
        parts = (value or {}).get("parts") if isinstance(value, dict) else None
        rises = [max(0.0, float(p["right_after"]) - float(p["right_before"]))
                 for p in (parts or []) if isinstance(p, dict)
                 and isinstance(p.get("right_before"), (int, float))
                 and isinstance(p.get("right_after"), (int, float))]
        return sum(rises) / len(rises) if rises else None

    def _held_out(self, parts: list) -> dict | None:
        """This turn's held-out reading over the parts trained: the share right and its slope, or None with none read.

        Intention (Andrew, 2026-11-01; the area held_out_delta): each concept's held-back pieces are read before and
        after its training (Eye.train_set / block_set). Its slope is its share right now against its last reading,
        kept beside the Eye (held_out.json) — so forgetting between turns counts as well as learning within one —
        and against this turn's reading before training the first time. Concepts are weighed by how many watched
        rows they have.
        """
        from warp2.record.kept_file import read_kept
        path = Path(self.shared.state) / "models" / "eye" / "held_out.json"
        last = read_kept(path, dict)  # an unreadable file stops the turn; it is never written over
        rights, slopes, weights, now, apart, told = [], [], [], {}, [], []
        for row in parts or []:
            if not isinstance(row, dict) or "class" not in row:
                continue
            after, before = row.get("watched_right_after"), row.get("watched_right_before")
            count = row.get("watched") or 0
            if not isinstance(after, (int, float)) or isinstance(after, bool) or not count:
                continue
            concept = row["class"] if row.get("part") == "pictures" else f"{row.get('part')}: {row['class']}"
            was = (last.get(concept) or {}).get("right")
            if not isinstance(was, (int, float)):
                was = before if isinstance(before, (int, float)) and not isinstance(before, bool) else None
            if was is None:
                continue
            rights.append(float(after))
            slopes.append(float(after) - float(was))
            weights.append(float(count))
            now[concept] = {"right": round(float(after), 6), "at": time.time()}
            verdict = self._one_verdict(row.get("watched_verdicts"))
            if verdict:
                apart.append({"concept": concept, "verdict": verdict, "pieces": sum(row["watched_verdicts"].values()),
                              "watched": int(count), "right": round(float(after), 6)})
            else:
                told.append((float(after), float(count)))
        if not weights:
            return None
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({**last, **now}, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass
        total = sum(weights)
        return {"right": round(sum(r * w for r, w in zip(rights, weights)) / total, 6),
                "slope": round(sum(d * w for d, w in zip(slopes, weights)) / total, 6),
                "concepts": len(weights), "watched": int(total),
                "from": "held-back pieces, never trained on",
                # Intention (muse-2185, 2026-11-22): concepts whose held-back pieces all have one verdict stay in
                # the score above and are said here apart, with how many watched rows of it rest on them.
                "one_verdict": apart, "one_verdict_watched": sum(a["watched"] for a in apart),
                # Intention (muse-2188, 2026-11-22): beside the headline, the share right over the concepts whose
                # held-back pieces have both verdicts - so the gap shows at a glance; None when none are left.
                "right_without_one_verdict": self._weighed(told)}

    @staticmethod
    def _weighed(pairs: list) -> float | None:
        """The (share, weight) pairs' weighted share, rounded; None with no weight.

        Intention (muse-2188, 2026-11-22): the second number beside the held-out headline.
        """
        total = sum(w for _, w in pairs)
        return round(sum(r * w for r, w in pairs) / total, 6) if total else None

    @staticmethod
    def _one_verdict(verdicts) -> str | None:
        """"all are it" or "none are it" when every held-back piece has that one verdict; else None (or unread).

        Intention (muse-2185, 2026-11-22): such a concept reads right by giving its one answer alone.
        """
        if not isinstance(verdicts, dict):
            return None
        yes, no = verdicts.get("is"), verdicts.get("is_not")
        if not all(isinstance(v, int) and not isinstance(v, bool) for v in (yes, no)) or yes + no == 0:
            return None
        if no == 0:
            return "all are it"
        if yes == 0:
            return "none are it"
        return None

    def _raw_pace_path(self) -> Path:
        """Intention: the raw concept's measured pace, beside the Eye (eye/pace.py), for its part of the turn."""
        return Path(self.shared.state) / "models" / "eye" / "raw_pace.json"

    def _raw_seconds(self, warp, left: float) -> float:
        """The raw concept's part of `left`, by its measured pace against the parts' and the master's claims.

        Intention (Andrew, 2026-11-01; eye/turn_split.py): the raw concept was given everything left of the turn
        and trained first, so the parts and the master ran out of time. It claims what one raw picture has cost it
        (unmeasured: the others' mean), like every other claimant.
        """
        from projects.behemoth_eye.eye.pace import Pace
        from projects.behemoth_eye.eye.turn_split import split
        try:
            kept = json.loads(self._raw_pace_path().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            kept = {}
        pace = Pace.of(kept)
        try:
            claims = dict(warp.claims())
        except Exception:  # noqa: BLE001 — with no claims read, the raw concept shares with nothing measured
            claims = {}
        claims["(raw concept)"] = pace.each if pace.rounds >= 1 and pace.each > 0.0 else None
        given = split(left, claims)["(raw concept)"]
        # Intention (2026-11-01, measured on the 18:33 turn: given 0.1 s, it used 9.2 s and did 0 rounds, as every
        # turn that day): the raw concept is given at least what one raw picture measurably costs, up to an even
        # claimant's share of the turn — enough for a round, never more than its share.
        if pace.rounds >= 1 and pace.each > 0.0:
            given = max(given, min(pace.each, left / (len(claims) + 1)))
        # Intention (BUILD_LOG 2515; measured 2026-12-02 over 7 turns: given 0.5-9.1 s, 0 rounds every time, 10-18 s
        # spent each turn on a training that never finished one round): the floor above is "an even claimant's share",
        # and with ~140 parts claiming, that share is a few seconds - less than one raw round ever costs. So the raw
        # concept is also given what a raw call that FINISHED a round cost (`_raw_floor`), found by doubling while
        # none has; never more than a third of what is left (the turn does three kinds of work: the raw concept, the
        # owed retrains, the parts), so the parts and the master are never starved again (Andrew, 2026-11-01).
        floor = self._raw_floor(kept, left)
        if floor:
            given = max(given, floor)
        return given

    @staticmethod
    def _raw_floor(kept: dict, left: float) -> float:
        """Intention (BUILD_LOG 2515): the seconds one raw round is known to need - what a call that finished a round
        cost, or twice the most given to a call that finished none - capped at a third of what is left; 0 unknown."""
        known = (kept or {}).get("round") or {}
        each, short = float(known.get("each") or 0.0), float(known.get("short") or 0.0)
        want = each if each > 0.0 else 2.0 * short
        return min(want, max(0.0, float(left)) / 3.0) if want > 0.0 else 0.0

    def _raw_round_kept(self, given: float, used: float, knowledge: dict) -> None:
        """Intention (BUILD_LOG 2515): whether this raw call finished a round, kept beside its pace for `_raw_floor`:
        a call that finished rounds keeps what one cost; a call that finished none keeps the seconds it was given as
        too few. A call that does not say its rounds keeps nothing."""
        from warp2.record.kept_file import read_kept, write_kept
        rounds = (knowledge or {}).get("rounds")
        if not isinstance(rounds, int) or isinstance(rounds, bool):
            return
        path = self._raw_pace_path()
        kept = read_kept(path, dict)
        known = dict(kept.get("round") or {})
        if rounds >= 1:
            known = {"each": round(float(used) / rounds, 3), "short": 0.0}
        else:
            known["short"] = round(max(float(known.get("short") or 0.0), float(given)), 3)
        kept["round"] = known
        path.parent.mkdir(parents=True, exist_ok=True)
        write_kept(path, kept)

    def _raw_measured(self, seconds: float, knowledge: dict) -> None:
        """Intention: one raw picture's cost and gain, kept for the next turn's split."""
        from projects.behemoth_eye.eye.pace import Pace
        from warp2.record.kept_file import read_kept, write_kept
        path = self._raw_pace_path()
        kept = read_kept(path, dict)
        pace = Pace.of(kept)
        gain = float(knowledge.get("goal_before") or 0.0) - float(knowledge.get("goal_after") or 0.0)
        pace.add(max(0.0, gain), seconds, 1)
        pace.into(kept)
        write_kept(path, kept)

    def _learned_raw(self) -> Path:
        """Intention: where the pictures already learned raw are named, beside the Eye."""
        return Path(self.shared.state) / "models" / "eye" / "raw_learned.json"

    def _next_raw(self, learned: set):
        """Intention: the first confirmed picture not yet learned raw, or None."""
        try:
            from warp2.ask.visual import VisualLearning
            # Intention (2026-11-01): only the rows that could be used are checked, until one passes — hashing every
            # confirmed picture took minutes of the turn's own time (warp2/ask/visual.py first_reference).
            return VisualLearning(self.shared.root, self.shared.state).first_reference(status="confirmed",
                                                                                       skip=learned)
        except Exception:
            return None

    def _look(self):
        """Intention: the web fetcher research uses, or None where it cannot be had."""
        try:
            from warp2.research.look import web_fetcher
        except Exception:
            return None
        return web_fetcher

    def _watch(self, warp, seconds: float) -> dict:
        """How big the Eye is and how long its turn took, kept a line a turn.

        Intention: so its growth is seen as it happens — how many pairs of
        each kind, how much the saved Eye takes on disk, and how long the
        turn took — written to state/models/eye/watch.jsonl and said.
        """
        kinds: dict = {}
        for pair in warp.eye.concepts.pairs.values():
            kinds[pair.kind] = kinds.get(pair.kind, 0) + 1
        home = Path(self.shared.state) / "models" / "eye"
        size = sum(f.stat().st_size for f in home.rglob("*") if f.is_file()) if home.is_dir() else 0
        row = {"when": time.strftime("%Y-%m-%dT%H:%M:%S"), "pieces": warp.eye.pieces,
               "pairs": sum(kinds.values()), "kinds": kinds, "megabytes": size / 1e6, "seconds": seconds}
        # Intention (Andrew 2026-11-13 10:06, BUILD_LOG 1600c): how many of the pairs' kept examples this turn's
        # process was handed as the one tensor it already held, and the megabytes that were not held twice
        # (projects/behemoth_eye/pairs/kept_once.py) - what using the dehydrated form saved, as a number each turn.
        from projects.behemoth_eye.pairs import kept_once
        row["kept_once"] = kept_once.KEPT.said()
        if home.is_dir():
            with (home / "watch.jsonl").open("a", encoding="utf-8") as out:
                out.write(json.dumps(row) + "\n")
        return row

    def _earned(self) -> float:
        """How long this turn may train: its share of the time the machine has run since the last one.

        Intention: the step marks when it finished. What has passed since is
        what the rest of the machine spent, and that is what this turn is
        given, so training and everything else share the time evenly without
        a number being set anywhere. The first turn of a sitting is given the
        time since the sitting began.
        """
        # Intention (2026-10-09, fix 4.9, check C7): ITS SHARE of that time.
        # All of it, with a small share, made each turn longer than the last
        # (60 s, 1,140 s, 21,660 s): the cadence spaces turns by turn / share,
        # so the gap grew and the next turn was the whole gap. The share is
        # handed over by the turns (warp2/work/side/turns.py _run); a step run
        # on its own has the whole time, as before.
        # Intention (BUILD_LOG 929): AND NO MORE THAN ONE TURN. The gap since this step's last turn has no top —
        # it holds every other step's hours and every hour a person was waiting — and the first turn of a sitting
        # was given the time since the sitting began. Measured 2026-10-29: one turn of 11,401 s (3.2 h) that trained
        # nothing ("depth did 0, draw did 0, growth []"). The cap is the same turn length the true-image lessons use
        # while untrained (true_image_lessons.UNTRAINED_TURN_SECONDS, 10 minutes); the pool of training steps gives
        # it its next turn by worst times front, so a long gap is paid back as more turns, not one long one.
        if self.given is not None:
            return max(0.0, float(self.given))
        from warp2.work.side.true_image_lessons import UNTRAINED_TURN_SECONDS
        share = float(getattr(self, "share", 1.0) or 1.0)
        return min(float(UNTRAINED_TURN_SECONDS), max(0.0, time.monotonic() - self._since) * share)

    def child(self):
        """The turn as a child process can run it: the root, the state and the seconds this turn earned.

        Intention: the seconds are measured here, from the runner's own clock (`_earned`), so moving the turn changes
        where it runs, not how long it has. A stand-in with no state, or WARP3_EYE_INLINE=1, runs it here instead.
        """
        import os
        if os.environ.get("WARP3_EYE_INLINE") == "1" or getattr(self.shared, "state", None) is None:
            return None
        from warp2.work.side.picture_child import EyeInChild
        return EyeInChild(self.shared.root, self.shared.state, self._earned())

    def before_child(self) -> None:
        """Intention: the runner's Eye saved and let go, so the child's Eye has the card and reads the latest work."""
        from warp2.work.side.asked_child import put_down_picture_work
        put_down_picture_work()

    def after_child(self, value) -> None:
        """What the runner does once the child's turn is back.

        Intention: its own clock reset however the turn ended (BUILD_LOG 929, as `body` does); its copy of the Eye
        dropped, not saved (the child's save is the newer one); then the Eye's needs asked of a person and its finds
        named (the runner's question door, store and fleet), the Eye saved, and the turn said.
        """
        self._since = time.monotonic()
        from warp2.work.side.asked_child import put_down_picture_work
        put_down_picture_work(save=False)
        if not isinstance(value, dict) or not value.get("in_child") or "parts" not in value:
            return
        try:
            from projects.behemoth_eye.eye.warp_eye import WarpEye
            warp = WarpEye.for_state(self.shared.state)
            said = dict(value)
            self._ask(warp, warp.eye, said)
            warp.save()
            self._say(said)
        except Exception as exc:  # noqa: BLE001 - the child's training is saved and on the record; asking is extra
            from warp2.record.swallowed import noted
            noted("warp2/work/side/eye.py:EyeStep.after_child", exc)

    def _owed_raw_row(self, warp):
        """Intention (2026-11-22): the confirmed picture of a raw concept the master used and is owed a retrain for,
        or None - only rows naming an owed concept are checked."""
        reading = getattr(warp, "owed_raw", None)
        owed = reading() if reading is not None else []
        if not owed:
            return None
        from warp2.ask.visual import VisualLearning
        return VisualLearning(self.shared.root, self.shared.state).first_reference(status="confirmed", subjects=owed)

    @staticmethod
    def _pictures_set_aside(warp) -> bool:
        """Intention (BUILD_LOG 2588): whether the Eye's own picture part is set aside (eye/set_aside.py) - then
        this step teaches nothing from pictures. An Eye with no such list (a stand-in in a test) has none set aside."""
        aside = getattr(warp, "set_aside", None)
        return aside is not None and "pictures" in aside.names()

    def _retrain_owed_raw(self, warp, eye, said: dict, earned: float, trained: float) -> None:
        """Intention (Andrew, muse-468: "when the master uses the subnetwork, of any kind it should retrain that
        network"; 2026-11-22): the raw concepts the master used are learned again from their own confirmed pictures
        and their debt paid. Measured 2026-11-22: 952 of the 1,066 owed retrains could never be paid - only parts'
        classes were retrained.

        Intention (Andrew, 2026-11-30 16:25: "get it all done" - of the ways to improve things, the retrain debt;
        BUILD_LOG 2465): AS MANY AS THE TURN HAS TIME FOR, NOT ONE. Measured that day: 998 owed and 3 paid a turn,
        with a turn every few hours - weeks of debt, growing. One retrain was measured at 26 seconds in a turn of
        1,000, so the turn can pay dozens. The first is always paid; after that one more is paid only while what
        is left of the turn still holds what the raw concept's own measured pace says one takes.
        """
        paid = []
        while True:
            left = earned - (time.monotonic() - trained)
            given = self._raw_seconds(warp, max(1e-6, left))
            if paid and left < given:
                break
            row = self._owed_raw_row(warp)
            if row is None:
                break
            name = eye.named(str(row["subject"]).lower())
            began = time.monotonic()
            with eye.within(max(1e-6, given)):
                knowledge = RawFromWebTags(self.shared.state, warp, eye).learn(
                    name, row["path"], "a person's confirmed reference, again: the master used it",
                    seconds=max(1e-6, given))
            self._raw_measured(time.monotonic() - began, knowledge)
            self._raw_round_kept(given, time.monotonic() - began, knowledge)
            warp.used_by_master.paid(name, path="raw", seconds=time.monotonic() - began)
            paid.append({"concept": name, "goal_before": knowledge["goal_before"],
                         "goal_after": knowledge["goal_after"],
                         "seconds_used": round(time.monotonic() - began, 1)})
        if paid:
            # Intention: the last one is said where one used to be said, so nothing that reads this line breaks,
            # with how many were paid and the first few beside it.
            said["retrained_after_master_use"] = paid[-1]
            said["retrained_after_master_use_count"] = len(paid)
            said["retrained_after_master_use_each"] = paid[:20]   # fault: ok how many are named in the line;
            # the count beside it is the whole, and a line that names a thousand is read by nobody

    def _retrain_owed_held(self, warp, eye, said: dict, earned: float, trained: float) -> None:
        """Intention (Andrew, muse-468: "when the master uses the subnetwork, of any kind it should retrain that
        network"; BUILD_LOG 2798): the held pairs the master used are retrained from their kept token pieces in a
        share of the turn of their own - an even claimant's share of what is left, as growth is given. Read from the
        saved Eye 2026-12-08: 293 of the 330 owed were held pairs, and growth's leftover paid one a turn."""
        claims = getattr(warp, "claims", None)
        claimants = (len(claims()) if claims is not None else 0) + 2
        share = max(0.0, earned - (time.monotonic() - trained)) / claimants
        # Intention (BUILD_LOG 2800; measured 2026-12-08 12:42: the raw step and the owed raw retrain used up the turn,
        # this share was 0, the held path returned without a word and the 330 stayed owed): the held debt is a peer
        # of the raw debt under the same order, so it is given at least what the owed raw retrains took this turn,
        # and the first is paid even when that is nothing (OwedHeld.pay) - said in the line either way.
        raw_took = sum(float(p.get("seconds_used", 0.0)) for p in said.get("retrained_after_master_use_each", []))
        why = "an even claimant's share of what is left of the turn"
        if raw_took > share:
            share, why = raw_took, "what the owed raw retrains took this turn (the turn had less left)"
        from projects.behemoth_eye.eye.owed_held import OwedHeld
        with eye.within(max(1e-6, share)):
            paid = OwedHeld(eye).pay(share)
        said["retrained_held"] = {"count": len(paid), "seconds_given": round(share, 1), "why": why,
                                  "each": paid[:20]}   # fault: ok how many are named; the count is the whole
        # Intention (BUILD_LOG 2813; Muse 3375): then the owed pairs with no birth rows and no held pieces, from the
        # looks they fired on that the master used (eye/use_looks.py) - what is left of the same share, the first
        # always.
        from projects.behemoth_eye.eye.use_looks import OwedLooked
        rest = max(1e-6, share - sum(float(p.get("seconds_used", 0.0)) for p in paid))
        with eye.within(rest):
            looked = OwedLooked(eye).pay(rest)
        said["retrained_looked"] = {"count": len(looked), "seconds_given": round(rest, 1),
                                    "each": looked[:20]}   # fault: ok how many are named; the count is the whole

    def _ask(self, warp, eye, said: dict) -> None:
        """Intention: the Eye's needs asked of a person, and what it found named by the models and the web."""
        from warp2.work.side.eye_names import EyeNames
        from warp2.work.side.eye_needs import EyeNeeds
        loop = getattr(self.shared, "loop", None)
        said["needs"] = EyeNeeds(self.shared.state, loop).run(eye)
        # Intention: the web is asked only by a running loop - a step run on
        # its own (a test, a dry run) never reaches out.
        said["names"] = EyeNames(self.shared.state, loop, self._look() if loop is not None else None).run(eye)

    def body(self) -> dict:
        """Intention: raw concepts, then every part's kept set, then growth, then save — and say what happened.
        Intention (BUILD_LOG 929): the clock is reset however the turn ends, so a turn that raised does not hand the
        next one a longer gap."""
        try:
            return self._body()
        finally:
            self._since = time.monotonic()

    def _body(self) -> dict:
        """Intention: the turn itself; `body` keeps the clock."""
        from projects.behemoth_eye.eye.warp_eye import WarpEye
        started = time.time()
        warp = WarpEye.for_state(self.shared.state)
        eye = warp.eye
        said = {}
        # Intention (2026-10-09, fix 4.9, check C6): the turn's time is known
        # first, and the raw concept is trained within it — it had no limit.
        earned = self._earned()
        trained = time.monotonic()
        # Intention (BUILD_LOG 1001): the whole turn runs inside the Eye's turn clock — every look and training inside
        # it stops at the turn's end where it can stop cleanly (eye/turn_clock.py). Measured 2026-10-30: the seconds
        # reached the training but one look at a dense tag side had no clock and ran 7 hours.
        from projects.behemoth_eye.eye.turn_clock import turn
        owed_before = self._owed_count(warp)
        with turn(max(earned, 1e-6)), eye.within(earned):
            return self._owed_said(warp, owed_before, self._turn(warp, eye, said, earned, trained, started))

    @staticmethod
    def _owed_count(warp) -> dict:
        """Intention (Andrew, muse-468: "when the master uses the subnetwork, of any kind it should retrain that
        network"; 2026-11-27): how many networks the master used are owed a retrain, and how many retrains were ever
        given - read before and after each turn, so whether the debt is being paid down is seen turn by turn.
        Measured that day: 1,037 owed on the 26th, 1,028 on the 27th, only 10 paid in between."""
        # Intention (Codex 640, BUILD_LOG 2319): no record is not the same as a record that says empty - an Eye
        # without a used_by_master book reads "unavailable" with no counts, never a made-up zero.
        rows = getattr(getattr(warp, "used_by_master", None), "rows", None)
        if rows is None:
            return {"owed": None, "retrained": None, "record": "unavailable"}
        return {"owed": sum(1 for r in rows.values() if r.get("owed")),
                "retrained": sum(int(r.get("retrained", 0)) for r in rows.values()),
                "record": "read" if rows else "empty"}

    def _owed_said(self, warp, before: dict, said: dict) -> dict:
        """Intention (2026-11-27): the turn's line carries the master-use debt before and after it and what it paid."""
        after = self._owed_count(warp)
        known = before["retrained"] is not None and after["retrained"] is not None
        said["owed_retrains"] = {"owed_before": before["owed"], "owed_after": after["owed"],
                                 "paid_this_turn": after["retrained"] - before["retrained"] if known else None,
                                 "record": {"before": before["record"], "after": after["record"]}}
        # Intention (BUILD_LOG 2797; Andrew, muse-468: "of any kind it should retrain that network"): which pay path
        # can reach each owed network, or none - said only where the WARP has an Eye and a book to read.
        if getattr(warp, "eye", None) is not None and after["record"] != "unavailable":
            from warp2.record.swallowed import noted
            from warp2.work.side.owed_reach import OwedReach, confirmed_subjects
            try:
                said["owed_retrains"]["reach"] = OwedReach(
                    warp, confirmed_subjects(self.shared.root, self.shared.state)).count()
            except Exception as trouble:  # noqa: BLE001 - the count is a reading; the turn's training is kept
                noted("warp2/work/side/eye.py:EyeStep._owed_said.reach", trouble)
                said["owed_retrains"]["reach"] = {"error": f"{type(trouble).__name__}: {trouble}"}
        return said

    def _turn(self, warp, eye, said: dict, earned: float, trained: float, started: float) -> dict:
        """Intention: the turn's steps, inside the turn clock `_body` set."""
        retirements_before = len(getattr(getattr(eye, "adapters", None), "retirements", None) or [])
        # Intention (BUILD_LOG 2407): first, every proposal the lab left for a pair this Eye holds is judged -
        # before this, one was judged only when its own pair was being taught, so a proposal for a pair not taught
        # again waited for ever (three waited 23 hours). One look at the inbox folder when none waits.
        from warp2.record.swallowed import noted
        try:
            said["refined_taken"] = eye.take_every_refined_waiting()
        except Exception as trouble:  # noqa: BLE001 - the turn's training is what matters; this is said, not fatal
            noted("warp2/work/side/eye.py:EyeStep._turn.take_every_refined_waiting", trouble)
            said["refined_taken"] = {"error": f"{type(trouble).__name__}: {trouble}"}
        path = self._learned_raw()
        learned = set(json.loads(path.read_text(encoding="utf-8"))) if path.is_file() else set()
        # Intention (BUILD_LOG 2588; Andrew 2026-12-03 17:12: a part not trained in the dehydrated form is
        # "USELESS"): the raw concepts are taught from pictures inside the Eye, never through the door. While the
        # Eye's picture parts are set aside this turn teaches none - said in the turn's line, so it is seen.
        # Intention (BUILD_LOG 2636; Andrew 2026-12-03 23:01: "do not leave things like that form not on"; 2026-12-04
        # 16:03: "Then fix what is not done"): THE RAW CONCEPTS ARE LEARNED IN THE DEHYDRATED FORM. From 2588 this
        # round was simply not run while the Eye's picture parts were set aside, so on the new Eye no raw concept
        # was learned at all. Now a confirmed picture is written against the web-tag book and given as tags through
        # the door (RawFromWebTags) - the same form the picture lessons use - so the round runs again.
        said["picture_round"] = "raw concepts from confirmed pictures, as web tags through the door"
        row = self._next_raw(learned)
        if row is not None:
            # Intention (BUILD_LOG 929): the raw concept gets what is LEFT of the turn, not the whole turn again.
            # Intention (Andrew, 2026-11-01): and only ITS PART of it, by measured pace (`_raw_seconds`).
            given = self._raw_seconds(warp, max(1e-6, earned - (time.monotonic() - trained)))
            raw_began = time.monotonic()
            with eye.within(max(1e-6, given)):
                knowledge = RawFromWebTags(self.shared.state, warp, eye).learn(
                    str(row["subject"]).lower(), row["path"], "a person's confirmed reference",
                    seconds=max(1e-6, given))
            self._raw_measured(time.monotonic() - raw_began, knowledge)
            self._raw_round_kept(given, time.monotonic() - raw_began, knowledge)
            learned.add(row["digest"])
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(sorted(learned)), encoding="utf-8")
            said["raw"] = {"subject": row["subject"], "rounds": knowledge.get("rounds"),
                           "goal_before": knowledge["goal_before"], "goal_after": knowledge["goal_after"],
                           "seconds_given": round(given, 1), "seconds_used": round(time.monotonic() - raw_began, 1)}
        self._retrain_owed_raw(warp, eye, said, earned, trained)
        self._retrain_owed_held(warp, eye, said, earned, trained)
        # Intention: ONE round per kept set a turn. A pass is small on purpose
        # (turns.py); every part is also taught its set in one step each time
        # it learns, so one tensegrity round a turn is the careful part, not
        # the only learning.
        # AND FOR AS LONG AS THE REST OF THE MACHINE HAS RUN since this step
        # last finished — no more (#121). Measured on the first real run:
        # one turn took 2 h 22 m and the machine did nothing else in it. The
        # time is not a setting: it is what everything else has just spent,
        # so the Eye takes at most half the machine, and the parts inside it
        # are given that time by what they are measurably learning a second
        # (warp_eye.train_pending, eye/pace.py). Andrew, 2026-09-20: "we just
        # need to have it go on for less time".
        # Intention (2026-11-01, measured: growth was handed what the parts left, which was nothing, and decided
        # nothing in any turn that day): growth keeps an even claimant's share of what is left, set aside before the
        # parts are given theirs.
        left_now = max(1e-6, earned - (time.monotonic() - trained))
        # Intention (2026-11-07): the claims are read or the turn says why; growth is not quietly given nothing.
        # Intention (BUILD_LOG 2636): of what is truly left, not of the floor above - a turn that earned nothing
        # gives growth nothing (the floor's millionth of a second had been handed on as a share, and growth was
        # started with it; warp2/work/side/tests/test_runtime_repairs.py had been failing on that).
        growth_share = max(0.0, earned - (time.monotonic() - trained)) / (len(warp.claims()) + 2)
        said["parts"] = warp.train_pending(made=1, limit=1, seconds=max(1e-6, left_now - growth_share))
        # Intention (Andrew, 2026-11-01): the score read on held-back pieces, the old within-turn rise beside it.
        said["held_out"] = self._held_out(said["parts"])
        said["within_turn_rise"] = self._within_turn_rise(said)
        # Intention (Andrew, 2026-11-01; eye/keep_if_better.py): how many trainings were kept, and how many put back
        # because the pieces held back from them got worse.
        gates = [str(p.get("held_out_gate")) for p in said["parts"] if isinstance(p, dict) and p.get("held_out_gate")]
        said["held_out_gates"] = {g: gates.count(g) for g in sorted(set(gates))}
        said["trained_examples"] = sum(int(p.get("examples") or 0) for p in said["parts"] if isinstance(p, dict)
                                       and "class" in p) + sum(int(p.get("master taught") or 0)
                                                               for p in said["parts"] if isinstance(p, dict))
        # Intention (BUILD_LOG 929 & 2844): what the parts learned is on disk before growth begins — a turn cut here
        # keeps it, without rewriting the derived multi-GB hierarchy.json and concept_web.json twice in one turn.
        warp.save(checkpoint=True)
        # Intention: THE HOLDERS TAKE WHAT IS LEFT of the same time, not a
        # turn of their own (#121). Measured on the first real run: training
        # the synthetic holders from their tokens was more than half of a
        # 2 h 22 m turn and three of the five still answered at a coin flip.
        # They are trained inside growth, so growth is given the rest of the
        # time and shares it out the same way — by what each is measurably
        # learning a second.
        # Intention (2026-11-01, measured on the 20:39 turn: growth_share was set aside, but the parts used past what
        # they were given and growth was handed 0 s and decided nothing): the share set aside for growth is kept for
        # it even when the parts overrun theirs.
        left = max(growth_share, earned - (time.monotonic() - trained))
        said["growth"] = ([r["decision"] for r in eye.grow(seconds=left)]
                          if left > 0.0 else [])
        if not self.in_child:
            self._ask(warp, eye, said)
        said["actions"] = {name: dict(count) for name, count in warp.answers.items()}
        said["birth_rows_kept"] = self._birth_rows_said(eye, self._owed_names(warp))
        retirements_now = list(getattr(getattr(eye, "adapters", None), "retirements", None) or [])
        if len(retirements_now) > retirements_before:
            said["retirements"] = retirements_now[retirements_before:]
        warp.save()
        said["watch"] = self._watch(warp, time.time() - started)
        if self.in_child:
            # Intention: the runner asks, names and says it (`after_child`).
            said["in_child"] = True
            return said
        self._say(said)
        return said

    @staticmethod
    def _owed_names(warp):
        """Intention (BUILD_LOG 2803): the names of the networks the master used that are owed a retrain, or None when
        the WARP keeps no used_by_master book (no record is not an empty record)."""
        rows = getattr(getattr(warp, "used_by_master", None), "rows", None)
        if rows is None:
            return None
        return [name for name, row in rows.items() if row.get("owed")]

    @staticmethod
    def _birth_rows_said(eye, owed=None) -> dict:
        """Intention (BUILD_LOG 2802, Muse 3357: "does its receipt show the birth rows were kept"): the turn's line
        names each birth-row book on the Eye and how much it keeps (hidden pairs, BUILD_LOG 2799; given tokens'
        synthetic pairs, 2801), so the keeping is seen, not inferred. An Eye without a book says "none".
        BUILD_LOG 2803 (Muse 3359: "name only the owed pairs with kept rows, plus a count of owed pairs still at
        zero"): given the owed names, each book also says which owed pairs it keeps rows for, by name, and how many
        owed pairs of its kind it keeps none for - so a starved pair is not hidden behind a count."""
        said = {}
        pairs = getattr(getattr(eye, "concepts", None), "pairs", None) or {}
        for book, kind in (("hidden_birth", "hidden"), ("synthetic_birth", "synthetic")):
            kept = getattr(eye, book, None)
            try:
                said[book] = kept.count() if kept is not None else "none"
                if kept is not None and owed is not None:
                    said[book]["owed"] = EyeStep._owed_in_book(kept, kind, owed, pairs)
            except Exception as trouble:  # noqa: BLE001 - a reading; the turn's training is kept
                said[book] = {"error": f"{type(trouble).__name__}: {trouble}"}
        # Intention (BUILD_LOG 2813): the looks kept at the master's use, and which owed pairs they cover.
        # An Eye without the book (older or stand-in) says nothing of it.
        looks = getattr(eye, "use_looks", None)
        try:
            if looks is not None:
                said["use_looks"] = looks.count()
                if owed is not None:
                    said["use_looks"]["owed_with_looks"] = sorted(n for n in owed if n in looks.rows)
        except Exception as trouble:  # noqa: BLE001 - a reading; the turn's training is kept
            said["use_looks"] = {"error": f"{type(trouble).__name__}: {trouble}"}
        if owed is not None:
            said["owed_at_zero_elsewhere"] = EyeStep._owed_at_zero_elsewhere(eye, owed, pairs)
        return said

    @staticmethod
    def _owed_at_zero_elsewhere(eye, owed, pairs: dict) -> dict:
        """Intention (BUILD_LOG 2805, Muse 3361: "an owed pair at zero is still owed, whatever its kind"): the owed
        pairs of any kind other than hidden or synthetic (e.g. concept: a hidden pair since named) that no birth-row
        book keeps rows for, counted by kind - so the counts add up to every owed pair with no kept rows. It says no
        more than that: such a pair may still be paid by another path (the raw retrain)."""
        kept = set()
        for book in ("hidden_birth", "synthetic_birth"):
            kept.update(getattr(getattr(eye, book, None), "rows", None) or {})
        counts: dict = {}
        for name in owed:
            kind = getattr(pairs.get(name), "kind", None)
            if name not in kept and kind not in ("hidden", "synthetic"):
                counts[str(kind)] = counts.get(str(kind), 0) + 1
        return dict(sorted(counts.items()))

    @staticmethod
    def _owed_in_book(kept, kind: str, owed, pairs: dict) -> dict:
        """Intention (BUILD_LOG 2803): of the owed networks, those this book keeps birth rows for (named, sorted),
        and how many owed pairs of the book's kind it keeps none for (at_zero)."""
        rows = getattr(kept, "rows", None) or {}
        named = sorted(n for n in owed if n in rows)
        at_zero = sum(1 for n in owed if n not in rows and getattr(pairs.get(n), "kind", None) == kind)
        return {"named_with_rows": named, "at_zero": at_zero}

    def _say(self, said: dict) -> None:
        """Intention: the turn said in one line on the thread."""
        raw = said.get("raw")
        needs = said.get("needs") or {"asked": 0, "made": []}
        names = said.get("names") or {}
        self.shared.tell(
            "Eye: " + (f"learned '{raw['subject']}' from one confirmed picture plus made ones "
                       f"(goal {raw['goal_before']:.3f} -> {raw['goal_after']:.3f}); " if raw else "")
            + f"{len(said['parts'])} part sets trained by tensegrity; "
            + f"{len(said['growth'])} growth changes tried; "
            + f"{needs.get('asked', 0)} need(s) asked, {len(needs.get('made') or [])} action(s) made; "
            + (f"names asked for {names['pair']}" if names.get("pair") else "no names asked")
            + f"; {said['watch']['pairs']} pairs ({', '.join(f'{k} {v}' for k, v in sorted(said['watch']['kinds'].items()))}), "
            + f"{said['watch']['megabytes']:.0f} MB, {said['watch']['seconds']:.0f} s",
            parts=len(said["parts"]))
