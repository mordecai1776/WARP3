# WARP3/projects/behemoth_eye/eye/concept_cycle.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/concept_cycle.py
#  Used by   : eye/eye.py.
#  Uses      : eye/tree_wake.py (TreeWake - the tree is the activation, BUILD_LOG 2950); eye/tree_read.py (TreeRead - a pair is asked on its own tree, BUILD_LOG 2947); eye/few_fired.py (fired_and_surely_not, BUILD_LOG 2922); eye/fed.py (Fed, given_with, BUILD_LOG 2924); eye/tree_explore.py (the explorer, through Eye.rewired, BUILD_LOG 2925); ladder (values, levels, looks, glimpse; flower.sees_by_flower - picture and video, BUILD_LOG
#              2211), heads/registry.py
#              (Taken, for its sides), eye/adapters.py, eye/concepts.py, eye/activation.py,
#              eye/prime_space.py, eye/tags.py, eye/dependencies.py,
#              eye/space.py, eye/node_tags.py (a firing pair's nodes put on
#              the place — the connection layer), eye/missing_pair.py (a pair
#              the layer names but the book lost); torch; (stdlib) dataclasses.
#  Description:
#    One cascade on the concept side, for one piece of data. Each cycle:
#      1. every current look is read through its side's adapter;
#      2. the activation layer reads everything there is — the looks, the
#         tags on the piece, the prime space — and activates pairs;
#      3. each activated pair reads every look with the tags on that place,
#         and fires where it says "is" more than "is not";
#      4. where it fires, its output is mapped onto the data (a tag on that
#         place) and into the prime space, and what was already attached
#         there is recorded as a dependency;
#      5. the next cycle looks at the smaller parts of every look something
#         fired on.
#    A pair fires where its strength is above the Eye's `fire_point` — 0 (its own
#    undecided point) unless a meta pair has moved it through the creation
#    cycle. A pair fires once per cascade. The cascade ends when the activation
#    layer no longer activates anything — or when nothing fired, so there
#    are no smaller parts left to look at. How many cycles that takes is the
#    situation's; no count is set.
#  User intention (2026-09-08, 2026-09-19):
#    "the eye should have a attention layer that activates the concept
#    network pairs then that output is maped onto the image and the vector
#    space and that should be fed back into the attention layer and that
#    loop should continue until that layer no longer activates". "the
#    continual activation system that will tag all the smaller parts in
#    repeating cycles". "It should depend on the situation."
# ============================================================================
"""One concept-side cascade over one piece of data."""
from __future__ import annotations

from dataclasses import dataclass, field
from contextlib import nullcontext

import os
import sys
import time
from pathlib import Path
import numpy as np
import torch

from .heads.registry import Taken
from .cascade_timing import CascadeTiming
from .ladder.glimpse import glimpse, glimpse_many, glimpse_width, place
from .ladder.levels import Levels
from .ladder.two_reads import read_many, read_one
from .ladder.looks import children, detail_first_looks, first_look
from .ladder.values import ValueLadder
from .loops import OrderBook, Rerun
from .missing_pair import MissingPairs
from .node_tags import put_nodes
from .few_fired import fired_and_surely_not
from .fed import Fed, given_with
from .tree_read import TreeRead
from .tree_bottom import given_label
from .tree_wake import comes_raw, TreeWake
from .signal_carried import SignalCarried, parents_of
from .space import identity


def on_the_warps_own_host() -> bool:
    """Intention (2026-12-05, BUILD_LOG 2679): the warp runs only on Andrew's
    Windows machine; a builder's plain script run from a Linux VM on the same
    tree (2026-12-05: generation 769, child-8) is never the warp, so it never
    files into the live archive. Andrew (2026-08-17 / 2026-09-18): running the
    suite can never reach the live system."""
    return sys.platform == "win32"


def capture_archive_dir(repo_root: Path) -> Path:
    """Where the in-flight capture files a cascade's generation.

    Intention (2026-10-27, BUILD_LOG 805): a run under pytest never files into
    the tree's live state/archive/raw_capture, even when the tree's conftest.py
    was not loaded to set WARP3_RAW_CAPTURE_DIR (pytest sets PYTEST_CURRENT_TEST
    while a test runs; the live warp never does). On 2026-10-27 a test run from
    a scratch Python (child marks 4, 5, 170) filed 100+ test cascades there as
    live generations 771 onward. Andrew (2026-08-17 / 2026-09-18): running the
    suite can never reach the live system. A process off the warp's own host
    (a builder's VM) never files there either (BUILD_LOG 2679).
    """
    env_override = os.environ.get("WARP3_RAW_CAPTURE_DIR")
    if env_override:
        return Path(env_override).resolve()
    if os.environ.get("PYTEST_CURRENT_TEST") or not on_the_warps_own_host():
        import tempfile
        return Path(tempfile.mkdtemp(prefix="warp2_raw_capture_test_")).resolve()
    warp_state = repo_root / "state"
    if warp_state.is_dir():
        return (warp_state / "archive" / "raw_capture").resolve()
    return Path("state/archive/raw_capture").resolve()


# Intention: the kinds whose answers make up a firing signature — concepts a
# person defined and hidden ones already found, plus synthetic pairs so their
# line can help with anything that helps it in the master.
KNOWN_KINDS = ("concept", "hidden", "synthetic")

# Intention: how many unexplained looks pass between offers of a paced capture
# (the capture itself is still spaced by time; this only gives it a chance).
UNEXPLAINED_PACE_EVERY = 2000

# Intention: where new pairs get their starting node count from.
POP_CONFIG = Path(__file__).resolve().parents[1] / "pairs" / "pop_config.toml"


def pair_memory_scope(home, run, cycle, name, inputs):
    """Use only an already-loaded picture observer; standalone Eyes add no sink."""
    module = sys.modules.get("warp2.work.side.picture_device")
    observe = getattr(module, "observe_pair_strength", None)
    return (observe(home, run.timing.cascade_id, cycle, name, inputs)
            if callable(observe) else nullcontext())


def birth_config(path: Path = POP_CONFIG) -> dict:
    """Intention: the birth setting as the file says it now, read — never a typed-in copy.

    A record that claims a value must have read it; if the file cannot be
    read, the record says so instead of guessing.
    """
    try:
        import tomllib
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        value = data.get("graph", {}).get("initial_active_nodes")
        return {"initial_active_nodes": None if value is None else int(value),
                "source": "projects/behemoth_eye/pairs/pop_config.toml", "read": True}
    except Exception as exc:
        return {"initial_active_nodes": None, "source": str(path), "read": False,
                "error": f"{type(exc).__name__}: {exc}"}


