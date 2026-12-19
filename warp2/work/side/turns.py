# WARP3/warp2/work/side/turns.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/turns.py
#  Used by   : warp2/work/loop.py (Loop.run, once per pass).
#  Uses      : warp2/work/side/{shared,asked,eye_book_small,depth_lessons,sound_lessons,video_lessons,volume_lessons,true_image_lessons,images,triage,games,code,make_code,house_steps,logic,maths,fleet,
#              proofs,pairs,eye,chat,wise_men,inflate,builds,models_life,gate_candles,break_down,refine,turn_book,blender,capability,make_eye,tag_catchup,practice,doctor,assemble_webs,tag_types,keep_outputs,raw_capture_backlog,dehydrate_rest,to_the_kg,pieces_book,shelf_reread,whole_papers,research_reliability,seed,share,picture_concepts,picture_pull}.py, warp2/work/cadence.py (via the
#              loop), warp2/ask/waiting.py, warp2/record/pathway.py (act),
#              warp2/work/lanes.py (which steps this process's lane owns),
#              warp2/control/reload_waiting.py (a round makes way for a reload, BUILD_LOG 2537),
#              warp2/work/side/failures.py (StepFailures — spacing a step that
#              keeps failing), warp2/work/side/self_repair.py (SelfRepair),
#              warp2/work/side/repair_temperature.py (the step history a
#              repair is read against),
#              warp2/work/side/need.py (BUILD_LOG 2719 - each learning step's share and place by its need),
#              warp2/work/side/progress.py (learning progress and the shares
#              worked out from it).
#              warp2/room/disk.py (BUILD_LOG 2868 - what each step takes of the drive).
#              warp2/work/loop.py (take_what_was_asked - what a person asked
#              for, taken between the steps of a training round).
#  Description:
#    Gives the side steps their turns inside Loop.run. At most one side step a
#    pass, chosen in rotation from the ones the cadence says are due, and each
#    one run through the pathway so it has a stop check, a deadline and a
#    journal entry.
#  User intention (Andrew, 2026-09-18):
#    "First we need to make sure all of the parts are hooked up inside of it."
#    Chose: hook them into Loop.run, not keep the hand-made loop.
#    2026-11-09 19:05 (BUILD_LOG 1484): the model house's two turns.
#    2026-11-13 17:27 (BUILD_LOG 1614c): "ok make sure it all goes in the kg and
#    keep going" - a training round takes what was asked for between its steps.
#    (BUILD_LOG 2290) A step refused for no room on the machine is not failed:
#    its turn is given back (train_eye, 2026-11-26 16:46 UTC, refused in 5 s,
#    then waited out a whole spacing with a failure streak on top).
#  2026-11-30 (BUILD_LOG 2447): a step's line carries the turn it was given (turn_seconds).
#  2026-12-11 (BUILD_LOG 2868): a step's take of the drive is measured; one the drive cannot hold now stands aside.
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
# Intention (Andrew, 2026-11-23 10:57): the Eye taught real sound and real video, as the depth lessons teach photos.
from warp2.work.side.picture_lessons import PictureLessonsStep
from warp2.work.side.sound_lessons import SoundLessonsStep
from warp2.work.side.video_lessons import VideoLessonsStep
# Intention (BUILD_LOG 2843): the 3-D lessons, as change forms through the 3-D door.
from warp2.work.side.volume_lessons import VolumeLessonsStep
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
from warp2.work.side.practice_draw import PracticeDrawStep
from warp2.work.side.tag_catchup import TagCatchUpStep
from warp2.work.side.tag_types import TagTypesStep
from warp2.work.side.models_life import ModelLifeStep
from warp2.work.side.pairs import PairsStep
from warp2.work.side.proofs import ProofStep
from warp2.work.side.refine import RefineStep
from warp2.work.side.publish import PublishStep
from warp2.work.side.publish_source import PublishSourceStep
from warp2.work.side.keep_kg_small import KeepKgSmallStep
from warp2.work.side.dehydrate_rest import DehydrateRestStep
from warp2.work.side.to_the_kg import ToTheKgStep
from warp2.work.side.eye_book_small import KeepEyeBookSmallStep
from warp2.work.side.lab_mine import MineTheLabStep
from warp2.work.side.mine_lessons import MineLessonsStep
from warp2.work.side.needs_tags import NeedsTagsStep
from warp2.work.side.pieces_book import PiecesBookStep
from warp2.work.side.shelf_reread import ShelfRereadStep
from warp2.work.side.whole_papers import WholePapersStep
from warp2.work.side.research_reliability import ResearchReliabilityStep
from warp2.work.side.seed import SeedStep
from warp2.work.side.share import ShareStep
from warp2.work.side.self_repair import SelfRepair
from warp2.work.side.shared import Shared
from warp2.work.side.webs import WebsStep
from warp2.work.side.wise_men import WiseMenStep
from warp2.work.side.triage import TriageStep
from warp2.work.side.turn_book import TurnBook
from warp2.work.side.dehydrated_lessons import DehydratedLessonsStep
from warp2.work.side.eye_from_models import EyeFromModelsStep
from warp2.work.side.kg_checks import KgChecksStep
from warp2.work.side.kg_note_contest import KgNoteContestStep
from warp2.work.side.turn_judge import JudgeTurnsStep
from warp2.work.side.tag_repair import TagRepairStep
from warp2.work.side.kg_own_layers import KgCombineStep, KgOwnNotesStep
from warp2.work.side.sentence_roles import SentenceRolesStep
from warp2.work.side.worker_areas import WorkerAreasStep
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
ORDER = (RefineStep, DoctorSweepStep, MakeEyeStep, TagCatchUpStep, PracticeStep, CapabilityStep, ComponentsStep, ImageFeedbackStep, AskedImageStep, DepthLessonsStep, SoundLessonsStep, VideoLessonsStep, PictureLessonsStep, VolumeLessonsStep, TrueImageLessonsStep, ImagesStep, TriageStep, GamesStep,
         # Intention (Andrew, 2026-11-08 20:44: code "should be looking for new types of code ... different ways to
         # write different types of codes ... looking for examples as well"; BUILD_LOG 1466): tasks with tests and
         # examples found, written, fixed and written other ways (warp2/work/side/make_code.py).
         CodeStep, MakeCodeStep,
         # Intention (Andrew, 2026-11-09 19:05: "holds models like ollama and comfy could inside the warp ... add back
         # in loras ... keep the bulk on the eye still"; BUILD_LOG 1484): the house draws a person's ask once beside the
         # Eye's own work, and one house model learns a little of the Eye's tags (warp2/work/side/house_steps.py).
         HouseDrawStep, TagLoraStep,
         # Intention (Andrew, 2026-11-22 16:50: "we need to get the action side fixed"; BUILD_LOG 3022): when no
         # person waits, the Eye practises drawing one subject it has pictures of, so its draw action learns when
         # drawing is right (warp2/work/side/practice_draw.py).
         PracticeDrawStep,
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
         # Intention (Andrew, 2026-11-14 22:25: "a system to look for nondehydrated things and dehydrates them and puts
         # them in the smaller kg"; BUILD_LOG 1651c): everything else the warp holds that is not in its small form yet -
         # the KG's new facts, the state's text, the connection web - found and kept small inside the turn, what is
         # still waiting (and what has no small form yet) said (warp2/work/side/dehydrate_rest.py).
         DehydrateRestStep,
         # Intention (Andrew, 2026-11-26: "Let's build a folder for all the new ones from this side to go and dehydrated
         # and compressed to the kg from there."; BUILD_LOG 2257): WARP3/to_the_kg/ brought into the KG each turn, every
         # file proved byte for byte first, his design sent in each time it changes (warp2/work/side/to_the_kg.py).
         ToTheKgStep,
         # Intention (Andrew, 2026-11-23 18:25-18:28: "it should not be possible for the tag system to produce things
         # bigger than they were before" - "then fix it"; BUILD_LOG 2218): the Eye's tensor book swept, its room given
         # back and its tensors made smaller, every turn it gets (warp2/work/side/eye_book_small.py).
         KeepEyeBookSmallStep,
         # Intention (Andrew, 2026-11-27 23:02: "make this lab a continued space to mine for better configurations";
         # 2026-11-28 13:10: "so it is not done finish it"; BUILD_LOG 2374): the lab's mine for the Eye's concept pairs is
         # the warp's own step - its next readings each turn, in a child, off the card (warp2/work/side/lab_mine.py).
         MineTheLabStep,
         # Intention (Andrew, 2026-11-29 15:19: "we need to get a part of the eye learning on both of them to
         # internalize their results to the eye in case we need them in the future"; BUILD_LOG 2428): one part of
         # the Eye is taught what BOTH mines found - the lab's settings and the compression knobs - so what they
         # read is inside the Eye and not only in their records (warp2/mines/lessons.py).
         MineLessonsStep,
         # Intention (Andrew, 2026-11-18 16:03: "have it mine a little each run and a little each time it saves
         # something"; BUILD_LOG 1600w): one more of the warp's own files mapped onto the pieces book's shelves each
         # turn, or a shelf kept again or dug into; the files themselves are only read (warp2/work/side/pieces_book.py).
         PiecesBookStep,
         # Intention (BUILD_LOG 3005; Muse 3855; Andrew's protocol: keep everything, measure it, show it): every file on
         # the pieces book's shelves read back again, a turn at a time, as its own step - so the check goes on when the
         # book's own turn is sick; it rests as long as a whole re-read took (warp2/work/side/shelf_reread.py).
         ShelfRereadStep,
         # Intention (0250n, Andrew 2026-11-20 02:47): a short look, each turn, for what is not dehydrated yet and
         # what has no tag yet; it changes nothing, it keeps the list (warp2/work/side/needs_tags.py).
         NeedsTagsStep,
         # Intention (Andrew, 2026-11-19 17:23: "if it doesn't keep the whole paper it keeps a link to it ... we
         # should be able to handle keeping the whole paper now"; BUILD_LOG 1800p): every paper given a link to the
         # whole of it, and the arXiv ones fetched as their source text and kept (warp2/work/side/whole_papers.py).
         WholePapersStep,
         # Intention (Andrew, 2026-11-19 17:43: "a degree of reliability to research when it is not the main source
         # that we can get form all the models that touch it with a reason"; BUILD_LOG 1845r): one model asked about
         # one source a turn; joined on the source when all have said (warp2/work/side/research_reliability.py).
         ResearchReliabilityStep,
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
         # Intention (Andrew, 2026-12-03 03:14: "And does this update the same as the seed" - "Do so"): the tree's
         # own source, checked the same way and for his private words, recorded and sent to its own repository
         # (warp2/work/side/publish_source.py).
         PublishSourceStep,
         # Intention (Andrew, 2026-10-28; BUILD_LOG 868): the concept pairs fed by the dataset generation system.
         # (BUILD_LOG 895: kept last, where Andrew's design test reads it.)
         ConceptDatasetsStep,
         # Intention (Andrew, 2026-12-01 01:20: "then lets get the sentence parts in"; BUILD_LOG 2482): the parts
         # of a sentence, found from where words sit in the warp's own prose and kept, so text can be tagged by
         # what KIND of word a word is - the half code has had since 2026-09-23 (warp2/parts/atoms.py).
         SentenceRolesStep,
         # Intention (Andrew, 2026-12-01 04:37: "have the eye training on the dehydrated form"; BUILD_LOG 2483):
         # one segment of the record a turn, its web tags broken into the smaller things they are built from, and
         # the Eye taught which of the dehydration's ways will say the next part. Once it can call that, the Eye
         # is one more way in the mixture, where a way that earns no weight costs the record nothing.
         DehydratedLessonsStep,
         # Intention (BUILD_LOG 2597; Andrew 2026-12-03 20:49: "Everything that is done by a model should train the
         # eye on that task"): the Eye taught every kind of work the models do, from the record of their answers.
         EyeFromModelsStep,
         # Intention (Andrew, 2026-12-01: the layered KG; BUILD_LOG 2500): the inference web, in the order it
         # has to run in. A note on each source first, because there is nothing to read together until there
         # are notes; then the layer above, which stops by itself when the web stops getting deeper; then the
         # logic, maths and common-error passes, which read what the other two wrote and write what they find
         # as contenders in the same KG.
         # Intention (BUILD_LOG 2534, Andrew 2026-12-02 15:14: "the warp should use the tools it already has to
         # combine parts of previous layers to make the new layers"): THE LAYERS ARE BUILT BY THE WARP'S OWN TOOLS
         # NOW - the first note read out of the store and its grades, every layer above made by combining the
         # parts of the layers below. The two turns that ASKED A MODEL for them (kg_notes.py, kg_insight.py) are
         # out of the order, kept in their files with their tests: measured 2026-12-02, one ask took 498 seconds
         # and gave the asking's own line back, and all fifteen notes a model ever wrote were that line.
         KgOwnNotesStep,
         KgCombineStep,
         KgChecksStep,
         # Intention (BUILD_LOG 2607; Andrew 2026-12-03 23:49: every note kept, "they should compete to stay",
         # judged "and continue to be judged ... and if it thinks it is not better than what it can to it make
         # another submission of the note"): the notes on each piece of data put before every model as a judge,
         # the best set to stand, an unhappy judge's own note asked for - round after round.
         # Intention (Andrew, 2026-12-17 21:58: "segregate models to continuous task such as one for the gui one
         # for model research and one for another part ... where when we build that model makes sure the parts of
         # that part it is looking into is the best that can be there and follows the intentions of why it is
         # there"): every part of the tree given to whoever has held the most work in it, and one part a turn read
         # against its own headers (warp2/work/side/worker_areas.py).
         WorkerAreasStep,
         KgNoteContestStep,
         # Intention (BUILD_LOG 2609; Andrew 2026-12-04 00:46: "set these kind of results as failures and tack them
         # on the models recorded ... each model take turns playing the role of judged ... The pass conditions
         # should be improvement or proof best possible on current machine"; "make the judge a new warp step that
         # goes over anything new"): one model at a time, in its turn, judges every new finished turn; a turn that
         # gave nothing is a failure on the record of the model that did it.
         JudgeTurnsStep,
         # Intention (BUILD_LOG 2613; Andrew 2026-12-04 01:17: tag repair on the judge step, "and keep it elsewhere
         # in a deeper way the judge will be for the newest and the other will be for older things"): the whole KG
         # gone over, a stretch a turn, every thing's tags repaired by what the tag types say now.
         TagRepairStep)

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
# Intention (Andrew, 2026-12-03 16:38: "I have repeated and constantly stated and demanded the the eye learn and work
# through dehydrated forms"; 17:07: "IS HAS NOT BEEN DONE YET"): THE EYE'S LESSONS ON THE DEHYDRATED FORM ARE IN HIS
# FOCUS. Seen 17:06 the same day: with the step second on the training front (BUILD_LOG 2578), the first training
# turn after the restart still went to learn_math - the front only weights the pick, and a round opens with this
# list. A thing he has asked for since September leads the round; it does not wait to be picked.
# (BUILD_LOG 2593; Andrew 2026-12-03 20:08, of the Eye working from dehydrated forms: "Then reset it and get it
# changed") the sound and video lessons are lessons on the dehydrated form now (web tags through the door) and
# lead the round with it. Seen that evening: after two restarts the round's training turn went to train_chat and
# no sound lesson in the new form had run in an hour.
# (BUILD_LOG 2605; Andrew 2026-12-03 23:01: "do not leave things like that form not on") the picture lessons in the
# dehydrated form (the curated pictures as web tags) lead the round with the sound and video lessons.
# (BUILD_LOG 2621; Andrew 2026-09-19: "every part that trains gets tensegrity"; 2026-12-04 01:36: "Is the tensegrety
# training system still being used?") train_eye is the step that runs the tensegrity round on every part's kept
# examples. Measured 2026-12-04: the new Eye (started 2026-12-03 evening) had had no train_eye turn in 9 hours and
# its tensegrity map (maps.json) was empty - the lesson steps above teach by a plain weighted step and took every
# focus turn. It is in the focus now, last, so the lessons still lead.
# (BUILD_LOG 2714; Andrew 2026-12-05 19:31: "The chat should work and be trained the same way as the rest of it")
# the chat's training is in the focus with the rest of the Eye's lessons. Measured 2026-12-06 02:5x UTC: train_chat
# had not had a turn in 1,777 minutes - its learning share was nought (7 turns, every one scored 0.0, because the Eye
# could not speak - BUILD_LOG 2710), and a nought share is never picked, so it could never show it had got better.
FOCUS_FIRST = ("learn_depth", "learn_true_image", "learn_the_dehydrated_form", "teach_eye_what_models_did",
               "learn_sounds", "learn_videos", "learn_pictures", "learn_volumes", "train_chat", "train_eye")


