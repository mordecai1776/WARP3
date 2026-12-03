# WARP3/warp2/work/side/picture_device.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/picture_device.py
#  Used by   : warp2/work/side/asked_child.py (AskedInChild.__call__ — before
#              the picture body runs in its child, and after it returns).
#  Uses      : warp2/record/swallowed.py (noted — a failed ledger write is on
#              the record); warp2/control/inside.py (_process_memory — this
#              child's own private and working memory); stdlib ctypes, json,
#              os, random, sys, threading, time, pathlib; torch only to ask
#              whether the graphics card was already started in this process.
#  Description:
#    Which device a picture child runs on — the graphics card or the
#    processor — chosen from what each one has done before. Each child writes
#    a "start" line before the picture work and an "end" line when the work
#    comes back (returned or raised). A child that crashes natively (exit
#    0xC0000005) or is killed never writes its end, so a start without an end
#    is a run that did not finish — unless its own size lines show it alive up
#    to the master deadline: that run was cut off, not crashed, and is left
#    out of the draw (BUILD_LOG 441). The choice is a draw from each device's
#    record of finishing (Beta(finished + 1, unfinished + 1)): an untried
#    device is tried, a device that keeps crashing is drawn less and less,
#    and nothing is ever ruled out for good — a temperature, not a switch.
#    The processor is chosen by hiding the card from this child only
#    (CUDA_VISIBLE_DEVICES set to -1 before the card is started, then
#    checked); the runner
#    and every other process are untouched.
#    While the work runs, the child also writes a "size" line every minute:
#    its own private and working memory and the machine's free memory and
#    free commit (BUILD_LOG 315). A crash leaves its last sizes just before
#    the missing end, so the record shows how big the child and how short
#    the machine were when it died. When the card is started, the line also
#    says what torch holds on it (BUILD_LOG 316), to tell card growth from
#    processor growth. It also says what the Eye's room-making has done in
#    this child so far — pairs let go, read back, written on leaving (BUILD_LOG
#    321) — read from the Eye's keeping module only if it is already loaded.
#    Inside a running cascade it also says, per list the cascade keeps
#    between looks, how many items it holds and how much memory its tensors
#    keep alive (BUILD_LOG 482), spaced by the measure's own cost. It also
#    says at most how much memory the kept tags themselves take as Python
#    objects (BUILD_LOG 485) — tags are not tensors, so the list measure
#    sees them as nothing. And per cycle it says how many of that cycle's
#    tags were carried (same concept, same place as an earlier cycle), moved
#    (concept seen before, new place) or new (concept never seen before in
#    the cascade) — muse-588, spaced by its own cost.
#    run_of_receipt (BUILD_LOG 449) goes the other way: from a journal entry's
#    "child_pid" and time window to that child's own run on this ledger.
#  User intention (Andrew, 2026-10-16: open item d — "Picture-maker native
#    crashes under low RAM; Muse suggested a CPU-only trial to tell memory
#    from GPU"; direction packet: "nothing is a solid bar … reality and
#    history are the judges"). Measured 2026-10-17: five picture children
#    crashed natively in 03:22-04:46 UTC, two of them after the memory floor
#    (BUILD_LOG 302) was in place, all inside Eye readings on the card while
#    two llama-server processes also held the card.
# ============================================================================
from __future__ import annotations

import json
from copy import deepcopy
import os
import random
import sys
import threading
import time
from pathlib import Path

from warp2.record.swallowed import noted
from warp2.work.side.pair_memory import observe_pair_strength

DEVICES = ("cuda", "cpu")
LEDGER_NAME = "picture_device.jsonl"
# The value that hides every card from CUDA. Intention: an ordinal that does
# not exist hides them all on every platform; an empty value is deleted on
# Windows and hides nothing.
HIDE_ALL_CARDS = "-1"
# Observation sink exists only during an explicitly started picture trial.
_CASCADE_OBSERVER = None
# Seconds between two size lines of one running picture child. Intention:
# often enough that the last line before a crash is close to it, rare enough
# that a 30-minute child writes about thirty short lines.
SIZE_EVERY = 60.0



