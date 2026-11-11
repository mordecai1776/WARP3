# WARP2/warp2/work/side/turns.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/turns.py
#  Used by   : warp2/work/loop.py (Loop.run, once per pass).
#  Uses      : warp2/work/side/{shared,asked,depth_lessons,true_image_lessons,images,triage,games,code,make_code,house_steps,logic,maths,fleet,
#              proofs,pairs,eye,chat,wise_men,inflate,builds,models_life,gate_candles,break_down,refine,turn_book,blender,capability,make_eye,tag_catchup,practice,doctor,assemble_webs,tag_types,keep_outputs,raw_capture_backlog,seed,share,picture_concepts,picture_pull}.py, warp2/work/cadence.py (via the
#              loop), warp2/ask/waiting.py, warp2/record/pathway.py (act),
#              warp2/work/lanes.py (which steps this process's lane owns),
#              warp2/work/side/failures.py (StepFailures — spacing a step that
#              keeps failing), warp2/work/side/self_repair.py (SelfRepair),
#              warp2/work/side/repair_temperature.py (the step history a
#              repair is read against),
#              warp2/work/side/progress.py (learning progress and the shares
#              worked out from it).
#  Description:
#    Gives the side steps their turns inside Loop.run. At most one side step a
#    pass, chosen in rotation from the ones the cadence says are due, and each
#    one run through the pathway so it has a stop check, a deadline and a
#    journal entry.
#  User intention (Andrew, 2026-09-18):
#    "First we need to make sure all of the parts are hooked up inside of it."
#    Chose: hook them into Loop.run, not keep the hand-made loop.
#    2026-11-09 19:05 (BUILD_LOG 1484): the model house's two turns.
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path

from warp2.work.side.asked import AskedImageStep, ImageFeedbackStep
from warp2.work.side.assemble_webs import AssembleWebsStep
from warp2.work.side.blender import BlenderStep
from warp2.work.side.break_down import BreakDownStep
from warp2.work.side.picture_concepts import PictureConceptsStep
from warp2.work.side.concept_datasets_step import ConceptDatasetsStep
from warp2.work.side.graph_play import EvolveOnGraphStep
from warp2.work.side.house_steps import HouseDrawStep, TagLoraStep
from warp2.work.side.picture_pull import PicturePullStep
from warp2.work.side.capability import CapabilityStep
from warp2.work.side.components import ComponentsStep
from warp2.work.side.builds import BuildRecord
from warp2.work.side.chat import ChatStep
from warp2.work.side.code import CodeStep
from warp2.work.side.depth_lessons import DepthLessonsStep
from warp2.work.side.true_image_lessons import TrueImageLessonsStep
from warp2.work.side.doctor import DoctorSweepStep
from warp2.work.side.eye import EyeStep
from warp2.work.side.failures import StepFailures
from warp2.work.side.fleet import FleetStep
from warp2.work.side.games import GamesStep
from warp2.work.side.gate_candles import GateCandlesStep
from warp2.work.side.images import ImagesStep
from warp2.work.side.inflate import InflateStep
from warp2.work.side.keep_outputs import KeepOutputsStep
from warp2.work.side.raw_capture_backlog import RawCaptureBacklogStep
from warp2.work.side.logic import LogicStep
from warp2.work.side.make_eye import MakeEyeStep
from warp2.work.side.make_code import MakeCodeStep
from warp2.work.side.maths import MathStep
from warp2.work.side.practice import PracticeStep
from warp2.work.side.tag_catchup import TagCatchUpStep
from warp2.work.side.tag_types import TagTypesStep
from warp2.work.side.models_life import ModelLifeStep
from warp2.work.side.pairs import PairsStep
from warp2.work.side.proofs import ProofStep
from warp2.work.side.refine import RefineStep
from warp2.work.side.publish import PublishStep
from warp2.work.side.keep_kg_small import KeepKgSmallStep
from warp2.work.side.seed import SeedStep
from warp2.work.side.share import ShareStep
from warp2.work.side.self_repair import SelfRepair
from warp2.work.side.shared import Shared
from warp2.work.side.webs import WebsStep
from warp2.work.side.wise_men import WiseMenStep
from warp2.work.side.triage import TriageStep
from warp2.work.side.turn_book import TurnBook
from warp2.record.swallowed import noted


def _says_untrained(step) -> bool:
    """Intention: a step's own answer to "still untrained?"; a step whose answer breaks keeps its usual place."""
    try:
        return bool(step.untrained())
    except Exception as exc:
        noted("warp2/work/side/turns.py:_says_untrained", exc)
        return False


