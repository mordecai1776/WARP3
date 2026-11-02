# WARP2/warp2/work/side/eye.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/eye.py
#  Used by   : warp2/work/side/turns.py, warp2/work/side/progress.py
#              (EyeStep.progress).
#  Uses      : projects/behemoth_eye/eye/warp_eye.py (WarpEye — the WARP's one
#              Eye), warp2/ask/visual.py (VisualLearning.references — the
#              pictures a person confirmed), warp2/work/side/step.py,
#              warp2/work/side/shared.py, warp2/work/side/eye_needs.py,
#              warp2/work/side/eye_names.py, warp2/work/side/picture_child.py
#              (EyeInChild - the turn in a child process), warp2/work/side/
#              asked_child.py (put_down_picture_work); (stdlib) json, pathlib, time.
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
        path = Path(self.shared.state) / "models" / "eye" / "held_out.json"
        try:
            last = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        except (OSError, ValueError):
            last = {}
        rights, slopes, weights, now = [], [], [], {}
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
                "from": "held-back pieces, never trained on"}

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
        return given

    def _raw_measured(self, seconds: float, knowledge: dict) -> None:
        """Intention: one raw picture's cost and gain, kept for the next turn's split."""
        from projects.behemoth_eye.eye.pace import Pace
        path = self._raw_pace_path()
        try:
            kept = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        except (OSError, ValueError):
            kept = {}
        pace = Pace.of(kept)
        gain = float(knowledge.get("goal_before") or 0.0) - float(knowledge.get("goal_after") or 0.0)
        pace.add(max(0.0, gain), seconds, 1)
        pace.into(kept)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(kept), encoding="utf-8")
        except OSError:
            pass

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
        where it runs, not how long it has. A stand-in with no state, or WARP2_EYE_INLINE=1, runs it here instead.
        """
        import os
        if os.environ.get("WARP2_EYE_INLINE") == "1" or getattr(self.shared, "state", None) is None:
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
        with turn(max(earned, 1e-6)), eye.within(earned):
            return self._turn(warp, eye, said, earned, trained, started)

    def _turn(self, warp, eye, said: dict, earned: float, trained: float, started: float) -> dict:
        """Intention: the turn's steps, inside the turn clock `_body` set."""
        path = self._learned_raw()
        learned = set(json.loads(path.read_text(encoding="utf-8"))) if path.is_file() else set()
        row = self._next_raw(learned)
        if row is not None:
            reader = eye.heads.readers["picture"]
            data, meta = reader.read(row["path"])
            meta.origin.maker, meta.origin.how = str(row["subject"]), "captured"
            # Intention (BUILD_LOG 929): the raw concept gets what is LEFT of the turn, not the whole turn again.
            # Intention (Andrew, 2026-11-01): and only ITS PART of it, by measured pace (`_raw_seconds`).
            given = self._raw_seconds(warp, max(1e-6, earned - (time.monotonic() - trained)))
            raw_began = time.monotonic()
            with eye.within(max(1e-6, given)):
                knowledge = eye.learn_raw(str(row["subject"]).lower(), eye.heads.take("picture", data, meta),
                                          "a person's confirmed reference", seconds=max(1e-6, given))
            self._raw_measured(time.monotonic() - raw_began, knowledge)
            learned.add(row["digest"])
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(sorted(learned)), encoding="utf-8")
            said["raw"] = {"subject": row["subject"], "rounds": knowledge.get("rounds"),
                           "goal_before": knowledge["goal_before"], "goal_after": knowledge["goal_after"],
                           "seconds_given": round(given, 1), "seconds_used": round(time.monotonic() - raw_began, 1)}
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
        try:
            growth_share = left_now / (len(warp.claims()) + 2)
        except Exception:  # noqa: BLE001 — with no claims read, growth is given what the parts leave, as before
            growth_share = 0.0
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
        # Intention (BUILD_LOG 929): what the parts learned is on disk before growth begins — a turn cut here keeps it.
        warp.save()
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
        warp.save()
        said["watch"] = self._watch(warp, time.time() - started)
        if self.in_child:
            # Intention: the runner asks, names and says it (`after_child`).
            said["in_child"] = True
            return said
        self._say(said)
        return said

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