def tag_cut_now() -> dict:
    """The tag-read temperature this child reads with, and what it changed so far (BUILD_LOG 641).

    Intention (Muse-583): the cut value goes in the record with the round, so
    a later round is never compared with this one without knowing the cut
    that shaped it; the guard's numbers sit beside it. Read from the Eye's
    own loaded module, so it is what this child actually used; {} when the
    Eye has not loaded it.
    """
    for name, module in list(sys.modules.items()):
        guard = getattr(module, "GUARD", None) if name.endswith("eye.overlap") else None
        if guard is not None:
            try:
                return guard.snapshot()
            except Exception as exc:  # Intention: a failed read is noted; the size line goes out without it.
                noted("warp2/work/side/picture_device.py:tag_cut_now", exc)
    return {}

def ledger_path(state) -> Path:
    """Intention: one ledger for the whole warp, beside the other side-step records."""
    return Path(state) / "work" / LEDGER_NAME


def card_visible() -> bool:
    """True when this process can still see a graphics card.

    Intention (2026-10-17, BUILD_LOG 306): asked after the card is hidden, so
    a processor run that still has the card is written down as not honored.
    A machine with no torch, or no cuda part, sees no card.
    """
    try:
        import torch
        return bool(torch.cuda.is_available())
    except Exception:  # Intention: no torch, or a torch without cuda — no card to see.
        return False


def card_already_started() -> bool:
    """True when this process has already started the graphics card.

    Intention: hiding the card only works before it is started; a choice of
    the processor that could not be carried out is written down as such,
    never claimed.
    """
    torch = sys.modules.get("torch")
    if torch is None:
        return False
    try:
        return bool(torch.cuda.is_initialized())
    except Exception:  # Intention: a torch without a cuda part has no card to have started.
        return False


def machine_memory() -> dict:
    """The machine's free memory and free commit in MB (Windows), or {} where it cannot be read.

    Intention (2026-10-17, BUILD_LOG 315): read in one cheap call
    (GlobalMemoryStatusEx), so a size line never waits on the slow process
    list that status.json uses.
    """
    try:
        import ctypes

        class Status(ctypes.Structure):
            """Intention: the Windows MEMORYSTATUSEX record, laid out field by field."""
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
        status = Status()
        status.dwLength = ctypes.sizeof(Status)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return {}
        return {"ram_free_mb": round(status.ullAvailPhys / 2**20),
                "commit_free_mb": round(status.ullAvailPageFile / 2**20)}
    except Exception:  # Intention: not Windows (no windll) — the machine's sizes are simply not on the line.
        return {}


def card_memory() -> dict:
    """What torch in this child holds on the graphics card, in MB, or {} when the card was never started.

    Intention (2026-10-17, BUILD_LOG 316): a picture child grows from 6 to
    13+ GB private and the runner's train_eye ran out of card memory with
    13.91 GiB "allocated by PyTorch" on an 8 GiB card — on Windows the card
    spills into the machine's memory. Writing the card's share beside the
    child's own size tells growth on the card from growth on the processor.
    Only read when torch is already loaded and the card already started, so
    a size line never imports torch or starts the card.
    """
    torch = sys.modules.get("torch")
    if torch is None:
        return {}
    try:
        if not torch.cuda.is_initialized():
            return {}
        return {"card_allocated_mb": round(torch.cuda.memory_allocated() / 2**20),
                "card_reserved_mb": round(torch.cuda.memory_reserved() / 2**20)}
    except Exception as exc:  # Intention: a card share that cannot be read is said, never fatal to the line.
        noted("warp2/work/side/picture_device.py:card_memory", exc)
        return {}


def eye_room() -> dict:
    """Intention: what the Eye's room-making has done in this process so far, or nothing when the Eye is not loaded.

    Why (2026-10-17, BUILD_LOG 321; Muse, muse-31): pairs arriving
    faster than they are let go would still back memory up; with these counts
    on every size line, the next crash comes with that pattern already on the
    record. It only looks at a keeping module already imported (whatever its
    package name), so a size line never imports torch or the Eye.
    """
    for name, module in list(sys.modules.items()):
        room = getattr(module, "ROOM", None) if name.endswith("eye.keeping") else None
        if isinstance(room, dict):
            return {f"pairs_{key}": int(value) for key, value in room.items()}
    return {}


def child_size() -> dict:
    """Intention: this child's own memory, its share on the card, the machine's, and the Eye's room-making, as one dict for a size line."""
    from warp2.control.inside import _process_memory
    return {**_process_memory(), **card_memory(), **machine_memory(), **eye_room(),
            **cascade_size()}