@dataclass
class Side:
    """One side of a piece (its data, or its metadata), ready to be looked at.

    Intention: `name` is unique within a cascade (the piece being seen has
    "data" and "metadata"; a second piece seen with it, such as the previous
    actions, has its modality in front); `modality` and `kind` say which
    adapter reads it.
    """

    name: str
    modality: str
    kind: str
    shape: object
    size: tuple
    channels: int
    ladder: ValueLadder
    levels: Levels


@dataclass
class ConceptRun:
    """What one cascade did.

    Intention: `cycles` says, per cycle, what was activated and what fired;
    `contributions` is what went into the prime space; `unexplained` holds
    the pair inputs of every place nothing fired on, for the hidden finder;
    `first_state` is what the activation layer first read; `parents` is,
    for every look whose smaller parts were looked at, its input and how
    many of its parts each concept fired on (the count patterns hidden
    concepts such as numbers are found in); `together` lists the names that
    fired on the same look; `signatures` holds, for every place nothing
    fired on while pairs were active, its pair input and how strongly each
    known concept (concept or hidden kind) answered there — the overlapping
    firing new hidden concepts are found in (bear = X of cat, Y of dog).
    For the relations and the hierarchy (eye/relations/, eye/hierarchy/):
    `strengths` holds, per cycle, how strongly every active pair answered
    on every look of that cycle; `activation` the activation layer's answer
    for every pair, per cycle (ActivationLayer.signed); `first_fired` the cycle each pair first
    fired at (the load order), and `first_strength` how strongly; `rows` the pair input of every look
    something fired on, by (cycle, look); `fired_on` which of those looks
    each pair fired on.
    """

    cycles: list = field(default_factory=list)
    parents: list = field(default_factory=list)
    together: list = field(default_factory=list)
    contributions: list = field(default_factory=list)
    unexplained: list = field(default_factory=list)
    signatures: list = field(default_factory=list)
    first_state: object = None
    looks: int = 0
    strengths: list = field(default_factory=list)
    # Intention (BUILD_LOG 2922): per cycle that ran pairs, the activation layer's answer for those pairs and as
    # many it said most surely are not here (eye/few_fired.py).
    layer_fired: list = field(default_factory=list)
    # Intention (BUILD_LOG 2925): per cycle, what exploring read quietly and what it showed (eye/tree_explore.py).
    explored: list = field(default_factory=list)
    # Intention (BUILD_LOG 2926): what the activation read at each cycle - so a concept made above what fired
    # together is taught the state it will be asked in (eye/fired_together.py state_after).
    states: dict = field(default_factory=dict)
    # Intention (BUILD_LOG 2929): the seconds this cascade's own pairs took to answer, and the seconds its quiet
    # reads took - exploring is held to the first times what it pays (eye/tree_explore.py room).
    pair_seconds: float = 0.0
    explore_seconds: float = 0.0
    activation: list = field(default_factory=list)
    first_fired: dict = field(default_factory=dict)
    first_strength: dict = field(default_factory=dict)
    rows: dict = field(default_factory=dict)
    fired_on: dict = field(default_factory=dict)
    # Intention (BUILD_LOG 1001): how many fired looks' rows were not kept because the room for them was full.
    rows_dropped: int = 0
    # Intention (2026-10-31, Remy for Andrew: "fix everything that is wrong"): how many unexplained looks, firing
    # signatures and parents' inputs were not kept because the room for them was full (RowRoom, as for `rows`).
    # Measured 2026-10-31: the runner grew ~2.4 GB an hour inside one look; these lists had no room and held views
    # into each cycle's whole input batch.
    kept_dropped: int = 0
    refeeds: int = 0
    # Intention: OBSERVATION ONLY (BUILD_LOG 613, muse-558/560). How many
    # times a pair fired on a re-fed look — what the re-feed found. A pair
    # fires once per cascade, so every such fire is by a pair that had not
    # fired anywhere yet. Not an input, target or growth signal.
    refeed_fires: int = 0
    # Intention: OBSERVATION ONLY (BUILD_LOG 616, muse-562). How many times a
    # pair fired on a smaller part of a look that was re-fed in the same cycle
    # — the children's side of the same question, kept right beside
    # refeed_fires so "the re-feed's job is done by the children" and "the
    # whole look adds nothing" can be told apart from the record itself.
    refeed_child_fires: int = 0
    stop_reason: str = ""
    # Intention (BUILD_LOG 891): how many passes the cascade took and what each changed (eye/loops.py).
    passes: dict = field(default_factory=dict)
    rerun_cycles: list = field(default_factory=list)
    # Intention: OBSERVATION ONLY (muse-464): what each sub-concept connection carried (eye/signal_carried.py).
    carried: object = field(default_factory=SignalCarried)
    # Observation only: not an input, target, growth signal or CUDA kernel timer.
    timing: CascadeTiming = field(default_factory=CascadeTiming)


def sides_of(taken: Taken, alongside: bool = False, prefix: str = "") -> dict:
    """Each side of a piece with its ladder and levels, built once per piece.

    Intention: a piece seen alongside the main one gets its modality (or the
    caller's `prefix`, such as "previous response") in front of its side
    names, so the two never share a place in the tags.

    Intention (BUILD_LOG 2617): inside an open SidesOnce (eye/sides_read_once.py) a piece's sides are built once
    and handed to every lesson that reads it again.
    """
    from .sides_read_once import sides_once
    return sides_once(taken, alongside, prefix, _sides_built)


def _sides_built(taken: Taken, alongside: bool = False, prefix: str = "") -> dict:
    """Intention: each side of a piece with its ladder and levels, built now."""
    out = {}
    for kind, shape, array in taken.sides():
        name = f"{prefix or taken.modality}/{kind}" if alongside else kind
        ladder = ValueLadder(array)
        out[name] = Side(name, taken.modality, kind, shape, tuple(int(n) for n in array.shape[1:]),
                         int(array.shape[0]), ladder, Levels(ladder.coarse()))
    return out


