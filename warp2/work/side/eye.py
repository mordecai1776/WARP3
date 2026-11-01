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
#              warp2/work/side/eye_names.py; (stdlib) json, pathlib, time.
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

    def __init__(self, shared) -> None:
        """Intention: from here, the machine's own clock — what it spends between this step's turns."""
        super().__init__(shared)
        self._since = time.monotonic()

    def progress(self, value) -> float | None:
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

    def _learned_raw(self) -> Path:
        """Intention: where the pictures already learned raw are named, beside the Eye."""
        return Path(self.shared.state) / "models" / "eye" / "raw_learned.json"

    def _next_raw(self, learned: set):
        """Intention: the first confirmed picture not yet learned raw, or None."""
        try:
            from warp2.ask.visual import VisualLearning
            rows = VisualLearning(self.shared.root, self.shared.state).references(status="confirmed")
        except Exception:
            return None
        for row in rows:
            if row.get("digest") not in learned and row.get("subject"):
                return row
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
        from warp2.work.side.true_image_lessons import UNTRAINED_TURN_SECONDS
        share = float(getattr(self, "share", 1.0) or 1.0)
        return min(float(UNTRAINED_TURN_SECONDS), max(0.0, time.monotonic() - self._since) * share)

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
            knowledge = eye.learn_raw(str(row["subject"]).lower(), eye.heads.take("picture", data, meta),
                                      "a person's confirmed reference",
                                      seconds=max(1e-6, earned - (time.monotonic() - trained)))
            learned.add(row["digest"])
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(sorted(learned)), encoding="utf-8")
            said["raw"] = {"subject": row["subject"], "rounds": knowledge.get("rounds"),
                           "goal_before": knowledge["goal_before"], "goal_after": knowledge["goal_after"]}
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
        said["parts"] = warp.train_pending(made=1, limit=1,
                                           seconds=max(1e-6, earned - (time.monotonic() - trained)))
        # Intention (BUILD_LOG 929): what the parts learned is on disk before growth begins — a turn cut here keeps it.
        warp.save()
        # Intention: THE HOLDERS TAKE WHAT IS LEFT of the same time, not a
        # turn of their own (#121). Measured on the first real run: training
        # the synthetic holders from their tokens was more than half of a
        # 2 h 22 m turn and three of the five still answered at a coin flip.
        # They are trained inside growth, so growth is given the rest of the
        # time and shares it out the same way — by what each is measurably
        # learning a second.
        left = max(0.0, earned - (time.monotonic() - trained))
        said["growth"] = ([r["decision"] for r in eye.grow(seconds=left)]
                          if left > 0.0 else [])
        from warp2.work.side.eye_names import EyeNames
        from warp2.work.side.eye_needs import EyeNeeds
        loop = getattr(self.shared, "loop", None)
        said["needs"] = EyeNeeds(self.shared.state, loop).run(eye)
        # Intention: the web is asked only by a running loop — a step run on
        # its own (a test, a dry run) never reaches out.
        said["names"] = EyeNames(self.shared.state, loop, self._look() if loop is not None else None).run(eye)
        said["actions"] = {name: dict(count) for name, count in warp.answers.items()}
        warp.save()
        said["watch"] = self._watch(warp, time.time() - started)
        raw = said.get("raw")
        self.shared.tell(
            "Eye: " + (f"learned '{raw['subject']}' from one confirmed picture plus made ones "
                       f"(goal {raw['goal_before']:.3f} -> {raw['goal_after']:.3f}); " if raw else "")
            + f"{len(said['parts'])} part sets trained by tensegrity; "
            + f"{len(said['growth'])} growth changes tried; "
            + f"{said['needs']['asked']} need(s) asked, {len(said['needs']['made'])} action(s) made; "
            + (f"names asked for {said['names']['pair']}" if said["names"].get("pair") else "no names asked")
            + f"; {said['watch']['pairs']} pairs ({', '.join(f'{k} {v}' for k, v in sorted(said['watch']['kinds'].items()))}), "
            + f"{said['watch']['megabytes']:.0f} MB, {said['watch']['seconds']:.0f} s",
            parts=len(said["parts"]))
        return said