def cascade_size() -> dict:
    """Intention: count retained tags and completed look reads without changing the cascade.

    The selected look count can stay fixed for hours while seen_by_many runs.
    Its populated readings entries count completed calls; preallocated None
    slots are not work done. Report that only while the matching TagLayer's
    batch frame is present, never as a task outcome.
    """
    frame = sys._current_frames().get(threading.main_thread().ident)
    batch = None
    reading_list = None
    try:
        while frame is not None:
            if (batch is None and frame.f_globals.get("__name__", "").endswith("eye.tags")
                    and frame.f_code.co_name == "seen_by_many"):
                values = frame.f_locals
                readings, looks = values.get("readings"), values.get("looks")
                if (isinstance(readings, list) and isinstance(looks, (list, tuple))
                        and len(readings) <= len(looks)):
                    batch = (values.get("self"), sum(row is not None for row in readings), len(looks))
                    reading_list = readings
            if (frame.f_globals.get("__name__", "").endswith("eye.concept_cycle")
                    and frame.f_code.co_name == "run"):
                values = frame.f_locals
                tags = values.get("tags")
                if tags is None:
                    return {}
                readable = sum(len(rows) for rows in tags._seen.values())
                sizes = {"cascade_tags": len(tags.tags), "cascade_readable_tags": readable,
                         "cascade_looks": len(values.get("looks", ())),
                         "cascade_cycle": int(values.get("cycle", 0))}
                timing = getattr(values.get("run"), "timing", None)
                if timing is not None:
                    try:
                        sizes["cascade_timing"] = timing.snapshot()
                    except Exception as exc:
                        noted("warp2/work/side/picture_device.py:cascade_timing", exc)
                if batch is not None and batch[0] is tags:
                    sizes.update(cascade_batch_looks_done=batch[1], cascade_batch_looks_total=batch[2])
                cut = tag_cut_now()
                if cut:
                    sizes["tag_cut"] = cut
                extra = {"tags.seen_by_many.readings": reading_list} if reading_list is not None else {}
                try:
                    sizes.update(cascade_lists_of(values, extra=extra))
                except Exception as exc:  # Intention: a list measure that fails is noted; the size line still goes out without it.
                    noted("warp2/work/side/picture_device.py:cascade_lists_of", exc)
                try:
                    sizes["cascade_tag_objects"] = TagObjectMeasure().of(tags.tags)
                except Exception as exc:  # Intention: a tag measure that fails is noted; the size line still goes out without it.
                    noted("warp2/work/side/picture_device.py:TagObjectMeasure", exc)
                try:
                    sizes.update(tag_split_of(tags.tags))
                except Exception as exc:  # Intention: a split that fails is noted; the size line still goes out without it.
                    noted("warp2/work/side/picture_device.py:tag_split_of", exc)
                return sizes
            frame = frame.f_back
        return {}
    finally:
        del frame


# The share of the time between two list measures that one measure may cost.
# Intention (2026-10-23, BUILD_LOG 482): walking a million kept rows takes
# seconds; the next walk waits its own cost divided by this share, so the
# measure is spaced by what it actually costs, never by a fixed clock.
LIST_SHARE = 0.02
# Intention: when the next list measure may run (seconds since 1970); the
# size thread is its only reader and writer.
_LISTS = {"next": 0.0}


def tensors_in(value, tensor_type, depth: int = 2) -> list:
    """Intention: every tensor one kept item holds — itself, or inside a tuple, list or dict — two levels down at most."""
    if isinstance(value, tensor_type):
        return [value]
    if depth <= 0:
        return []
    if isinstance(value, dict):
        inner = list(value.values())
    elif isinstance(value, (list, tuple)):
        inner = list(value)
    else:
        return []
    found = []
    for one in inner:
        found.extend(tensors_in(one, tensor_type, depth - 1))
    return found