class RowRoom:
    """Intention (BUILD_LOG 1001): how many fired looks' rows a cascade may keep — a share of the memory free where
    the rows live, measured once when the cascade starts (eye/step_room.py SHARE), so the number follows the machine."""

    def __init__(self, share: float | None = None) -> None:
        """Intention: nothing measured yet; the room is read from the first rows seen. `share` is the part of the
        free memory this room may take — step_room.SHARE when not given."""
        self.room_bytes = None
        self.kept_bytes = 0
        self.share = share

    def _measure(self, inputs) -> None:
        """Intention: the room, from the memory free where these rows are."""
        from .step_room import SHARE, free_on
        try:
            self.room_bytes = int(free_on(inputs.device) * (SHARE if self.share is None else float(self.share)))
        except Exception:  # noqa: BLE001 — no reading is no limit, as before
            self.room_bytes = None

    def _row_bytes(self, inputs) -> int:
        """Intention: what one kept row costs."""
        return int(inputs.shape[-1]) * int(inputs.element_size())

    def has(self, inputs) -> bool:
        """Intention: whether one more row of these fits."""
        if self.room_bytes is None:
            self._measure(inputs)
        return self.room_bytes is None or self.kept_bytes + self._row_bytes(inputs) <= self.room_bytes

    def took(self, inputs, count: int = 1) -> None:
        """Intention: one more row kept (or `count` more)."""
        self.kept_bytes += self._row_bytes(inputs) * int(count)

    def fits(self, inputs, wanted: int) -> int:
        """Intention: how many of `wanted` more rows of these fit (all of them when there is no reading)."""
        if self.room_bytes is None:
            self._measure(inputs)
        if self.room_bytes is None:
            return int(wanted)
        per = max(self._row_bytes(inputs), 1)
        return max(0, min(int(wanted), (self.room_bytes - self.kept_bytes) // per))


def evidence_room() -> RowRoom:
    """Intention (2026-10-31): the room for what a cascade keeps for the finders (unexplained looks, firing
    signatures, parents' inputs) — a share of what the rows' room leaves free (SHARE of the rest), measured once
    when the cascade starts, so the two together never reach all of the free memory. Never a count."""
    from .step_room import SHARE
    return RowRoom(share=SHARE * (1.0 - SHARE))


def kept_rows(inputs, where: list, room: RowRoom, run) -> list:
    """Intention (2026-10-31): the rows at `where`, as their own copy (detached, so neither the cycle's whole input
    batch nor its graph is held alive by one view), as many as the room has; the rest counted in `run.kept_dropped`.
    Kept in the order given, so a kept row and what is kept beside it (a signature) stay together."""
    if not where:
        return []
    n = room.fits(inputs, len(where))
    if n < len(where):
        run.kept_dropped += len(where) - n
    if n <= 0:
        return []
    index = torch.as_tensor(list(where[:n]), dtype=torch.long, device=inputs.device)
    block = inputs.detach().index_select(0, index).clone()
    room.took(inputs, n)
    return list(block.unbind(0))


def first_looks(sides: dict) -> list:
    """Intention: the whole of every channel of every side — plus local detail scales for long time-axis sounds."""
    out = []
    for side in sides.values():
        is_long_time = side.shape.space == 0 and side.shape.timed and len(side.size) == 1 and side.size[0] > side.shape.retina[0]
        base = side.levels.arrays[0] if is_long_time else None
        for ch in range(side.channels):
            if is_long_time and base is not None:
                arr = base[ch]
                peak = float(int(np.argmax(np.abs(arr)))) if arr.size else None
                out.extend(detail_first_looks(side.name, ch, side.size, side.shape, peak=peak))
            else:
                out.append(first_look(side.name, ch, side.size, side.shape))
    return out


def line_of(side: Side, look) -> np.ndarray:
    """Intention: what one look sees and where it is — the row its side's adapter reads."""
    # Intention (Andrew, muse-477; BUILD_LOG 592): picture data is seen through the flower of life.
    # Intention (Andrew, 2026-11-08; BUILD_LOG 1373): a picture look is read two ways - the flower and the
    # square of the same place (ladder/two_reads.py) - and its adapter gets both.
    # Intention (BUILD_LOG 2211; Andrew 2026-11-23 11:53): and a video's frames, through the same flowers.
    from .ladder.flower import sees_by_flower
    return read_one(side, look, flower=sees_by_flower(side.modality))


def lines_of(side: Side, looks: list) -> list:
    """What many looks of one side see and where each is — row k is exactly `line_of(side, looks[k])`.

    Intention (2026-10-25, BUILD_LOG 619): a cycle of a big cascade has up
    to a million looks; reading them one at a time made the adapter read
    the longest part of a picture step. The retina is read in batches
    (`glimpse_many`); the numbers and their order are unchanged.
    """
    from .ladder.flower import sees_by_flower
    return read_many(side, looks, flower=sees_by_flower(side.modality))


class ConceptCycle:
    """The concept side's loop, over the Eye's parts."""

    def __init__(self, adapters, concepts, activation, prime, dependencies, settings: dict) -> None:
        """Intention: the loop owns nothing; it runs the Eye's own parts, by the Eye's own settings."""
        self.adapters, self.concepts = adapters, concepts
        self.activation, self.prime, self.dependencies = activation, prime, dependencies
        # Intention (Andrew 2026-12-13 13:51, 13:53; BUILD_LOG 2924): the trees decide which concepts may be asked
        # (eye/fed.py); the Eye gives it the prerequisite book (Eye.rewired).
        self.fed = Fed(concepts, dependencies)
        # Intention (BUILD_LOG 2950; Andrew 2026-12-14 17:59: "lets go with one"): the tree is the activation - which
        # asked concepts are run is said by each one's own tree, not by a learned node (eye/tree_wake.py). It reads
        # the book of parts through the same callable the trees do, so it sees the one the Eye gives them.
        self.wake = TreeWake(concepts, dependencies, lambda: self.fed.prerequisites())
        # Intention (BUILD_LOG 2925): who is read quietly outside its tree (eye/tree_explore.py); the Eye gives it
        # (Eye.rewired). None: nothing is explored.
        self.explorer = None
        self.settings = settings
        # Intention (Andrew, 2026-10-28: "running in the proper order ... or rerunning if needed ... build that in to
        # the concept network itself"; BUILD_LOG 891): which concept goes first, learned; kept with the Eye.
        self.order = OrderBook()
        # Intention (BUILD_LOG 1001): the turn's clock while the Eye is inside a turn (Eye.within); None outside one.
        self.clock = None

    def _under(self, name: str) -> list:
        """Intention (BUILD_LOG 2947): what feeds a concept - what it fired on top of at least as much as usual, and its
        named parts (the same rule as Eye._under)."""
        book = self.fed.prerequisites()
        parts = list(book.of(name)) if book is not None and hasattr(book, "of") else []
        return list(dict.fromkeys(list(self.dependencies.under(name)) + parts))

    def _true_under(self, present: dict, given: set, here: set) -> dict:
        """Intention (BUILD_LOG 2950): what a concept that fired on a place rests on - only what is truly on the
        piece (`here`: given with it, or fired in this look), never a pair's line (a line of every pair is put
        on every piece, so a line is not that pair being here - read 2026-12-14: one label's tree held another
        label's tokens, by their lines, more heavily than its own); and without the labels that were not given
        with the piece - a label that is here only because it fired is not something to rest on."""
        pairs = self.concepts.pairs
        return {other: amount for other, amount in present.items()
                if other in here and (other in given or other not in pairs or not given_label(pairs[other]))}

    def read_looks(self, sides: dict, looks: list) -> tuple:
        """Every look in the shared space, and how much of each was real data.

        Intention: looks are read side by side, each side through its own
        adapter, and put back in the order they came.
        """
        coverage = [0.0] * len(looks)
        by_side: dict = {}
        for i, look in enumerate(looks):
            by_side.setdefault(look.side, []).append(i)
        batches = []
        for side_name, where in by_side.items():
            side = sides[side_name]
            lines = lines_of(side, [looks[i] for i in where])
            for i, line in zip(where, lines):
                coverage[i] = float(line[glimpse_width(side.shape) - 1])
            read = self.adapters.read(side.modality, side.kind, side.shape, lines)
            batches.append(read)
        # Iterating a tensor unbinds every row into a Python tensor wrapper.
        # Keep whole side batches instead; a million looks need no million
        # row wrappers. Preserve the old independent, contiguous output and
        # the gradient path, including the original interleaved look order.
        if len(batches) == 1:
            return batches[0].clone(memory_format=torch.contiguous_format), coverage
        grouped = torch.cat(batches, dim=0)
        order = torch.empty(len(looks), dtype=torch.long, device=grouped.device)
        offset = 0
        for where in by_side.values():
            order[torch.tensor(where, dtype=torch.long, device=grouped.device)] = torch.arange(
                offset, offset + len(where), device=grouped.device)
            offset += len(where)
        return grouped.index_select(0, order), coverage

    def state(self, adapted: torch.Tensor, tags, contributions: list) -> torch.Tensor:
        """Intention: everything there is at this point, as the activation layer reads it."""
        return torch.cat([adapted.mean(dim=0), tags.pooled().to(adapted.device),
                          self.prime.view(contributions).reshape(-1).to(adapted.device)])

    def _explore(self, run, cycle: int, here: set, around: list, asked: set, asked_now: int, tried: set, inputs,
                 seen, looks, state) -> None:
        """A few concepts outside their trees read quietly on this cycle's looks; what it showed, kept in the run.

        Intention (BUILD_LOG 2925): the pair only answers - nothing is tagged, fed on, counted as fired or written
        to the relations, and its reading is not set aside (a read made to measure). Where it fires, what was on
        those places goes on trial as feeding it (eye/tree_trials.py); a trial that ends proven is written into
        the tree (Explorer.keep), and its node is taught that this state fires it, so the trees ask it from then
        on.
        """
        from .turn_clock import over
        waiting, new = self.explorer.pick(around, asked, tried, getattr(self.activation, "retired", ()), asked_now)
        # Intention (BUILD_LOG 2950): A LABEL'S TREE IS GROWN BY ITS LESSONS, NOT BY EXPLORING. A quiet read of a
        # label on a piece where it was not given is an answer, not a truth - read 2026-12-14: a label whose pair
        # was still young "fired" quietly on another label's piece and that label's tokens were written into its
        # tree at its full usual weight. Hidden concepts, which no lesson names, are still explored.
        pairs = self.concepts.pairs
        waiting = [n for n in waiting if n not in pairs or not given_label(pairs[n])]
        new = [n for n in new if n not in pairs or not given_label(pairs[n])]
        said = {"cycle": cycle, "waiting": len(waiting), "new": len(new), "read": 0, "fired": [], "proven": [],
                "dropped": 0}
        began = time.monotonic()
        for name in waiting + new:
            # Intention (BUILD_LOG 2929): IN THE MEASURE OF TIME - over the cascade, the quiet reads take no longer
            # than its own pairs took times what exploring pays, but for the one read a cascade always gets.
            spent = run.explore_seconds + (time.monotonic() - began)
            if (tried or said["read"]) and spent >= self.explorer.room(run.pair_seconds):
                break
            if not self.missing.ready(name, self.concepts):
                continue
            tried.add(name)
            said["read"] += 1
            strength = self.concepts.pairs[name].strength(inputs, aside=False)
            present: dict = {}
            where = [i for i in range(len(looks)) if float(strength[i]) > self.settings["fire_point"]]
            for i in where:
                for other, amount in seen[i][1].items():
                    if other != name and amount > 0.0:
                        present[other] = present.get(other, 0.0) + float(amount)
            ended = self.explorer.trials.saw(
                name, here, bool(where), present,
                known=lambda under, n=name: self.dependencies.weights.get((under, n), 0.0) > 0.0)
            if where:
                said["fired"].append(name)
            grown = self.explorer.keep(name, ended["proven"])
            if grown:
                self.activation.settle(state, name, self.settings["activation_point"])
                said["proven"] += grown
            said["dropped"] += len(ended["dropped"])
            if over(getattr(self, "clock", None)):
                break
        said["seconds"] = round(time.monotonic() - began, 4)
        run.explore_seconds += time.monotonic() - began
        run.explored.append(said)

    def run(self, sides: dict, tags) -> ConceptRun:
        """Intention: one cascade over the sides being seen, until the activation layer or population settles."""
        looks, fired, run, cycle = first_looks(sides), set(), ConceptRun(), 0
        explained: set = set()
        expanded: set = set()
        parent_of: dict = {}
        # Intention: the keys of this cycle's looks that are re-feeds (counted by refeed_fires).
        refed: set = set()
        # Intention: the parents (run.parents index) whose look was also re-fed (counted by refeed_child_fires).
        refed_parents: set = set()
        # Intention (BUILD_LOG 891): when the cascade settles it is looked at again from the first looks — every
        # concept free to fire once more, with all that is now attached — while the pass changed what the layer reads
        # enough (eye/loops.py: the soft cut, cooling, fading, most passes).
        rerun, pass_start, first_active = Rerun(self.settings), None, None
        # Intention (BUILD_LOG 1001): the turn's clock, if the Eye is inside a turn. The cascade stops at the turn's
        # end at the next clean place — between cycles, between pairs, or between batches of the tag read — with
        # everything it did so far kept and `stop_reason` saying so. Measured: one look at a dense tag side ran 7 h
        # (1.8M looks) past a 10-minute turn and was lost whole at the restart.
        from .turn_clock import OutOfTurn, over
        clock = getattr(self, "clock", None)
        # Intention (BUILD_LOG 1001): the room the kept rows may take — a share of the memory free where the pairs
        # run, measured once at the start (eye/step_room.py), never a count. Measured: 1.43M rows of 256 held as
        # python tuples took the runner to 21.5 GB.
        room = RowRoom()
        # Intention (2026-10-31): the room the finders' evidence may take (evidence_room) — before, it had none.
        keep = evidence_room()
        # Intention (Andrew, 2026-10-25: concept pairs are saved and retrained, not thrown away; BUILD_LOG 1688): a pair
        # the layer names but the book lost is reloaded from its saved file once a run, or skipped with a finding —
        # before, one such name (KeyError 'skill: update_test: update_test') ended the whole cascade.
        self.missing = MissingPairs(getattr(self, "observation_home", None))
        # Intention (Andrew, muse-464; closes 2833.2): each parent is deferred at most once per pass when one of its
        # sub-concepts is active in the same cycle, so the sub-concept fires first and its tag reaches the parent.
        deferred_once: set = set()
        # Intention (Andrew 2026-12-13 13:51: "The concepts should fire in layers and they should feed into each
        # other"; BUILD_LOG 2924): every name on the piece - given with it, then each concept as it fires. Each cycle
        # is one layer: only the concepts these names feed are asked (eye/fed.py), so the cascade climbs the trees
        # from the tokens up and a concept nothing here leads to is never asked.
        here = given_with(tags)
        # Intention (BUILD_LOG 2925): for the explorer - what was given, in one order every run; the concepts in the
        # order they fired; and what was read quietly in this cascade already.
        given_names, climbed, tried = sorted(here), [], set()
        given_set = set(here)
        # Intention (BUILD_LOG 2956; Andrew 2026-10-28: "rerunning if needed"): WHERE THE TREES ARE THE ACTIVATION, A
        # PASS IS MEASURED FROM WHERE THE PASS BEFORE IT ENDED - the way the action loop and the picture's error
        # loop already measure. Each pass was measured from its own first cycle to its own last; those two states
        # are read on different looks, so they differed by the same share EVERY pass whether or not the pass said
        # anything new. Read 2026-12-14 on a small Eye: every pass of a quiet look "changed" 0.80, 34 passes
        # running, until the cooling cut climbed past it - 73 to 143 cycles a look; from the last pass's end a look
        # is 2 passes, 4 to 6 cycles, the same answers.
        # ONLY ON A PIECE THAT COMES WITH TOKENS. On a raw piece no tree is written and the activation node still
        # decides (eye/tree_wake.py); measured, its answers lean on the repeat passes - 61 of 72 fresh raw
        # pictures right as it is, 51 with this, 31 of 144 on more seeds - so there a pass is measured as before
        # until a raw piece has a first layer of its own (BUILD_LOG 2954).
        from_last_end = bool(getattr(self.activation, "asks_some", False)) and not comes_raw(self.concepts.pairs, given_set)
        while looks:
            if over(clock) and run.looks:
                run.stop_reason = "out of time"
                break
            with run.timing.measure("adapter_read"):
                adapted, coverage = self.read_looks(sides, looks)
            state = self.state(adapted, tags, run.contributions)
            if run.first_state is None:
                run.first_state = state
            run.states[cycle] = state
            if pass_start is None:
                pass_start = state
            # Intention (BUILD_LOG 2924): an activation with a node for each pair is asked only for the concepts
            # that are fed; one that cannot be asked a few at a time (the old one layer, a stand-in) is asked whole.
            # Intention (BUILD_LOG 2950; Andrew 2026-12-14 17:49/17:59): with the Eye's own pairs the tree is the
            # activation - each concept the trees ask wakes by how much of its own tree is on the piece
            # (eye/tree_wake.py); no node is asked. A stand-in activation is asked whole, as before.
            by_tree = getattr(self.activation, "asks_some", False)
            if by_tree:
                given = self.wake.asked(self.fed.askable(here, fired), here, given_set)
                woke = self.wake.pick(given, fired)
                if self.wake.bare:
                    # A raw piece (no tokens): for a concept nothing feeds the trees cannot say - its node does,
                    # by its own rule (shares, pick), as before.
                    said = self.activation.shares(state, self.wake.bare)
                    woke += [name for name in self.activation.pick(said, fired, self.settings["activation_point"])
                             if name not in given]
                    given.update(self.activation.signed(said, self.settings["activation_point"]))
                active = self.order.sort(woke, given)
            else:
                given = self.activation.shares(state)
                active = self.order.sort(self.activation.pick(given, fired, self.settings["activation_point"]), given)
            # Intention (muse-464; closes 2833.2): if a sub-concept ("cat paw") and its parent ("cat") are both
            # active in the same cycle, defer the parent once so the sub-concept attaches its tag first and the
            # parent reads it on the next cycle (still firing at most once per cascade).
            active_set = set(active)
            to_defer = {
                parent for name in active
                for parent in parents_of(name, self.concepts.pairs)
                if parent in active_set and parent not in deferred_once
            }
            if to_defer and len(to_defer) < len(active):
                active = [n for n in active if n not in to_defer]
                deferred_once |= to_defer
            else:
                to_defer = set()
            # Intention: the layer's answer for every pair, kept for the relations.
            run.activation.append(dict(given) if by_tree
                                  else self.activation.signed(given, self.settings["activation_point"]))
            run.looks += len(looks)
            if not active:
                if fired and rerun.again(pass_start, state):
                    looks, fired, expanded, cycle = first_looks(sides), set(), set(), cycle + 1
                    pass_start = state if from_last_end else None
                    continue
                run.stop_reason = "activation settled"
                self._unexplained(run, looks, adapted, sides, tags, explained, keep)
                break
            if first_active is None:
                first_active = active[0]
            with run.timing.measure("tag_read"):
                def _tag_read_pace(idx, total):
                    """Intention: at each batch of the tag read, keep the in-flight capture and stop the read when the turn is out of time."""
                    self._in_flight_capture_hook(
                        run,
                        tags,
                        boundary="in_tag_read_batch",
                        cursor=run.looks + idx,
                        force=False,
                    )
                    # Intention (BUILD_LOG 1001): the turn ended in the middle of the read — the read cannot stop by
                    # itself, so it is stopped here and the cycle ends; what earlier cycles did is kept.
                    if over(clock) and run.cycles:
                        raise OutOfTurn()
                try:
                    seen = tags.seen_by_many(
                        looks,
                        {name: side.shape for name, side in sides.items()},
                        pace_callback=_tag_read_pace,
                    )
                except OutOfTurn:
                    run.stop_reason = "out of time"
                    break
            inputs = torch.cat([adapted, torch.stack([v.to(adapted.device) for v, _ in seen])], dim=1)
            tree_read = TreeRead(self.concepts.pairs, self._under, seen)
            hits, fired_now = set(), []
            fired_at: dict = {}
            answered: dict = {}
            # Intention: every active pair's answer on every look — what the
            # relations are read from (eye/relations/book.py).
            every: dict = {}
            pairs_began = time.monotonic()
            for name in active:
                if not self.missing.ready(name, self.concepts):
                    continue
                with pair_memory_scope(getattr(self, "observation_home", None), run, cycle, name, inputs), run.timing.measure("pair_strength"):
                    # Intention (BUILD_LOG 2947): a pair above the tokens is asked on the piece's tokens and its own tree -
                    # never on its own tag, or on a concept that does not feed it (eye/tree_read.py).
                    strength = self.concepts.pairs[name].strength(tree_read.rows(name, inputs, adapted.shape[1]))
                every[name] = strength
                if self.concepts.pairs[name].kind in KNOWN_KINDS:
                    answered[name] = strength
                where = [i for i in range(len(looks)) if float(strength[i]) > self.settings["fire_point"]]
                for i in where:
                    side = sides[looks[i].side]
                    s = float(strength[i])
                    tags.add(name, looks[i], side.shape, side.size, s, f"pair:{name}", cycle)
                    # Intention (2026-10-31): detached — what goes into the prime space is a value, so it never holds
                    # the cycle's whole adapted batch (and its graph) alive.
                    content = s * (identity(name) + adapted[i].detach()) / 2.0
                    run.contributions.append((name, content, s * coverage[i]))
                    # Intention (BUILD_LOG 2950): WHAT A CONCEPT RESTS ON IS WRITTEN FROM WHAT IS TRUE. A label a
                    # lesson or a person gave learns its tree only on a piece where it is given - its firing anywhere
                    # else is an answer, not a lesson - and no label that was not given on this piece is written
                    # under anything (it fired here wrongly, as far as the lesson says). Before, every firing wrote
                    # everything on the place, so labels came to rest on each other and on whatever was on a piece
                    # they fired on by mistake - and a tree that wakes its concept has to be true.
                    if by_tree:
                        if name in given_set or not given_label(self.concepts.pairs[name]):
                            self.dependencies.saw(name, self._true_under(seen[i][1], given_set, here))
                    else:
                        self.dependencies.saw(name, seen[i][1])
                    hits.add(i)
                    fired_at.setdefault(i, []).append(name)
                    if looks[i].key() in refed:
                        run.refeed_fires += 1
                    # Intention: the look kept for this cascade only, so the
                    # hierarchy's group pairs can be taught on it.
                    # Intention (BUILD_LOG 1001): kept while the room for rows lasts (its own copy, so the whole
                    # cycle's inputs are not held alive by one view); past the room the look fired all the same, but
                    # the hierarchy is not taught on it this cascade — a row and its firing are kept together or not
                    # at all (hierarchy/node_pairs.py reads rows by what fired).
                    if (cycle, i) in run.rows or room.has(inputs):
                        if (cycle, i) not in run.rows:
                            run.rows[(cycle, i)] = inputs[i].detach().clone()
                            room.took(inputs)
                        run.fired_on.setdefault(name, set()).add((cycle, i))
                    else:
                        run.rows_dropped += 1
                    # Hidden and synthetic network pairs have their line like concept models added
                    # to them to where anything can help with anything that helps it in the master.
                    pair = self.concepts.pairs.get(name)
                    if pair is not None and hasattr(side, "size") and len(side.size) >= 2 and len(looks[i].center) >= 2:
                        n_r, n_c = float(side.size[0]), float(side.size[1])
                        mid_r, mid_c = float(looks[i].center[0]), float(looks[i].center[1])
                        sp_r, sp_c = float(looks[i].span(side.shape)[0]), float(looks[i].span(side.shape)[1])
                        whole_c, whole_r = (n_c - 1.0) / 2.0, (n_r - 1.0) / 2.0
                        pair.lines = [(name, (mid_r, whole_c), (sp_r, n_c), s * 0.5),
                                      (name, (whole_r, mid_c), (n_r, sp_c), s * 0.5)]
                        pair.line = list(pair.lines)
                # Intention: THE OUTSIDE STACK — where this model answered "is
                # not", that is put on the place too, at the `outside` share,
                # so every model after it reads what it said either way.
                outside = float(self.settings.get("outside", 0.0))
                if outside > 0.0:
                    for i in range(len(looks)):
                        s = float(strength[i])
                        if s < 0.0:
                            side = sides[looks[i].side]
                            tags.add(name, looks[i], side.shape, side.size, outside * s, f"not:{name}", cycle)
                share = float(self.settings.get("node_tags", 0.0))
                if where and share > 0.0:
                    put_nodes(tags, self.concepts.pairs[name], name, inputs, where, looks, sides, cycle, share)
                if where:
                    # Intention (muse-464): does each sub-concept's tag on these looks move this pair? Measuring reads only.
                    run.carried.heard(name, self.concepts.pairs[name], inputs, where, seen, self.concepts.pairs)
                    # Intention (muse-614, BUILD_LOG 685): the cycle is kept, to name parents that fired too early to read it.
                    run.carried.fired(name, self.concepts.pairs, cycle)
                    fired.add(name)
                    if by_tree and (name in given_set or not given_label(self.concepts.pairs[name])):
                        # Intention (BUILD_LOG 2950): what it fired with is kept - its own usual (eye/tree_wake.py) -
                        # from what is true: a label's own usual is written only where the label is given.
                        self.wake.fired(name)
                    fired_now.append(name)
                    here.add(name)
                    climbed.append(name)
                    run.first_fired.setdefault(name, cycle)
                    # Intention: how strongly it fired the first time — what its
                    # place in the load order is counted at.
                    run.first_strength.setdefault(name, max(float(strength[i]) for i in where))
                self._in_flight_capture_hook(run, tags, boundary="in_pair_loop", cursor=run.looks, force=False)
                # Intention (BUILD_LOG 1001): the turn ended between pairs — this pair's answers are whole; the rest
                # of this cycle's pairs wait for another look.
                if over(clock):
                    run.stop_reason = "out of time"
                    break
            # Intention (Andrew 2026-12-13 16:17: "does it explore the rest of the concepts to see if it can grow its
            # tree"; BUILD_LOG 2925): a few concepts nothing here feeds are read quietly on this cycle's looks.
            run.pair_seconds += time.monotonic() - pairs_began
            if self.explorer is not None and getattr(self.activation, "asks_some", False) and not over(clock):
                self._explore(run, cycle, here, climbed[::-1] + given_names, set(given) | fired, len(given), tried,
                              inputs, seen, looks, state)
            # Every pair has consumed this cycle's snapshot for dependency
            # learning, and inputs owns the copied vectors. Release the large
            # reading list before the next cycle adapts its expanded looks.
            del seen
            # Intention (2026-10-31): kept as values (detached) — read only by the relations, never trained through.
            run.strengths.append({n: v.detach() for n, v in every.items()})
            # Intention (Andrew 2026-12-13 11:21: "only a few should be tought or fire at any given time"; BUILD_LOG
            # 2922): of the activation layer's answer, only the pairs that ran this cycle and as many again that it
            # said most surely are not here (eye/few_fired.py) - what the relations take from the layer.
            run.layer_fired.append(fired_and_surely_not(run.activation[-1], every))
            # Intention (BUILD_LOG 891): a pass after the first is a cascade of its own (each concept still fires once a
            # cascade, muse-467), kept apart in run.rerun_cycles.
            (run.cycles if rerun.passes == 1 else run.rerun_cycles).append(
                {"cycle": cycle, "activated": list(active), "fired": fired_now, "looks": len(looks),
                 "asked": len(given)})
            explained |= {looks[i].key() for i in hits}
            for i, names in fired_at.items():
                if len(names) > 1:
                    run.together.append(sorted(names))
                parent = parent_of.get(looks[i].key())
                if parent is not None:
                    if parent in refed_parents:
                        run.refeed_child_fires += len(names)
                    counts = run.parents[parent]["counts"]
                    for name in names:
                        counts[name] = counts.get(name, 0) + 1
            unexplained = [i for i in range(len(looks)) if i not in hits]
            # Intention (2026-10-31): kept as their own copies while the room lasts (kept_rows); a signature is kept
            # with the same copy of its look, so the two never cost twice.
            left = kept_rows(inputs, unexplained, keep, run)
            run.unexplained.extend(left)
            self._in_flight_capture_hook(run, tags, boundary="in_cycle_paced", cursor=run.looks, force=False)
            if answered and left:
                cpu = {n: v.detach().float().reshape(-1).cpu() for n, v in answered.items()}
                run.signatures.extend((row, {n: float(v[i]) for n, v in cpu.items()})
                                      for row, i in zip(left, unexplained))
            has_unfired = any(n not in fired and n not in self.activation.retired for n in self.concepts.pairs)
            nxt, keys, refed = [], set(), set()
            for i in sorted(hits):
                look = looks[i]
                side = sides[look.side]
                key = look.key()
                # Intention: attachment_and_refeed — when new tags were attached to this look and
                # unfired concepts remain in the population, re-feed the enriched look itself back
                # through the same population before handing off to the master.
                if has_unfired and key not in keys:
                    keys.add(key)
                    nxt.append(look)
                    refed.add(key)
                    run.refeeds += 1
                if key not in expanded:
                    expanded.add(key)
                    # Intention (2026-10-31): its own copy while the room lasts; past it the parent is still counted
                    # (its children's counts), with no input kept — the count finder passes it by (count_finder.py).
                    own = kept_rows(inputs, [i], keep, run)
                    run.parents.append({"input": own[0] if own else None, "counts": {}})
                    parent_idx = len(run.parents) - 1
                    if key in refed:
                        refed_parents.add(parent_idx)
                    for child in children(look, side.shape, side.ladder.most_rungs(look.channel)):
                        if child.key() not in keys:
                            keys.add(child.key())
                            nxt.append(child)
                            parent_of[child.key()] = parent_idx
            if not nxt and to_defer:
                for look in looks:
                    key = look.key()
                    if key not in keys:
                        keys.add(key)
                        nxt.append(look)
            if not nxt:
                ended = self.state(adapted, tags, run.contributions)
                if fired and rerun.again(pass_start, ended):
                    nxt, fired, expanded, deferred_once = first_looks(sides), set(), set(), set()
                    pass_start = ended if from_last_end else None
                else:
                    run.stop_reason = "population settled"
            looks, cycle = nxt, cycle + 1
        if first_active is not None:
            self.order.record(first_active, cycle)
        run.passes = rerun.said()
        return run

    def _unexplained(self, run, looks, adapted, sides, tags, explained, keep: RowRoom | None = None) -> None:
        """Intention: the last looks, when the layer stops, are unexplained too if nothing fired on them."""
        # Intention (2026-10-25): READ IN BATCHES, NOT ONE LOOK AT A TIME. One
        # `seen_by` per look rebuilt the side's tag arrays from every readable
        # tag for every look; on a big cascade this read ran ~13 looks a second
        # for hours and was cut at the deadline. `seen_by_many` builds them once
        # per batch and gives the same readings (eye/tests/test_compact_tags.py).
        # No tag is added while this runs, so one batch's arrays stay true.
        # Batches are UNEXPLAINED_PACE_EVERY long, so only that many readings
        # are held at once.
        # Intention (2026-10-31, Remy): this read had no clock and no room — it now stops at the turn's end between
        # batches (eye/turn_clock.py, as the cascade does), keeping what it read, and keeps rows only while the
        # evidence room lasts (evidence_room).
        from .turn_clock import over
        clock = getattr(self, "clock", None)
        keep = keep if keep is not None else evidence_room()
        shapes = {name: side.shape for name, side in sides.items()}
        waiting = [i for i, look in enumerate(looks) if look.key() not in explained]
        for start in range(0, len(waiting), UNEXPLAINED_PACE_EVERY):
            if over(clock):
                run.stop_reason = "out of time"
                break
            batch = waiting[start:start + UNEXPLAINED_PACE_EVERY]
            room_for = None
            readings = tags.seen_by_many([looks[i] for i in batch], shapes)
            for i, (vector, _) in zip(batch, readings):
                row = torch.cat([adapted[i].detach(), vector.to(adapted[i].device)])
                if room_for is None:
                    room_for = keep.fits(row.reshape(1, -1), len(batch))
                if room_for > 0:
                    run.unexplained.append(row)
                    keep.took(row.reshape(1, -1))
                    room_for -= 1
                else:
                    run.kept_dropped += 1
            del readings
            # Intention: this read can run for hours on a big cascade; offer the
            # paced capture inside it too, so a deadline cut here still keeps
            # what was learned (Andrew 2026-10-24: "Everything should be kept").
            if start + len(batch) < len(waiting):
                self._in_flight_capture_hook(run, tags, boundary="in_unexplained_paced",
                                             cursor=len(run.unexplained), force=False)
        self._in_flight_capture_hook(run, tags, boundary="after_unexplained_look", cursor=len(run.unexplained), force=True)

    def _in_flight_capture_hook(self, run: ConceptRun, tags, boundary: str, cursor: int, force: bool = False) -> None:
        """Intention: cooperative, non-disruptive raw in-flight preservation at safe boundaries."""
        try:
            if not hasattr(self, "_capture") or self._capture is None:
                from .in_flight_capture import InFlightCapture
                archive_dir = capture_archive_dir(Path(__file__).resolve().parents[3])

                # Intention (BUILD_LOG 936): no interval set here — the capture paces itself by what it measured
                # itself to cost (in_flight_capture.pace); WARP3_RAW_CAPTURE_PACE pins it only when a person sets it.
                pinned = os.environ.get("WARP3_RAW_CAPTURE_PACE")
                # Intention (Andrew, 2026-11-01: "everything it makes should be dehydrated when it makes it and put
                # into the kg right then"): a capture filed in the warp's own state is dehydrated into that state's KG
                # as it is published; one filed anywhere else (a test, a set WARP3_RAW_CAPTURE_DIR) never is.
                live_state = (Path(__file__).resolve().parents[3] / "state").resolve()
                kg_state = live_state if Path(archive_dir).resolve() == live_state / "archive" / "raw_capture" else None
                self._capture = InFlightCapture(archive_dir=archive_dir,
                                                pace_seconds=float(pinned) if pinned else None,
                                                kg_state=kg_state)
            # Intention (BUILD_LOG 936): the records are built only when a capture is due — before, every boundary
            # built the whole of them (every pair's node counts, every cycle) and threw them away on all but one
            # call in the pace.
            if not self._capture.due(force):
                return
            parents_counts = [p.get("counts", {}) for p in run.parents] if run.parents else []
            from .node_counts import resident_node_counts
            node_counts = resident_node_counts(getattr(self, "concepts", None))
            measured_p = sum(1 for r in node_counts.values() if isinstance(r, dict) and r.get("complete"))
            partial_p = sum(1 for r in node_counts.values() if isinstance(r, dict) and r.get("status") == "partial")
            deferred_p = sum(1 for r in node_counts.values() if isinstance(r, dict) and r.get("status") == "not_resident")
            unknown_p = sum(1 for r in node_counts.values() if isinstance(r, dict) and r.get("status") not in ("measured", "partial", "not_resident"))
            node_counts_summary = {
                "measured_pairs": measured_p,
                "partial_pairs": partial_p,
                "deferred_pairs": deferred_p,
                "unknown_pairs": unknown_p,
                "total_pairs": len(node_counts),
            }

            compact_records = {
                "looks_done": run.looks,
                "cycles_count": len(run.cycles),
                "contributions_count": len(run.contributions),
                "unexplained_count": len(run.unexplained),
                "refeeds": run.refeeds,
                "refeed_fires": run.refeed_fires,
                "refeed_child_fires": run.refeed_child_fires,
                "stop_reason": run.stop_reason,
                "first_fired": dict(run.first_fired),
                "first_strength": {k: float(v) for k, v in run.first_strength.items()},
                "together": [list(t) for t in run.together],
                "parents_counts": parents_counts,
                "node_counts": node_counts,
                "node_counts_summary": node_counts_summary,
                "birth_config": birth_config(),
                "cycles": [
                    {
                        "cycle": c.get("cycle"),
                        "activated": list(c.get("activated", [])),
                        "fired": list(c.get("fired", [])),
                        "looks": c.get("looks", 0),
                    }
                    for c in run.cycles
                ],
            }
            readable = sum(len(rows) for rows in tags._seen.values()) if hasattr(tags, "_seen") else 0
            tag_summary = {
                "total_tags": len(tags.tags) if hasattr(tags, "tags") else 0,
                "readable_tags": readable,
            }
            cascade_id = getattr(getattr(run, "timing", None), "cascade_id", "default_cascade")
            self._capture.maybe_capture_paced(
                cascade_id=cascade_id,
                piece=getattr(run, "piece", "active"),
                boundary=boundary,
                cursor=cursor,
                compact_records=compact_records,
                tag_summary=tag_summary,
                extras={"node_counts_summary": node_counts_summary},
                force=force,
            )
        except Exception as exc:
            try:
                from warp2.record.swallowed import noted
                noted("concept_cycle._in_flight_capture_hook", exc)
            except Exception:  # the noting itself failed; a capture is never worth stopping the cycle for
                pass