def _keep_take_back(state, back: dict) -> None:
    """Intention (BUILD_LOG 2861): the last take-back of each child step, kept in state/work/take_back.json with the
    time it ended, so a filing can read the after_child sample the journal line could not carry. A state folder
    that cannot be written loses only this note."""
    if state is None:
        return
    import json
    import os
    from datetime import datetime, timezone
    path = os.path.join(str(state), "work", "take_back.json")
    try:
        with open(path, encoding="utf-8") as handle:
            kept = json.load(handle)
        if not isinstance(kept, dict):
            kept = {}
    except (OSError, ValueError):  # fault: ok - no note yet, or a torn one: this take-back starts it afresh
        kept = {}
    kept[back.get("for") or "?"] = dict(back, at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path + ".tmp", "w", encoding="utf-8") as handle:
            json.dump(kept, handle, indent=1, sort_keys=True)
        os.replace(path + ".tmp", path)
    except OSError:  # fault: ok - only this note is lost; the turn goes on
        return


def refused_for_room(done) -> bool:
    """Intention (BUILD_LOG 2290): whether a turn was refused by the supervisor because the machine had no room for
    the step's child (warp2/record/supervisor.py: outcome "refused", run isolated, its memory says nought room) -
    the machine's state, not anything the step did. Read from the journal entry the pathway hands back."""
    if not isinstance(done, dict) or done.get("outcome") != "refused":
        return False
    entry = done.get("entry") if isinstance(done.get("entry"), dict) else done
    if not entry.get("isolated"):
        return False
    memory = entry.get("memory")
    return isinstance(memory, dict) and "needed_mb" in memory and memory.get("room_mb") == 0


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
        # Intention (BUILD_LOG 2261): the steps that had a turn in the round being taken (none outside a round).
        self._round_ran: set = set()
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
        (progress.py `share_factors`, set aside by BUILD_LOG 2720 for the need
        factor below), read from the record AS IT IS NOW — the shares had been
        worked out once, at start-up.
        """
        from warp2.work.side import progress
        from warp2.train.focus import step_paused
        verbs = [s.verb for s in self.steps if s.learning
                 and not step_paused(getattr(getattr(self, "shared", None), "state", None), s.verb)]
        base = learning_share() if callable(learning_share) else float(learning_share)

        by_verb = {s.verb: s for s in self.steps}

        def current(verb: str) -> float:
            """Intention: one step's share now: the learning share times its NEED factor, at most 1.

            Intention (BUILD_LOG 2719; Andrew 2026-12-05 22:57: "What is trained on should be a open system that dose
            what has the most need and that includes how things are doing to where things that are mostly trained
            have less need. To where the worst is done the most."): the factor is the step's need - one less how good
            its own measure says it is, all the need there is while it has none - over the mean need of the learning
            steps (need.py). It was the measured progress per second (progress.py), which gave the most to what was
            already improving and nought to a step that had never improved - train_chat had no turn for 31 hours."""
            from warp2.work.side.need import joined_errors, need_factors
            given = learning_share() if callable(learning_share) else float(learning_share)
            # Intention (BUILD_LOG 2720): the older ranked needs (training_needs.py) count in, as the round's order does.
            own = {v: self._error_of(by_verb[v]) for v in verbs if v in by_verb}
            factor = need_factors(joined_errors(own, getattr(self, "_answered", {}))).get(verb, 1.0)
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
        mine = self._fits_the_room(mine)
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
        fallen = self._behind_first(mine, cadence)
        if fallen is not None:
            return self._run(fallen, cadence, occurrence)
        for verb in self.book.longest_waiting([step.verb for step in mine]):
            if cadence.due(verb):
                return self._run(by_verb[verb], cadence, occurrence)
        return None

    def _fits_the_room(self, mine: list) -> list:
        """The steps that may take this turn, given the room there is right now.

        Intention (Andrew, 2026-11-29 19:00: "the memory should not work like that it should adapt to what is
        there with what it is doing"): WHEN THE ROOM IS SHORT THE WORK NARROWS, IT DOES NOT WAIT. The warp used to
        sleep between passes until the rest of the machine gave memory back (warp2/work/memory_gate.py) and say
        "Paused for memory" in the window. Now a short room means the turn goes to a step that sizes its own work
        to the room, piece by piece, as it goes (`Step.sizes_itself`) - the dehydration, the tag finding, the
        mines' lessons - all of which have real work waiting at any size. With room again, every step is back in
        the running on its own order, and nothing here changes what a person asked for: that is chosen above.
        A machine that cannot say what is free is never narrowed (warp2/room/tight.py).
        Intention (BUILD_LOG 2868, 2026-12-11: C: full; assemble_webs grew its file with 55 MB free and
        teach_eye_what_models_did lost 1,447 s to "no space left"): THE DRIVE NARROWS THE WORK TOO. A step that took more
        of the drive last time than is free now stands aside until there is room (warp2/room/disk.py); a step never
        measured is tried and measured.
        """
        mine = self._fits_the_disk(mine)
        try:
            from warp2.room.tight import tight
            if not tight():
                return mine
        except Exception as exc:  # noqa: BLE001 - a room that cannot be read leaves every step in the running
            noted("warp2/work/side/turns.py:SideTurns._fits_the_room", exc)
            return mine
        fits = [step for step in mine if getattr(step, "sizes_itself", False)]
        return fits or mine

    def _fits_the_disk(self, mine: list) -> list:
        """Intention (BUILD_LOG 2868): the steps the state's drive can hold now, by what each took of it last time; every
        step when there is no state or the record cannot be read."""
        state = getattr(getattr(self, "shared", None), "state", None)
        if state is None:
            return mine
        try:
            from warp2.room.disk import fits_the_disk
            return fits_the_disk(state, mine)
        except Exception as exc:  # noqa: BLE001 - a drive that cannot be read leaves every step in the running
            noted("warp2/work/side/turns.py:SideTurns._fits_the_disk", exc)
            return mine

    def _behind_first(self, mine: list, cadence=None):
        """Intention (2026-11-22): of the steps that are not training, the one that has waited longest among those
        whose upkeep has fallen behind (Step.behind), or None. A step that cannot tell, or whose telling breaks,
        is not behind.
        Intention (BUILD_LOG 2261): ONCE A ROUND. A step that has already had a turn in this round (`take_round`) is not
        put first again in it. Measured 2026-11-26: three steps that stay behind (the Eye's book, the shared feed, the
        folder to the KG) took every turn that was not training, a round ends when a step comes round again, and 20
        steps had not run for 48 to 55 hours.
        Intention (BUILD_LOG 2274): EVERY OTHER SLOT. Measured 2026-11-26 15:50 UTC, after 2261: the same steps had
        still not run (59 to 64 hours) - a live round has only a few slots that are not training before a training
        step comes round again, and the four steps that stay behind (the Eye's book, the KG kept small, the shared
        feed, the folder to the KG) filled them every round. So right after a behind step had the slot, the next
        slot goes to the longest-waiting step as usual; the behind steps still go first every other time. Like 2261,
        this holds inside a round (`take_round`); a lone `take` before any round is as it was."""
        if getattr(self, "_in_round", False) and getattr(self, "_gave_behind", False):
            self._gave_behind = False
            return None
        ran = getattr(self, "_round_ran", None) or set()
        by_verb = {step.verb: step for step in mine if not step.learning and step.verb not in ran}
        behind = []
        for verb in self.book.longest_waiting(list(by_verb)):
            try:
                if by_verb[verb].behind():
                    behind.append(verb)
            except Exception as exc:  # noqa: BLE001 - a step that cannot say keeps its usual place
                noted("warp2/work/side/turns.py:SideTurns._behind_first", exc)
        if not behind:
            return None
        # Intention (BUILD_LOG 2481, measured 2026-12-01): BEING BEHIND IS A CLAIM, NOT A TRUMP. 2261 gave the
        # behind steps one slot a round and 2274 every other slot, and the same starvation was measured a third
        # time: the KG-keeping family (share_public_kg, weigh_the_gate, bring_the_folder_to_the_kg,
        # keep_the_kg_small, keep_eye_book_small) had all run within the hour while fourteen other steps had
        # waited 33 to 65 hours - keep_papers_whole and say_how_reliable_research_is 65 h, the seed and the public
        # KG 33 h. Maintenance steps are behind BY NATURE, so a flag that always wins always wins.
        # Both claims are now weighed the same dimensionless way: HOW MANY OF ITS OWN WAITS A STEP HAS WAITED,
        # waited(verb) / cadence.wait(verb) - its cost over its share of the machine, which is already measured for
        # every step. The greatest claim goes. A step behind by a little loses to one that has waited a thousand
        # times its own gap; a step badly behind still beats one that just ran. No number is chosen anywhere.
        best_behind = max(behind, key=lambda v: self._claim(v, cadence))
        if cadence is not None:
            over = [step.verb for step in mine if not step.learning and step.verb not in ran
                    and step.verb not in behind and cadence.due(step.verb)]
            if over and max(self._claim(v, cadence) for v in over) > self._claim(best_behind, cadence):
                # Intention: the slot goes to that step instead - the caller's own longest-waiting-and-due loop
                # picks it up, which is where a step that is not behind is chosen.
                return None
        self._gave_behind = True
        return by_verb[best_behind]

    def _claim(self, verb: str, cadence) -> float:
        """How strong this step's claim on the next turn is: how many of its own waits it has waited.

        Intention (BUILD_LOG 2481): `waited / wait` - dimensionless, so a four-second step ignored for 65 hours
        and an hour-long one ignored for three can be set against each other without a number being picked for
        either. A step that has never run, or whose wait cannot be measured, has waited forever and goes first.
        """
        waited = self.book.waited(verb)
        gap = None
        if cadence is not None:
            try:
                gap = float(cadence.wait(verb))
            except Exception as exc:  # noqa: BLE001 - a step whose wait cannot be measured is taken as overdue
                noted("warp2/work/side/turns.py:SideTurns._claim", exc)
        if not gap or gap <= 0.0:
            return float("inf")
        return waited / gap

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
        # Intention (BUILD_LOG 2484, measured 2026-12-01): A ROUND IS EVERY DUE STEP ONCE (take_round), SO A TRAINING
        # STEP THAT HAS HAD ITS TURN THIS ROUND IS OUT OF THE POOL UNTIL THE NEXT ONE. Before, the worst training step
        # was picked again after the round's first list had already run it; the round saw the repeat and ended. So
        # each round gave the steps that are not training exactly ONE slot, and the worst picture step a second turn
        # it was not due - which is why keep_papers_whole and the others still waited 70 h after 2481.
        if getattr(self, "_in_round", False):
            ran = getattr(self, "_round_ran", None) or set()
            training = [step for step in training if step.verb not in ran]
        if not training:
            self.gave_untrained_turn = False
            return None
        if getattr(self, "gave_untrained_turn", False):
            fallen = self._behind_first(mine, cadence)
            if fallen is not None:
                self.gave_untrained_turn = False
                return fallen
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

    def _by_need(self) -> tuple:
        """Intention (BUILD_LOG 2719): every learning step, most need first (need.py by_need) - his focus at the front
        of the front, then the training front, then the rest of the learning steps."""
        import time
        from warp2.train.closeness import closest_first
        from warp2.train.front import Front, training_front
        from warp2.work.side.need import by_need
        learning = [step for step in self.steps if step.learning]
        names = list(dict.fromkeys(list(closest_first(FOCUS_FIRST)) + [step.verb for step in learning]))
        front = Front(list(dict.fromkeys(list(closest_first(FOCUS_FIRST)) + list(training_front().order) + names)))
        by_verb = {step.verb: step for step in learning}
        now = time.time()
        from warp2.work.side.need import joined_errors
        # Intention (BUILD_LOG 2720): a step's own measure joined with the biggest older need it answers.
        errors = joined_errors({n: self._error_of(by_verb[n]) for n in names if n in by_verb},
                               getattr(self, "_answered", {}))
        waited = {n: self.book.waited(n, now) for n in names}
        return tuple(by_need(names, errors, waited, front))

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

    def take_round(self, cadence, occurrence: str = "", first=(), needs=()) -> list:
        """Every due side step, once each, longest-waiting first; what ran.

        Intention: the general training phase — "general training of projects
        and datasets it can find and anything else" (Andrew, 2026-09-24) — is
        a round of every side step that is due, not one.
        """
        ran, seen = [], set()
        # Intention (BUILD_LOG 2261): the steps that had a turn in this round - a step fallen behind goes first once a
        # round, not every other turn (`_behind_first`).
        self._round_ran = seen
        # Intention (BUILD_LOG 2720): the ranked needs the loop measured (training_needs.py, Andrew 2026-09-24) - each
        # step's biggest need it answers - kept for the order below and for the shares.
        from warp2.work.side.need import answered_needs
        self._answered = answered_needs(needs)
        # Intention (BUILD_LOG 2274): inside a round a behind step goes first every other slot (`_behind_first`).
        self._in_round, self._gave_behind = True, False
        # Intention: Andrew's focus (FOCUS_FIRST) leads, then the needs below.
        # Intention (BUILD_LOG 2719; Andrew 2026-12-05 22:57: "a open system that dose what has the most need ... To
        # where the worst is done the most"): the round's training goes in order of NEED - every learning step, not a
        # fixed list - error times the front plus how long each has waited (need.py by_need, the worst-first rule of
        # 2026-10-29). His focus is the front of that front, so it weighs most where the need is the same.
        # Intention (BUILD_LOG 2720): a step the ranked needs named that is not a learning step (the gate's weighing,
        # the Eye's task trial) keeps its lead, as before 2719, behind only his focus steps when the need order puts
        # them first - the need order is over the learning steps, and their need now counts the ranked needs too.
        learning = {step.verb for step in self.steps if step.learning}
        led = tuple(verb for verb in first if verb not in learning and verb not in FOCUS_FIRST)
        need_order = self._by_need()
        focus_lead = 0
        while focus_lead < len(need_order) and need_order[focus_lead] in FOCUS_FIRST:
            focus_lead += 1
        first = (need_order[:focus_lead] + led + need_order[focus_lead:]
                 + tuple(verb for verb in first if verb not in FOCUS_FIRST and verb not in led))
        # Intention: WHAT NEEDS TRAINING MOST GOES FIRST (warp2/make/
        # training_needs.py): the steps that answer the biggest needs, when
        # due, before the rest of the round in its usual order.
        by_verb = {step.verb: step for step in self.steps}
        lane = getattr(self.loop, "lane", None)
        # Intention (Andrew, 2026-12-02 16:40: "can you improve it"; BUILD_LOG 2537): A RELOAD DOES NOT WAIT OUT THE
        # ROUND. Measured 2026-12-02: a reload asked at 21:41 UTC was still waiting at 22:05 behind a round begun at
        # 19:59, because the reload door is only looked at between passes and a round is one pass. Between its steps
        # the round asks whether a reload is waiting and ends there, once for each asking
        # (warp2/control/reload_waiting.py); the loop then reaches its boundary and the door takes the reload as it
        # always has. `made_way_for_reload` tells the loop not to start the long training turn after such a round.
        self.made_way_for_reload = False
        for verb in first:
            if self._makes_way_for_a_reload():
                break
            step = by_verb.get(verb)
            if (step is not None and verb not in seen and cadence.due(verb)
                    and (lane is None or lane.takes_step(verb))):
                seen.add(verb)
                ran.append(self._run(step, cadence, occurrence))
                self._take_what_was_asked(occurrence)
                # Intention (BUILD_LOG 2540): the front list shares its turns one each with the rest.
                if step.learning and not self._makes_way_for_a_reload():
                    other = self._one_for_the_rest(cadence, occurrence, seen)
                    if other is not None:
                        ran.append(other)
                        self._take_what_was_asked(occurrence)
        while not self.loop.pathway.stop.raised():
            if self.made_way_for_reload or self._makes_way_for_a_reload():
                break
            done = self.take(cadence, occurrence=occurrence)
            verb = str((done or {}).get("verb") or "") if isinstance(done, dict) else ""
            if done is None or (verb and verb in seen):
                break
            seen.add(verb)
            ran.append(done)
            self._take_what_was_asked(occurrence)
            if len(ran) >= len(self.steps):
                break
        self._in_round = False
        return ran

    def _one_for_the_rest(self, cadence, occurrence: str, seen: set):
        """Intention (Andrew, 2026-12-02 16:50: "then get started and do them all"; BUILD_LOG 2540): TURNS GO ONE EACH
        IN THE FRONT LIST TOO. The round opens with a list of training steps (Andrew's focus, then what needs
        training most) and ran all of it before anything else. Measured over 30 hours, 2026-12-01/02: the runner was
        started 18 times, so most rounds ended inside that list - the same ten training steps ran round after round
        (104 training turns to 46 for the 32 steps that are not training, one turn each every 34 hours; the judging
        waited 32). After each training step of the front list, the step that is not training, is due, and has waited
        longest - a step fallen behind first, by the same rule as the rest of the round (`_behind_first`) - gets one
        turn. The rule is the one the rest of the round already goes by (BUILD_LOG 671); the order of the front list
        is not changed. While a person waits, their work is not held up for this. What ran, or None."""
        if self.loop.pathway.stop.raised() or self.someone_waiting():
            return None
        lane = getattr(self.loop, "lane", None)
        from warp2.train.focus import step_paused
        state = getattr(getattr(self, "shared", None), "state", None)
        rest = [step for step in self.steps if not step.learning and step.verb not in seen
                and (lane is None or lane.takes_step(step.verb)) and not step_paused(state, step.verb)]
        rest = self._fits_the_room(rest)
        chosen = self._behind_first(rest, cadence)
        if chosen is None:
            by_verb = {step.verb: step for step in rest}
            chosen = next((by_verb[verb] for verb in self.book.longest_waiting(list(by_verb)) if cadence.due(verb)),
                          None)
        if chosen is None:
            return None
        seen.add(chosen.verb)
        return self._run(chosen, cadence, occurrence)

    def _makes_way_for_a_reload(self) -> bool:
        """Intention (BUILD_LOG 2537): True when a reload is asked for and this is the first round to meet that asking;
        the round ends here. Only the runner's own lane does this - the reload door is the runner's (warp2/run.py),
        the web lane has none. A look that breaks is said and the round goes on."""
        lane = getattr(self.loop, "lane", None)
        if lane is not None and getattr(lane, "web", False):
            return False
        # Intention: a stand-in with no shared things (a test's lane) has no state folder, so no reload door.
        if getattr(self, "shared", None) is None:
            return False
        try:
            if getattr(self, "_reload_waiting", None) is None:
                from warp2.control.reload_waiting import ReloadWaiting
                self._reload_waiting = ReloadWaiting(self.shared.state)
            if self._reload_waiting.ends_the_round():
                self.made_way_for_reload = True
        except Exception as exc:  # noqa: BLE001 - a look that breaks must never stop the round
            noted("warp2/work/side/turns.py:SideTurns._makes_way_for_a_reload", exc)
        return bool(self.made_way_for_reload)

    def _take_what_was_asked(self, occurrence: str) -> None:
        """What a person asked for, taken after each step of a training round (the card lane's; the web lane takes none).

        Intention (Andrew, 2026-11-13 17:27: "ok make sure it all goes in the kg and keep going"; BUILD_LOG 1614c):
        the round takes every due step, and on 2026-11-13 one round ran from 17:01 past 18:20 - research put in the
        inbox at 17:19 and 17:32 waited the whole round, because what was asked for was taken only when a phase
        began. Taking it between the steps costs next to nothing (it took 0 s on each of its turns that day) and
        nothing waits a whole round. Each take is its own attempt (the turn number in its occurrence), so the door
        does not hand back the last one's answer.
        """
        lane = getattr(self.loop, "lane", None)
        if lane is not None and getattr(lane, "web", False):
            return
        if getattr(self.loop, "taking", None) is None:
            return
        from warp2.work.loop import take_what_was_asked
        try:
            take_what_was_asked(self.loop, f"{occurrence}:asked:{self.turns_given}")
        except Exception as exc:                 # what was asked for must never stop the round
            noted("warp2/work/side/turns.py:SideTurns._take_what_was_asked", exc)

    def _run(self, step, cadence, occurrence: str) -> dict:
        """Intention: one step through the one door, with its cost measured."""
        from warp2.train.focus import step_paused
        if step_paused(getattr(getattr(self, "shared", None), "state", None), step.verb):
            # A human pause is neither productive progress nor a failure.
            # Do not consume cadence, make a child, or alter a failure streak.
            return {"did": "paused", "verb": step.verb, "why": "Andrew's Eye/images focus"}
        # Intention (BUILD_LOG 2311): a step being done right now as an odd job in spare memory
        # (warp2/room/side_step_jobs.py) is not also given a turn here - two at once would write the same things.
        from warp2.room.side_step_jobs import running_as_odd_job
        state_folder = getattr(getattr(self, "shared", None), "state", None)
        if state_folder is not None and running_as_odd_job(state_folder, step.verb):
            return {"did": "being done as an odd job", "verb": step.verb}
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
        # Intention (BUILD_LOG 2415; Muse-2686): THE PUT-DOWN IS ON THE STEP'S LINE, apart from its own seconds. The
        # runner's save of its Eye before a child once took 4,357 s on no line (eye_debt.py); now the line says what it
        # cost and which steps left it held back. A step run here notes whether it held the Eye's save back.
        debt = self._eye_debt()
        put_down = None
        if body is not None:
            put_down = debt.put_down(step)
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
        on_line = {"put_down": put_down} if put_down is not None else {}
        # Intention (BUILD_LOG 2824; Muse 3400): SETUP A STEP DID BEFORE ITS CLOCK (train_pairs choosing its pairs)
        # IS ON ITS LINE, named, and the door counts it inside the step's seconds (pathway.py `_record`).
        setup = getattr(step, "setup_seconds", None)
        if isinstance(setup, (int, float)) and not isinstance(setup, bool) and setup >= 0:
            on_line["setup"] = {"seconds": round(float(setup), 3),
                                "what": str(getattr(step, "setup_what", "") or "setup")}
            step.setup_seconds = None
        # Intention (BUILD_LOG 2447; Codex 710): THE TURN THE STEP WAS GIVEN IS ON ITS LINE, so its seconds are read
        # against what it was given, not against its usual. None when the step opens its own turn (it says its own).
        given = self._turn_given(step)
        if given is not None:
            on_line["turn_seconds"] = round(given, 3)
            # Intention (BUILD_LOG 2517): the turn given is also said on disk, so the status can time a step with no
            # measured usual yet against it (warp2/control/overdue.py); the notes turn held the runner 4,220 s unseen.
            state_now = getattr(getattr(self, "shared", None), "state", None)
            if state_now is not None:
                from warp2.control.turn_given import note_turn_given
                note_turn_given(state_now, step.verb, given)
        if body is None:
            debt.before()
        # Intention (BUILD_LOG 2868): what the step takes of the drive is watched while it runs and kept, so the next
        # turn is given only when the drive can hold it (`_fits_the_disk`).
        with self._turn_of(step, body is not None), self._disk_watch(step):
            done = self.loop.pathway.act(
                step.verb, body if body is not None else step, target=step.target, mutating=True,
                score=self.score, basis="side step, spaced by its measured cost",
                occurrence=occ, isolate=body is not None, produced=step.produced, **on_line)
        if body is None:
            debt.after(step.verb)
        if body is not None:
            # Intention (BUILD_LOG 2861; Codex 852): the take-back is timed with the runner's bytes on each side and
            # kept on disk, because the step's line is already written (eye_debt.py take_back).
            from warp2.work.side.eye_debt import take_back
            back = take_back(step, (done or {}).get("value"))
            if isinstance(done, dict):
                done["take_back"] = back
            _keep_take_back(getattr(getattr(self, "shared", None), "state", None), back)
        # Intention: the turn says which step it was, so a round can stop when
        # a step comes round again (`take_round` reads it; the pathway's own
        # answer does not carry the verb).
        if isinstance(done, dict):
            done.setdefault("verb", step.verb)
        # Intention (BUILD_LOG 2290): a step refused because the machine had no room for it did none of its work -
        # it is not the step's failure (no streak, no repair offered, no gain of nought in its progress) and it has
        # served none of its wait, so its turn is given back. It still goes to the back of the waiting line
        # (`book.ran` above), so the other steps have their turns before it is tried again.
        if refused_for_room(done):
            give_back = getattr(cadence, "give_back", None)
            if give_back is not None:
                give_back(step.verb)
            done["turn_given_back"] = "no room on the machine: not the step's failure"
            return done
        spent = cadence.that_took(step.verb)
        self._learn_from(step, done, spent)
        return done

    def _disk_watch(self, step):
        """Intention (BUILD_LOG 2868): the watch on the state's drive for this step's run; nothing when there is no state."""
        from contextlib import nullcontext
        state = getattr(getattr(self, "shared", None), "state", None)
        if state is None:
            return nullcontext()
        from warp2.room.disk import DiskWatch
        return DiskWatch(state, step.verb)

    def _eye_debt(self):
        """Intention (BUILD_LOG 2415): this lane's record of who left the runner's Eye held back, made on first use."""
        debt = getattr(self, "eye_debt", None)
        if debt is None:
            from warp2.work.side.eye_debt import EyeDebt
            debt = self.eye_debt = EyeDebt()
        return debt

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
    def _turn_given(step) -> float | None:
        """Intention (BUILD_LOG 2447): the seconds this lane clocks the step's turn at, here or in its child
        (`_turn_of`, ClockedChild) - None for a step that opens its own turn, as no clock is opened for it here."""
        if getattr(step, "opens_its_turn", False) is True:
            return None
        return SideTurns._turn_seconds(step)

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
            # Intention (BUILD_LOG 2614; Andrew 2026-12-04 00:46: "set these kind of results as failures"): a turn
            # that ended "ok" is not a success while the judge's verdict of a failure waits for this step.
            if not self._judged_a_failure(step, done, spent, before):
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

    def _judged_a_failure(self, step, done, spent: float, before) -> bool:
        """Intention (BUILD_LOG 2614): the judge's failure for this step, if one waits, acted on as a break is - the
        step is counted as failed (so the cadence spaces it out) and a fix for its own file is offered as improve
        work. Whether one was waiting."""
        from warp2.work.side.judged_failures import JudgedFailures
        waiting = JudgedFailures(self.shared.state).take(step.verb)
        if waiting is None:
            return False
        error = f"judged a failure by {waiting.get('by')}: {waiting.get('why')}"
        weight = self.failures.failed(step.verb, error, spent)
        where = {}
        try:
            import inspect
            from pathlib import Path
            source = Path(inspect.getsourcefile(type(step))).resolve()
            where = {"path": source.relative_to(Path(self.shared.root).resolve()).as_posix(), "function": "body"}
        except (TypeError, ValueError, OSError):  # fault: ok a step whose file is not in this tree is failed with no fix offered
            where = {"function": "body"}
        if isinstance(done, dict):
            done["judged_failure"] = waiting
            try:
                done["repair"] = self.repair.offer(step.verb, where, error, weight, before)
            except Exception as exc:
                done["repair"] = {"offered": False, "why": f"{type(exc).__name__}: {exc}"}
        return True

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