class ListMeasure:
    """How many items each list the cascade keeps between looks holds, and the memory its tensors keep alive.

    Intention (2026-10-23, BUILD_LOG 482; Muse, muse-422/424: "measure every
    list the cycle keeps between looks ... let the numbers pick"): for each
    named list, `n` is its item count, `own_mb` what its tensors' own
    elements take, and `held_mb` the whole memory blocks (storages) those
    tensors keep alive. A row taken out of a bigger matrix is a view: it
    keeps the whole matrix alive, so held can be far above own. A block
    shared by two lists is counted in each list, and once in the total.
    """

    def __init__(self, tensor_type) -> None:
        """Intention: `tensor_type` is torch.Tensor in the child; a test gives its own small kind."""
        self.tensor_type = tensor_type

    def held(self, named: dict) -> tuple:
        """Intention: (per-list counts and sizes, MB held by all of them together, without double counting)."""
        everything: dict = {}
        out: dict = {}
        for name, container in named.items():
            # Intention: one C-level copy, so the cascade appending meanwhile cannot tear the walk.
            items = list(container.values()) if isinstance(container, dict) else list(container)
            mine: dict = {}
            own = 0
            for item in items:
                for tensor in tensors_in(item, self.tensor_type):
                    own += int(tensor.numel()) * int(tensor.element_size())
                    storage = tensor.untyped_storage()
                    mine[storage.data_ptr()] = int(storage.nbytes())
            everything.update(mine)
            out[name] = {"n": len(items), "own_mb": round(own / 2**20, 1),
                         "held_mb": round(sum(mine.values()) / 2**20, 1)}
        return out, round(sum(everything.values()) / 2**20, 1)


def cascade_named(values: dict, tensor_type) -> dict:
    """Intention: every list, set, dict and big tensor the running cascade (concept_cycle.run's locals) keeps between looks, by name."""
    named: dict = {}
    run = values.get("run")
    if run is not None and hasattr(run, "__dict__"):
        for key, value in dict(vars(run)).items():
            if isinstance(value, (list, dict)):
                named[f"run.{key}"] = value
            elif isinstance(value, tensor_type):
                named[f"run.{key}"] = [value]
    for key in ("fired", "explained", "expanded", "parent_of"):
        if isinstance(values.get(key), (set, dict)):
            named[key] = values[key]
    for key in ("adapted", "inputs", "state"):
        if isinstance(values.get(key), tensor_type):
            named[key] = [values[key]]
    return named


def cascade_lists_of(values: dict, now: float = None, extra: dict = None) -> dict:
    """What every list the cascade keeps holds, on a size line — or {} when it is not yet due or torch is not loaded.

    Intention (2026-10-23, BUILD_LOG 482): a child's private memory never
    falls at a cycle edge (BUILD_LOG, handoff 2026-10-23 11:55), and process
    bytes cannot say which list holds it; these counts at fixed positions
    (cycle, looks read) say it per list. Read-only: nothing in the cascade
    is changed, copied for keeps, or freed. `extra` adds lists found in a
    deeper frame (the readings list of tags.seen_by_many, mid-batch).
    """
    now = time.time() if now is None else now
    if now < _LISTS["next"]:
        return {}
    torch = sys.modules.get("torch")
    if torch is None:
        return {}
    started = time.perf_counter()
    named = {**cascade_named(values, torch.Tensor), **(extra or {})}
    lists, held = ListMeasure(torch.Tensor).held(named)
    cost = time.perf_counter() - started
    _LISTS["next"] = now + cost / LIST_SHARE
    return {"cascade_lists": lists, "cascade_lists_held_mb": held, "cascade_lists_ms": round(cost * 1000)}


# How many kept tags one tag measure looks at, evenly spread over the list.
# Intention (2026-10-23, BUILD_LOG 485): a sample keeps the measure to a
# fraction of a millisecond even at millions of tags.
TAG_SAMPLE = 256
# The tag fields that can each hold their own object per tag. cycle, hidden
# and node are small ints and bools Python shares, so they cost nothing more.
TAG_FIELDS = ("center", "span", "strength", "name", "by", "look")


def object_bytes(value) -> int:
    """Intention: the bytes one field value itself takes — the object, and for a tuple its items too."""
    size = sys.getsizeof(value)
    if isinstance(value, tuple):
        size += sum(sys.getsizeof(item) for item in value)
    return size