class _AdaptiveShare(float):
    """A numeric share for old callers that also recalculates when called."""

    def __new__(cls, base, current):
        """Intention: make a float of the base share that also keeps the function giving the current share."""
        obj = float.__new__(cls, base)
        obj._current = current
        return obj

    def __call__(self):
        """Intention: work out the share again now, when called."""
        return float(self._current())

# Intention: the order the hand-made loop ran them in, kept, so the rotation
# starts where it always started — except that feedback now comes before the
# asked picture. Urgent steps are checked in this order, and what a person
# said about a subject must be learned before that subject is made again.
# Intention (Andrew, 2026-10-25; BUILD_LOG 659): the Eye learning depth from
# exact depth maps, its drawings shown in the Pictures tab, beside the picture work.
# Intention (Andrew, 2026-10-26: "We have to start at true point of view";
# BUILD_LOG 708): stage 1, the lens-bending error concept taught from the
# lesson well on true frames, beside the picture work.
# Intention: the dataset step first among equals (Andrew, 2026-09-24: "lets
# do that just to test it to see what it looks for") — a step never run goes
# first in list order (turn_book.py), so first here means it runs next.
ORDER = (RefineStep, DoctorSweepStep, MakeEyeStep, TagCatchUpStep, PracticeStep, CapabilityStep, ComponentsStep, ImageFeedbackStep, AskedImageStep, DepthLessonsStep, TrueImageLessonsStep, ImagesStep, TriageStep, GamesStep,
         # Intention (Andrew, 2026-11-08 20:44: code "should be looking for new types of code ... different ways to
         # write different types of codes ... looking for examples as well"; BUILD_LOG 1466): tasks with tests and
         # examples found, written, fixed and written other ways (warp2/work/side/make_code.py).
         CodeStep, MakeCodeStep,
         # Intention (Andrew, 2026-11-09 19:05: "holds models like ollama and comfy could inside the warp ... add back
         # in loras ... keep the bulk on the eye still"; BUILD_LOG 1484): the house draws a person's ask once beside the
         # Eye's own work, and one house model learns a little of the Eye's tags (warp2/work/side/house_steps.py).
         HouseDrawStep, TagLoraStep,
         LogicStep, MathStep, FleetStep, ProofStep, PairsStep, BlenderStep, EyeStep, ChatStep, WiseMenStep, InflateStep, KeepOutputsStep,
         WebsStep, AssembleWebsStep, TagTypesStep, ModelLifeStep, GateCandlesStep, BreakDownStep,
         PictureConceptsStep, PicturePullStep,
         # Intention (Andrew, 2026-10-28: "Evolve on graph ... try to add that in too"; BUILD_LOG 894): the graph plays
         # against itself.
         EvolveOnGraphStep,
         # Intention (Andrew, 2026-11-01: "Wait have the warp itself do it"): the Eye's raw captures written before
         # they were dehydrated when made, a bounded batch a turn, into the KG (warp2/work/side/raw_capture_backlog.py).
         RawCaptureBacklogStep,
         # Intention (Andrew, 2026-11-10 21:17: "Build it all in and have it active as needed in it building itself";
         # BUILD_LOG 1504): the warp keeps its own knowledge graph dehydrated with web tags, each closed segment read
         # back before it counts (warp2/work/side/keep_kg_small.py).
         KeepKgSmallStep,
         # Intention (Andrew, 2026-11-02: "we need to get it building the warp seed"; BUILD_LOG 1073): the warp grows
         # its own seed from the tree when the tree moved (warp2/work/side/seed.py).
         SeedStep,
         # Intention (Andrew, 2026-11-03: "all of the ones connected should have the same updating public kg"; BUILD_LOG
         # 1155): the public side out to this machine's feed, and every other machine's in (warp2/work/side/share.py).
         ShareStep,
         # Intention (Andrew, 2026-11-10 02:13: "we need an automatic"; BUILD_LOG 1492): what is public - the seed
         # when it moved, every new chunk of the public feed - checked for anything that could help someone into a
         # machine, and sent to the public place (warp2/work/side/publish.py). After the seed and the share, so it
         # sends what they just made.
         PublishStep,
         # Intention (Andrew, 2026-10-28; BUILD_LOG 868): the concept pairs fed by the dataset generation system.
         # (BUILD_LOG 895: kept last, where Andrew's design test reads it.)
         ConceptDatasetsStep)

