# WARP3/projects/behemoth_eye/eye/warp_eye.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/warp_eye.py
#  Used by   : warp2/decide/model.py, warp2/train/weigher.py,
#              warp2/train/block_pairs.py, warp2/work/side/eye.py (and its
#              tests, test_eye_needs_and_names),
#              eye/warp_pictures.py; eye/tests.
#  Uses      : eye/actions_by_kind.py (ActionsByKind - the action answers counted by kind of piece, BUILD_LOG 3041),
#              eye/sides_read_once.py (open_here - train_pending's held pieces built once, BUILD_LOG 2709),
#              eye/conversation_look.py (Conversation, ConversationLook - a conversation as one instance, for
#              saying and learning to say, BUILD_LOG 2710),
#              eye/lesson_look.py (LessonSet, LabelTaught, MasterTaught, WholeTag - a lesson as a whole look with
#              its label on it, BUILD_LOG 2697), eye/kg_hold.py (KgHold - KG block examples held back every fifth, BUILD_LOG 2633),
#              eye/phase_clock.py (PhaseClock - where a class's seconds went, BUILD_LOG 2625),
#              eye/carried_tally.py (CarriedTally — per-look sub-concept counts, muse-617),
#              eye/depth_painter.py (DepthPainter — the depth action pair, BUILD_LOG 659),
#              eye/save_pace.py (SavePace, ChangedFiles — saves paced by cost,
#              files written only when changed), eye/eye.py (Eye, RAW_MADE), eye/painter.py (Painter — the pop
#              pair; and the best drawing so far, kept apart), eye/master_practice.py,
#              eye/replay.py (old kept examples taught beside new, 2026-10-09),
#              pairs/rest.py (idle networks rest at each save), eye/pace.py (Pace —
#              how fast a part learns, measured), eye/made.py (Made — how
#              much made data is worth making), eye/training
#              (teach_master), heads (ArrayReader, Shape, Metadata, Origin),
#              pairs/fronts.py (IMAGE, VECTOR), eye/hierarchy/summary.py
#              (hierarchy.json, for the window), eye/hierarchy/kept_relations.py
#              (its relations copied when nothing moved, BUILD_LOG 2214), eye/own_temporary.py (each save's own
#              temporary file, BUILD_LOG 1638), eye/piece_json.py (PieceJson) and
#              eye/concept_web_parts.py (WebParts) - the save's JSON written a piece at a
#              time (BUILD_LOG 1574); numpy, torch; (stdlib) json,
#              math, os, time, pathlib.
#              eye/heads/words_as_trees.py (tree_formed - what a tag says and
#              why, as tag trees, at `piece`; BUILD_LOG 1598c).
#  Description:
#    The one Eye the WARP has. The master is the entire Eye; everything the
#    WARP used a pop-network pair for is now a PART of it — a set of the
#    Eye's own concepts ("decide: <point>: <choice>", "worth: <kind>:
#    <band>", "blocks: <domain>: right" ...), taught and read through the
#    Eye, in the one shared concept space, so the Eye can derive concepts
#    from all of them together.
#      * WarpEye — the Eye for a state folder (one per process), its parts,
#        what each part has been taught since its last tensegrity round, the
#        painter; saved whole under state/models/eye.
#      * EyePart — a part, answering the way a pair did (a share per class)
#        so the WARP's callers keep working unchanged.
#      * EyeMaster — the "everything" part: the Eye itself. What it is taught
#        is kept; at the WARP's Eye step the whole Eye sees each, and the
#        master is taught the conclusion.
#      * EyeBook — the book the WARP opens parts from, in place of PairBook.
#    A part is given tags — named numbers or formed tags — or text or code,
#    and reads them as a web of tag-tokens (heads/web.py). (Hashed vectors
#    and pictures are still taken.)
#    Every part learns each example at once (a plain step), and keeps it; the
#    WARP's Eye step (warp2/work/side/eye.py) later trains each part's kept
#    examples by tensegrity training, with synthetic data.
#    Each part's kept set is kept by the map: after a round, an example
#    stays while training it still teaches (Eye.train_set's `keep`), and a
#    set is trained again when something new comes in. The turn's time is
#    given out by what each part is measurably learning a second (#121,
#    eye/pace.py): the parts that are learning get it, a part that is not is
#    passed over, and a big set is worked through over turns. The everything
#    part's pieces are also where the Eye's needs come from (what the WARP
#    did after each) and where its approved actions answer beside the WARP
#    (`answer_with_actions`, counted in answers.json). The maps are written
#    where the WARP can read them (maps.json).
#    The Eye speaks (#116, #117): its say pair is taught answers
#    (`learn_to_say`, the chat's learning) and says them (`say`). A reply is
#    made whole, in one pass, from one look at the prompt: each place of the
#    reply reads the look, the prompt's part turned by the place, and the
#    place's name, and all places are read together (BUILD_LOG 1497; Andrew,
#    2026-11-10: "It should do the entire response as a pic not one at a
#    time"). Before, each word had a look of its own and read the words
#    already said. The answers it cannot say yet are saved with it. It acts
#    and speaks from a quiet look that changes nothing it knows.
#  User intention (Andrew, 2026-09-19): "get the eye in place of the pop
#    network in all places where the master is the entire eye and all the
#    rest are just parts. That it will use to derive concepts." "The eye
#    will be trained by the warp". (2026-10-05) "it should just be the pair
#    and the master" — the pop pair is strictly the painter.
# ============================================================================
"""The WARP's one Eye, and its parts."""
from __future__ import annotations

import hashlib
import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np
import torch
import logging

_ADAPTIVE_SRC = Path(__file__).resolve().parents[2] / "adaptive_layers_by_attention" / "src"
if _ADAPTIVE_SRC.is_dir() and str(_ADAPTIVE_SRC) not in sys.path:
    sys.path.insert(0, str(_ADAPTIVE_SRC))

# These imports intentionally follow the optional adaptive-layer sys.path
# setup above, so installations without that companion keep working.
from ..pairs.fronts import IMAGE, VECTOR  # noqa: E402
from .eye import Eye  # noqa: E402
from .carried_tally import CarriedTally  # noqa: E402
from .heads import WEB, ArrayReader, Metadata, Origin, Shape  # noqa: E402
from .heads import words_as_trees  # noqa: E402
from .painter import Painter, pair_back  # noqa: E402
from .save_pace import ChangedFiles, SavePace  # noqa: E402

# Intention (Andrew, 2026-10-05: "it should just be the pair and the master"):
# where the pop pair painter is kept.
PAINTER_FILES = {"pop": "painter.pt"}
# Intention: where the best drawing so far is kept (a copy of a painter, see `keep_best`).
BEST_FILE = "painter_best.pt"
# Intention (Andrew, 2026-10-25; BUILD_LOG 659): the depth map's action pair, kept beside the painter.
DEPTH_FILE = "depth_action.pt"
# Intention (BUILD_LOG 816): the picture head's reading and true-picture pairs, kept beside the Eye (its concepts are
# the Eye's own, in the pairs folder).
HEAD_FILE = "picture_head.pt"

RECORDS = "warp record"

# Intention: the Eye's own speaking action — its choices are words (tokens),
# one a place, and rest ends what it says.
SAY = "say"
# Intention (BUILD_LOG 1497): how the say action reads - kept in speaking.json, so a say pair saved before, which read
# the words already said, is told apart and remade.
SAY_READS = "the look and the place"

# Intention: every fifth example the machine gives a part is held back for
# measuring — the same rule every pair follows.
HOLD_EVERY = 5

# Intention: a record's named numbers are read point for point — each value
# is a separate name (fronts.named_vector hashes names to places), so seeing
# them coarsely would blur one name into the next. Measured 2026-09-19: at
# the 1-D retina of 64 two records that differ in one name read 0.001 apart
# and a decision could not be learned in 150 outcomes.
RECORD_WIDTH = 256
EVERYTHING = "everything"


def _atomic(path: Path, write) -> None:
    """Intention: a file written whole under a temporary name and moved into place — never torn.

    The move waits through a passing hold on the file (BUILD_LOG 1374: OneDrive syncing it), as the pair files do.
    Each writer has its own temporary file (eye/own_temporary.py, BUILD_LOG 1638).
    """
    from .keeping import replace_patiently
    from .own_temporary import own_temporary
    path.parent.mkdir(parents=True, exist_ok=True)
    # Intention (BUILD_LOG 1638): a temporary file of this writer's own - two saves at once once shared
    # "hierarchy.json.tmp" and left a torn file that could not be read.
    temporary = own_temporary(path)
    try:
        write(temporary)
    except BaseException:
        # Intention: a write that failed leaves no half-written file of its own behind.
        try:
            temporary.unlink()
        except OSError:
            pass
        raise
    replace_patiently(temporary, path)


def _atomic_torch(path: Path, data, books=None):
    """Intention (Andrew 2026-11-12 09:49: "ok now for the models all of them"; BUILD_LOG 1570; 2026-11-21: the book
    alone): one of the Eye's own torch files kept in the Eye's tensor book only (eye/held_small/door.py) - the small
    form is the saved copy; the name is kept so readers find it as before (read_home).
    BUILD_LOG 2539 (Codex 743 via Muse 2949): gives keep_only's stage seconds and bytes, and tells `books` (the save's
    BooksInside, eye/books_inside.py) of this one write, so each books job carries its writes and bytes."""
    # Intention (Andrew 2026-11-21 19:10, "then do so" - the Eye run from its book alone): kept only small, in the same
    # book as its pairs; no file is written, and an older file of that name is taken away (held_small/door.py keep_only).
    from .held_small.door import keep_home_only
    parts = keep_home_only(path, data)
    if books is not None:
        books.wrote(parts)
    return parts


def _flush_all() -> None:
    """Intention: at the end of the process, every open Eye with a save held back is written."""
    for held in list(_registry().values()):
        if getattr(held, "unsaved", False):
            # Intention (BUILD_LOG 2135): the process is ending - the write carries the mixes over, works none out.
            held.ending = True
            try:
                held.save(force=True)
            except Exception as exc:  # Intention: one Eye failing to write must not stop the others.
                logging.getLogger("warp2.eye").warning("held-back Eye save failed: %r", exc)


def _write_held_for(home) -> None:
    """Intention: before a folder is read, an open Eye of that folder with a held-back save writes it."""
    if home is None:
        return
    held = _registry().get(str(Path(home).resolve()))
    if held is not None and getattr(held, "unsaved", False):
        held.save(force=True)


def _flush_at_exit() -> None:
    """Intention: register the end-of-process write once per process, however many Eyes open."""
    import atexit
    holder = sys.modules.get("_warp_eye_flush")
    if holder is None:
        import types
        holder = types.ModuleType("_warp_eye_flush")
        sys.modules["_warp_eye_flush"] = holder
        atexit.register(_flush_all)


def free_memory() -> int:
    """Intention: the machine's free memory in bytes, as measured now; 0 when it cannot be measured (nothing is let go)."""
    try:
        import psutil
        return int(psutil.virtual_memory().available)
    except Exception:  # noqa: BLE001 - no psutil: no measure, so no letting go
        return 0