class TagObjectMeasure:
    """At most how much memory the cascade's kept tags take as Python objects.

    Intention (2026-10-23, BUILD_LOG 485; handoff 14:08 "the next measure is
    Python-object size of tags.tags"): the per-list measure counts tensors
    only, and a Tag holds none, so millions of tags show as nothing there.
    Each sampled tag gives its own object size; each field gives how many
    sampled tags have their own copy of it (distinct_share) and its size.
    Tags far apart in the list rarely share a value, so the share is high
    and the estimate is an upper bound ("at_most"), never an exact count.
    Read-only: the tags are looked at, never copied for keeps or changed.
    """

    def __init__(self, sample: int = TAG_SAMPLE) -> None:
        """Intention: `sample` is how many tags to look at; a test gives a small one."""
        self.sample = max(1, int(sample))

    def of(self, tags: list) -> dict:
        """Intention: {n, sample, object_bytes, fields, at_most_mb} for one tag list; +8 bytes per tag for its slot in the list."""
        n = len(tags)
        if n == 0:
            return {"n": 0, "sample": 0, "object_bytes": 0, "fields": {}, "at_most_mb": 0.0}
        step = max(1, n // self.sample)
        picked = [tags[i] for i in range(0, n, step)][: self.sample]
        own = sum(sys.getsizeof(tag) for tag in picked) / len(picked)
        total = (own + 8) * n
        fields: dict = {}
        for name in TAG_FIELDS:
            values = [getattr(tag, name, None) for tag in picked]
            distinct = {id(value): value for value in values if value is not None}
            if not distinct:
                continue
            share = len(distinct) / len(values)
            mean = sum(object_bytes(value) for value in distinct.values()) / len(distinct)
            total += n * share * mean
            fields[name] = {"distinct_share": round(share, 3), "bytes": round(mean),
                            "at_most_mb": round(n * share * mean / 2**20, 1)}
        return {"n": n, "sample": len(picked), "object_bytes": round(own), "fields": fields,
                "at_most_mb": round(total / 2**20, 1)}


# Intention: when the next tag split may run (seconds since 1970), spaced by
# its own cost at LIST_SHARE like the list measure; the size thread is its
# only reader and writer.
_SPLIT = {"next": 0.0}


def tag_kind(by: str) -> str:
    """Intention: what a tag says — "is" (a pair fired), "is not" (the outside stack), or who put it ("node", "person", ...)."""
    head = str(by).split(":", 1)[0]
    return {"pair": "is", "not": "is not"}.get(head, head)


class TagCycleSplit:
    """Per cycle of one cascade: how many of that cycle's tags were carried, moved, or new.

    Intention (2026-10-25, muse-585/muse-588; handoff 21:06 "new-vs-carried
    tag counts per cycle"): the tag count about doubles each cycle, and two
    stories fit — the cascade keeps the same concepts on the same places, or
    concepts come back on new places. Three numbers keep them apart. A tag
    of cycle c is "carried" when the same concept (name and what it says)
    sat on the same place (side, center, span) in an earlier cycle of this
    cascade; "moved" when that concept was seen before but never on this
    place; "new" when the concept was never seen before in this cascade.
    Every cycle is counted from cycle 0, since each tag keeps its cycle.
    Read-only: the tags are looked at, never copied for keeps or changed.
    """

    def of(self, tags: list) -> dict:
        """Intention: {cycle: {"carried", "moved", "new"}} for one cascade's tag list, cycles in order."""
        by_cycle: dict = {}
        for tag in tags:
            by_cycle.setdefault(int(tag.cycle), []).append(tag)
        places: set = set()
        concepts: set = set()
        split: dict = {}
        for cycle in sorted(by_cycle):
            counts = {"carried": 0, "moved": 0, "new": 0}
            now_places, now_concepts = set(), set()
            for tag in by_cycle[cycle]:
                concept = (tag.name, tag_kind(tag.by))
                place = (concept, tag.side, tuple(tag.center), tuple(tag.span))
                if place in places:
                    counts["carried"] += 1
                elif concept in concepts:
                    counts["moved"] += 1
                else:
                    counts["new"] += 1
                now_places.add(place)
                now_concepts.add(concept)
            places |= now_places
            concepts |= now_concepts
            split[str(cycle)] = counts
        return split


def tag_split_of(tags: list, now: float = None) -> dict:
    """The per-cycle carried/moved/new split on a size line — or {} when it is not yet due.

    Intention: one pass over millions of tags takes seconds, so the next
    pass waits its own cost divided by LIST_SHARE, like the list measure.
    """
    now = time.time() if now is None else now
    if now < _SPLIT["next"]:
        return {}
    started = time.perf_counter()
    split = TagCycleSplit().of(tags)
    cost = time.perf_counter() - started
    _SPLIT["next"] = now + cost / LIST_SHARE
    return {"cascade_tag_split": split, "cascade_tag_split_ms": round(cost * 1000)}


class SizeWatch:
    """Writes a size line for one picture run now and every SIZE_EVERY seconds until stopped.

    Intention (2026-10-17, BUILD_LOG 315): a native crash writes nothing, so
    the sizes must already be on the record before it — a side thread keeps
    writing them while the picture work runs.
    """

    def __init__(self, write, mark: str, every: float = SIZE_EVERY, measure=None) -> None:
        """Intention: `write` appends one ledger line; `measure` lets a test give fixed sizes (default: child_size)."""
        self.write, self.mark, self.every = write, mark, float(every)
        self.measure = measure or child_size
        self.stopped = threading.Event()
        self.thread = threading.Thread(target=self._run, name="picture-size", daemon=True)

    def start(self) -> "SizeWatch":
        """Intention: the first line at once, then the thread keeps writing."""
        self.thread.start()
        return self

    def stop(self) -> None:
        """Intention: no more size lines; waits briefly so a last line is not torn by the end line."""
        self.stopped.set()
        if self.thread.is_alive():
            self.thread.join(timeout=5.0)

    def _run(self) -> None:
        """Intention: one line per beat; a failed measure is noted and the beat goes on."""
        while True:
            try:
                sizes = self.measure()
            except Exception as exc:  # Intention: a size that cannot be read is said, never fatal to the picture.
                noted("warp2/work/side/picture_device.py:SizeWatch._run", exc)
                sizes = {}
            self.write({"event": "size", "mark": self.mark, "t": time.time(), **sizes})
            if self.stopped.wait(self.every):
                return


class DeviceRecord:
    """How many picture runs each device started, how many came back, and how many the deadline cut off.

    Intention: read from the ledger each time, so the record is what actually
    happened, rebuilt from the file rather than kept in memory.

    Intention (2026-10-22, BUILD_LOG 441; Andrew via muse-369: "If there's
    something that stops it, that data's still recorded ... it's simply a
    smaller test. And smaller tests are still valid tests."): A RUN THE
    MASTER DEADLINE CUT OFF IS NOT A CRASH. It also leaves a start without an
    end, but its own size lines show it alive up to the deadline. Counting it
    as unfinished made the device draw read deadline cut-offs as crashes (on
    2026-10-22, 11 of the 24 unended runs were six-hour cut-offs). A cut-off
    run says nothing about the device crashing, so it is counted apart and
    left out of the draw: neither finished nor crashed.
    """

    def __init__(self, path: Path, deadline: float | None = None) -> None:
        """Intention: count starts, ends and cut-offs per device from the ledger (an absent ledger is an empty record).

        `deadline` is the master deadline in seconds (default: the
        supervisor's own MASTER_SECONDS, so no second number is held here).
        """
        if deadline is None:
            from warp2.record.supervisor import MASTER_SECONDS
            deadline = float(MASTER_SECONDS)
        self.started = {one: 0 for one in DEVICES}
        self.finished = {one: 0 for one in DEVICES}
        self.cut_off = {one: 0 for one in DEVICES}
        starts: dict[str, str] = {}
        first: dict[str, float] = {}
        last: dict[str, float] = {}
        ended: set = set()
        for line in _lines(path):
            mark = str(line.get("mark") or "")
            if line.get("event") == "start" and line.get("honored", True):
                device = str(line.get("device") or "")
                if device in self.started:
                    self.started[device] += 1
                    starts[mark] = device
            elif line.get("event") == "end" and mark in starts:
                ended.add(mark)
                if line.get("how") == "returned":
                    self.finished[starts[mark]] += 1
            if mark in starts and isinstance(line.get("t"), (int, float)):
                first.setdefault(mark, float(line["t"]))
                last[mark] = float(line["t"])
        for mark, device in starts.items():
            if mark not in ended and _alive_to_deadline(first.get(mark), last.get(mark), deadline):
                self.cut_off[device] += 1

    def draw(self, device: str, rng) -> float:
        """Intention: one draw of how likely this device is to finish, from its own record; cut-offs are left out."""
        done = self.finished[device]
        undone = max(0, self.started[device] - done - self.cut_off[device])
        return rng.betavariate(done + 1, undone + 1)


def _alive_to_deadline(first, last, deadline: float) -> bool:
    """True when a run's own lines show it still alive within two size lines of the master deadline.

    Intention: the size thread writes a line every SIZE_EVERY seconds, so a
    run killed at the deadline has its last line no more than one interval
    before it; two intervals allows for a late line. A run with no times
    (older ledgers) is never called a cut-off.
    """
    if first is None or last is None:
        return False
    return (last - first) >= float(deadline) - 2.0 * SIZE_EVERY


def _lines(path: Path) -> list:
    """Intention: every readable line of the ledger; a torn or foreign line is skipped, never fatal."""
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError:
        return []
    found = []
    for raw in text.splitlines():
        try:
            one = json.loads(raw)
        except ValueError:
            continue
        if isinstance(one, dict):
            found.append(one)
    return found


# Seconds a child's own start line may fall before its step's start as the
# journal reckons it. Intention: the step's start is worked out as its end
# minus its rounded seconds, so the child's first line can land a moment
# "early"; a few seconds covers that rounding, and no more, so a reused
# process id from an older run never falls inside the window.
JOIN_SLACK = 5.0


def run_of_receipt(path: Path, entry: dict) -> dict | None:
    """The picture child's own run for one journal entry, or None when it has none on the ledger.

    Intention (2026-10-22, BUILD_LOG 449; handoff of 22:55 and muse-378: "the
    join is half-built — field yes, reader no"): BUILD_LOG 444 put
    "child_pid" on every isolated entry; this is the reader that goes from
    that receipt to the child's real progress. A ledger mark is
    "<pid>-<start time>". A run belongs to the entry only when BOTH the pid
    matches AND the run's start time lies inside the entry's own window (its
    end minus its seconds, to its end) — Windows reuses process ids, so the
    pid alone could name an older, unrelated child. When two runs fit, the
    later one is taken (a child writes one start). What is returned is what
    the ledger says, nothing derived: the mark, the device, how it ended
    ("returned", "raised", or None for no end line — a cut-off or a crash),
    the number of size lines, and the last size line as written. If that
    last size has phase timing, timing_sample binds it to this receipt and
    explicitly marks it partial even when the child returned normally.
    """
    pid = entry.get("child_pid")
    end = _entry_end(entry)
    seconds = entry.get("seconds")
    if not isinstance(pid, int) or end is None or not isinstance(seconds, (int, float)):
        return None
    begin = end - float(seconds) - JOIN_SLACK
    runs: dict[str, dict] = {}
    for line in _lines(path):
        mark = str(line.get("mark") or "")
        if line.get("event") == "start" and _mark_fits(mark, pid, begin, end):
            runs[mark] = {"mark": mark, "device": line.get("device"), "how": None,
                          "sizes": 0, "last_size": None}
        elif mark in runs and line.get("event") == "end":
            runs[mark]["how"] = line.get("how")
        elif mark in runs and line.get("event") == "size":
            runs[mark]["sizes"] += 1
            runs[mark]["last_size"] = line
        elif (mark in runs and line.get("event") == "cascade_completed"
              and isinstance(line.get("cascade_id"), str) and line["cascade_id"]
              and line.get("partial") is False):
            runs[mark].setdefault("completed_cascade_events", {})[line["cascade_id"]] = line
    if not runs:
        return None
    run = runs[max(runs, key=lambda one: float(one.split("-", 1)[1]))]
    if "completed_cascade_events" in run:
        run["completed_cascade_events"] = list(run["completed_cascade_events"].values())
    sample = timing_sample_of_run(run, entry)
    if sample is not None:
        run["timing_sample"] = sample
    return run


def timing_sample_of_run(run: dict, entry: dict) -> dict | None:
    """Keep a sampled cascade tied to its child and receipt, never as a full-run total.

    Intention: even a returned child can have a last sample taken mid-cascade.
    Child completion, step outcome and timing coverage are different evidence.
    An older child without these fields has unknown timing, not zero seconds.
    """
    size = run.get("last_size") or {}
    timing = size.get("cascade_timing")
    if (size.get("mark") != run.get("mark") or not isinstance(timing, dict)
            or not isinstance(timing.get("cascade_id"), str) or not timing["cascade_id"]):
        return None
    return {"childmark": run["mark"], "cascade_id": timing["cascade_id"],
            "sampled_at": size.get("t"), "partial": True,
            "coverage": "last size sample of one cascade; not a completed cascade or full image total",
            "phase_scope": {"adapter_read": "whole read_looks call",
                            "tag_read": "whole seen_by_many batch, including grouping and projection",
                            "pair_strength": "whole concept strength call, including any lazy read"},
            "excludes": "unwrapped phases and separately synchronized CUDA kernel time",
            "child_end": run.get("how"), "step_outcome": entry.get("outcome"),
            "receipt": entry.get("receipt"), "timing": deepcopy(timing)}


def _mark_fits(mark: str, pid: int, begin: float, end: float) -> bool:
    """Intention: True when a mark names this pid and a start time inside [begin, end]; a foreign mark never fits."""
    head, _, when = mark.partition("-")
    try:
        return int(head) == pid and begin <= float(when) <= end
    except ValueError:
        return False


def _entry_end(entry: dict) -> float | None:
    """Intention: the entry's own end time as seconds since 1970 (its "ts"), or None when it has none readable."""
    from datetime import datetime
    try:
        return datetime.fromisoformat(str(entry.get("ts"))).timestamp()
    except (TypeError, ValueError):
        return None


def record_completed_cascade(home, observation: dict) -> None:
    """Retain a completed look's phase observation in the existing child stream.

    Intention: completion belongs to this cascade only, never the whole image.
    Standalone Eyes, foreign state folders and in-flight snapshots write nothing.
    """
    active = _CASCADE_OBSERVER
    timing = observation.get("cascade_timing")
    if (active is None or observation.get("kind") != "look" or not isinstance(timing, dict)
            or not isinstance(timing.get("cascade_id"), str) or not timing["cascade_id"]
            or "current_phase" not in timing or timing["current_phase"] is not None):
        return
    trial, mark, pid = active
    if os.getpid() != pid or home is None or Path(home).resolve() != trial.eye_home:
        return
    trial._write({"event": "cascade_completed", "mark": mark, "t": time.time(),
                  "cascade_id": timing["cascade_id"], "piece": observation.get("piece"),
                  "partial": False, "scope": "completed_cascade_wrapped_host_phases",
                  "coverage": "wrapped phases of this completed cascade only; not a full image total",
                  "timing": deepcopy(timing)})


class DeviceTrial:
    """The device choice for one picture child, and its start and end on the record."""

    def __init__(self, state, rng=None) -> None:
        """Intention: the ledger lives under the state folder; `rng` lets a test fix the draws."""
        self.path = ledger_path(state)
        self.eye_home = (Path(state) / "models" / "eye").resolve()
        self.rng = rng or random.Random()
        self.watch = None
        self._write_lock = threading.Lock()

    def choose(self) -> str:
        """Intention: the device with the higher draw from its own record; the card wins a tie (it is faster)."""
        record = DeviceRecord(self.path)
        draws = {one: record.draw(one, self.rng) for one in DEVICES}
        return max(DEVICES, key=lambda one: (draws[one], one == "cuda"))

    def apply(self, device: str) -> bool:
        """Carry out the choice in this process; True when it took effect.

        Intention: the processor is chosen by hiding the card before it is
        started. If the card is already started the choice cannot be carried
        out, and the record says so (honored false), so it is not counted.
        """
        if device != "cpu":
            return True
        if card_already_started():
            return False
        # Intention (2026-10-17, BUILD_LOG 306): "-1", never "". On Windows an
        # empty value DELETES the variable, so the card stayed visible: the
        # 06:14 "cpu" child crashed at 06:56 inside torch.cuda.empty_cache().
        os.environ["CUDA_VISIBLE_DEVICES"] = HIDE_ALL_CARDS
        # Intention: honored only when the card is really gone from this
        # process — checked, not assumed.
        return not card_visible()

    def begin(self, device: str, honored: bool) -> str:
        """Intention: the start line, written before the picture work; returns its mark."""
        mark = f"{os.getpid()}-{time.time():.3f}"
        self._write({"event": "start", "mark": mark, "device": device,
                     "honored": bool(honored), "t": time.time()})
        global _CASCADE_OBSERVER
        _CASCADE_OBSERVER = (self, mark, os.getpid())
        # Intention (BUILD_LOG 315): sizes on the record while the work runs.
        self.watch = SizeWatch(self._write, mark).start()
        return mark

    def end(self, mark: str, how: str) -> None:
        """Intention: the end line — "returned" or "raised"; a native crash never reaches here."""
        if self.watch is not None:
            self.watch.stop()
            self.watch = None
        global _CASCADE_OBSERVER
        if _CASCADE_OBSERVER is not None and _CASCADE_OBSERVER[:2] == (self, mark):
            _CASCADE_OBSERVER = None
        self._write({"event": "end", "mark": mark, "how": how, "t": time.time()})

    def _write(self, line: dict) -> None:
        """Intention: one line appended; a failed write never stops the picture work."""
        try:
            with self._write_lock:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with open(self.path, "a", encoding="utf-8") as handle:
                    handle.write(json.dumps(line) + "\n")
        except OSError as exc:
            noted("warp2/work/side/picture_device.py:DeviceTrial._write", exc)