# Intention (Andrew, 2026-10-25: "focus on getting the depth map going and
# then the eye will have a semi 3d view to work off of"; BUILD_LOG 669): the
# depth lessons lead every general training round. Found 2026-10-26: the
# round goes longest-waiting first, so learn_depth came after eight other
# steps and taught 3 frames in 90 minutes.
# Intention (Andrew, 2026-10-26, on pausing depth "while stage 1 (visual
# acuity, the true image) is built": "Yeah, that's probably a good idea";
# BUILD_LOG 753): the true-image lessons are the stage being built, so they
# are in the focus too. Found 2026-10-27: after the well's first step passed,
# the step was no longer "untrained" and waited its longest-waiting turn —
# no lesson from 04:18 to 05:55 UTC (it had taught every ~10 minutes).
FOCUS_FIRST = ("learn_depth", "learn_true_image")


class SideTurns:
    """Which side step runs this pass, and running it through the one door.

    Intention: ONE STEP A PASS. A pass is small on purpose, so a pass that
    goes wrong loses one step. The hand-made loop ran all nine every round,
    one after another, and that was the three and four hour gaps in the
    journal with nothing written.
    """

    def __init__(self, loop, score: int) -> None:
        """Intention: one shared ingestor and pairs trainer for all steps; the score is the loop's."""
        self.loop = loop
        self.score = int(score)
        self.shared = Shared(loop)
        self.steps = [cls(self.shared) for cls in ORDER]
        self.builds = BuildRecord(self.shared)
        # Intention: WHO WAITED LONGEST GOES NEXT, kept on disk. A position
        # held in memory started again at the first step on every restart, and
        # the warp restarts on every code change — so the last four steps in
        # ORDER had never had one turn (found 2026-09-24).
        self.book = TurnBook(self.shared.state / "work" / "side_turns.json")
        # Intention (2026-10-04): whether the last turn given while a person
        # waited was one of the machine's own (`_fair_turn`) — the asked work
        # goes next, so they take turns one each.
        self.gave_fair_turn = False
        # Intention (BUILD_LOG 671): whether the last turn was an untrained step's, so the next goes to the others once.
        self.gave_untrained_turn = False
        # Intention (2026-10-09, check A1): every turn given in this run is
        # numbered, so two turns of one step in one pass (the urgent turn and
        # the round) never share a receipt key and the second is never handed
        # the first one's answer instead of running.
        self.turns_given = 0
        # Intention: EACH STEP'S FAILURE STREAK, FROM THE RECORD. Read once
        # here so a restart does not make a broken step's next turn free. See
        # warp2/work/side/failures.py for what was measured.
        receipts = getattr(getattr(loop, "pathway", None), "receipts", None)
        lane = getattr(getattr(receipts, "journal", None), "path", None)
        self.failures = StepFailures(lane or (self.shared.state / "receipts" / "receipts.jsonl"),
                                     [s.verb for s in self.steps])
        self.repair = SelfRepair(loop, self.shared)
        # Intention (2026-10-09, fix 6.1, check E4): A NEW FILE FOR THE NEW
        # RULE. side_gains.json was written by the old rule (any "ok" = 1.0,
        # every score at its 2.0 cap); reading it would carry those made-up
        # gains into the new shares. It is left on disk, unread.
        self._gain_path = self.shared.state / "work" / "side_progress.json"
        self._gains, self._rates, self._observations = {}, {}, {}
        self._levels, self._seconds = {}, {}
        self._read_gains()

    def _read_gains(self) -> dict[str, float]:
        """Read each step's measured progress record across restarts; the smoothed progress by step.

        Intention: what is on disk is taken into this lane's copy, entry by
        entry (score, rate, last level, seconds, observations), so a restart
        goes on from the record, not from nothing.
        """
        # Intention (2026-11-07): a torn gains file stops the lane rather than losing the other lane's records.
        from warp2.record.kept_file import read_kept
        data = read_kept(self._gain_path, dict)
        if not isinstance(data, dict):
            from warp2.record.kept_file import UnreadableKept
            raise UnreadableKept(f"{self._gain_path} holds a {type(data).__name__}, not the gains dict")
        for name, row in data.items():
            if isinstance(row, dict):
                self._take_row(str(name), row)
        return self._gains

    def _take_row(self, name: str, row: dict) -> None:
        """Intention: one step's saved record into this lane's copy; a field that is not a number is left out."""
        for field, into in (("score", self._gains), ("rate", self._rates),
                            ("level", self._levels), ("seconds", self._seconds)):
            got = row.get(field)
            if isinstance(got, (int, float)) and not isinstance(got, bool):
                into[name] = float(got)
        if isinstance(row.get("observations"), dict):
            self._observations[name] = row["observations"]

    def _row(self, name: str) -> dict:
        """Intention: one step's record as it is written to disk."""
        return {"score": self._gains.get(name), "rate": self._rates.get(name),
                "level": self._levels.get(name), "seconds": self._seconds.get(name),
                "observations": self._observations.get(name, {})}

    def _write_gains(self, verb: str) -> dict:
        """The record written with this step's own entry, every other step's as the file has it; what was written.

        Intention (2026-10-04, review): MERGED, NOT OVERWRITTEN, as the turn
        book is (turn_book.py). The card lane and the web lane each wrote
        their whole copy, so each wiped the other's measures. Under the
        file's lock, what is on disk is read first: the other steps' entries
        are taken from it (and into this lane's own copy), and only this
        step's entry is this lane's.
        """
        from warp2.record.locks import Lock
        from warp2.util import atomic_write_bytes
        self._gain_path.parent.mkdir(parents=True, exist_ok=True)
        mine = self._row(verb)
        with Lock(self._gain_path, forever=True):
            self._read_gains()
            self._take_row(verb, mine)
            names = set(self._gains) | set(self._levels) | set(self._observations) | {verb}
            payload = {name: self._row(name) for name in sorted(names)}
            atomic_write_bytes(self._gain_path, json.dumps(payload, indent=1, sort_keys=True).encode("utf-8"))
        return payload

    def _observe(self, verb: str, gain: float) -> None:
        """Intention: the running mean and spread of a step's measured progress (Welford).

        Intention (2026-10-04, review): m2 is kept beside the variance — it was
        read back as m2 but only the variance was written, so every turn's
        spread started again from nothing.
        """
        obs = self._observations.get(verb, {})
        count = int(obs.get("count", 0)) + 1
        old_mean = float(obs.get("mean", 0.0)) if count > 1 else 0.0
        mean = old_mean + (gain - old_mean) / count
        m2 = (float(obs.get("m2", 0.0)) if count > 1 else 0.0) + (gain - old_mean) * (gain - mean)
        self._observations[verb] = {"count": count, "mean": mean, "m2": m2, "variance": m2 / max(count - 1, 1)}

    def _record_gain(self, step, done: dict):
        """Take what this turn learned into the step's record; the turn's gain, None when nothing was measured.

        Intention (2026-10-09, fix 6.1, check E4): the measure is learning
        progress (warp2/work/side/progress.py `turn_progress`): the step's own
        words, the common words, or how much its score rose. An "ok" with no
        measure changes nothing — it had counted as a gain of 1.0, so the
        steps that did nothing measurable took the biggest shares. A failure
        is a turn that gained nothing. The update's weights add to one.
        """
        from warp2.work.side import progress
        verb = step.verb
        gain, level = progress.turn_progress(step, done, self._levels.get(verb))
        level_moved = level is not None and level != self._levels.get(verb)
        if level is not None:
            self._levels[verb] = level
        if gain is None:
            if level_moved:
                self._write_gains(verb)
            return None
        seconds = float((done or {}).get("seconds") or 0.0)
        self._gains[verb] = progress.smoothed(self._gains.get(verb), gain)
        self._seconds[verb] = progress.smoothed(self._seconds.get(verb), seconds)
        self._rates[verb] = progress.rate_of(self._gains[verb], self._seconds[verb])
        self._observe(verb, gain)
        self._tell_store(step, done, gain)
        payload = self._write_gains(verb)
        try:
            from warp2.work.policy_snapshot import save
            save(self.shared.state / "work" / "adaptive_policy_snapshot.json",
                 gains=payload, budgets={}, roster={})
        except Exception:
            # Intention: the snapshot is a copy for reading; the record above
            # is already written, so a snapshot that fails loses nothing.
            pass
        return gain

    def _tell_store(self, step, done: dict, gain: float) -> None:
        """Intention: the measured progress as a fact in the store, where tags and allocators read the same thing.

        A scheduler record must never turn a side step's turn into a loop
        failure; the pathway's receipt still has the outcome if this fails.
        """
        try:
            self.loop.store.assert_fact(
                f"part:{step.verb}", "has", attr="adaptive_gain",
                value={"score": round(self._gains[step.verb], 6), "observed": round(gain, 6),
                       "outcome": str((done or {}).get("outcome") or ""),
                       "target": str((done or {}).get("target") or "")})
        except Exception as exc:
            noted("warp2/work/side/turns.py:SideTurns._tell_store", exc)

    def shares(self, learning_share) -> dict:
        """The cadence share for each learning step, worked out again every time it is read.

        Intention: practice follows competence, like training. The rest keep
        the cadence's ordinary share, so they are left out of this dict.
        Intention (2026-10-09, fix 6.1, check E4): each share is the learning
        share times the step's factor from its measured progress per second
        (progress.py `share_factors`), read from the record AS IT IS NOW —
        the shares had been worked out once, at start-up.
        """
        from warp2.work.side import progress
        from warp2.train.focus import step_paused
        verbs = [s.verb for s in self.steps if s.learning
                 and not step_paused(getattr(getattr(self, "shared", None), "state", None), s.verb)]
        base = learning_share() if callable(learning_share) else float(learning_share)

        def current(verb: str) -> float:
            """Intention: one step's share now: the learning share times its progress factor, at most 1."""
            given = learning_share() if callable(learning_share) else float(learning_share)
            factor = progress.share_factors(self._rates, verbs).get(verb, 1.0)
            return min(1.0, float(given) * factor)
        return {verb: _AdaptiveShare(float(base), lambda verb=verb: current(verb)) for verb in verbs}

    def take(self, cadence, occurrence: str = "") -> dict | None:
        """Run the next due side step, or nothing.

        Intention: SOMEBODY WAITING COMES FIRST. Andrew, 2026-09-12: a user
        job may take the whole machine, its own work must hand control back.
        These are its own work, so they stand down while a person waits.
        """
        if self.loop.pathway.stop.raised():
            return None
        # Intention: the cadence spaces a failing step by its streak.
        cadence.minds(self.failures)
        # Intention: WHAT A PERSON ASKED FOR GOES FIRST, whatever the cadence
        # says and even while the waiting mark is up — the mark is for the
        # machine's own work, and this is not that.
        # Intention: ONLY THE STEPS THIS PROCESS'S LANE OWNS (warp2/work/lanes.py)
        # — the dataset search is the web lane's while it is alive.
        lane = getattr(self.loop, "lane", None)
        from warp2.train.focus import step_paused
        mine = [step for step in self.steps if (lane is None or lane.takes_step(step.verb))
                and not step_paused(getattr(getattr(self, "shared", None), "state", None), step.verb)]
        urgent = [step for step in mine if step.urgent()]
        if urgent:
            fair = self._fair_turn(mine, urgent, cadence)
            if fair is not None:
                return self._run(fair, cadence, occurrence)
            self.gave_fair_turn = False
            return self._run(urgent[0], cadence, occurrence)
        if self.someone_waiting() and not self._fair_while_waiting(mine, cadence):
            return None
        by_verb = {step.verb: step for step in mine}
        # Intention (Andrew, 2026-10-26: "Set training as priaiorty if things
        # are untrained"; BUILD_LOG 671): a learning step whose work is still
        # untrained goes before the machine's other work, without waiting out
        # its cadence spacing — after what a person asked for. Turns go one
        # each: after an untrained step's turn, the longest-waiting other step
        # that is due gets one, so nothing else starves.
        chosen = self._untrained_first(mine, by_verb, cadence)
        if chosen is not None:
            return self._run(chosen, cadence, occurrence)
        # Intention (BUILD_LOG 903): the steps that are not training keep their own order — longest waiting first.
        # (BUILD_LOG 900 sorted them "closest first", which put every step that is not training in front of the
        # training it meant to bring back.) Training is chosen above, by worst times front.
        for verb in self.book.longest_waiting([step.verb for step in mine]):
            if cadence.due(verb):
                return self._run(by_verb[verb], cadence, occurrence)
        return None

    def _untrained_first(self, mine: list, by_verb: dict, cadence):
        """Intention: the training step to run now — the worst at its job, weighted by how near the front it is
        (warp2/train/worst_first.py) — or None when this lane has no training step.

        Intention (Andrew, 2026-10-29; BUILD_LOG 903): EVERY training step is in the pool, trained or not, proven or
        not: "It should constantly train everything, but you're constantly trying to train the thing that was worst
        in accordance with training the things that are closest to the front." Nothing is held back for being
        unproven: "The fact that it hasn't proven something shouldn't be a barrier."
        Turns still go one each (BUILD_LOG 671): after a training turn, the longest-waiting step that is not training
        and is due gets one, so the machine's other work never starves. Before (BUILD_LOG 753, 900), only the
        untrained steps and FOCUS_FIRST were in this pool and the one slot after each went closest-ring first, with
        ring 0 (not training) sorting ahead of every ring — measured 2026-10-29: code, logic, maths, chat and the
        wise men had not run in 10 to 20 days and did not run in the five hours after 900.
        """
        training = [step for step in mine if step.learning]
        if not training:
            self.gave_untrained_turn = False
            return None
        if getattr(self, "gave_untrained_turn", False):
            for verb in self.book.longest_waiting([s.verb for s in mine if not s.learning]):
                if cadence.due(verb):
                    self.gave_untrained_turn = False
                    return by_verb[verb]
        self.gave_untrained_turn = True
        return by_verb[self._worst_first(training)]

    def _worst_first(self, training: list) -> str:
        """Intention: of the training steps, the one worst times front picks — error from `_error_of`, the wait from
        the turn book; a learning step the front does not name stands behind the last it does."""
        import time
        from warp2.train.front import Front, training_front
        from warp2.train.worst_first import Candidate, WorstFirst
        front = Front(list(training_front().order) + [step.verb for step in training])
        now = time.time()
        pool = [Candidate(step.verb, self._error_of(step), self.book.waited(step.verb, now)) for step in training]
        return WorstFirst(front).pick(pool)

    def _error_of(self, step) -> float | None:
        """Intention: how bad a step is at its job, 0 good to 1 as bad as it gets — the step's own `competence`
        (1 - how good), else the level the record kept for it, else None: never measured, as bad as it gets."""
        hook = getattr(step, "competence", None)
        if callable(hook):
            try:
                got = hook()
                if got is not None:
                    return 1.0 - float(got)
            except Exception as exc:  # noqa: BLE001 — a step whose reading breaks keeps its usual weight
                noted("warp2/work/side/turns.py:SideTurns._error_of", exc)
        level = getattr(self, "_levels", {}).get(step.verb)
        return None if level is None else 1.0 - float(level)

    def _fair_turn(self, mine: list, urgent: list, cadence):
        """The machine's own step that gets a turn before the asked work goes again, or None.

        Intention (Andrew, 2026-10-04, chose "Fair turns"): what a person asked
        for still goes first, but any of the machine's own steps that has
        waited longer than one whole turn of the asked work (one full round of
        a picture) gets one turn, and then the asked work goes again — one
        each, in turn, longest waiting first. Found that day: a picture asked
        for on Sep 28 had kept 19 of the 28 side steps from running for six
        days. Nothing is set by hand: one turn of the asked work is the
        measure, and before it has finished one, nothing is let in.
        """
        took = [cadence.last_took(step.verb) for step in urgent]
        took = [t for t in took if t is not None]
        if not took:
            return None
        lap = max(took)
        asked = {step.verb for step in urgent}
        own = [step.verb for step in mine if step.verb not in asked]
        by_verb = {step.verb: step for step in mine}
        if getattr(self, "gave_fair_turn", False):
            return None
        for verb in self.book.longest_waiting(own):
            if self.book.waited(verb) > lap and cadence.due(verb):
                self.gave_fair_turn = True
                return by_verb[verb]
        return None

    def fair_for(self, name: str, cadence) -> bool:
        """Whether the loop's own work called `name` (a phase) may run now though a person's request is open.

        Intention (Andrew, 2026-10-04, "Fair turns"): the same rule as the side
        steps (`_fair_turn`) for a phase's own work — research, wiring,
        training: once it has waited longer than one whole turn of the asked
        work it gets one turn, then the asked work goes again. Before the
        asked work has finished a turn in this sitting, nothing is let in.
        """
        if self.gave_fair_turn:
            return False
        took = [cadence.last_took(step.verb) for step in self.steps if step.urgent()]
        took = [t for t in took if t is not None]
        if not took or self.book.waited(str(name)) <= max(took):
            return False
        self.gave_fair_turn = True
        return True

    def _fair_while_waiting(self, mine: list, cadence) -> bool:
        """Whether this lane's own steps may run though a person is waiting on another lane.

        Intention (2026-10-04, "Fair turns"; review: the picture downloads
        stood down exactly while the picture they serve was waiting): the
        waiting mark is raised by the card lane while it makes what was
        asked. The web lane (downloads and research, its own process, no
        graphics card) never competes with that work, so its steps run in
        turn as usual. The card lane, with nothing of its own asked, still
        stands down for a person waiting on another window.
        """
        lane = getattr(self.loop, "lane", None)
        return bool(lane is not None and getattr(lane, "web", False))

    def someone_asked(self) -> bool:
        """Intention: whether a step this lane owns has a person's request still open (its `urgent`)."""
        lane = getattr(self.loop, "lane", None)
        return any((lane is None or lane.takes_step(step.verb)) and step.urgent() for step in self.steps)

    def take_urgent(self, cadence, occurrence: str = "") -> dict | None:
        """Run a step a person is waiting on, or nothing.

        Intention: in the action cycle (warp2/work/phases.py) what was asked
        for is looked at on every pass, whatever the phase; the machine's own
        side steps wait for the general training phase.
        """
        if self.loop.pathway.stop.raised():
            return None
        lane = getattr(self.loop, "lane", None)
        for step in self.steps:
            if (lane is None or lane.takes_step(step.verb)) and step.urgent():
                return self._run(step, cadence, occurrence)
        return None

    def take_round(self, cadence, occurrence: str = "", first=()) -> list:
        """Every due side step, once each, longest-waiting first; what ran.

        Intention: the general training phase — "general training of projects
        and datasets it can find and anything else" (Andrew, 2026-09-24) — is
        a round of every side step that is due, not one.
        """
        ran, seen = [], set()
        # Intention: Andrew's focus (FOCUS_FIRST) leads, then the needs below.
        from warp2.train.closeness import closest_first
        first = tuple(closest_first(FOCUS_FIRST)) + tuple(verb for verb in first if verb not in FOCUS_FIRST)
        # Intention: WHAT NEEDS TRAINING MOST GOES FIRST (warp2/make/
        # training_needs.py): the steps that answer the biggest needs, when
        # due, before the rest of the round in its usual order.
        by_verb = {step.verb: step for step in self.steps}
        lane = getattr(self.loop, "lane", None)
        for verb in first:
            step = by_verb.get(verb)
            if (step is not None and verb not in seen and cadence.due(verb)
                    and (lane is None or lane.takes_step(verb))):
                seen.add(verb)
                ran.append(self._run(step, cadence, occurrence))
        while not self.loop.pathway.stop.raised():
            done = self.take(cadence, occurrence=occurrence)
            verb = str((done or {}).get("verb") or "") if isinstance(done, dict) else ""
            if done is None or (verb and verb in seen):
                break
            seen.add(verb)
            ran.append(done)
            if len(ran) >= len(self.steps):
                break
        return ran

    def _run(self, step, cadence, occurrence: str) -> dict:
        """Intention: one step through the one door, with its cost measured."""
        from warp2.train.focus import step_paused
        if step_paused(getattr(getattr(self, "shared", None), "state", None), step.verb):
            # A human pause is neither productive progress nor a failure.
            # Do not consume cadence, make a child, or alter a failure streak.
            return {"did": "paused", "verb": step.verb, "why": "Andrew's Eye/images focus"}
        # Intention (2026-10-09, fix 4.9): the step is told its share of the
        # machine, so a step that sizes its own turn sizes it by that share.
        share_for = getattr(cadence, "share_for", None)
        step.share = share_for(step.verb) if share_for is not None else 1.0
        cadence.took_its_turn(step.verb)
        self.book.ran(step.verb)
        self.turns_given += 1
        occ = f"{occurrence}:{self.turns_given}"
        # Intention (Andrew, 2026-10-08: "go on with 3"): A STEP THAT HANDS
        # BACK A CHILD BODY RUNS IN A CHILD PROCESS — the runner keeps beating
        # while it works. The step lets go of what it must before, and takes
        # back what it must after (warp2/work/side/step.py child).
        body = step.child()
        if body is not None:
            step.before_child()
            # Intention (Andrew, 2026-11-10 17:10: "Put it in everywhere"; BUILD_LOG 1499): EVERY CHILD BODY RUNS
            # INSIDE ITS STEP'S TURN. A step run here already does (`_turn_of`); a child body did only when it opened
            # a clock itself, and train_pairs' did not (it ran 6 hours). A step that opens its own turn once what it
            # works on is loaded keeps doing so (`opens_its_turn`).
            if getattr(step, "opens_its_turn", False) is not True:
                from warp2.work.side.clocked_child import ClockedChild
                body = ClockedChild(body, self._turn_seconds(step))
        # Intention (BUILD_LOG 1008): a step run here runs inside its own turn — every look the Eye takes for it ends
        # with the turn (eye/turn_clock.py). The turn is the step's own measure when it has one (`turn_seconds` or
        # `_earned`), else the one-turn cap the trainers share, by this step's share of the machine. A child body
        # opens its own clock in the child (blender_turn).
        with self._turn_of(step, body is not None):
            done = self.loop.pathway.act(
                step.verb, body if body is not None else step, target=step.target, mutating=True,
                score=self.score, basis="side step, spaced by its measured cost",
                occurrence=occ, isolate=body is not None, produced=step.produced)
        if body is not None:
            step.after_child((done or {}).get("value"))
        # Intention: the turn says which step it was, so a round can stop when
        # a step comes round again (`take_round` reads it; the pathway's own
        # answer does not carry the verb).
        if isinstance(done, dict):
            done.setdefault("verb", step.verb)
        spent = cadence.that_took(step.verb)
        self._learn_from(step, done, spent)
        return done

    @staticmethod
    def _turn_of(step, in_child: bool):
        """Intention (BUILD_LOG 1008): the turn clock a step runs inside here — none for a child body (it opens its own)."""
        from contextlib import nullcontext
        if in_child:
            return nullcontext()
        # Intention (Andrew, 2026-11-01; warp2/work/side/eye.py `opens_its_turn`): a step that opens its own turn once
        # what it works on is loaded is not clocked here as well — the sooner clock would count its loading.
        if getattr(step, "opens_its_turn", False) is True:
            return nullcontext()
        from projects.behemoth_eye.eye.turn_clock import turn
        return turn(SideTurns._turn_seconds(step))

    @staticmethod
    def _turn_seconds(step) -> float:
        """Intention (BUILD_LOG 1008; 1499: one measure for a step run here and for one run in a child): the seconds
        a step's turn is given - its own measure when it has one (`turn_seconds` or `_earned`), else the one-turn cap
        the trainers share, by this step's share of the machine."""
        seconds = None
        for name in ("turn_seconds", "_earned"):
            own = getattr(step, name, None)
            if callable(own):
                try:
                    seconds = float(own())
                except Exception as exc:  # noqa: BLE001
                    # Intention (2026-11-07): a step whose own measure fails is not run on a substituted number; the
                    # turn is refused with the reason, and the journal says so.
                    raise RuntimeError(f"{getattr(step, 'verb', step)}: its own turn measure ({name}) failed: "
                                       f"{type(exc).__name__}: {exc}") from exc
                break
        if seconds is None:
            from warp2.work.side.true_image_lessons import UNTRAINED_TURN_SECONDS
            seconds = float(UNTRAINED_TURN_SECONDS) * float(getattr(step, "share", 1.0) or 1.0)
        return max(float(seconds), 1e-6)

    def _learn_from(self, step, done: dict, spent: float) -> None:
        """Keep the streak, and turn a failure into work to fix it.

        Intention: "ok" ends the streak. A halt or a replay says nothing about
        the step, so it changes nothing. Anything else is a failure: the streak
        grows, and the file the error came from is offered as revise work.
        """
        outcome = str((done or {}).get("outcome") or "")
        # Intention (open item b, 2026-10-17): the step's history as it stood
        # before this turn, for a repair offered now, and this turn's measure
        # with the other steps' mean gain as the drift candle, for a repair
        # already closed. The repair is read as a temperature, not passed.
        before = self._before_turn(step.verb)
        gain = self._record_gain(step, done)
        measure = {"gain": gain, "seconds": (done or {}).get("seconds"),
                   "others": self._others_gain(step.verb),
                   "stepped_past": ((done or {}).get("entry") or {}).get("stepped_past") or {}}
        try:
            self.repair.after_turn(step.verb, outcome, str((getattr(step, "broke_at", {}) or {}).get("path") or ""),
                                   measure)
        except Exception as exc:
            if isinstance(done, dict):
                done["repair_check"] = f"{type(exc).__name__}: {exc}"
        if outcome == "ok":
            self.failures.worked(step.verb)
            return
        if outcome in ("halted", "already_done", ""):
            return
        error = str((done or {}).get("error") or outcome)
        weight = self.failures.failed(step.verb, error, spent)
        try:
            done["repair"] = self.repair.offer(step.verb, getattr(step, "broke_at", {}) or {},
                                               error, weight, before)
        except Exception as exc:
            done["repair"] = {"offered": False, "why": f"{type(exc).__name__}: {exc}"}

    def _others_gain(self, verb: str):
        """Intention: the mean smoothed gain of every other measured step — the drift candle; None when there are none."""
        others = [float(v) for k, v in self._gains.items() if k != verb and v is not None]
        return sum(others) / len(others) if others else None

    def _before_turn(self, verb: str) -> dict:
        """Intention: the step's smoothed gain and seconds and the others' mean, before this turn changes them."""
        from warp2.work.side.repair_temperature import RepairTemperature
        return RepairTemperature.before(self._gains.get(verb), self._seconds.get(verb), self._others_gain(verb))

    def after_pass(self, result: dict, occurrence: str = "") -> dict | None:
        """Write the pass's gate verdicts into the training blocks.

        Intention: through the pathway too. It writes, so it gets a receipt
        and a journal line like any other write.
        """
        if not isinstance(result, dict) or not self.builds.wanted(result):
            return None
        return self.loop.pathway.act(
            self.builds.verb, self.builds, target="state:training_blocks",
            args=(result,), mutating=True, score=self.score,
            basis="the gate's verdict on this pass's writes",
            occurrence=str(occurrence), isolate=False,
            produced=("state:training_blocks",))

    def someone_waiting(self) -> bool:
        """Intention: the same check training uses. If it cannot be read, nobody is waiting."""
        try:
            from warp2.ask.waiting import Waiting
            return bool(Waiting(self.loop.state).says())
        except Exception:
            return False