def _example_key(item) -> str:
    """Intention: a kept example's identity — its input and its label — the same however often it is kept."""
    import hashlib
    raw = json.dumps([item[0] if item[1] == WEB else np.asarray(item[0]).tolist(), item[1], item[2]],
                     sort_keys=True, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


def _registry() -> dict:
    """The open Eyes of this process, shared however this file was imported.

    Intention: the WARP imports this file as `projects.behemoth_eye.eye...`
    and the picture side as `behemoth_eye.eye...`; Python treats those as two
    modules, so a class-level dict would give each its own Eye for the same
    folder, and each would save over the other's learning. One dict kept in
    sys.modules is shared by both.
    """
    import sys
    import types
    holder = sys.modules.get("_warp_eye_registry")
    if holder is None:
        holder = types.ModuleType("_warp_eye_registry")
        holder.open = {}
        sys.modules["_warp_eye_registry"] = holder
    return holder.open


def _measured_cost(known: dict):
    """Seconds one example (or master piece) costs: the last training's, else the running mean; None unmeasured.

    Intention (2026-11-01): the running mean in the pace remembers every round alike, so after the turn's looks were
    clocked one master piece measured 75 s while its mean still said 592 s; the last training is what the next costs.
    """
    last = (known or {}).get("last_each")
    if isinstance(last, (int, float)) and not isinstance(last, bool) and last > 0.0:
        return float(last)
    pace = (known or {}).get("pace") or {}
    each = pace.get("each", 0.0)
    return float(each) if int(pace.get("rounds", 0) or 0) >= 1 and isinstance(each, (int, float)) and each > 0.0 else None


def held_verdicts(held) -> dict:
    """How many held-back pieces are the concept ("is") and how many are not ("is_not").

    Intention (muse-2185, 2026-11-22; Andrew's keep-everything rule): a concept whose held-back pieces all have one
    verdict reads right by answering that verdict alone; its reading stays in the score and is said apart.
    """
    count = {"is": 0, "is_not": 0}
    for item in held or ():
        try:
            is_it = bool(item[1])
        except (TypeError, IndexError):
            continue
        count["is" if is_it else "is_not"] += 1
    return count


def taught_again(count: dict) -> int:
    """Intention (BUILD_LOG 2384; Andrew 2026-11-22: "we need to get the action side fixed"): how many more steps a
    done action's choice is taught on this piece, so it is taught as often as rest is - the action's own measured
    count of pieces it was not done on, to each time it was done, less the one step already taken. Measured
    2026-11-28: depth did 24 of 1,412 and draw did 27, and every one of those was missed (times - same = did): taught
    one step to every ~58 of rest, the action never chose its choice."""
    did = int(count.get("did", 0))
    if did <= 0:
        return 0
    rest = max(0, int(count.get("times", 0)) - did)
    return max(0, round(rest / did) - 1)


class WarpEye:
    """The Eye for one state folder, and everything the WARP keeps with it."""

    def __init__(self, home, device: str = "") -> None:
        """Intention: loaded from the state folder when it has been saved before, else made new."""
        self.home = Path(home) if home is not None else None
        self.device = str(device)
        # Intention (Andrew, 2026-12-03 16:45; eye/door_count.py): every piece through the warp's door is counted,
        # dehydrated or not, by its kind of input - the number that says whether his rule is met.
        from .door_count import DoorCount
        self.door = DoorCount()
        # Intention (Andrew, 2026-12-03 17:16; eye/set_aside.py): the parts taught on arrays are set aside - not
        # taught, not trained, and every one of them kept as it is.
        from .set_aside import SetAside
        self.set_aside = SetAside(self.home)
        # Intention (2026-10-16): AN EYE READ FROM A FOLDER SEES WHAT IS HELD
        # BACK FOR IT — an open Eye with an unwritten save for the same folder
        # writes it first, so a paced save never makes a reader see old work.
        _write_held_for(self.home)
        # Intention (2026-10-16): SAVES ARE PACED BY WHAT THEY COST, and a file
        # is written only when it changed (eye/save_pace.py). Anything held
        # back is written when the Eye is let go or the process ends.
        self.pace = SavePace()
        self.changed = ChangedFiles()
        self.unsaved = False
        _flush_at_exit()
        from .held_small.door import has_home
        saved = self.home / "eye.pt" if self.home else None
        self.eye = Eye.load(saved, device) if saved is not None and (saved.is_file() or has_home(saved)) else Eye(device=device)
        # Intention (BUILD_LOG 2594; Andrew 2026-12-03 20:16): an Eye started again on the dehydrated form (its
        # folder says so, eye/dehydrated_only.py) takes no array of any kind, by any way in.
        from .dehydrated_only import hold
        self.dehydrated_only = hold(self.home, self.eye.heads)
        # Observation provenance only; never stored as learning or a model input.
        self.eye.concept_cycle.observation_home = self.home
        # Intention (pairs/best_settings.py): where the lab writes the settings it has proven; a new concept pair
        # reads it when it is born.
        from ..pairs import best_settings
        best_settings.SOURCE = (self.home / "lab_best.json") if self.home else None
        # Intention: what the Eye uses this moment, written where the window's
        # Eye tab shows it, constant down its right (Andrew, 2026-09-26: "the
        # eye tab should have and active thing constant on the right").
        if self.home is not None:
            self.eye.watch = self._now
        self._ensure_heads()
        self.parts = self._read_json("parts.json", {})
        # Intention (Andrew, 2026-11-05): the named links from a concept to its parts, kept beside the Eye.
        from .prerequisites import PrerequisiteBook
        if not hasattr(self.eye, "prerequisites"):
            self.eye.prerequisites = PrerequisiteBook()
        self.eye.prerequisites.restore(self._read_json("prerequisites.json", {}))
        self.answers = self._read_json("answers.json", {})
        # Intention (BUILD_LOG 3041; Muse 3938): the same answers counted by the kind of piece, in their own file.
        from .actions_by_kind import KIND_FILE, ActionsByKind
        self.answers_by_kind = ActionsByKind(self._read_json(KIND_FILE, {}))
        self.speaking = self._read_json("speaking.json", {})
        said = self._read_torch("speaker.pt", None)
        if said is not None:
            from ..pairs.pop_pair import PopPair
            self.speaker = PopPair.restore(said, device)
        else:
            self.speaker = None
        # Intention: the answers the Eye cannot say yet, as prompts (tags) and
        # words — saved with the Eye, so a restart goes on where it was.
        self.to_say: list = list(self.speaking.get("to_say", []))
        # Intention (Andrew, 2026-10-16: "Then lets do b"): the answers that
        # left that set, still checked after each lesson until they have
        # stayed right as long as they took to learn (see `learn_to_say`).
        self.watched: list = list(self.speaking.get("watched", []))
        self._pending = None
        # Intention (Andrew, 2026-10-05: "it should just be the pair and the
        # master"): strictly the PopPair painter and the master — no redundant
        # plain painter network. `painter` is the PopPair drawing now.
        self.painters = {}
        for name, file in PAINTER_FILES.items():
            kept = self._read_torch(file, None)
            self.painters[name] = Painter(3, device, pair=pair_back(kept, device) if kept is not None else None)
        if "pop" not in self.painters:
            self.painters["pop"] = Painter(3, device)
        drawn = self._read_json("painter.json", {})
        self.drawing = str(drawn.get("drawing", "pop"))
        if self.drawing not in self.painters:
            self.drawing = "pop"
        # Intention (2026-10-03, measured — build log 242): THE BEST DRAWING
        # SO FAR IS KEPT APART. The painters above keep every lesson; `best`
        # is a copy, never taught, of whichever painter last drew closest,
        # and it is what draws. Putting a learner back when a round made it
        # worse kept the live painters at a plain grey picture for rounds on
        # end (a painter gets worse before it gets better); kept apart, the
        # drawing never goes backward and the learners still go forward.
        self.best = None
        self.best_error = drawn.get("best_error")
        kept = self._read_torch(BEST_FILE, None)
        if kept is not None:
            self.best = Painter(3, device, pair=pair_back(kept, device))
        # Intention (Muse 2200; BUILD_LOG 2195): the actions a child taught and wrote alone (actions_taught.pt) are
        # put over the ones in eye.pt - the whole save writes that file too, so it is never the older of the two.
        from .actions_kept import ACTIONS_FILE, actions_back
        actions_back(self.eye, self._read_torch(ACTIONS_FILE, None), device)
        self.eye.actions.need("draw", ["pixels"], effect=lambda choice, strength: "draw")
        # Intention (Andrew, 2026-10-25: "have the depth map as a action
        # network pair"; BUILD_LOG 659): the depth map is drawn by its own
        # action pair, the painter's way, from what the Eye sees in the photo
        # (eye/depth_painter.py), and it is one of the Eye's actions.
        from .depth_painter import DepthPainter
        kept = self._read_torch(DEPTH_FILE, None)
        self.depth = DepthPainter(device, pair=pair_back(kept, device) if kept is not None else None)
        self.eye.actions.need("depth", ["depth map"], effect=lambda choice, strength: "depth")
        # Intention (Andrew, 2026-10-27: "these should act as the picture head"; BUILD_LOG 816): the picture head back.
        from .picture_head import PictureHead
        self.eye.picture_head = PictureHead.restore(self._read_torch(HEAD_FILE, None), device)
        # Intention (BUILD_LOG 820): the head reads depth with the Eye's own depth pair (its file and lessons as they are).
        self.eye.picture_head.depth.source = lambda: getattr(self, "depth", None)
        # Intention: the master's practice — what it has been taught, gone
        # over every turn until its answers come apart (master_practice.py).
        from .master_practice import MasterPractice
        self.master_practice = MasterPractice.restore(self._read_torch("master_practice.pt", None))
        # Intention (Andrew, muse-468; BUILD_LOG 590): what the master used is retrained.
        from .used_by_master import UsedByMaster
        # Intention (Codex 646; BUILD_LOG 2325): each payment written as its own line beside the book.
        from .used_by_master import PAYMENTS_FILE
        self.used_by_master = UsedByMaster(self._read_json("used_by_master.json", {}),
                                           ledger=(self.home / PAYMENTS_FILE) if self.home else None)
        # Intention (2026-11-22): the Eye pays the debts of the held pairs it retrains (eye.py train_held).
        self.eye.used_by_master = self.used_by_master
        # Intention (2026-10-02, measured): A LOADED NETWORK HAS NOT LEARNED
        # YET. Its saved optimizer state is let go at once (pairs/rest.py),
        # so after a start only the networks that learn take that memory —
        # waiting for the first save left the runner at 16.8 GB for minutes.
        from ..pairs.rest import rest_idle
        self.rested = rest_idle()

    @classmethod
    def for_state(cls, state_dir=None, device: str = "") -> "WarpEye":
        """Intention: one Eye per state folder in a process; with no folder, one Eye kept in memory only."""
        home = (Path(state_dir) / "models" / "eye") if state_dir is not None else None
        key = str(home.resolve()) if home is not None else "(memory)"
        opened = _registry()
        if key not in opened:
            opened[key] = cls(home, device)
        return opened[key]

    @classmethod
    def forget(cls, state_dir=None) -> None:
        """Intention: drop the open Eye for a folder, so the next use loads it fresh (tests, and a restart).

        A save held back by the pace is written first, so letting go never loses work.
        """
        home = (Path(state_dir) / "models" / "eye") if state_dir is not None else None
        held = _registry().pop(str(home.resolve()) if home is not None else "(memory)", None)
        if held is not None and getattr(held, "unsaved", False):
            held.save(force=True)

    def _now(self, now: dict) -> None:
        """Intention: the moment written whole, small, beside the Eye (now.json) — read by the window, never by the Eye."""
        # Optional observation sink: do not import WARP into a standalone Eye.
        import sys
        sink = getattr(sys.modules.get("warp2.work.side.picture_device"), "record_completed_cascade", None)
        if sink is not None:
            try:
                sink(self.home, now)
            except Exception as exc:
                logging.getLogger(__name__).warning("completed cascade observation: %s", exc)
        _atomic(self.home / "now.json", lambda p: p.write_text(json.dumps(now, ensure_ascii=False), encoding="utf-8"))
        # Intention (muse-617): each look's sub-concept counts kept, for the live parent-unserved share.
        try:
            CarriedTally(self.home).add(now)
        except Exception as exc:
            logging.getLogger(__name__).warning("carried tally: %s", exc)

    def _ensure_heads(self) -> None:
        """Intention: the WARP's own head — its named-number records — on every Eye it opens."""
        if RECORDS not in self.eye.heads.readers:
            self.eye.heads.add(ArrayReader(RECORDS, Shape(1, False, (RECORD_WIDTH,))))

    def save_prerequisites(self) -> None:
        """Intention (2026-11-07): the parts book written now, alone and merged - a link is small and the save pace
        held the child's save back, so links never reached disk. Like save_picture_head, not paced.

        Intention (codex-465, BUILD_LOG 1642): read, merged and written while this writer holds the file's turn
        (eye/merge_lock.py), so a second writer merges onto this one's links instead of writing them away."""
        if self.home is None:
            return
        from .merge_lock import MergeLock
        with MergeLock(self.home / "prerequisites.json"):
            data = json.dumps(self._prerequisites_to_save(), ensure_ascii=False).encode("utf-8")
            _atomic(self.home / "prerequisites.json", lambda p: p.write_bytes(data))

    def _prerequisites_to_save(self) -> dict:
        """Intention: the parts book merged with the file as it stands now (another child may have linked since this
        Eye was opened), so a save never wipes a link this process did not unlink."""
        return self.eye.prerequisites.merged(self._read_json("prerequisites.json", {})).kept()

    def _read_json(self, name: str, empty):
        """Intention: a kept JSON file, or `empty` when there is none."""
        path = self.home / name if self.home else None
        return json.loads(path.read_text(encoding="utf-8")) if path is not None and path.is_file() else empty

    def _read_torch(self, name: str, empty):
        """Intention: a kept torch file, or `empty` when there is none."""
        path = self.home / name if self.home else None
        # Intention: onto whatever machine is here (#128) — see
        # keeping.where_to_load. A file saved on a card must open without one.
        from .keeping import where_to_load
        from .held_small.door import has_home, read_home
        if path is None or (not path.is_file() and not has_home(path)):
            return empty
        saved = read_home(path)   # BUILD_LOG 1570: from its small form while that matches the file, or when only small is kept
        return saved if saved is not None else torch.load(path, weights_only=False,
                                                          map_location=where_to_load(self.device))

    # -- parts ------------------------------------------------------------------

    def part(self, name: str, classes: list, kind: str = VECTOR, fresh: bool = False):
        """A part by name, made the first time; new classes join it and keep what the old ones learned.

        Intention: `fresh` starts the part over — for a caller that rebuilds
        it from its own record (the decisions replay their ledger). Its
        concepts are made again from their names, so they start exactly as
        they first did, and the rebuilt part is the part.
        """
        name = str(name)
        if fresh:
            self.renew(name)
        known = self.parts.setdefault(name, {"classes": [], "kind": kind})
        if known["kind"] != kind:
            raise ValueError(f"{name} takes {known['kind']} input, not {kind}")
        for c in classes:
            if str(c) not in known["classes"]:
                known["classes"].append(str(c))
        made = (EyeMaster if name.startswith(EVERYTHING) else EyePart)(self, name, known["classes"], kind)
        made.ensure()
        return made

    def renew(self, name: str) -> None:
        """Intention: a part's concepts, kept examples, count and held-back pieces taken out, so it starts again."""
        known = self.parts.pop(str(name), None)
        self.pending.pop(str(name), None)
        for c in (known or {}).get("classes", []):
            concept = f"{name}: {c}"
            self.eye.concepts.pairs.pop(concept, None)
            self.eye.held.pop(concept, None)
            self.eye.taught.pop(concept, None)
            self.eye.stats.pop(concept, None)

    def keep(self, part: str, array, modality: str, label: str, weight: float = 1.0,
             rows=None) -> None:
        """An example a part was taught — with its weight, and the rows it reads as — kept for its set; tags are kept as the tags they are.

        Intention (2026-10-04, review): THE SAME EXAMPLE IS KEPT ONCE. A
        picture round teaches the same pictures every round and leaves the
        pictures part to its own blocks, so the part's list grew by every
        picture every round, in memory and in pending.pt, until a training
        turn trimmed it. An example already kept (same part, modality,
        label and contents) is kept again in its place with the newer
        weight and rows, not added.
        """
        kept = array if modality == WEB else np.asarray(array)
        items = self.pending.setdefault(str(part), [])
        key = self._example_key(kept, modality, label)
        places = self._places(str(part), items)
        if key is not None and key in places:
            items[places[key]] = (kept, str(modality), str(label), float(weight), rows)
            return
        items.append((kept, str(modality), str(label), float(weight), rows))
        if key is not None:
            places[key] = len(items) - 1
        # Intention (2026-11-06; Andrew: "never a hard cap anywhere"): the set is not cut at a number. What leaves it
        # is what a training turn measured as not worth (train_pending), or - only when the machine's free memory
        # cannot hold the set - the oldest, to the replay store, until it fits.
        if self._fit_in_memory(str(part), items):
            places = self._places(str(part), items)
        self._kept_places[str(part)] = (id(items), len(items), places)

    def _fit_in_memory(self, part: str, items: list) -> bool:
        """Intention: the oldest kept examples go to replay only while the set's bytes are more than the free memory;
        True when any left."""
        held = sum(int(item[0].nbytes) for item in items if isinstance(item[0], np.ndarray))
        room = free_memory()
        if room <= 0 or held <= room:
            return False
        gone = 0
        while held > room and gone < len(items) - 1:
            item = items[gone]
            held -= int(item[0].nbytes) if isinstance(item[0], np.ndarray) else 0
            self.replay.let_go(part, item, room=len(items))
            gone += 1
        del items[:gone]
        if hasattr(self, "_kept_places"):
            self._kept_places.pop(part, None)
        return True

    def _places(self, part: str, items: list) -> dict:
        """Intention: where each kept example of a part is in its list, by its key — built again only when the list was replaced or changed length elsewhere (a training turn trims it)."""
        if not hasattr(self, "_kept_places"):
            self._kept_places = {}
        known = self._kept_places.get(part)
        if known is not None and known[0] == id(items) and known[1] == len(items):
            return known[2]
        places = {}
        for at, item in enumerate(items):
            key = self._example_key(item[0], item[1], item[2])
            if key is not None:
                places[key] = at
        self._kept_places[part] = (id(items), len(items), places)
        return places

    @staticmethod
    def _example_key(array, modality, label):
        """Intention: what makes two kept examples the same: modality, label and the contents; None for contents that cannot be written out."""
        import hashlib
        if isinstance(array, np.ndarray):
            return (str(modality), str(label), array.shape, hashlib.sha1(np.ascontiguousarray(array).tobytes()).hexdigest())
        # Intention (2026-10-09, fix 4.9, check C8): a tag/web example (words
        # and their strengths) is the same example when its contents are —
        # it was kept again every time it was given, pushing out unique ones.
        try:
            import json
            written = json.dumps(array, sort_keys=True, default=str)
        except (TypeError, ValueError):
            return None
        return (str(modality), str(label), "written", hashlib.sha1(written.encode("utf-8")).hexdigest())

    def sync_from_kg_blocks(self, ingestor=None, limit: int = 50) -> int:
        """Pull weighted training blocks directly from the Knowledge Graph into pending queues.

        Intention: everything trained in WARP3 pulls from weighted training blocks
        in the Knowledge Graph. Ensures domain parts and the master are always
        seeded with contrastive positive and negative boundary examples.
        """
        if ingestor is None:
            try:
                from warp2.train.training_blocks import TrainingBlockIngestor
                # Intention (2026-10-16): an Eye kept in memory only has no KG of
                # its own; a bare "state" path read and wrote the real one.
                from warp2.train.scratch_state import scratch_state
                state_dir = self.home.parent.parent if self.home else scratch_state()
                ingestor = TrainingBlockIngestor(state_dir)
            except ImportError as exc:
                # Intention (2026-11-07): only a KG that is not there is 0 synced; any other error is raised, not "0".
                logging.getLogger(__name__).warning("sync_from_kg_blocks: no KG to pull from: %s", exc)
                return 0
        if not hasattr(ingestor, "pull_from_kg"):
            return 0
        blocks = ingestor.pull_from_kg(limit=limit)
        if not blocks:
            return 0

        # Intention (BUILD_LOG 931): the same examples the pairs step teaches — the real words, labelled by the grade
        # (warp2/train/block_sides.py) — never the digests, never an empty side as "wrong".
        from warp2.train.block_sides import RIGHT, WRONG, sides
        evidence = None
        try:
            from warp2.record.evidence import Evidence
            from warp2.store.store import store_home
            state_dir = self.home.parent.parent if self.home else None
            evidence = Evidence(store_home(state_dir) / "evidence") if state_dir else None
        except Exception:  # noqa: BLE001 — no evidence store is no words, not a stop
            evidence = None
        from .eye import HELD_PIECES
        from .kg_hold import KgHold
        holder = KgHold(HOLD_EVERY, WEB, HELD_PIECES)
        synced = 0
        for block in blocks:
            domain = str(block.domain or "general")
            part_name = f"blocks: {domain}"
            examples = sides(block, evidence)
            if not examples:
                continue
            part = self.part(part_name, [RIGHT, WRONG], VECTOR)
            existing = self.pending.get(part_name, [])
            existing_keys = {
                _example_key((item[0], item[1], item[2]))
                for item in existing
            }
            for tags, label, weight in examples:
                key = _example_key((tags, WEB, label))
                if key not in existing_keys:
                    # Intention (BUILD_LOG 2633; eye/kg_hold.py): the KG's examples follow the every-fifth hold
                    # rule too - a held one is measured on, never kept for training.
                    if holder.held_back(part, tags, label, key):
                        existing_keys.add(key)
                        continue
                    w = max(0.05, float(weight))
                    self.keep(part_name, tags, WEB, label, weight=w)
                    self.keep(f"{EVERYTHING}: {WEB}", tags, WEB, f"{part_name}: {label}", weight=w)
                    existing_keys.add(key)
                    synced += 1
        return synced

    def train_pending(self, made: int = 1, limit: int = 0, seconds: float = 0.0, skip=()) -> list:
        """Intention (BUILD_LOG 2709; Andrew 2026-10-02: "one would be enough"): every part's kept examples trained,
        inside one SidesOnce, so each held piece's sides are built once for the whole training and not again for
        every growth trial's score. Measured 2026-12-06 01:00-01:40 UTC: a 2,434 s train_eye turn sat 9 of 16 stack
        samples in see -> growth trial -> score -> readings -> sides_of with no span open (2706 opened one only in
        the lesson look). Kept sides stay within the span's room (half the free memory, BUILD_LOG 2620)."""
        from .sides_read_once import open_here
        with open_here():
            return self._train_pending(made=made, limit=limit, seconds=seconds, skip=skip)

    def _train_pending(self, made: int = 1, limit: int = 0, seconds: float = 0.0, skip=()) -> list:
        """Every part's kept examples trained by tensegrity training, with synthetic data.

        Intention: `skip` names parts left for this turn (build log 250: a
        picture round teaches the pictures part as weighted blocks itself and
        gives the rest of the Eye its turn here); they keep their place.
        """
        try:
            self.sync_from_kg_blocks(limit=32)
        except Exception as exc:
            logging.getLogger(__name__).warning("train_pending: %s: %s", type(exc).__name__, exc)
        # Intention (eye/set_aside.py): a part set aside is passed over every turn; it keeps its place and all it has.
        aside = getattr(self, "set_aside", None)
        skip = tuple(set(skip) | (aside.names() if aside is not None else set()))
        from .made import Made
        from .pace import Pace
        from .training.stages import pooled_conclusion, teach_master
        from .turn_split import split
        started = time.monotonic()
        done = []
        trained = 0
        out_of_time = False
        # Intention (Andrew, 2026-11-01: "we need better training"; eye/turn_split.py): the turn's seconds are split
        # among the parts due and the master by what each one's due work costs at its own measured pace — the first
        # part no longer takes the whole turn and the master is given time in proportion to its backlog. What a part
        # leaves unspent, or a part that rests, goes to the ones after it: each part's time is the split of what is
        # left of the turn among itself and the claims still to come. The turn's own end still stops everything.
        claims = self.claims(skip) if seconds else {}
        # Intention (Andrew, 2026-11-01: "no improvement from training is a problem"; measured on the 18:33 turn: the
        # picture master claimed 592 s a piece times 70 pieces, about 70 turns, and was given 411 of a ~560 s turn
        # for one piece while fifteen parts got nothing): no claimant asks for more than the whole turn. What waits
        # beyond one turn is paid back as later turns, not by taking this one from everything else.
        if seconds:
            claims = {p: (min(float(c), float(seconds)) if isinstance(c, (int, float)) and not isinstance(c, bool)
                          and c > 0.0 else c) for p, c in claims.items()}
        passed = set()
        gave_waiter = False
        # Intention (2026-11-01, first turn on this split: the masters came last and got 1-20 s of a 600 s turn for
        # backlogs of 68-373, as the parts before them overran their parts): each master's part of the whole turn is
        # set aside at the start, and a part may not spend into what the masters still to come were given.
        kept_for_masters = {p: s for p, s in (split(float(seconds), claims) if seconds else {}).items()
                            if str(p).startswith(EVERYTHING)}
        # Intention (Andrew, 2026-11-01: "no improvement from training is a problem"; measured on the 15:45 turn: the
        # blocks parts were given 0.2-3.7 s for trainings that cost 3-17 s, so every one ran out of time and fell back
        # to a weighted block, and the web master was given -21 s): what one piece of each master costs, measured, is
        # all a part may not spend into — the rest of a master's split is not held from a part whose smallest batch
        # would otherwise not fit.

        def owed_to_masters(this=None) -> float:
            """Intention: the seconds still set aside for the masters to come (not `this` one)."""
            return sum(v for p, v in kept_for_masters.items() if p not in passed and p != this)
        for part in self._in_order([p for p in self.pending if p not in set(skip)]):
            items = self.pending.get(part)
            if not items:
                continue
            turn_left = (float(seconds) - (time.monotonic() - started)) if seconds else 0.0
            if seconds and turn_left <= 0.0:
                out_of_time = True
            # Intention: once a part has used up the turn's training budget,
            # the other parts wait for the next turn — but the master still
            # has its pass, so it is taught every turn.
            if out_of_time and not part.startswith(EVERYTHING):
                continue
            if seconds:
                still = {p: c for p, c in claims.items() if p not in passed}
                still[part] = claims.get(part)
                left = min(turn_left, split(max(0.0, turn_left), still)[part])
                # Intention (2026-11-01, measured on the 18:33 turn: the picture master took 418 s and the three masters
                # after it were given -8, -10 and -21 s): every claimant, a master too, is held to what is left of the
                # turn after what the masters still to come were set aside, read against the clock now.
                left = max(0.0, min(left, turn_left - owed_to_masters(part)))
            else:
                left = 0.0
            passed.add(part)
            part_began = time.monotonic()
            # Intention: A TURN ALWAYS TEACHES SOMETHING. The time runs out
            # for the parts after the first, never before one of them has
            # had its smallest portion — otherwise a fast machine with a
            # short gap between turns would train nothing at all.
            # AND THE MASTER IS NEVER THE ONE LEFT OUT: it goes last, so it
            # learns from parts that have just been trained, and it always
            # gets at least one piece (Andrew, 2026-09-24: "train all of its
            # parts then train with all of the parts").
            if seconds and left <= 0.0 and trained and not part.startswith(EVERYTHING):
                continue
            classes = self.parts.get(part, {}).get("classes", [])
            if part.startswith(EVERYTHING):
                # Intention: THE MASTER TAKES ITS TIME LIKE EVERYTHING ELSE
                # (#128). Every kept piece is seen by the whole Eye and taught
                # to the master, and that set only grows — measured on the
                # live Eye, 42 pieces was most of a two-minute turn on its
                # own, before any part had been trained. It takes what fits
                # the time it has; the rest keep their place and go first
                # next turn.
                known = self.parts.setdefault(part, {})
                pace = Pace.of(known)
                # Intention (2026-11-01, measured on the 18:33 turn: one picture piece took 411 s — the look's cascade
                # goes on until it settles or its clock ends, and a picture's never settled, so a piece cost whatever it
                # was given): each piece gets its even part of the master's time for the square root of its backlog,
                # the same tasting rule as the parts, and the look stops at that part's end keeping what it did. More
                # pieces are taught while time is left.
                planned = max(1, min(len(items), math.isqrt(len(items))))
                each_clock = (left / planned) if seconds else None
                take = len(items)
                # Intention (2026-11-01; measured: every picture pass so far lowered the masters' shared held-back
                # score, mean -0.006, while vector's raised it): a master whose own passes have on average lowered
                # that score is taught its pass as ONE batch — one averaged step for the pass, not one full step a
                # piece. Read from its own record, not set.
                w_past = known.get("held_out_changes") or {}
                batched = int(w_past.get("n", 0) or 0) >= 2 and float(w_past.get("mean", 0.0) or 0.0) < 0.0
                rows_in, rows_wanted = [], []
                # Intention (BUILD_LOG 2697; Andrew 2026-12-05 13:42: "the concepts should feed into bigger concepts"):
                # the labels kept beside this master's pieces, so a label's fellows of the same lesson can be taught
                # "not this" when they fire on a piece that is not them (eye/lesson_look.py LabelTaught).
                labels_here = {str(i[2]) for i in items}

                def fellows_of(label: str) -> list:
                    """Intention: the kept labels of the same lesson as `label` - the same words before its last ": "."""
                    lesson = str(label).rsplit(": ", 1)[0]
                    return [other for other in labels_here if other.rsplit(": ", 1)[0] == lesson]
                began = time.monotonic()
                taught = 0
                # Intention (Andrew, 2026-11-01; eye/keep_if_better.py): the master's pass is kept only if its check
                # rows (never taught) do not fall past the noise its own past passes measured; else it goes back.
                from .keep_if_better import restore, snapshot, worse
                # Intention (2026-11-01, measured on the 20:39 turn): before and after are read on the rows kept before
                # this pass — the pass adds check rows, and reading after on more rows than before measured the rows,
                # not the pass (vector: put back exactly, still read 0.2115 -> 0.1975).
                # Intention (Codex 2680; BUILD_LOG 2681): WHERE THE MASTER'S SECONDS WENT. A pass given 35 s used 1,404 s
                # and taught 1 of 21, and its receipt could not say whether the reading before, the look, the teaching,
                # the actions' answers, the batch or the reading after took it. Only the look is held to its clock;
                # the rest is now measured apart on the same receipt (eye/phase_clock.py), so it can be fixed by measure.
                from .phase_clock import PhaseClock
                clock = PhaseClock(left if seconds else 0.0, first="reading_before")
                kept_before = len(getattr(self.master_practice, "inputs", None) or [])
                practice_held = self.master_practice._measured_on()[1]
                master_before = self.master_practice.measure(self.eye.master) if practice_held else None
                master_state = snapshot(self.eye.master.pair) if practice_held else None
                for item in items[:take]:
                    # Intention: THE CLOCK IS CHECKED PIECE BY PIECE. A piece
                    # is one whole look by the whole Eye, and the first turn
                    # has no measurement of what that costs — measured on the
                    # live Eye, a first "taste" of 17 pieces was 85 seconds
                    # against a 6-second turn. Here the time can be read
                    # between pieces, so it is.
                    if taught and seconds and (time.monotonic() - part_began) >= left:
                        break
                    # Intention (BUILD_LOG 1001): the look itself runs inside what is left of the turn — one look at a
                    # dense side ran 7 hours past the turn's end before this — and inside its own piece's part of it.
                    clock.into("looking")
                    # Intention (BUILD_LOG 2697; Andrew 2026-12-05 13:18-13:42: "EVERY PART THAT TRAINS THE EYE SHOULD
                    # BREAK ITSELF DOWN INTO BASIC CONCEPTS"; "The eye works of of fucking concepts not god dam
                    # classes"): THE LABEL IS ON THE PIECE WHEN THE EYE LOOKS. It is put on as a person's tag over the
                    # whole piece (eye/lesson_look.py), so the look makes the label a concept the first time and the
                    # hidden concepts it makes from what nothing explains, and on top of concepts that fire together,
                    # are made under it; a label concept already there is taught the piece. A check row is looked at
                    # with no label and nothing taught from it, so it still measures.
                    from .lesson_look import LabelTaught, MasterTaught, WholeTag
                    taken = self.piece(item[0], item[1], not_dehydrated=True)
                    check = MasterTaught(self).check_next()
                    label = self.eye.named(item[2])
                    had = label in self.eye.concepts.pairs
                    with self.eye.within(max(1e-6, min(each_clock, left - (time.monotonic() - part_began)))
                                         if seconds else None):
                        seen = self.eye.see(taken, person_tags=[] if check else [WholeTag.of(label, taken)])
                    clock.into("teaching")
                    if not check:
                        LabelTaught(self.eye).teach(taken, label, had, seen, fellows_of(item[2]))
                    # Intention (2026-10-09, fix 4.4): kept first; a check row is never taught.
                    # Intention (BUILD_LOG 2841, put back by 2850): keep what the carry gate needs with each
                    # practice row, so master practice can also teach the Eye what to carry to the master.
                    carry_ctx = (
                        {"settled": seen.master_settled, "base_pooled": seen.master_base_pooled,
                         "candidates": seen.carry_candidates}
                        if getattr(seen, "carry_candidates", None) and getattr(seen, "master_settled", None) is not None
                        else None
                    )
                    if not self.master_practice.add(seen.master_input, pooled_conclusion(seen), item[2],
                                                    carry_context=carry_ctx):
                        if batched:
                            rows_in.append(seen.master_input.reshape(1, -1))
                            rows_wanted.append(pooled_conclusion(seen).reshape(1, -1))
                        else:
                            teach_master(self.eye, seen)
                    # Intention (Andrew, muse-468): every network the master was taught on is owed a retrain.
                    self.used_by_master.saw(seen)
                    # Intention (2026-11-22): a kept example is taught to its part; the WARP did none of the Eye's
                    # actions on it, so every action is answered with rest. (Its label was passed here as what the WARP
                    # did - never an action's name, so the effect was the same, but a label that happened to be one
                    # would have taught that action a wrong yes.)
                    clock.into("answering_actions")
                    self.answer_with_actions(seen, "")
                    # Intention (2026-11-22): the example's label is not something the WARP did, so it is not written
                    # as a need (it was: 55 questions like "eye action: blocks: text: right" went to Andrew). What the
                    # WARP really does is written in `answer_with_actions`.
                    taught += 1
                clock.into("batch_learning")
                if rows_in:
                    self.eye.master.learn(torch.cat(rows_in, dim=0), torch.cat(rows_wanted, dim=0),
                                          holdable=[False] * len(rows_in))
                take = taught
                pace.add(0.0, time.monotonic() - began, max(take, 1))
                pace.into(known)
                known["last_each"] = (time.monotonic() - began) / max(take, 1)
                clock.into("reading_after")
                gate, master_after, master_tried, master_noise = "unmeasured", None, None, None
                master_all_rows, forgot = None, 0
                if master_before is not None and self.master_practice._measured_on(kept_before)[1]:
                    master_after = self.master_practice.measure(self.eye.master, upto=kept_before)
                    # Intention: the noise is the spread of what earlier passes changed (Welford, kept in the part's
                    # record); with fewer than two passes read, there is no noise measured and the pass is kept.
                    w = known.setdefault("held_out_changes", {"n": 0, "mean": 0.0, "square": 0.0})
                    master_noise = math.sqrt(w["square"] / (w["n"] - 1)) if w["n"] >= 2 else None
                    gate = "kept" if master_noise is not None else "unmeasured"
                    change = master_after - master_before
                    w["n"] += 1
                    d = change - w["mean"]
                    w["mean"] += d / w["n"]
                    w["square"] += d * (change - w["mean"])
                    if worse(master_before, master_after, master_noise):
                        if restore(self.eye.master.pair, master_state):
                            gate, master_tried = "rolled_back", master_after
                            forgot = self.master_practice.forget_after(kept_before)
                            master_after = self.master_practice.measure(self.eye.master, upto=kept_before)
                        else:
                            gate = "kept (could not restore)"
                if master_before is not None:
                    # Intention: the score on every row kept now, said apart — what the next pass is read on.
                    master_all_rows = self.master_practice.measure(self.eye.master)
                master_state = None
                # Intention: the master's pass does not count as the turn's
                # one guaranteed teaching — a part still gets its portion, or
                # a short turn would be the master and nothing else.
                done.append({"part": part, "master taught": take, "of": len(items), "taught_as_one_batch": batched,
                             "held_out_before": master_before, "held_out_after": master_after,
                             "held_out_tried": master_tried, "held_out_gate": gate,
                             "held_out_noise": master_noise, "held_out_rows_before_pass": kept_before,
                             "held_out_on_all_rows_now": master_all_rows, "rows_put_back": forgot,
                             "phases": clock.said(),
                             "seconds_given": round(left, 1) if seconds else None,
                             "seconds_used": round(time.monotonic() - part_began, 1)})
                rest = items[take:]
                if rest:
                    self.pending[part] = rest
                else:
                    self.pending.pop(part, None)
                continue
            if not classes:
                self.pending.pop(part, None)
                continue
            known = self.parts.get(part, {})
            # Intention (Andrew, muse-468; BUILD_LOG 590): a part holding a
            # network the master used is trained now, even when not yet due.
            owed = self.used_by_master.owed([c if part == "pictures" else f"{part}: {c}" for c in classes])
            # Intention (2026-12-05, BUILD_LOG 2662; Andrew, muse-468: "when the master uses the subnetwork ... it
            # should retrain that network"): a part with nothing new since its last kept set waits - unless it owes a
            # retrain, which is paid on the set it already has (measured: "blocks: hidden_concept" held 2 examples,
            # kept_after 2, and its debt stayed unpaid every turn).
            if len(items) < 2 or (len(items) <= int(known.get("kept_after", 0)) and not owed):
                continue
            pace = Pace.of(known, self._parts_count())
            # Intention (2026-10-09, fix 4.8, check C3): a part not worth more
            # time rests, and is tried again when it has rested (eye/pace.py).
            if not owed and not pace.due():
                pace.wait()
                pace.into(self.parts.setdefault(part, known))
                continue
            # Intention (Andrew, 2026-11-01: "no improvement from training is a problem"; KG: the September
            # tensegrity rounds gave each part the time its set needed): a part is given at least what its smallest
            # batch (the square root of its set, as below) measurably costs, when the turn has that beyond one piece
            # of each master still to come. When it has not, the part waits for a later turn with its place kept and
            # goes first then (`_in_order`) — it is not handed a part of a second, overrun it, and fall back to a
            # weighted block that teaches nothing the held-back pieces show.
            cost = _measured_cost(known) if seconds else None
            if cost:
                need = cost * max(2, math.isqrt(len(items)))
                if left < need:
                    turn_now = float(seconds) - (time.monotonic() - started)
                    room = turn_now - owed_to_masters()
                    if room >= need:
                        left = need
                    elif room > 0.0 and (not trained or (not gave_waiter and int(known.get("waited_for_time", 0)))):
                        # Intention (2026-11-01, measured on the 18:33 turn: fifteen parts needed ~4,000 s of a ~560 s
                        # turn and all waited): the first part of a turn, and the longest-waiting part that does not
                        # fit, are given what room there is — one such slot a turn — so every part has a real turn
                        # within a few, as the September tensegrity rounds gave each part its time.
                        left = min(need, room)
                        gave_waiter = gave_waiter or bool(trained)
                    else:
                        known = self.parts.setdefault(part, known)
                        known["waited_for_time"] = int(known.get("waited_for_time", 0)) + 1
                        done.append({"part": part, "waits_for_time": True, "seconds_needed": round(need, 1),
                                     "seconds_there": round(max(0.0, room), 1)})
                        continue
            taken = pace.portion(len(items), left) if seconds else len(items)
            # Intention (Andrew, 2026-11-01: "we need better training"): at least the square root of the set, the
            # same rule as an unmeasured pace — not 2. The seconds an example is measured on 2-example trainings is
            # mostly the training's own fixed cost, so it gave 2 again every turn, and the rounds went over the same 2
            # until they were right while the held-back pieces fell. On bigger portions the measured cost corrects
            # itself; the rounds stop when the held-back share stops rising (Eye.train_set).
            taken = max(2, math.isqrt(len(items)), min(taken, len(items)))
            taken = min(taken, len(items))
            # Intention: STARTING WHERE IT LEFT OFF, round the set, so every
            # example gets its turn over the turns and none is starved by
            # always being at the back.
            first = int(known.get("from", 0)) % len(items)
            places = [(first + i) % len(items) for i in range(taken)]
            chosen = [items[i] for i in places]
            # Intention (2026-10-09, fix 4.7): as many old examples from the
            # replay store as new ones, taught beside them (Rolnick et al.
            # 2019). They come after the new ones, so what is measured of the
            # kept set below (worth, losses) is read for the new ones only.
            again = self.replay.beside(part, len(chosen))
            pieces = [(self.piece(item[0], item[1], not_dehydrated=True), item[2]) for item in chosen + again]
            # Intention: HOW MUCH MADE DATA IS MEASURED, NOT SET (#121). The
            # record tries each amount on the ladder, keeps what each bought
            # a second, and gives back the amount that is certainly best —
            # while anything untried could still beat it, that is tried
            # instead. `made` is only where it starts.
            record = Made.of(known)
            amount = record.next(int(made))
            shown = {label for _, label in pieces}
            worth = [False] * len(chosen)
            losses = [0.0] * len(chosen)
            gained = []
            began = time.monotonic()
            taught_classes = [c for c in classes if c in shown]
            for at, c in enumerate(taught_classes):
                concept = c if part == "pictures" else f"{part}: {c}"
                class_began = time.monotonic()  # Intention (BUILD_LOG 2325): the seconds a payment took.
                from .tensegrity.trainable import TrainingBudgetExpired
                # Intention (2026-11-01, measured on the 20:39 turn: the first class used most of a part's time and the
                # second fell to an out-of-time block that ran 1-17 s past the part's end): each class is given an even
                # share of what is left of the part, and a measured block's cost is kept out of it for the block.
                share = (max(0.0, left - (time.monotonic() - part_began)) / (len(taught_classes) - at)) if seconds else 0.0
                class_end = time.monotonic() + share
                block_cost = float(known.get("block_each", 0.0) or 0.0)
                remaining = max(0.000001, share - block_cost if block_cost < share else share) if seconds else 0.0
                late = False
                # Intention (Codex 778, BUILD_LOG 2625): this class's own phases, not the last class's.
                self.eye.last_set_phases, block_seconds = None, None
                try:
                    # Intention (BUILD_LOG 1001): and the training's own looks inside the same turn.
                    with self.eye.within(remaining if seconds else None):
                        knowledge = self.eye.train_set(concept, [(p, label == c) for p, label in pieces],
                                                       made=amount, limit=limit, seconds=remaining)
                except TrainingBudgetExpired:
                    # Intention (build log 250): the time ran out in the map; the
                    # chosen pieces are taught as one weighted block instead
                    # (Eye.block_set), so the turn still teaches, and the part's
                    # record goes on as for any training; then the turn ends.
                    # Intention (2026-11-01, measured on the 18:33 turn: a part given 29.5 s used 131.6 s, 100 s of it
                    # in this block, which reads no clock): the block runs only while the turn has time beyond what the
                    # masters still to come were set aside; otherwise this class waits for a later turn. The turn's
                    # first part still always teaches something.
                    spare = (float(seconds) - (time.monotonic() - started)) - owed_to_masters() if seconds else 1.0
                    if seconds and trained and spare <= 0.0:
                        done.append({"part": part, "class": c, "out_of_time": True, "examples": 0,
                                     "where_the_time_went": self._where_the_time_went(remaining),
                                     "seconds_given": round(left, 1),
                                     # Intention (Codex 784, BUILD_LOG 2631): this class's own seconds, apart from
                                     # seconds_used (kept as it was: the part's seconds so far, all classes in it).
                                     "class_seconds": round(time.monotonic() - class_began, 3),
                                     "seconds_used": round(time.monotonic() - part_began, 1)})
                        late = True
                        break
                    block_began = time.monotonic()
                    # Intention (2026-11-01): the block's looks and steps read the class's own end and stop there
                    # cleanly, keeping what they did (eye/turn_clock.py); its held-back gate still decides.
                    with self.eye.within(max(0.000001, class_end - time.monotonic()) if seconds else None):
                        knowledge = self.eye.block_set(concept, [(p, label == c) for p, label in pieces],
                                                       made=amount)
                    known["block_each"] = block_seconds = round(time.monotonic() - block_began, 3)
                    # Intention (2026-11-01): THIS PART's time ran out; the other parts keep theirs.
                    late = True
                # Intention: what the WARP is told is what the map found —
                # how much of the set is right before and after, how far
                # from the goal, and how far training the kept examples
                # together differed from training each alone.
                retrained = concept in owed
                if retrained:
                    # Intention (Codex 795 via muse-3148; BUILD_LOG 2668): the receipt names the examples the
                    # retrain used and how many were kept before this turn, so a retrain on nothing new shows it.
                    # (BUILD_LOG 2673): the counts ride on the paying block; the call stays as Andrew's test reads it.
                    with self.used_by_master.paying("part", class_began, inputs=len(items),
                                                    kept_before=int(known.get("kept_after", 0))):
                        self.used_by_master.paid(concept)
                done.append({"part": part, "class": c, "retrained_after_master_use": retrained,
                             "examples": knowledge["examples"],
                             "watched": knowledge["watched"], "chosen": knowledge["chosen"],
                             "goal_before": knowledge["goal_before"], "goal_after": knowledge["goal_after"],
                             "right_before": knowledge["right_before"],
                             "right_after": knowledge["right_after"],
                             "together_differs": knowledge["map"]["together_differs"],
                             "trained": taken, "of": len(items), "made": amount,
                             "kept": sum(knowledge["keep"]),
                             # Intention (Andrew, 2026-11-01): the held-back pieces, never trained on.
                             "watched_right_before": knowledge.get("watched_right_before"),
                             "watched_right_after": knowledge.get("watched_right_after"),
                             "watched_right_tried": knowledge.get("watched_right_tried"),
                             "held_out_gate": knowledge.get("held_out_gate"),
                             "held_out_noise": knowledge.get("held_out_noise"),
                             # Intention (BUILD_LOG 2658; Codex 792): the gate's reason beside its verdict.
                             "held_out_why": knowledge.get("held_out_why"),
                             # Intention (muse-2185, 2026-11-22: "keep them in and report them apart"): how many
                             # held-back pieces are the concept and how many are not, so a one-verdict reading
                             # (every piece one answer) can be told apart from the rest of the held-out score.
                             "watched_verdicts": self._held_verdicts(concept),
                             # Intention (Codex 778, BUILD_LOG 2625): preparing, held reading and fitting apart.
                             "where_the_time_went": self._where_the_time_went(remaining, block_seconds),
                             "seconds_given": round(left, 1) if seconds else None,
                             # Intention (Codex 784, BUILD_LOG 2631): this class's own seconds (its train_set, any
                             # block and any master payment), apart from seconds_used, which stays the part's
                             # seconds so far across its classes, as before.
                             "class_seconds": round(time.monotonic() - class_began, 3),
                             "seconds_used": round(time.monotonic() - part_began, 1)})
                gained.append(float(knowledge["right_after"]) - float(knowledge["right_before"]))
                worth = [a or b for a, b in zip(worth, knowledge["keep"])]
                losses = [a + b["loss"] for a, b in zip(losses, knowledge["pieces"])]

                # User intention (Andrew, 2026-09-27):
                # "also make sure all eye networks are always trying to murge into one. but always keep networks for each concept"
                # "it should also do this each training round."
                # "and if it is training and it hits this it trains like this on all of its data in that thing like this."
                if float(knowledge.get("right_after", 0.0)) >= 0.999:
                    try:
                        from warp2.train.centroid_cluster_training import CentroidClusterTrainingEngine
                        from warp2.train.scratch_state import scratch_state
                        state_dir = self.home.parent.parent if self.home else scratch_state()
                        c_engine = CentroidClusterTrainingEngine(state_dir=state_dir)
                        all_concept_data = [
                            {"id": f"{concept}_{idx}", "data": str(it[0]), "certainty": (1.0 if str(it[2]) == str(c) else 0.5)}
                            for idx, it in enumerate(items)
                        ]
                        c_engine.process_dataset(label=concept, dataset=all_concept_data)
                    except Exception as exc:
                        logging.getLogger(__name__).warning("train_pending: %s: %s", type(exc).__name__, exc)

                try:
                    self.eye.grow(seconds=0.1)
                except Exception as exc:
                    logging.getLogger(__name__).warning("train_pending: %s: %s", type(exc).__name__, exc)
                # Intention (2026-11-01): each class has its own share now, so one class's block ends that class, not
                # the part — the next class still has its share, while the part's time lasts.
                if late and (not seconds or time.monotonic() - part_began >= left):
                    break
            # Intention: cut off before any class of this part finished, the
            # part has learned nothing this turn, so nothing about its set is
            # judged — its examples keep their places for the next turn.
            if late and not gained:
                continue
            # Intention: WHAT THIS TIME BOUGHT, measured: how much more of the
            # set it gets right, per second. It is what decides whether this
            # part is given time again, and how much of its set fits in it.
            trained += 1
            spent = time.monotonic() - began
            gain = sum(gained) / len(gained) if gained else 0.0
            pace.add(gain, spent, taken)
            pace.into(known)
            known["last_each"] = spent / max(int(taken), 1)
            known.pop("waited_for_time", None)
            record.add(amount, gain, spent)
            record.into(known)
            known["from"] = (first + taken) % len(items)
            # Intention: a kept example must also be getting somewhere: one
            # whose loss (over all its part's concepts) is no lower than after
            # its last round has shown, as measured, that training it again
            # moves nothing, and it is let go. Measured 2026-09-20: records
            # the WARP had labelled both ways stayed in the set round after
            # round, and every round measured a bigger set.
            before = known.get("last_loss", {})
            keys = [_example_key(item) for item in chosen]
            worth = [w and (k not in before or loss < before[k]) for w, k, loss in zip(worth, keys, losses)]
            last_loss = dict(before)
            for key, loss, w in zip(keys, losses, worth):
                if w:
                    last_loss[key] = loss
                else:
                    last_loss.pop(key, None)
            known["last_loss"] = last_loss
            at = {place: where for where, place in enumerate(places)}
            kept = [item for i, item in enumerate(items) if i not in at or worth[at[i]]]
            # Intention (2026-10-09, fix 4.7): an example let go is kept in the
            # replay store — let go from the set, not from what is remembered.
            for i, item in enumerate(items):
                if i in at and not worth[at[i]]:
                    self.replay.let_go(part, item, room=len(items))
            if kept:
                self.pending[part] = kept
                # Intention: a part only part-way through its set is not
                # waiting on anything new — it is waiting on time, so it is
                # not held back until more comes in.
                known["kept_after"] = len(kept) if taken >= len(items) else 0
            else:
                self.pending.pop(part, None)
                known.pop("kept_after", None)
        # Intention: THE MASTER PRACTISES LAST, EVERY TURN, on everything it
        # has been taught (master_practice.py) — after the parts, so it works
        # from parts that have just been trained (Andrew, 2026-09-24: "train
        # all of its parts then train with all of the parts"). It goes until
        # its answers stop coming further apart, or the turn's time is used.
        left = (float(seconds) - (time.monotonic() - started)) if seconds else 0.0
        if not seconds or left > 0.0:
            # Intention (BUILD_LOG 2841, put back by 2850): practice also trains the carry gate on the kept rows.
            said = self.master_practice.practice(
                self.eye.master,
                seconds=max(0.0, left),
                carry_gate=getattr(self.eye, "master_carry", None),
            )
            if said.get("rounds"):
                done.append({"part": "master practice", **said})
        return done

    def _where_the_time_went(self, given: float, block: float | None = None) -> dict:
        """Intention (Codex 778, BUILD_LOG 2625): where one class's seconds went - the Eye's train_set marks its
        phases (preparing, held_reading, fitting, after; eye/phase_clock.py), and the phase it was in when its time
        ran out - beside the seconds the class was given and what its weighted block then took. A class that never
        reached train_set says so (phases empty), never a made-up zero."""
        clock = getattr(self.eye, "last_set_phases", None)
        said = clock.said() if clock is not None else {"phases": {}, "given": None, "total": None, "ended_in": None}
        said["class_given"] = round(float(given), 3) if given else None
        said["block"] = block
        return said

    def _held_verdicts(self, concept: str) -> dict | None:
        """The concept's held-back verdict count (held_verdicts), or None when the Eye holds none to read.

        Intention (muse-2185, 2026-11-22): a count beside the training, never its reason to fail.
        """
        held = getattr(self.eye, "held", None)
        if not isinstance(held, dict):
            return None
        named = getattr(self.eye, "named", None)
        try:
            # Intention (BUILD_LOG 2696): verdicts counted on the pieces the score reads - a repeat once.
            from .held_once import HeldOnce
            return held_verdicts(HeldOnce.of(held.get(named(concept) if callable(named) else concept, ())))
        except Exception as exc:  # noqa: BLE001 — a reading beside the training, never its reason to fail
            logging.getLogger(__name__).warning("held verdicts: %s: %s", type(exc).__name__, exc)
            return None

    def _parts_count(self) -> int:
        """Intention: how many parts (not masters) the turns are shared among - the most a resting part waits (Pace.due)."""
        return sum(1 for p in self.parts if not str(p).startswith(EVERYTHING))

    def claims(self, skip=()) -> dict:
        """The seconds each part due and the master would take for what is waiting, by its own measured pace.

        Intention (Andrew, 2026-11-01; eye/turn_split.py): what a turn's seconds are split by. A part claims its
        measured seconds an example times the examples waiting in its set; the master its seconds a piece times its
        backlog — so the master's time grows with what it has to learn. Unmeasured is None (turn_split gives it the
        measured mean). A part that rests this turn, or has too little to train, claims nothing — as train_pending
        decides it.
        """
        from .pace import Pace
        out = {}
        for part in [p for p in self.pending if p not in set(skip)]:
            items = self.pending.get(part) or []
            if not items:
                continue
            known = self.parts.get(part, {})
            pace = Pace.of(known, self._parts_count())
            if not str(part).startswith(EVERYTHING):
                classes = known.get("classes", [])
                if not classes or len(items) < 2:
                    continue
                try:
                    owed = self.used_by_master.owed([c if part == "pictures" else f"{part}: {c}" for c in classes])
                except Exception:  # noqa: BLE001 — a claim read wrong only shifts a split; the part is tried as usual
                    owed = []
                # Intention (BUILD_LOG 2662): nothing new since the kept set claims nothing - unless a retrain is owed.
                if len(items) <= int(known.get("kept_after", 0)) and not owed:
                    continue
                if not owed and not pace.due():
                    continue
            out[part] = pace.each * len(items) if pace.rounds >= 1 and pace.each > 0.0 else None
        return out

    def _in_order(self, parts: list) -> list:
        """The parts, in the order their time should be given out.

        Intention: THE PARTS FIRST, THEN THE WHOLE EYE WITH ALL OF THEM
        (Andrew, 2026-09-24: "The eye needs to train all of its parts then
        train with all of the parts"). Among the parts, whatever has not been
        measured goes first, so nothing is judged before it has been seen;
        then the highest gain a second a part could be showing
        (`Pace.first`), so the time goes where the learning is. The
        everything part — the Eye itself, the master — goes last, so what it
        sees and is taught is the parts as they now are.
        """
        from .pace import Pace

        # Intention: the order key of one part: the everything part last, waiting parts first, then the measured ones by gain a second.
        def where(part: str):
            if str(part).startswith(EVERYTHING):
                return (1, 0, 0.0)
            # Intention (2026-11-01): a part that waited for time (train_pending) goes before the measured ones, the
            # longest waiting first, so a part whose smallest batch costs much is not left out turn after turn.
            known = self.parts.get(part, {})
            first = Pace.of(known).first()
            waited = 0 if first == float("inf") else int(known.get("waited_for_time", 0))
            if waited:
                # Intention (2026-11-01): among parts that waited as long, the one whose smallest batch costs least
                # goes first, so one big part does not take the room several would fit in; the big ones wait longer
                # and so come to the front.
                cost = _measured_cost(known) or 0.0
                return (0, -waited, cost * max(2, math.isqrt(len(self.pending.get(part) or []))))
            return (0, 0, -first)

        return sorted(parts, key=where)

    def look_many(self, taken, labels, continuing: bool = False, alongside: dict = None) -> dict:
        """Intention (BUILD_LOG 2707): one piece that is several things at once, looked at by the whole Eye with every
        label on it as a person's tag (eye/lesson_look.py LessonLook.look_many) - the chat lessons' door to it."""
        from .lesson_look import LessonLook
        return LessonLook(self).look_many(taken, labels, continuing=continuing, alongside=alongside)

    def answer_with_actions(self, seen, did: str, practice: bool = False) -> None:
        """The Eye's own actions, answering beside the WARP.

        Intention: each action a person approved (a need the Eye had) chose
        something when the Eye saw this piece; the WARP then did `did`.
        Whether the Eye's choice matched what the WARP did is counted — how
        near the Eye is to doing it itself — and the action is taught what
        the WARP did: its first choice when it was done, rest when it was not.
        So the Eye produces its answer on every piece, and learns from the
        one that was used, before it is ever the one that acts.
        """
        from .activation import REST
        chose = {step["action"]: step["choice"] for step in seen.actions}
        # Intention (2026-11-22): what the WARP did that no action of the Eye's does is a need the Eye may grow an
        # action for (eye/needs.py) - only real doings, never an example's label.
        if did and str(did) not in self.eye.actions.pairs:
            self.eye.record_outside_action(seen, str(did), "the WARP")
        for name, action in list(self.eye.actions.pairs.items()):
            done_here = str(did) == name
            # Intention (Andrew 2026-11-22 16:50: "we need to get the action side fixed"): an action is taught its
            # own CHOICE when the WARP did it ("draw" chooses "pixels", "depth" chooses "depth map") and rest when
            # not. It used to be taught its NAME - not one of its choices - and its answer was matched against the
            # name, which no choice ever is; so a done action could never be learned or seen to be right.
            wanted = action.choices[0] if done_here and action.choices else REST
            mine = chose.get(name, REST)
            count = self.answers.setdefault(name, {"times": 0, "same": 0, "did": 0})
            count["times"] += 1
            count["same"] += int(mine == wanted)
            count["did"] = count.get("did", 0) + int(done_here)
            # Intention (BUILD_LOG 3022; handoff 2026-12-17 00:57Z, Muse 3801): a doing the WARP did only to practise
            # (warp2/work/side/practice_draw.py - no person asked) is counted apart as well, so "did" can be read as
            # what was asked for plus what was practised, never the two mixed with no way to tell them apart.
            if practice and done_here:
                count["practice_did"] = count.get("practice_did", 0) + 1
            # Intention (Andrew, 2026-11-30 16:25; BUILD_LOG 2464): the two sides are counted apart - how often it
            # is right WHEN THE WARP DID THE THING, and how often it is right when the WARP did not. Together they
            # say whether the action recognises the doing; `same` alone cannot, because a thing the WARP does 31
            # times in 1,444 is said right 97.9% of the time by never doing it at all.
            side = "did_same" if done_here else "rest_same"
            count[side] = count.get(side, 0) + int(mine == wanted)
            # Intention (BUILD_LOG 3041; Muse 3938): the same answer counted by the kind of piece it was (picture,
            # text, sound ...), so "the Eye said depth where nobody did depth" can be read per kind, as a rate.
            by_kind = getattr(self, "answers_by_kind", None)
            if by_kind is not None:
                by_kind.count(name, getattr(seen, "kind", ""), done_here, mine, wanted)
            again = taught_again(count) if done_here else 0
            if again > 0:
                self.eye.teach_action(name, seen, wanted, again=again)
            else:
                self.eye.teach_action(name, seen, wanted)

    def owed_raw(self) -> list:
        """Intention (Andrew, muse-468: "of any kind"; 2026-11-22): the pairs the master used that are owed a retrain
        and that neither a part (`train_pending`) nor their held tokens (eye.py train_held) can retrain - the concepts
        learned raw from one confirmed picture. The Eye step retrains each from its picture again. Most used first."""
        in_parts = {c if part == "pictures" else f"{part}: {c}"
                    for part, known in self.parts.items() for c in known.get("classes", [])}
        pairs = self.eye.concepts.pairs
        owed = [n for n in self.used_by_master.owed(list(pairs)) if n not in in_parts
                and not any(t in self.eye.token_pieces for t in getattr(pairs[n], "holds", {}) or {})]
        return sorted(owed, key=lambda n: -int(self.used_by_master.rows.get(n, {}).get("used", 0)))

    def answer_a_photo(self, taken, did: str) -> None:
        """Intention (2026-11-22): the WARP did `did` for this photo (the depth lessons: an exact depth map was made
        of it) - the Eye sees the photo and its actions are answered and taught from that, so the depth action has
        pieces where doing it was right, not only rest."""
        self.answer_with_actions(self.eye.see(taken, quiet=True), did)

    def answer_an_ask(self, words: str, did: str, practice: bool = False) -> None:
        """Intention (2026-11-22): a person asked in these words and the WARP did `did` (a picture was drawn for
        it) - the Eye sees the words as text and its actions are answered and taught from that.
        Intention (BUILD_LOG 3022): `practice` - the WARP did it to practise, not for a person; counted apart too."""
        data, meta = self.eye.heads.readers[WEB].read(str(words), Origin(maker="a person", how="captured"))
        self.answer_with_actions(self.eye.see(self.eye.heads.take(WEB, data, meta), quiet=True), did,
                                 practice=practice)

    def _prompt_part(self, prompt) -> torch.Tensor:
        """What the say action reads of the prompt itself, the same at every word.

        Intention: the prompt's own tokens, and how strongly the Eye finds
        in it each concept its answers were taught to convey — so an answer
        is driven by what is to be conveyed, and a new prompt that carries
        the same concepts leads to the same kind of answer. (Measured
        2026-09-20: the master's answers for "hi there" and "what time is
        it" were 0.036 apart on a length of 10.8, so the master alone could
        not tell prompts apart.)
        """
        from .space import names_vector
        from .conversation_look import Conversation
        # Intention (BUILD_LOG 2710): of a conversation, the part read is the turn being answered.
        prompt = prompt.last if isinstance(prompt, Conversation) else prompt
        given, _ = self.eye.token_layer(prompt)
        concepts = [c for c in self.speaking.get("concepts", []) if c in self.eye.concepts.pairs]
        found = self.eye.readings(prompt, concepts)[0] if concepts else {}
        pooled = given.pooled()
        return torch.cat([pooled, names_vector({c: v for c, v in found.items() if v > 0.0}, device=pooled.device)])

    def _look_to_say(self, prompt) -> torch.Tensor:
        """The Eye's one quiet look at a prompt before it speaks: the master's reading.

        Intention (Andrew, 2026-11-10 00:24: "It should do the entire response as a pic not one at a time. So
        something has went very wrong"; 00:26, asked which of two readings he meant: "The second" - the whole reply
        made in one pass, as one pattern; BUILD_LOG 1497): ONE LOOK FOR A WHOLE REPLY. Before, a look was taken
        before every word (measured 2026-11-02: 3320 looks a lesson; the longest kept answer, 1130 words, was 1131
        looks). The look is the costly part; it is taken once and every place of the reply reads it.
        """
        # Intention (BUILD_LOG 2710; Andrew 2026-12-05 19:31: "everything happens in a single instance with a history
        # and a network part of the conversation. It should be that way for each time it responds"): a conversation
        # is read in its one instance - every turn in order, the turn before beside each (eye/conversation_look.py).
        from .conversation_look import Conversation, ConversationLook
        if isinstance(prompt, Conversation):
            return ConversationLook(self).read(prompt)
        self.eye.new_instance()
        self.eye.history = []
        seen = self.eye.see(prompt, previous=True, quiet=True)
        self.eye.new_instance()
        return seen.master

    def _prompt_tags(self, prompt):
        """Intention (BUILD_LOG 2710): a prompt as kept beside an answer - one piece's tags, or a conversation's turns'
        tags in order ({"turns": [...]})."""
        from .conversation_look import Conversation
        if isinstance(prompt, Conversation):
            return {"turns": [self.eye.heads.readers[WEB].write(p.data, p.metadata) for p in prompt.pieces]}
        return self.eye.heads.readers[WEB].write(prompt.data, prompt.metadata)

    def _prompt_from(self, kept):
        """Intention (BUILD_LOG 2710): a kept prompt as the Eye reads it again - a conversation's turns through the
        door as one Conversation, or one piece."""
        from .conversation_look import Conversation
        if isinstance(kept, dict) and "turns" in kept:
            return Conversation([self.piece(turn, WEB) for turn in kept["turns"]])
        return self.piece(kept, WEB)

    def _say_rows_at(self, master: torch.Tensor, part: torch.Tensor, places: int) -> torch.Tensor:
        """What the say action reads for each place of a reply, as one stack: the look, the prompt's part, the place.

        Intention (BUILD_LOG 1497): THE REPLY IS ONE PATTERN OF PLACES. Each row is the same look and the same
        prompt's part with the name of one place in the reply; the say action reads the whole stack in one pass and
        gives every place its word together. Nothing a place reads depends on a word another place chose, so no
        place waits for another. (What it read before - the words already said, the last strongest - made every
        word wait for the one before it and for a look of its own.)
        """
        from .space import names_vector
        part = part.to(master.device)
        rows = []
        for place in range(int(places)):
            name = f"{SAY}@{place}"
            # Intention (BUILD_LOG 1497): THE PROMPT'S PART IS TURNED BY THE PLACE - moved round by an amount that
            # comes from the place's name. The same prompt at two places then reads as two different things, and two
            # prompts at one place stay as unlike as they were, so "this prompt, this place" is something the say
            # action can pick a word for directly. Measured 2026-11-10 on three answers (4, 17 and 15 words):
            # with the place only named beside an unturned part the say pair had not learned them in 600 lessons;
            # turned, it learned them in 426 (reading the words said, before: 513).
            turn = int.from_bytes(hashlib.blake2b(name.encode("utf-8"), digest_size=8).digest(), "little")
            turned = torch.roll(part, turn % max(1, part.numel()))
            rows.append(torch.cat([master, turned, names_vector({name: 1.0}, device=master.device)]))
        return torch.stack(rows)

    def learn_to_say(self, prompt, words: list, conveys=()) -> int:
        """The Eye taught to say `words` after `prompt`, with every answer it cannot say yet.

        Intention: for each place of the answer, what the say action reads
        (`_say_rows_at` - one look for the whole answer, BUILD_LOG 1497) is paired
        with the word that place should hold, and rest after the last. The answer
        joins the set of answers the Eye cannot yet say, and the whole set
        is taught in one batch — one answer a step made it forget the one
        before (measured 2026-09-20). An answer leaves the set once the Eye
        says every word of it right, so the set holds only what still has to
        be learned. The set is kept as prompts and words (saved with the
        Eye), and what the Eye reads is worked out afresh each time, since
        what it knows moves on. `conveys` are the concepts the answer was
        agreed to convey. The longest answer taught is how far the Eye may
        go when it speaks.

        Intention (Andrew, 2026-10-16: "Then lets do b"): an answer that
        leaves the set is watched, not forgotten about. Teaching the next
        answer can make the Eye forget it (measured 2026-10-17: with the
        graphics card's half-precision steps the set emptied while it said
        "hello friend!"). After every lesson each watched answer is read
        again — read only, never taught — and one it gets wrong goes back
        into the set. It stops being watched once it has stayed right for
        as many lessons as it took to learn, so the watch follows what each
        answer measured, not a count set by hand.
        """
        from .activation import REST
        words = [str(w) for w in words if str(w).strip()]
        if not words:
            return 0
        # Intention: degenerate answers (e.g. repeating punctuation loops) are ignored
        if len(words) > 2 and len(set(words)) == 1 and not words[0].isalnum():
            return 0
        known = set(self.speaking.get("concepts", []))
        self.speaking["concepts"] = sorted(known | {str(c) for c in conveys})
        tags = self._prompt_tags(prompt)
        same = [e for e in self.to_say + self.watched if e["prompt"] == tags and e["words"] == words]
        self.to_say = [e for e in self.to_say if e not in same]
        self.watched = [e for e in self.watched if e not in same]
        new = {"prompt": tags, "words": words, "lessons": max([int(e.get("lessons", 0)) for e in same] + [0])}
        self.to_say.append(new)
        taught, rows = self._within_turn(new, prompt, tags)
        # Intention (BUILD_LOG 2847; Experience Replay, Buzzega et al. 2020): interleave watched answers as
        # rehearsal anchors into the same training batch while the turn clock has room, so teaching a new reply
        # does not overwrite already-learned replies and trigger to_say <-> watched ping-pong.
        anchors, anchor_rows = self._rehearsal_anchors(prompt, tags)
        batch_entries = taught + anchors
        batch_rows = rows + anchor_rows
        wanted = [w for entry in batch_entries for w in entry["words"] + [REST]]
        target_dev = batch_rows[0].device if batch_rows else torch.device("cpu")
        every = torch.cat([r.to(target_dev) for r in batch_rows]) if batch_rows else torch.zeros(0)
        speaker = self._speaker([w for w in wanted if w != REST], every.size(1))
        # Intention: nothing held back — every step of an answer is needed to
        # say it (measured 2026-09-20: with steps held back it never said the
        # answer; with none held back, ten steps were learned in ten passes).
        steps = self._fit(speaker, every, wanted)
        for entry in taught:
            entry["lessons"] = int(entry.get("lessons", 0)) + 1
            entry["steps"] = int(entry.get("steps", 0)) + steps
        anchor_map = {id(e): r for e, r in zip(anchors, anchor_rows)}
        self._recheck(speaker, rows, prompt, tags, taught, anchor_map=anchor_map)
        # Intention (Andrew, 2026-11-30 17:32: "keep going"; BUILD_LOG 2470): THE LONGEST IT MAY SAY IS THE
        # LONGEST IT HAS LEARNED TO SAY. This was the longest answer ever TAUGHT, which is a different thing: it
        # grew to 1,164 while the Eye had learned NOT ONE answer (`watched` empty, 66 waiting), so `say` read out
        # 1,165 places from a pair that knew nothing and gave the same word 1,164 times - "Health", measured
        # 2026-11-30. What it has learned is what has left the set and stayed right (`watched`), so that is what
        # it may say. The longest ever taught is kept beside it, because it says how big the set's answers are.
        self.speaking["longest_taught"] = max(int(self.speaking.get("longest_taught", 0)), len(words))
        self.speaking["longest"] = self._longest_said()
        # A fresh ChatSpeaker checks this capability without opening the Eye.
        # Keep the manifest and matching weights together at the teaching
        # boundary; waiting for a later whole-Eye save made learned speech
        # disappear from discovery and could advertise weights that did not
        # survive a crash.
        self._save_speaker()
        return len(words)

    def _fit(self, speaker, every: torch.Tensor, wanted: list) -> int:
        """The say pair taught the same rows step after step, inside a turn, until it says them all or the turn ends; the steps taken.

        Intention (Claude, 2026-11-02, BUILD_LOG 1102; Andrew, 2026-10-16: "get everything in working order";
        Andrew, 2026-10-02: "long waits for a possible failure are not acceptable — split work into more small
        directed parts"). The rows are the costly part of a lesson (a quiet look per word); a step on them is cheap.
        Measured 2026-11-02: one step a lesson, one lesson a train_chat turn (about 2.5 h), and the say pair needed
        134 steps on the same rows to say "hello , friend !" — weeks at that pace. Its picks and its sureness barely
        move for the first 20 steps (it grows its second node at step 9), so a stop on "it stopped getting better"
        cut it off at 8; it does get there. Now, inside a turn, the rows worked out once are taught again until every
        word is picked right or the turn ends — the turn is the budget, as everywhere else in the Eye (BUILD_LOG
        1001). With no turn nothing changes (one step), as `_within_turn` does. The pair's reads to check it are not
        set aside (`aside=False`). The answers' lesson count is unchanged (one a lesson), so the watch keeps its
        meaning; the steps are counted beside it.
        """
        from .turn_clock import current
        if every.size(0) == 0:
            return 0
        clocks = (getattr(getattr(self, "eye", None), "clock", None), current())
        timed = any(c is not None and c.deadline is not None for c in clocks)
        steps = 0
        while True:
            speaker.learn(every, wanted, holdable=[False] * every.size(0))
            steps += 1
            if not timed or self._turn_over():
                return steps
            if all(max(d, key=d.get) == w for d, w in zip(speaker.read(every, aside=False), wanted)):
                return steps

    def _longest_said(self) -> int:
        """Intention (BUILD_LOG 2470 & 2845): the longest answer the Eye has learned to say - the longest of the
        answers currently watched OR already graduated from the watch (`longest_mastered`). Nought while it has
        learned none, which is what `can_say` then reports, because it cannot."""
        mastered = int(self.speaking.get("longest_mastered", 0))
        return max([mastered] + [len(entry.get("words") or []) for entry in self.watched])

    def _turn_over(self) -> bool:
        """Intention (BUILD_LOG 1090): whether the turn the Eye is working inside has ended (turn_clock.py) — never, outside a turn."""
        from .turn_clock import over
        return over(getattr(getattr(self, "eye", None), "clock", None))

    def _within_turn(self, new: dict, prompt, tags) -> tuple:
        """The answers taught this lesson, and their rows: the new answer, then the kept ones, until the turn ends.

        Intention (BUILD_LOG 1090; Andrew, 2026-10-02: "long waits for a possible failure are not acceptable — split
        work into more small directed parts"; BUILD_LOG 1001: everything the Eye does inside a turn reads the turn's
        one clock). Every kept answer's rows are a quiet look per word, worked out afresh each lesson. Measured
        2026-11-02: the set held 15 answers, four of them 209 to 1130 words — 3320 looks a lesson — and one
        train_chat turn ran past two hours, 1.6 times its usual, inside learn_to_say. Now the new answer is always
        taught; the kept ones follow in their order while the turn has time. Those not reached keep their place
        and their count of lessons, and go to the front, so the next lesson starts with them: over turns every
        answer is taught, and no lesson runs past its turn by more than one answer. With no clock nothing changes.
        """
        # Intention (Andrew, 2026-11-30 17:32; BUILD_LOG 2470): THE SHORTEST ANSWER IT STILL CANNOT SAY GOES
        # FIRST. The new answer went first, whatever its size, and chat hands it the whole of a model's best reply
        # - measured 2026-11-30: the set held 66 answers, 15 of them one to five words, and every turn was spent
        # fitting a 1,160-word answer that was never learned, so the fifteen short ones were never reached and the
        # pair had learned nothing at all in weeks. Shortest first is the gradient: what it can nearly say is
        # learned, leaves the set, and the next shortest becomes the first. Nothing is thrown away - a long answer
        # keeps its place and its lesson count and waits its turn.
        taught, rows = [], []
        for entry in sorted([new] + [e for e in self.to_say if e is not new],
                            key=lambda e: len(e.get("words") or [])):
            if taught and self._turn_over():
                break
            rows.append(self._say_rows(entry, prompt, tags))
            taught.append(entry)
        return taught, rows

    def _rehearsal_anchors(self, prompt, tags) -> tuple:
        """Intention (BUILD_LOG 2847): watched answers included as rehearsal anchors in the same batch while the
        turn clock has room (shortest first), preventing catastrophic forgetting of already-mastered replies."""
        anchors, anchor_rows = [], []
        for entry in sorted(self.watched, key=lambda e: len(e.get("words") or [])):
            if self._turn_over():
                break
            anchor_rows.append(self._say_rows(entry, prompt, tags))
            anchors.append(entry)
        return anchors, anchor_rows

    def _say_rows(self, entry: dict, prompt, tags):
        """Intention: what the say action reads for each place of one kept answer, and for its rest, as one stack - from one look (BUILD_LOG 1497)."""
        piece = prompt if entry["prompt"] == tags else self._prompt_from(entry["prompt"])
        return self._say_rows_at(self._look_to_say(piece), self._prompt_part(piece), len(entry["words"]) + 1)

    def _recheck(self, speaker, rows: list, prompt, tags, taught: list = None, anchor_map: dict = None) -> None:
        """After a lesson: the set keeps what it still gets wrong; what it says right is watched; a watched answer it got wrong comes back.

        Intention: see `learn_to_say`. A watched answer counts the lessons it
        has stayed right through ("right") and leaves the watch when that
        reaches the lessons it took to learn.
        """
        from .activation import REST

        def says(entry, r) -> bool:
            """Intention: whether the say action picks every word of the answer, then rest."""
            return all(max(d, key=d.get) == w for d, w in zip(speaker.read(r), entry["words"] + [REST]))

        # Intention (BUILD_LOG 1090): the rows are those of the answers taught this lesson (`taught`); all of the
        # set when none is named, as before.
        taught = self.to_say if taught is None else taught
        learned = [e for e, r in zip(taught, rows) if says(e, r)]
        self.to_say = [e for e in self.to_say if e not in learned]
        kept = []
        anchor_map = anchor_map or {}
        for at, entry in enumerate(self.watched):
            # Intention (BUILD_LOG 1090; 1495: one look an answer now): each watched answer is a look too; once the turn has ended, the
            # ones not read yet stay watched as they are, and are read at a later lesson.
            if id(entry) not in anchor_map and self._turn_over():
                kept.extend(self.watched[at:])
                break
            checked_rows = anchor_map.get(id(entry))
            if checked_rows is None:
                checked_rows = self._say_rows(entry, prompt, tags)
            if says(entry, checked_rows):
                entry["right"] = int(entry.get("right", 0)) + 1
                if entry["right"] < int(entry.get("lessons", 1)):
                    kept.append(entry)
                else:
                    self.speaking["longest_mastered"] = max(
                        int(self.speaking.get("longest_mastered", 0)),
                        len(entry.get("words") or []),
                    )
            else:
                entry.pop("right", None)
                self.to_say.append(entry)
        self.watched = kept + [dict(e, right=0) for e in learned]

    def _save_speaker(self, books=None) -> None:
        """Persist the speaking capability as one recoverable unit.
        Intention (BUILD_LOG 2539): `books` (the save's BooksInside) is told of its book write."""
        if self.home is None or self.speaker is None:
            return
        self.speaking["to_say"] = list(self.to_say)
        self.speaking["watched"] = list(self.watched)
        _atomic_torch(self.home / "speaker.pt", self.speaker.kept(), books)
        _atomic(self.home / "speaking.json",
                lambda p: p.write_text(json.dumps(self.speaking, ensure_ascii=False), encoding="utf-8"))

    def _speaker(self, words: list, width: int):
        """The say pair — made the first time, widened to take new words.

        Intention: it is the Eye's speaking action, kept apart from the
        action side's own cycle, because it reads more than an action does
        (the prompt's tokens beside the master and the words said).
        """
        from ..pairs.pop_pair import PopPair
        from .activation import REST
        by_place = self.speaking.get("reads") == SAY_READS
        if self.speaker is None or self.speaker.normal.width != int(width) or not by_place:
            # Intention: a say pair made for a different reading (an older
            # Eye) cannot read this one; a new one is made, and its making is
            # written as a receipt.
            # Intention (BUILD_LOG 1497): a say pair that read the words already said is one of those: what it
            # learned was "this word after those", which no place of a whole reply reads. The answers it was
            # taught are kept (to_say, watched) and are taught again to the new one.
            if self.speaker is not None:
                why = (f"it read {self.speaker.normal.width}, now {width}" if self.speaker.normal.width != int(width)
                       else "it read the words already said; a reply is now read by place, whole")
                self.eye.growth.record("say", SAY, f"remade: {why}")
                if not by_place:
                    self.to_say = self.to_say + [{k: v for k, v in e.items() if k != "right"} for e in self.watched]
                    self.watched = []
            self.speaking["reads"] = SAY_READS
            self.speaker = PopPair(f"action:{SAY}", [REST] + list(dict.fromkeys(words)), VECTOR,
                                   self.device, width=width)
        new = [w for w in dict.fromkeys(words) if w not in self.speaker.classes]
        if new:
            self.speaker.widen(new)
        # Intention (Claude, 2026-11-02, BUILD_LOG 1094): the say pair is
        # taught every answer it cannot yet say in each step (learn_to_say),
        # so its epoch ends when its ability probe is filled, not after 500
        # batches of a stream it never sees; a saved say pair from before is
        # marked too.
        self.speaker.whole_set = True
        return self.speaker

    def can_say(self) -> bool:
        """Intention: whether the Eye has been taught to say anything - by a say pair that reads a reply by place
        (BUILD_LOG 1497); one saved before says nothing until it is remade at its next lesson.
        Intention (BUILD_LOG 2470): WHAT IT HAS LEARNED TO SAY IS ASKED OF THE ANSWERS THEMSELVES, not of a number
        kept beside them. A kept number said 1,164 while nothing had been learned, so the Eye answered with one
        word 1,164 times; asked of the answers, it reports what it can do and needs no number put right."""
        return (self.speaker is not None and self._longest_said() > 0
                and self.speaking.get("reads") == SAY_READS)

    def say(self, prompt) -> str:
        """What the Eye says after `prompt`: the whole reply read out in one pass, every place together, up to its first rest.

        Intention (Andrew, 2026-11-10 00:24: "It should do the entire response as a pic not one at a time";
        BUILD_LOG 1497): one look at the prompt, then one pass of the say action over every place a reply can have
        - one more than the longest answer it was ever taught, and no further. The reply is the words of the places
        before the first place that rests. Words are joined with a space, and a symbol goes straight after the word
        before it.
        """
        from .activation import REST
        if not self.can_say():
            return ""
        # Intention (BUILD_LOG 2470): as far as the longest answer it has LEARNED, and one place more for the rest.
        rows = self._say_rows_at(self._look_to_say(prompt), self._prompt_part(prompt), self._longest_said() + 1)
        said = []
        for read in self.speaker.read(rows):
            word = max(read, key=read.get)
            if word == REST:
                break
            said.append(word)
        text = ""
        for w in said:
            text += w if (not text or not w[:1].isalnum()) else " " + w
        return text

    def proven(self, name: str) -> bool:
        """Whether an action of the Eye's has shown it can do what the WARP does.

        Intention: BOTH SIDES COUNT THE SAME (Andrew, 2026-11-30 16:25; BUILD_LOG 2464). How often it is right
        when the WARP did the thing, and how often it is right when the WARP did not, are averaged - so an action
        is proven by RECOGNISING THE DOING, not by staying quiet. Measured on the live Eye 2026-11-30: the WARP
        did "depth" 31 times in 1,444 and "draw" 36 in 1,444, so never doing either was right 97.9% of the time.
        By the old rule "draw" passed by 0.001 and "depth" failed, and the 62 actions the WARP has never been seen
        to do could not pass at all - their quiet side is the whole of their score, and the rule asks them to beat
        it. One action of 64 proven, by a margin a few more quiet answers would take away.
        The margin is still its own: one standard error of the averaged rate over the SMALLER side (the side that
        says whether it recognises anything), so a lucky few are not enough. Nothing is set.
        An action whose two sides have not both been answered yet is judged the old way, so a count kept before
        this still reads.
        """
        count = self.answers.get(str(name))
        if not count or count["times"] < 2:
            return False
        n = float(count["times"])
        did = float(count.get("did", 0))
        rest = n - did
        if did > 0 and rest > 0 and ("did_same" in count or "rest_same" in count):
            both = (float(count.get("did_same", 0)) / did + float(count.get("rest_same", 0)) / rest) / 2.0
            fewest = min(did, rest)
            return both - math.sqrt(both * (1.0 - both) / fewest) > 0.5
        rate = count["same"] / n
        guess = max(did, n - did) / n
        return rate - math.sqrt(rate * (1.0 - rate) / n) > guess

    def act(self, row, names: list) -> dict:
        """The Eye acting: which of these proven actions choose to do their thing for this input, and how strongly.

        Intention: the input is seen whole, as its own instance, and each
        named action answers; an action that chose anything but rest is the
        Eye doing it. Only proven actions are asked (the caller checks), so the
        cost of seeing is only paid where the Eye has earned it.
        """
        array, modality = row if isinstance(row, tuple) else (row, WEB)
        seen = self.eye.see(self.piece(array, modality, not_dehydrated=True), quiet=True)
        chose = {step["action"]: step for step in seen.actions}
        # Intention (2026-11-22): an action is doing its thing when it chose anything but rest - its choices are
        # what it does ("pixels", "depth map"), never its own name, so asking for the name found none.
        from .activation import REST
        return {n: float(chose[n]["strength"]) for n in names
                if n in chose and chose[n]["choice"] != REST}

    def route(self, task: str, row, actions: list, allowed=()) -> dict:
        """One governed entry point for a WARP task using the Eye.

        The Eye may score only actions that have proved themselves.  A caller
        separately names which of those actions it authorizes for this task;
        the trace always explains candidates, proof, scores and the boundary.
        This method performs no external action.
        """
        candidates = list(dict.fromkeys(str(name) for name in actions if str(name)))
        permitted = set(map(str, allowed or ()))
        proven = [name for name in candidates if self.proven(name)]
        scores = self.act(row, proven) if proven else {}
        selected = max(scores, key=scores.get) if scores else ""
        authorized = selected if selected and selected in permitted else ""
        return {"task": str(task), "candidates": candidates, "proven": proven,
                "scores": scores, "selected": selected, "authorized": authorized,
                "governed": bool(selected and not authorized)}

    def run_internal_model(self, row, context=None, task: str = "", actions: list = (), allowed=()) -> dict:
        """Primary internal-model bridge (`warp_internal_model_bridge`).

        Intention: accept a `Taken` or raw multimodal input plus optional
        context, run concept attachment and refeed to settlement, hand the
        settled conclusion to `Eye.master` once, evaluate governed actions,
        optionally compare against the task's `EyePart` adapter, and return a
        receipt-bearing report of cycles, refeeds, tags, master handoff,
        action decisions, and stop reasons.
        """
        taken = row if hasattr(row, "sides") else (
            self.piece(row[0], row[1]) if isinstance(row, tuple) else self.piece(row, WEB)
        )
        alongside = None
        if context is not None:
            ctx_piece = context if hasattr(context, "sides") else (
                self.piece(context[0], context[1]) if isinstance(context, tuple) else self.piece(context, WEB)
            )
            alongside = {"context": ctx_piece}
        seen = self.eye.see(taken, alongside=alongside, quiet=True)
        candidates = list(dict.fromkeys(str(name) for name in actions if str(name)))
        permitted = set(map(str, allowed or ()))
        proven = [name for name in candidates if self.proven(name)]
        chose = {step["action"]: step for step in seen.actions}
        scores = {n: float(chose[n]["strength"]) for n in proven
                  if n in chose and chose[n]["choice"] == n}
        selected = max(scores, key=scores.get) if scores else ""
        authorized = selected if selected and selected in permitted else ""
        adapter_shares: dict = {}
        adapter_choice = ""
        if task and str(task) in self.parts and not hasattr(row, "sides"):
            known = self.parts[str(task)]
            raw_in = row[0] if isinstance(row, tuple) else row
            adapter_shares = self.part(str(task), known["classes"], known["kind"]).read([raw_in])[0]
            adapter_choice = max(adapter_shares, key=adapter_shares.get) if adapter_shares else ""
        agrees = (selected.endswith(f": {adapter_choice}") or selected == adapter_choice) if (
            selected and adapter_choice
        ) else None
        return {
            "task": str(task),
            "piece": seen.piece,
            "cycles": seen.cycles,
            "refeeds": int(seen.refeeds),
            "carried": dict(getattr(seen, "carried", {}) or {}),
            "tags": seen.tags,
            "stop_reason": seen.stop_reason,
            "master_handoff": {
                "called_once": True,
                "concentration": float(seen.concentration),
                "norm": float(seen.master.norm()),
            },
            "action_cycles": seen.action_cycles,
            "action_stop_reason": seen.action_stop_reason,
            "candidates": candidates,
            "proven": proven,
            "scores": scores,
            "selected": selected,
            "authorized": authorized,
            "governed": bool(selected and not authorized),
            "adapter_shares": adapter_shares,
            "adapter_choice": adapter_choice,
            "agrees_with_adapter": agrees,
        }

    def piece(self, array: np.ndarray, modality: str, not_dehydrated: bool = False):
        """An example as a piece of the Eye's own heads, with the WARP as its origin.

        Intention (Andrew, 2026-12-01 21:46: "the eye should only be able to learn on dehydrated tags it should
        only be able to run in that form"; and 2026-11-13, BUILD_LOG 1598c: "everything should run from dehydrated
        forms"): THIS IS THE WARP'S ONLY DOOR TO THE EYE, AND ONLY THE DEHYDRATED FORM COMES THROUGH IT. WEB is
        that form - what a formed tag says and why, read as tag trees with its signatures kept once. Every maker
        of lessons in the warp already came this way; now nothing else can. A piece in any other form has to SAY
        SO, in the name of the argument, which is what makes every such place findable by its own word rather
        than by reading all of them: `not_dehydrated=True`. Every piece through the door is counted either
        way (eye/door_count.py, kept in door.json beside the Eye).
        WHO MAY SAY IT, AND THE WHOLE LIST IS SHORT ON PURPOSE: only the Eye reading back its own kept examples,
        where the form was decided when the example was first taken and is stored beside it - its pending pairs,
        its picture measures, and the capability trial that replays them. Nothing may say it to teach the Eye
        something new.
        WHAT THIS DOES NOT REACH, measured 2026-12-01 so it is not mistaken for done: the Eye's own picture
        machinery does not come through this door at all - it calls eye.heads.take directly (picture_head/,
        random_pictures.py, recreate/) - and of the Eye's 81 parts, 22 learn on images and 57 on vectors. So the
        warp's side of the boundary is now the dehydrated form only, and the Eye's own picture side is measured,
        named, and still to be brought in.
        """
        # Intention (BUILD_LOG 2758; Andrew 2026-12-06 17:25): THE DEHYDRATED KINDS - tags, and a picture as its change
        # form (made_of/picture_changes.py, given as the form's bytes and checked smaller by its head). Nothing else.
        from .heads.picture_changes_reader import PICTURE_CHANGES
        from .heads.sound_changes_reader import SOUND_CHANGES
        from .heads.array_changes_reader import VIDEO_CHANGES, VOLUME_CHANGES
        # Intention (Andrew 2026-12-08 23:47): a sound, a video and a 3-D volume as their change forms too.
        dehydrated_kinds = (WEB, PICTURE_CHANGES, SOUND_CHANGES, VIDEO_CHANGES, VOLUME_CHANGES)
        if modality not in dehydrated_kinds and getattr(self, "dehydrated_only", False):
            raise ValueError(
                f"this Eye was started again on the dehydrated form and takes only {WEB!r}: a piece of "
                f"{modality!r} is refused, kept example or not. Write it against the web-tag book and give it as tags.")
        if modality not in dehydrated_kinds and not not_dehydrated:
            raise ValueError(
                f"the Eye learns and runs on dehydrated tags: the warp's door takes {WEB!r}, not {modality!r}. "
                f"Dehydrate it into a formed tag first, or - only when reading back one of the Eye's own kept "
                f"examples - say not_dehydrated=True and be counted.")
        # Intention (2026-12-03): AND IT IS COUNTED. The words above promised it since 2026-12-01 and nothing did;
        # EyePart.learn and EyePart.read say not_dehydrated for every lesson of every part (eye/door_count.py).
        door = getattr(self, "door", None)   # a stand-in for the door in a test has no count; the Eye's own always has
        if door is not None:
            door.seen(modality, modality in dehydrated_kinds)
        meta = Metadata(modality, origin=Origin(maker="the WARP", how="derived"))
        if modality == WEB:
            # Intention (Andrew, 2026-11-13: "everything should run from dehydrated forms"; BUILD_LOG 1598c): THE
            # WARP'S DOOR TO THE EYE FOR TAGS. What a formed tag says and why reach the Eye as tag trees (signatures
            # kept once, tags joining them - heads/words_as_trees.py), never as plain words; every maker of formed
            # tags in the warp comes through here, so this is the one place.
            data, meta = self.eye.heads.readers[WEB].read(words_as_trees.tree_formed(array), meta.origin)
            return self.eye.heads.take(WEB, data, meta)
        if modality in (PICTURE_CHANGES, SOUND_CHANGES, VIDEO_CHANGES, VOLUME_CHANGES):
            data, meta = self.eye.heads.readers[modality].read(bytes(array), meta.origin)
            return self.eye.heads.take(modality, data, meta)
        if modality == RECORDS:
            return self.eye.heads.take(modality, np.asarray(array, dtype=np.float32).reshape(1, -1), meta)
        return self.eye.heads.take(modality, np.asarray(array), meta)

    # -- keeping ----------------------------------------------------------------

    @property
    def painter(self):
        """Intention: the painter that draws now — the best drawing so far when one is kept, else the chosen learner (see `painters`)."""
        return self.best if self.best is not None else self.painters[self.drawing]

    def choose_painter(self, name: str) -> None:
        """Intention: the named painter draws from now on (the one that measured closer)."""
        if name in self.painters:
            self.drawing = str(name)

    def keep_best(self, name: str, error: float) -> None:
        """The named painter, as it is now, kept apart as the best drawing so far.

        Intention: a copy made from its whole saved form, so the learner can
        go on learning without changing what draws; `error` is what it
        measured when it was kept.
        """
        if name not in self.painters:
            return
        self.best = Painter(3, self.device)
        self.best.pair = pair_back(self.painters[name].pair.kept(), self.device)
        self.drawing, self.best_error = str(name), float(error)

    # Intention: each part's waiting examples, read from pending.pt only when first asked for (its rows put back beside it).
    @property
    def pending(self) -> dict:
        if getattr(self, "_pending", None) is None:
            self._pending = self._read_torch("pending.pt", {})
            # Intention (2026-11-07; eye/kept_rows.py): the rows saved beside the kept set are put back on their
            # examples when their part still reads with the same concepts, so a restart does not read them all again.
            from .kept_rows import FILE, KeptRows
            try:
                KeptRows(self._example_key).restore(self._pending, self._read_torch(FILE, {}), self._classes_of())
            except Exception as exc:  # noqa: BLE001 - a bad rows file costs only a re-read, as before
                logging.getLogger(__name__).warning("kept rows not restored: %s: %s", type(exc).__name__, exc)
        return self._pending

    def _classes_of(self) -> dict:
        """Intention: each part's concept names, the stamp its saved rows are made under (eye/kept_rows.py)."""
        return {p: list(known.get("classes", [])) for p, known in (getattr(self, "parts", None) or {}).items()}

    # Intention: the waiting examples set in place, kept until the next save.
    @pending.setter
    def pending(self, val: dict) -> None:
        self._pending = val

    @property
    def replay(self):
        """Intention (2026-10-09, fix 4.7): each part's replay store (eye/replay.py), read when first needed."""
        if getattr(self, "_replay", None) is None:
            from .replay import Replay
            self._replay = Replay(self._read_torch("replay.pt", {}) if self.home else {})
        return self._replay

    def save(self, force: bool = False, checkpoint: bool = False) -> list:
        """The Eye written to its folder when a save is due, or when `force`; the names of its parts.

        Intention (2026-10-16): measured, every save wrote about 1.2 GB in
        about 40 s, every 3 min, into the synced folder. A save now happens
        when the time since the last one is large next to what saving costs
        (eye/save_pace.py); between, the Eye is marked unsaved and is written
        on the next due save, when it is let go, or when the process ends.
        Intention (BUILD_LOG 2845): `checkpoint=True` writes all learned weights
        and books (preserving BUILD_LOG 929's mid-turn crash safety before growth)
        without rewriting the derived multi-GB `hierarchy.json` and
        `concept_web.json` views until the end-of-turn full save.
        """
        # Intention (BUILD_LOG 1948): the last save's part timings, empty until a save is written (eye/save_phases.py).
        self.save_phases = {}
        # Intention (BUILD_LOG 1950; Codex-512): the last save's mix work per side ({side: {"due", "seconds"}}), apart
        # from the hierarchy aggregate, so the first full mix pass after a change shows by itself; empty until written.
        self.save_mixes = {}
        if self.home is None:
            return []
        if not force and not checkpoint and not self.pace.due():
            self.unsaved = True
            return sorted(self.parts)
        started = self.pace.began()
        # Intention (BUILD_LOG 2925): once a written save, the trials whose name has not come back since the save
        # before are let go (eye/tree_trials.py), so what is kept does not pile up.
        trials = getattr(self.eye, "tree_trials", None)
        if trials is not None:
            trials.let_go_unreturned()
        # Intention (BUILD_LOG 2927): how much of what the Eye knows funnels into something bigger, written beside
        # it at every written save (eye/tree_shape.py) - what the warp's chooser reads as the need to grow trees.
        self._write_tree_shape()
        parts = self._write_all(checkpoint=checkpoint)
        if not checkpoint:
            self.pace.ended(started)
        # Intention (2026-12-03): what came through the door since the last save, added to the kept count.
        self.door.write(self.home)
        self.unsaved = bool(checkpoint)
        return parts

    def _write_tree_shape(self) -> None:
        """Intention: trees.json beside the Eye - its tree's counts and `thin`, with when it was written. A file
        that cannot be written is let go: it is a reading for the chooser, written again at the next save."""
        import time
        from .tree_shape import tree_shape
        try:
            data = json.dumps(dict(tree_shape(self.eye), at=time.time())).encode("utf-8")
            _atomic(self.home / "trees.json", lambda p: p.write_bytes(data))
        except (OSError, AttributeError):  # fault: ok - a reading for the chooser; written again at the next save
            pass

    def save_picture_head(self) -> bool:
        """Intention (BUILD_LOG 816): the picture head written now, alone — its file and its kinds' concept pairs — as
        the depth pair is (a paced save could be held back and the lessons lost)."""
        head = getattr(self.eye, "picture_head", None)
        if self.home is None or head is None:
            return False
        self.home.mkdir(parents=True, exist_ok=True)
        _atomic_torch(self.home / HEAD_FILE, head.kept())
        from .keeping import save_pairs
        save_pairs(self.eye, self.home / "eye.pt", list(head.parts))
        head.changed = False
        return True

    def save_depth(self) -> bool:
        """Intention: the depth action pair written now, alone (BUILD_LOG 659).

        The depth lessons change only this pair. A paced save could be held
        back, and the runner's Eye is let go without writing before a picture
        child loads its own, so the lessons would be lost; this file is small
        and written at once.
        """
        if self.home is None or getattr(self, "depth", None) is None:
            return False
        self.home.mkdir(parents=True, exist_ok=True)
        _atomic_torch(self.home / DEPTH_FILE, self.depth.pair.kept())
        return True

    def save_actions(self) -> bool:
        """Intention (Muse 2200; BUILD_LOG 2195): the Eye's actions and their answers written now, alone - the action
        pairs and activation layer (actions_taught.pt) and answers.json - as the depth pair is. A child's paced save is
        held back and the child ends without writing it, so what the actions were taught was lost (did stayed 0)."""
        if self.home is None:
            return False
        from .actions_kept import ACTIONS_FILE, actions_kept
        self.home.mkdir(parents=True, exist_ok=True)
        _atomic_torch(self.home / ACTIONS_FILE, actions_kept(self.eye))
        self._json_if_changed("answers.json", self.answers)
        self._save_answers_by_kind()
        return True

    def _save_answers_by_kind(self) -> None:
        """Intention (BUILD_LOG 3041): the by-kind answer counts written beside answers.json, whenever it is."""
        by_kind = getattr(self, "answers_by_kind", None)
        if by_kind is not None:
            from .actions_by_kind import KIND_FILE
            self._json_if_changed(KIND_FILE, by_kind.rows)

    def _json_if_changed(self, name: str, value) -> bool:
        """Intention: one JSON file beside the Eye, written only when its contents changed.

        Intention (Andrew, 2026-11-11 21:31: "It works in chunks of time and not in the moment ... even if we need
        to breake things into smaller parts"; BUILD_LOG 1574): the file is fingerprinted and written a piece at a
        time (eye/piece_json.py) - the same bytes, with the whole text never held. Measured 2026-11-12: the save
        took a turn holding 5.9 GB to 8.3 GB making concept_web.json and hierarchy.json whole.
        """
        from .piece_json import PieceJson
        return self.changed.write_pieces(self.home / name, PieceJson(value), _atomic)

    def _append_delta(self, name: str, entry: dict) -> None:
        """Intention (BUILD_LOG 2847): append one lightweight delta record when a large derived snapshot waits out
        its earned gap, so every changed turn is durably logged without rewriting multi-GB JSON."""
        if self.home is None:
            return
        row = {"at": time.time(), **entry}
        with (self.home / name).open("a", encoding="utf-8") as out:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")

    def _compact_delta(self, name: str) -> None:
        """Intention (BUILD_LOG 2847): remove the append-only delta log once a fresh compacted snapshot is written."""
        if self.home is None:
            return
        path = self.home / name
        if path.is_file():
            path.unlink()

    def _write_all(self, checkpoint: bool = False) -> list:
        """Intention: the Eye, its parts, their kept examples and the painter, each written whole;
        when `checkpoint=True`, skips the derived hierarchy.json and concept_web.json views."""
        # Intention (2026-10-02): A SAVE ENDS A TURN. Every network that has
        # not learned since the last save lets its optimizer state go before
        # it is written (pairs/rest.py) — the weights are kept whole.
        from ..pairs.rest import rest_idle
        # Intention (BUILD_LOG 1948): each part of the save timed by name, so the slow write can be found.
        from .save_phases import SavePhases
        phases = SavePhases()
        # Intention (BUILD_LOG 2530): files noted before this save (a write outside a save) are not counted in it.
        self.changed.take_outcomes()
        self.rested = rest_idle()
        # Intention (BUILD_LOG 2526; Codex 736 via Muse 2923): what used to be one "eye_pt" is timed in its four
        # parts - resting the idle networks, the Eye's own save, building the actions' kept form, writing it - so a
        # doubled total is pinned to the part that grew, from the real save, with nothing run twice.
        phases.mark("resting")
        # Intention (2026-11-21): kept straight into the book (keeping.save -> keep_home_only, which replaces its small
        # form whole) - there is no file to write under a temporary name and move into place.
        self.eye.save(self.home / "eye.pt")
        phases.mark("eye_pt")
        # Intention (BUILD_LOG 2195): the actions' own file written with eye.pt, so it is never older than eye.pt.
        from .actions_kept import ACTIONS_FILE, actions_kept
        actions = actions_kept(self.eye)
        phases.mark("actions_built")
        _atomic_torch(self.home / ACTIONS_FILE, actions)
        phases.mark("actions_file")
        # Intention (BUILD_LOG 2539; Codex 743 via Muse 2949): "books" is many jobs, not one write - each job's
        # seconds, its tensor-book writes and their bytes are kept apart (eye/books_inside.py), so the save line
        # does not call the whole part writing.
        from .books_inside import BooksInside
        books = BooksInside()
        self._json_if_changed("parts.json", self.parts)
        books.mark("parts_json")
        # Intention (Grok 989/990, Claude 906; BUILD_LOG 2651): the KG-held pieces tallied beside parts.json from the
        # same memory both hold writes came from, so the two writes can be checked on disk without torch.
        from .held_tally import HeldTally
        from .eye import HELD_PIECES
        HeldTally(self.home, HELD_PIECES).write_safely(self.eye, self.parts)
        books.mark("held_tally")
        # Intention (BUILD_LOG 2676; Andrew: "Everything should be kept"): held pieces that left a full held set are
        # appended, compressed, to held_retired.book beside parts.json - never dropped.
        from .held_retired import HeldRetired
        HeldRetired(self.home).keep_safely(self.eye)
        books.mark("held_retired")
        # Intention (codex-465, BUILD_LOG 1642): the parts book read, merged and written in this writer's turn.
        from .merge_lock import MergeLock
        with MergeLock(self.home / "prerequisites.json"):
            self._json_if_changed("prerequisites.json", self._prerequisites_to_save())
        books.mark("prerequisites")
        self._json_if_changed("used_by_master.json", self.used_by_master.kept())
        books.mark("used_by_master")
        if getattr(self, "_pending", None) is not None:
            bounded = {}
            for part, items in self._pending.items():
                bounded[part] = [item[:4] + (None,) for item in items]
            _atomic_torch(self.home / "pending.pt", bounded, books)
            books.mark("pending")
            # Intention (2026-11-07; eye/kept_rows.py): the rows themselves, compact and stamped, in their own file.
            from .kept_rows import FILE, KeptRows
            # Intention (2026-11-08): rows on disk that this process never read are carried over, not written away.
            # Intention (codex-465, BUILD_LOG 1642): read and written in this writer's turn (eye/merge_lock.py), so a
            # second writer carries these rows over too instead of writing the older file back.
            with MergeLock(self.home / FILE):
                try:
                    before = self._read_torch(FILE, {})
                except Exception as exc:  # noqa: BLE001 - an unreadable rows file only means nothing to carry over
                    logging.getLogger(__name__).warning("kept rows not carried over: %s: %s", type(exc).__name__, exc)
                    before = {}
                _atomic_torch(self.home / FILE,
                              KeptRows(self._example_key).pack(self._pending, self._classes_of(), before), books)
            books.mark("kept_rows")
        if getattr(self, "_replay", None) is not None:
            stored = {part: dict(held, items=[item[:4] + (None,) for item in held["items"]])
                      for part, held in self._replay.kept().items()}
            _atomic_torch(self.home / "replay.pt", stored, books)
            books.mark("replay")
        for name, file in PAINTER_FILES.items():
            _atomic_torch(self.home / file, self.painters[name].pair.kept(), books)
        books.mark("painters")
        if self.best is not None:
            _atomic_torch(self.home / BEST_FILE, self.best.pair.kept(), books)
            books.mark("best")
        if getattr(self, "depth", None) is not None:
            _atomic_torch(self.home / DEPTH_FILE, self.depth.pair.kept(), books)
            books.mark("depth")
        # Intention (BUILD_LOG 816): the picture head only when it changed here, so a process that only read it never
        # writes an older head over the one its lessons wrote.
        head = getattr(self.eye, "picture_head", None)
        if head is not None and head.changed:
            _atomic_torch(self.home / HEAD_FILE, head.kept(), books)
            head.changed = False
            books.mark("picture_head")
        _atomic(self.home / "painter.json",
                lambda p: p.write_text(json.dumps({"drawing": self.drawing, "best_error": self.best_error}),
                                       encoding="utf-8"))
        books.mark("painter_json")
        _atomic_torch(self.home / "master_practice.pt", self.master_practice.kept(), books)
        books.mark("master_practice")
        # Intention: the maps, where the WARP and a person can read them — for
        # every concept, what its last tensegrity rounds measured each
        # training to do to the whole.
        if self.speaker is not None:
            self._save_speaker(books)
        else:
            self.speaking["to_say"] = list(self.to_say)
            self.speaking["watched"] = list(self.watched)
            _atomic(self.home / "speaking.json",
                    lambda p: p.write_text(json.dumps(self.speaking, ensure_ascii=False), encoding="utf-8"))
        books.mark("speaking")
        self._json_if_changed("answers.json", self.answers)
        self._save_answers_by_kind()
        books.mark("answers")
        self._json_if_changed("maps.json", self.eye.knowledge)
        books.mark("maps")
        # Intention (BUILD_LOG 2539): the books jobs kept for this save's line.
        self.save_books = books.kept()
        # Intention: the hierarchy and relations, small, where the window can
        # read them without opening the Eye (hierarchy/summary.py).
        phases.mark("books")
        if checkpoint:
            self.save_phases = dict(phases.seconds)
            return sorted(self.parts)
        from .concept_web_parts import WebParts
        from .concept_web_key import KeptWeb, WebKey
        web_key = WebKey(WebParts(self.eye))
        key = web_key.digest()
        # Intention (BUILD_LOG 2847; Closes 2808): pace full 6.47 GB hierarchy.json rewrites with the same
        # earned-gap gate KeptWeb already gives concept_web.json, appending a lightweight delta record on
        # waited saves and compacting (clearing) the delta log whenever a full snapshot is written.
        kept_hierarchy = KeptWeb(self.home / "hierarchy.json")
        kept_hierarchy.inputs = web_key.inputs
        h_action, h_reason = kept_hierarchy.decide(key)
        if h_action == "kept":
            kept_hierarchy.left_alone()
            # Intention (BUILD_LOG 2978): the line keeps "clean"/"since" though the carry was not read.
            from .hierarchy.carry import Carry
            self.save_carry = Carry(self.home).standing("kept")
            self.save_mixes = {}
            self.save_relations = {}
            phases.mark("hierarchy")
        elif h_action == "waited":
            self._append_delta("hierarchy.delta.jsonl", {"key": key, "reason": h_reason,
                                                         "inputs_moved": list(web_key.inputs.keys())})
            from .hierarchy.carry import Carry
            self.save_carry = Carry(self.home).standing("waited_delta")  # Intention (BUILD_LOG 2978)
            self.save_mixes = {}
            self.save_relations = {}
            phases.mark("hierarchy")
        else:
            from .hierarchy.summary import summary
            from .hierarchy.carry import Carry
            carry = Carry(self.home)
            before = carry.read(lambda: self._read_json("hierarchy.json", {}))
            # Intention (BUILD_LOG 2219): how the carry read and what it learned, kept for this save's phase line.
            self.save_carry = {"how": carry.how, **carry.learned}
            phases.mark("hierarchy_before")
            from .piece_json import Sections
            # Intention (BUILD_LOG 2862): each side's relations kept beside hierarchy.json as names and number
            # arrays (hierarchy/relations_file.py), not as 5 GB of JSON rows written whole on every full save.
            from .hierarchy.relations_file import RelationsFile
            kept_relations = RelationsFile(self.home)
            h_making = time.monotonic()
            hierarchy = summary(self.eye, before, streamed=True, work=not getattr(self, "ending", False),
                                kept=kept_relations)
            del before
            phases.mark("hierarchy_summary")
            self.save_mixes = {name: {"due": int(hierarchy[name].get("mixes_due") or 0),
                                      "total": hierarchy[name].get("mixes_total"),
                                      "seconds": float(hierarchy[name].get("mixes_seconds") or 0.0)}
                               for name in ("concepts", "actions") if isinstance(hierarchy.get(name), dict)}
            h_moved = self._json_if_changed("hierarchy.json", Sections(
                [(name, lambda value=value: value) for name, value in hierarchy.items()]))
            carry.write(hierarchy, self.changed.digests[str(self.home / "hierarchy.json")])
            kept_relations.settle()
            self.save_relations = dict(kept_relations.how)
            kept_hierarchy.make_seconds = time.monotonic() - h_making
            kept_hierarchy.mark(key, checked=h_action == "checked", moved=h_moved)
            self._compact_delta("hierarchy.delta.jsonl")
            phases.mark("hierarchy")
        kept_hierarchy.receipt(key, h_action, h_reason, None if h_action in ("kept", "waited") else h_moved)
        # Intention (BUILD_LOG 1574): the web made and written a section at a time, its edges one at a time.
        kept = KeptWeb(self.home / "concept_web.json")
        # Intention (BUILD_LOG 2222, Grok 743): each input's digest goes with the key, so a moved key names what moved.
        kept.inputs = web_key.inputs
        action, reason = kept.decide(key)
        moved = None
        if action == "kept":
            kept.left_alone()
        elif action == "waited":
            self._append_delta("concept_web.delta.jsonl", {"key": key, "reason": reason,
                                                           "inputs_moved": list(web_key.inputs.keys())})
        else:
            self.eye.made_edge_set = None  # Intention (BUILD_LOG 2228): the made web's edge set, for the receipt
            # Intention (BUILD_LOG 2863): the web's edges kept beside concept_web.json as number arrays
            # (eye/concept_web_arrays.py), not as 3.8 GB of JSON rows made a dict at a time on every full write.
            self.eye.web_home = self.home
            making = time.monotonic()
            moved = self._json_if_changed("concept_web.json", WebParts(self.eye).sections())
            kept.edges = getattr(self.eye, "made_edge_set", None)
            kept.make_seconds = time.monotonic() - making  # Intention (BUILD_LOG 2444): for the web's earned gap
            kept.mark(key, checked=action == "checked", moved=moved)
            self._compact_delta("concept_web.delta.jsonl")
        kept.receipt(key, action, reason, moved)
        phases.mark("concept_web")
        self.save_phases = dict(phases.seconds)
        # Intention (BUILD_LOG 2206): every written save's part seconds kept, one line each, beside the Eye, so the
        # 2201 marks show whichever step saved - not only on the seldom train_chat receipt.
        from .save_phases import ReadsSinceSave, SavePhaseLog
        # Intention (BUILD_LOG 2422; Muse 2706): pairs this save wrote and pairs read back since the last save, on
        # the same line, so the 2421 mark's two numbers come from one record.
        from .keeping import ROOM
        if getattr(self, "reads_since_save", None) is None:
            self.reads_since_save = ReadsSinceSave()
        reads = self.reads_since_save.take(ROOM, getattr(self.eye, "pairs_written_last_save", 0))
        # Intention (BUILD_LOG 2530; Codex 737 via Muse 2927): the files written or skipped and the web key's
        # decision kept on the save's line, beside the seconds they explain.
        # Intention (BUILD_LOG 2531; Codex 738 via Muse 2931): and the inside of eye_pt - its stages and counts.
        unlogged = SavePhaseLog(self.home).add(self.save_phases, getattr(self, "save_mixes", None),
                                               getattr(self, "save_carry", None), reads,
                                               files=self.changed.take_outcomes(),
                                               web={"action": action, "reason": reason},
                                               inside=getattr(self.eye, "save_inside_last", None),
                                               books=getattr(self, "save_books", None), started_at=phases.started_at,
                                               overlap=self._company_overlap())
        if unlogged:
            print(f"[WARP3] the save's part seconds were not logged: {unlogged}", file=sys.stderr, flush=True)
        return sorted(self.parts)

    def _company_overlap(self):
        """Intention (BUILD_LOG 2986; Muse 3822/3824): this child's company reads kept as a fixed-size mark beside the
        Eye, and counted against the newest earlier child's mark - probably read before, may over-count, never
        under-count. None when this child read no company pairs; the save never fails for it."""
        try:
            from .company_mark import CompanyMark
            from .keeping import CYCLE
            names = CYCLE.read_by_kind.get("company")
            return CompanyMark(self.home).file_and_compare(names) if names else None
        except Exception as why:  # noqa: BLE001 - the save's line says why rather than the save failing
            return {"error": f"{type(why).__name__}: {why}"}

    def concept_web(self, side: str = "concepts", min_weight: float = 0.0) -> dict:
        """Intention: the Eye's concept web graph for the WARP, window, and inspection."""
        return self.eye.concept_web(side=side, min_weight=min_weight)


class EyePart:
    """A part of the WARP's Eye: its classes are concepts of the Eye."""

    def __init__(self, warp: WarpEye, name: str, classes: list, kind: str) -> None:
        """Intention: a view onto the one Eye; it holds nothing the Eye does not (its count of examples lives with the Eye)."""
        self.warp, self.name, self.classes, self.kind = warp, str(name), classes, str(kind)

    @property
    def seen(self) -> int:
        """Intention: how many examples this part has been given, kept with the Eye so every view of the part counts the same."""
        return int(self.warp.parts[self.name].get("seen", 0))

    @seen.setter
    def seen(self, value: int) -> None:
        """Intention: the count kept with the part's record."""
        self.warp.parts[self.name]["seen"] = int(value)

    @property
    def eye(self) -> Eye:
        """Intention: the one Eye this part belongs to."""
        return self.warp.eye

    def concept(self, label: str) -> str:
        """Intention: a class's concept name in the Eye."""
        return f"{self.name}: {label}"

    def ensure(self) -> None:
        """Intention: every class is a concept of the Eye, defined by the WARP; and the part is a task — its own concept and action thing (tasks.py)."""
        for c in self.classes:
            if self.concept(c) not in self.eye.concepts.pairs:
                self.eye.define(self.concept(c), f"the WARP's {self.name} came out as {c}", "the WARP")
            # Intention (2026-11-05; build log 243): a picture part's concepts read through the Eye's running picture
            # scale, as every picture concept does. Without it they learned the shared part of the first look and
            # answered every picture the same - fashion_mnist, 100 steps: is / is-not -0.391 / -0.392; through the
            # scale 0.335 / -0.325.
            if self.kind == IMAGE:
                self.eye.concepts.measured(self.concept(c))
            # Intention (2026-11-05): a part's class concepts are taught their whole kept set in every step (_fit),
            # as the say pair is (BUILD_LOG 1094), so each ends an epoch when its ability probe is filled, not after
            # 500 batches of a stream it never sees - and only at an epoch's end can it grow. Measured (why6): 768
            # steps left the pairs at 1-2 nodes and 72% of their own pictures right.
            self.eye.concepts.pairs[self.concept(c)].pair.whole_set = True
        self.eye.tasks.ensure(self.eye, self.name, self.classes)

    def widen(self, classes: list) -> None:
        """Intention: new classes become new concepts; the old ones keep everything they learned."""
        self.warp.part(self.name, classes, self.kind)

    def _as_piece(self, row) -> tuple:
        """One input as (array, modality).

        Intention: tags are tokens — named numbers ({name: value}), formed
        tags, text or code come in as a web of tag-tokens. A vector already
        hashed is a record; an image is a picture (0..1 floats to bytes).
        """
        # Intention (Andrew, 2026-11-23 10:57: sound and video taught to the Eye): an input given as (array, the
        # modality its head reads - "sound samples", "video") is already a piece's data and is taken as it is.
        if isinstance(row, tuple) and len(row) == 2 and isinstance(row[1], str) and row[1] in self.eye.heads.readers:
            return row
        if not isinstance(row, torch.Tensor):
            return row, WEB
        row = row.detach().float().cpu()
        if self.kind == IMAGE:
            return (row.clamp(0, 1) * 255).round().to(torch.uint8).numpy(), "picture"
        return row.reshape(1, -1).numpy(), RECORDS

    def read(self, inputs: torch.Tensor, measure: bool = False) -> list:
        """Intention: a share for each class — each concept's strength lifted to 0..1, made to sum to one.

        Intention (BUILD_LOG 2489; Andrew's law: a self-test is a measure and a store, never a training input): with
        `measure` the read changes nothing in the Eye - no pair sets its reading aside for self-training and the
        task's use count is not moved - so a held-apart example read to score the part never teaches it."""
        out = []
        names = [self.concept(c) for c in self.classes]
        for row in inputs:
            array, modality = self._as_piece(row)
            # Intention: a part read alone brings its group from the master (hierarchy.py).
            strengths, _ = self.eye.readings(self.warp.piece(array, modality, not_dehydrated=True), names, part=self.name,
                                             aside=not measure)
            if not measure:
                self.eye.tasks.note(self.name, list(strengths) + list(getattr(self.eye, "last_company", [])))
            # Intention: THE TASK'S ACTION THING ANSWERS once it is proven
            # surely better than its concepts (tasks.py); until then, its
            # concepts answer as they always have.
            if self.eye.tasks.proven(self.name):
                out.append(self._chosen(strengths, measure))
                continue
            # Intention (2026-11-05): a part with more classes than wake for one read (MAX_ACTIVATED_CONCEPTS)
            # has no strength for a class that did not wake; it did not fire, so its share is nought (-1 lifts to 0).
            lifted = [(strengths.get(n, -1.0) + 1.0) / 2.0 for n in names]
            total = sum(lifted) or 1.0
            out.append({c: v / total for c, v in zip(self.classes, lifted)})
        return out

    def _chosen(self, strengths: dict, measure: bool = False) -> dict:
        """Intention: the action thing's answer as a share for each class — its own reading over the task's choices, rest left out."""
        from .activation import REST
        action = self.eye.tasks.actions[self.name]
        state = self.eye.tasks.state(strengths).to(action.pair.normal.device).reshape(1, -1)
        read = (action.pair.read(state, aside=False) if measure else action.pair.read(state))[0]
        shares = {c: float(read.get(c, 0.0)) for c in self.classes if c != REST}
        total = sum(shares.values()) or 1.0
        return {c: v / total for c, v in shares.items()}

    def learn(self, inputs: torch.Tensor, labels: list, weights=None, holdable=None, rate: float = 1.0) -> dict:
        """Each input kept, then every class's concept taught on the part's whole kept set in one step.

        Intention: a pair tells things apart from a batch that holds both,
        not from one example at a time, so each new example is taught
        together with the part's other kept examples (the same set its next
        tensegrity round trains on). A weight is how many trains an example
        stands for; nought teaches nothing. Every fifth example the machine
        gives is held back for measuring; `holdable` False marks a person's
        own example, which never is.
        """
        aside = getattr(self.warp, "set_aside", None)   # a stand-in for the Eye in a test has no list; the Eye's own always has
        if aside is not None:
            aside.refuse(self.name)
        taught, steps, pictures, left = 0, 0, 0, 0
        fit_seconds, fit_rows = 0.0, 0
        began = time.monotonic()
        # Intention (2026-11-26, BUILD_LOG 2251): the rows this lesson itself read, kept aside for its teaching when
        # every kept example's rows were marked to be read again and the turn has no time left to read them.
        read_now = []
        for i, (row, label) in enumerate(zip(inputs, labels)):
            # Intention (Andrew, 2026-11-09 22:53: "All work on the warp should use a set amount of compute and be
            # built to do so"; 2026-11-10 17:02: "why are things going over what is expected it should be built to
            # avoid that to begin with"; 17:10: "Put it in everywhere"; BUILD_LOG 1499): A LESSON FITS ITS TURN.
            # Reading an example is the costly part of a lesson (its concepts' parts are brought in as company);
            # the reading had no clock. Measured 2026-11-10: train_pairs ran 6 hours and try_eye_on_tasks 5.5, both
            # still reading, so the teaching that follows (`_fit`: step after step until the kept examples are read
            # right or the turn ends) found its turn already over and took one step - the task part then answered
            # the commonest class every time. Now the reading stops while the turn still has what the teaching
            # needs (`_reading_is_done`) - and what reading the kept examples again will take, at this lesson's own
            # measured seconds a read, when a measure has marked their rows to be read again; the examples not read
            # are counted (`left`) and are simply not taught this turn. With no turn open nothing changes.
            if taught and self._reading_is_done(began, self._kept_to_read(), (time.monotonic() - began) / taught):
                left = sum(1 for j in range(i, len(labels)) if weights is None or float(weights[j]) * float(rate) > 0.0)
                break
            weight = (1.0 if weights is None else float(weights[i])) * float(rate)
            if weight <= 0.0:
                continue
            may_hold = True if holdable is None else bool(holdable[i])
            array, modality = self._as_piece(row)
            piece = self.warp.piece(array, modality, not_dehydrated=True)
            self.seen += 1
            if may_hold and self.seen % HOLD_EVERY == 0:
                for c in self.classes:
                    self.eye.hold(self.concept(c), piece, c == str(label))
                continue
            # Intention (2026-11-05, Andrew's "number 2"): the rows are read as the part reads - its concepts' parts
            # as company - so the pair is taught on what it will see.
            rows = self.eye.piece_rows(piece, [self.concept(c) for c in self.classes], part=self.name)
            # Intention (2026-11-05): each new example moves the picture scale once, here; the kept set taught again
            # below does not move it again (the 2026-10-04 lesson: 9 pieces over 10 steps counted 90).
            if self.kind == IMAGE:
                self.eye.concepts.picture_scale.learn(rows)
            self.warp.keep(self.name, array, modality, str(label), weight, rows)
            read_now.append((str(label), weight, rows))
            # Intention (Andrew, 2026-11-08 08:05; BUILD_LOG 1374): a picture lesson also teaches so both reads are
            # used - shown changed, each read on its own, the copies agreeing - each measure on while it helps.
            # Intention (BUILD_LOG 1376): every part's lesson is taught by the measures its kind can use - the changed
            # copies only for pictures - each kept only while the part's held-back examples say it works.
            from .picture_measures import PictureMeasures
            PictureMeasures(self).lesson(array, modality, str(label), weight)
            pictures += 1
            # Intention: THE TASK TAUGHT TOO — its action thing what the WARP
            # did, its concept this piece (tasks.py) — after both are asked.
            names = [self.concept(c) for c in self.classes]
            strengths, _ = self.eye.readings(piece, names, part=self.name)
            self.eye.tasks.teach(self.eye, self.name, strengths, str(label), rows)
            taught += 1
            # Intention (Andrew, 2026-11-08 20:24: "Make sure when it stops training that it keeps the training it had
            # already done"; 2026-11-10 17:02: "I told you things save so that loss doesn't happen"; BUILD_LOG 1499):
            # kept as it goes - the Eye is written whenever a save is due by its own measured cost (eye/save_pace.py),
            # so a lesson stopped part way keeps the examples it had read.
            # Intention (2026-11-23, BUILD_LOG 2200): not while this lesson is inside a turn and this process has not
            # yet measured a save. A fresh child's first save is always due and was measured at 306 s (hierarchy 203,
            # concept_web 72); taken after the first example it used the turn, so "blocks: action" read one example
            # and was taught 0 steps on 0 rows, turn after turn. Then the save waits for the end of the lesson.
            if self._may_save_while_reading():
                self.warp.save()
        if taught:
            kept = self.warp.pending.get(self.name, [])
            # Intention: rows missing after a restart, or saved under a reading
            # of another width (eye/kept_rows.py), are read again from the kept
            # example; the rest are reused. All go onto the device the Eye
            # reads on now.
            from .kept_rows import needs_reading
            width, device = rows.size(-1), rows.device
            for i, k in enumerate(kept):
                # Intention (BUILD_LOG 1499): a kept example whose rows must be read again is read while the turn has
                # reading time; one not reached stays as it is, is left out of this step, and is read at a later lesson.
                if needs_reading(k[4], width) and not self._reading_is_done(began):
                    kept[i] = k[:4] + (self.eye.piece_rows(self.warp.piece(k[0], k[1], not_dehydrated=True),
                                                           [self.concept(c) for c in self.classes], part=self.name),)
            kept = [k for k in kept if not needs_reading(k[4], width)]
            # Intention (2026-11-26, BUILD_LOG 2251; Andrew's "pair stays at 0 steps while it has usable pictures ...
            # is a bug: fix it"): a measure that moved an adapter (picture_measures.py "own") marks every kept row to
            # be read again - this lesson's own too. Measured 2026-11-25 22:40 UTC: "blocks: chat/code/fleet" each read
            # one example (96 s, 3 s, 303 s), had no turn left to read any again, and were taught on 0 rows, 0 steps,
            # lesson after lesson. Then the lesson is taught on the rows it read itself (one adapter step old - the
            # best found so far) rather than on nothing; they are not put back on the kept set, which is read fresh
            # at a lesson with time for it.
            if not kept and read_now:
                kept = [(None, None, label, weight, rows) for label, weight, rows in read_now
                        if not needs_reading(rows, width)]
            if kept:
                rows = torch.cat([k[4].to(device) for k in kept])
                per_row = [(k[2], k[3]) for k in kept for _ in range(k[4].size(0))]
                from .picture_measures import PictureMeasures
                per_row = PictureMeasures(self).weighted(per_row, rows)
                fitting = time.monotonic()
                steps = self._fit(rows, per_row, [k[4].size(0) for k in kept], [k[2] for k in kept])
                fit_seconds, fit_rows = time.monotonic() - fitting, int(rows.size(0))
                self._teaching_took(time.monotonic() - fitting, [k[4].size(0) for k in kept], [k[2] for k in kept], rows)
                # Intention: THEN THE PART, ALONE, REAFFIRMS what the Eye has —
                # how its concepts went together on its own set, at how right the
                # part is on what it held back (Eye.reaffirm).
                self.eye.reaffirm([self.concept(c) for c in self.classes], rows,
                                  self.check()["normal"]["accuracy"])
                if pictures:
                    # Intention (BUILD_LOG 1374): what the lesson did to the held-back examples decides the measures.
                    from .picture_measures import PictureMeasures
                    PictureMeasures(self).noted()
        # Intention (2026-11-22, Andrew: "then correct the situation"; measured that day: "blocks: action" and
        # "blocks: code" answered one class for every held-back example for days, while the same networks learned
        # their held-back rows in 10 steps when given them): what the lesson's teaching did is said - its steps, their
        # seconds, the rows they were taught on, the reading time, and whether the kept set came out right - so a
        # part that gets one step a turn is seen to.
        # Intention (BUILD_LOG 2489): whether this lesson ENDED on a written save - nothing it changed is left unwritten -
        # so a caller that only measures after it need not write the whole Eye again (media_lessons.py).
        self.warp.lesson_ended_saved = False
        if taught and not self._may_save_while_reading():
            # Intention (BUILD_LOG 2200): the save held back while reading is made now, after the teaching, so the
            # lesson keeps what it read and what it was taught (paced as every save is; a fresh process's is due).
            self.warp.save()
            self.warp.lesson_ended_saved = self.warp.home is not None and not getattr(self.warp, "unsaved", True)
        return {"taught": taught, "steps": steps, "left": left, "fit_seconds": round(fit_seconds, 3),
                "fit_rows": fit_rows, "reading_seconds": round(time.monotonic() - began - fit_seconds, 3),
                "taught_right": self.warp.parts.get(self.name, {}).get("taught_right")}

    def _turn_left(self) -> float | None:
        """Intention: the seconds left of the turn this lesson is inside - the Eye's own clock or the process's turn, whichever ends first; None with no turn."""
        from .turn_clock import current
        lefts = [c.left() for c in (getattr(self.eye, "clock", None), current()) if c is not None]
        lefts = [x for x in lefts if x is not None]
        return min(lefts) if lefts else None

    def _may_save_while_reading(self) -> bool:
        """Intention (BUILD_LOG 2200): whether the Eye may be saved between examples - always with no turn open, and
        inside a turn only once this process has measured what a save costs (its pace has a last save); a first save
        of unknown cost waits until the lesson has been taught."""
        if self._turn_left() is None:
            return True
        pace = getattr(self.warp, "pace", None)
        return pace is None or getattr(pace, "last_end", None) is not None

    def _kept_to_read(self) -> int:
        """Intention: how many of this part's kept examples have no rows in hand (a measure marked them to be read again, or they were never read here)."""
        return sum(1 for k in self.warp.pending.get(self.name, []) if k[4] is None)

    def _reading_is_done(self, began: float, owed: int = 0, a_read: float = 0.0) -> bool:
        """Whether this lesson should stop reading examples and go on to teach.

        Intention (BUILD_LOG 1499): THE TURN IS SHARED BY THE READING AND THE TEACHING, BY MEASURE. What the teaching
        needed is what this part's last lesson measured (`_teaching_took`, kept with the part); the reading stops
        when no more than that is left of the turn. A part with no measure yet stops reading when it has used as
        much of the turn as is left, so its first lesson has as long to teach as it took to read. While new
        examples are being read, the reads still `owed` to the kept examples count too, each at this lesson's own
        measured seconds (`a_read`). No turn: never.
        """
        left = self._turn_left()
        if left is None:
            return False
        need = self.warp.parts[self.name].get("teaching_needs")
        return left <= (float(need) if need else time.monotonic() - began) + int(owed) * float(a_read)

    def _teaching_took(self, seconds: float, sizes: list, labels: list, rows: torch.Tensor) -> None:
        """Intention (BUILD_LOG 1499): what this lesson's teaching needed, kept with the part for its next lesson's
        share of the turn - what it took when the kept examples came out right; when the turn ended first, what it
        took on top of what it asked for, so a part that could not finish is given more next time."""
        if self._turn_left() is None or not sizes:
            return
        record = self.warp.parts[self.name]
        right = self._kept_right(rows, sizes, labels)
        record["teaching_needs"] = float(seconds) if right else float(record.get("teaching_needs") or 0.0) + float(seconds)
        record["taught_right"] = bool(right)

    def _fit(self, rows: torch.Tensor, per_row: list, sizes: list, labels: list) -> int:
        """Every class's concept taught on the kept rows, step after step inside a turn, until every kept example is
        read right or the turn ends; the steps taken.

        Intention (2026-11-05; Andrew: "make sure that the eye learns at the rate of the current standard ... if it is
        not we need to figure out why and correct"): one step a lesson left the Eye at chance on fashion_mnist after 20
        lessons, while a small CNN on the same pictures took 300 steps. The rows are the costly part of a lesson; a
        step on them is cheap. The same pattern as the say pair (BUILD_LOG 1102, WarpEye._fit): the turn is the
        budget; with no turn open it is one step, as before.
        """
        from .turn_clock import current
        clocks = (getattr(self.eye, "clock", None), current())
        timed = any(c is not None and c.deadline is not None for c in clocks)
        steps = 0
        while True:
            for c in self.classes:
                self.eye.teach_rows(self.concept(c), rows, [label == c for label, _ in per_row],
                                    [w for _, w in per_row])
            steps += 1
            if not timed or self.warp._turn_over() or self._kept_right(rows, sizes, labels):
                return steps

    def _kept_right(self, rows: torch.Tensor, sizes: list, labels: list) -> bool:
        """Intention: whether every kept example's own class has the highest strength, its rows averaged."""
        with torch.no_grad():
            strengths = torch.stack([self.eye.concepts.pairs[self.concept(c)].strength(rows, aside=False)
                                     for c in self.classes])
        return all(self.classes[int(block.mean(dim=1).argmax())] == str(label)
                   for block, label in zip(torch.split(strengths, list(sizes), dim=1), labels))

    def learn_soft(self, inputs: torch.Tensor, spread: torch.Tensor, weights=None, holdable=None,
                   rate: float = 1.0) -> dict:
        """Intention: a spread target taught as its largest class."""
        labels = [self.classes[int(i)] for i in spread.argmax(dim=1)]
        return self.learn(inputs, labels, weights, holdable, rate)

    def check(self) -> dict:
        """Intention: how the part's concepts do on what their pairs held back — normal and inverse networks, averaged."""
        normal, inverse = [], []
        for c in self.classes:
            said = self.eye.concepts.pairs[self.concept(c)].pair.check()
            normal.append(said["normal"]["accuracy"])
            inverse.append(said["inverse"]["accuracy"])
        return {"normal": {"accuracy": sum(normal) / max(len(normal), 1)},
                "inverse": {"accuracy": sum(inverse) / max(len(inverse), 1)}}


class EyeMaster(EyePart):
    """The "everything" part: the Eye itself, taught as a whole."""

    def concept(self, label: str) -> str:
        """Intention: the everything part's classes are already whole concept names ("<part>: <class>")."""
        return str(label)

    def ensure(self) -> None:
        """Intention: nothing to define — its classes are other parts' concepts."""

    def read(self, inputs, measure: bool = False) -> list:
        """Every part's concepts, read by the whole Eye — the master's classes are all of them, named whole.

        Intention: THE MASTER IS THE ENTIRE EYE. Its own class list is never
        filled (it holds other parts' concepts, `make: plan: <id>`), so read
        as a part it read nothing at all: every answer the Eye's master was
        asked to make came back "the Eye chose nothing it was taught"
        (measured 2026-09-25, state/models/eye/parts.json: "everything:
        vector" classes []). It now reads every concept of every part, so
        what the parts learned is combined here and read back out by name.
        """
        self.classes = [f"{part}: {c}" for part, known in sorted(self.warp.parts.items())
                        if not part.startswith(EVERYTHING) for c in known.get("classes", [])]
        return super().read(inputs, measure)

    def learn(self, inputs: torch.Tensor, labels: list, weights=None, holdable=None, rate: float = 1.0) -> dict:
        """Intention: each input kept for the WARP's Eye step, where the whole Eye sees it and the master is taught what it concluded (seeing is too heavy to do inline for every decision). A label is what the WARP did after it, named with its part ("decide: go: yes") — what the Eye's needs are read from."""
        aside = getattr(self.warp, "set_aside", None)
        if aside is not None:
            aside.refuse(self.name)
        for row, label in zip(inputs, labels):
            array, modality = self._as_piece(row)
            self.warp.keep(self.name, array, modality, str(label))
        return {"kept": len(labels)}


class EyeBook:
    """The parts of the WARP's Eye, opened by task name — in place of the pop-network pair book."""

    def __init__(self, state_dir=None, device: str = "") -> None:
        """Intention: the one Eye for this state folder."""
        self.warp = WarpEye.for_state(state_dir, device)

    def everything_name(self, kind: str) -> str:
        """Intention: the everything part — the Eye as a whole."""
        return f"{EVERYTHING}: {kind}"

    def pair(self, task: str, classes: list, kind: str = IMAGE, fresh: bool = False):
        """Intention: a task's part, made the first time (or made again, with `fresh`)."""
        return self.warp.part(task, classes, kind, fresh)

    def tasks(self) -> list:
        """Intention: every part the Eye has."""
        return sorted(self.warp.parts)

    def learn(self, task: str, inputs: torch.Tensor, labels: list, classes: list, kind: str = IMAGE,
              weights=None, everything: bool = True, holdable=None) -> dict:
        """Intention: the task's part learns; with `everything`, the Eye as a whole sees them too."""
        said = {"task": self.pair(task, classes, kind).learn(inputs, labels, weights, holdable)}
        if everything:
            said["everything"] = self.pair(self.everything_name(kind), [], kind).learn(
                inputs, [f"{task}: {label}" for label in labels])
        return said

    def look(self, task: str, inputs, label: str, classes=()) -> dict:
        """Intention (BUILD_LOG 2697; Andrew 2026-12-05: "The eye works of of fucking concepts not god dam classes and
        the concepts should feed into bigger concepts"): a lesson taken the way the Eye learns - each input looked at
        by the whole Eye with "<task>: <label>" on it as a person's tag (eye/lesson_look.py): the label's concept
        made or taught, hidden concepts made from what nothing explains and on top of concepts that fire together,
        the master taught. No part with a flat list of classes is taught."""
        from .lesson_look import LessonSet
        return LessonSet(self.warp).look(task, inputs, label, classes)

    def grow(self) -> list:
        """Intention (BUILD_LOG 2697; Andrew 2026-12-05 13:53: "all the funtions of mergeing and droping that it had
        before"): the Eye's growth round after a turn's looks, in what is left of the turn (eye/lesson_look.py
        LessonGrowth) - merges, drops, folds and token merges, each kept only when the Eye does as well."""
        from .lesson_look import LessonGrowth
        return LessonGrowth(self.warp.eye).round()

    def answer(self, task: str, inputs, classes) -> dict:
        """Intention (BUILD_LOG 2697): a lesson's answer by quiet looks - nothing made or taught - each class's share
        how strongly its concept ("<task>: <class>") fired, added over the inputs."""
        from .lesson_look import LessonSet
        return LessonSet(self.warp).answer(task, inputs, classes)

    def read(self, task: str, inputs: torch.Tensor, measure: bool = False) -> list:
        """Intention: a task's reading; a task the Eye has no part for is an error, not an empty answer. With
        `measure` (BUILD_LOG 2489) the read changes nothing in the Eye (EyePart.read)."""
        if str(task) not in self.warp.parts:
            raise KeyError(f"no part has been trained for {task}")
        known = self.warp.parts[str(task)]
        return self.pair(task, known["classes"], known["kind"]).read(inputs, measure)

    def save(self) -> list:
        """Intention: the whole Eye saved."""
        return self.warp.save()
