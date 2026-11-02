# WARP2/projects/behemoth_eye/eye/keeping.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/keeping.py
#  Used by   : eye/eye.py (Eye.save, Eye.load); eye/tests.
#  Uses      : eye/eye.py (Eye), eye/space_pair.py, eye/concepts.py,
#              eye/concept_scale.py (the picture scale and each concept's balance),
#              eye/actions.py, eye/hidden_finder.py, synthetic/converging.py
#              and eye/graduation.py (through the Eye), eye/relations/
#              (RelationBook), eye/hierarchy/ (Hierarchy), heads (Taken, Shape,
#              Metadata), pairs/pop_pair.py; torch; psutil (when there is one);
#              (stdlib) collections, ctypes, gc, hashlib, os, pathlib, time.
#  Description:
#    Saving an Eye and bringing it back exactly as it was: every pair (both
#    networks, their growth, their optimizers, their held-back examples,
#    their earned inverse share and set-aside readings), what each concept
#    is and who defined it, both activation layers, the master, both prime
#    spaces (what is settled, its evidence and who wrote where), the
#    dependencies, both sides' relations and hierarchies, both hidden finders' groups (unexplained places and
#    overlapping firing), the tokens each synthetic pair holds, what tokens
#    have agreed with, the graduation votes, the previous actions, and
#    everything growth keeps: settings, pair records, aliases, retired
#    pairs, held-back pieces, receipts, meta pairs, count patterns, needs
#    and the prime space's learned positions.
#    Each concept pair is kept in its own file (pairs/, beside the Eye) and
#    written only when it has learned since it was last written.
#    A pair is read back only when used, and pairs used longest ago leave the
#    card when it is over its own size (build log 319: make_room); off the
#    card, they leave memory when this process holds more than the machine's
#    own memory (build log 320: machine). What it let go, read back and
#    wrote on the way out is counted in ROOM (build log 321), so a picture
#    child's size lines carry it, with how often a release gave nothing back
#    and how much the others gave back (build log 322). A release that gave
#    nothing back runs the garbage collector once before giving up, and that
#    is counted too, with its time (build log 325).
#    An action's effect is code, not data, so it is not saved: it is given
#    back by asking for the action again (`need_action` with the effect),
#    which keeps the pair and everything it learned.
#  User intention (Andrew, 2026-09-19):
#    "Get everything in or place in detailed notes where it does not have a
#    part".
# ============================================================================
"""Saving and loading a whole Eye."""
from __future__ import annotations

import gc
import hashlib
import os
import time
from collections import deque
from pathlib import Path
import sys

import torch

_ADAPTIVE_SRC = Path(__file__).resolve().parents[2] / "adaptive_layers_by_attention" / "src"
if _ADAPTIVE_SRC.is_dir() and str(_ADAPTIVE_SRC) not in sys.path:
    sys.path.insert(0, str(_ADAPTIVE_SRC))

from ..pairs.pop_pair import PopPair
from ..pairs.fronts import VECTOR
from .actions import ActionPair
from .concepts import CONCEPT_INPUT, IS, IS_NOT, ConceptPair
from .heads import Metadata, Shape, Taken
from .hidden_finder import Group
from .hierarchy import Hierarchy
from .relations import RelationBook
from .relations.link import Link
from .tasks import Tasks
from .token_concepts import TokenConcepts
from .space_pair import SpacePair

# Intention: the shape of a saved Eye. A file of another shape is refused,
# never half-read.
KEPT_FORM = "behemoth eye 4"

# Intention: the earlier form this one can still read — everything it lacks
# (tokens held by synthetic pairs, overlapping-firing groups, convergence,
# graduation votes) starts empty, as it would in a new Eye.
READABLE_FORMS = ("behemoth eye 2", "behemoth eye 3", KEPT_FORM)


def _space_pair_kept(pair: SpacePair) -> dict:
    """Intention: a vector-answering pair as plain data."""
    return {"name": pair.name, "width": pair.width, "pair": pair.pair.kept()}


def _space_pair_back(kept: dict, device: str) -> SpacePair:
    """Intention: the same vector-answering pair, back with everything it learned."""
    pair = SpacePair.__new__(SpacePair)
    pair.name, pair.width = kept["name"], int(kept["width"])
    pair.pair = PopPair.restore(kept["pair"], device)
    return pair


def _prime_kept(space) -> dict:
    """Intention: what is settled in a prime space, its evidence, who wrote where, and the learned positions."""
    return {"slots": space.slots, "settled": space.settled.clone(), "mass": space.mass,
            "writers": {k: v.clone() for k, v in space.writers.items()},
            "learned": {k: v.clone() for k, v in space.learned.items()}}


def _prime_back(space, kept: dict) -> None:
    """Intention: a prime space of the same size given back what it had settled."""
    if int(kept["slots"]) != space.slots:
        raise ValueError("a prime space's size is fixed when the Eye is made")
    space.settled, space.mass = kept["settled"].clone(), float(kept["mass"])
    space.writers = {k: v.clone() for k, v in kept["writers"].items()}
    space.learned = {k: v.clone() for k, v in kept["learned"].items()}


def _piece_kept(taken) -> dict:
    """Intention: a held-back piece as plain data — its modality, shape, data and record."""
    return {"modality": taken.modality, "space": taken.shape.space, "timed": taken.shape.timed,
            "detail": list(taken.shape.detail), "data": taken.data.copy(),
            "metadata": taken.metadata.as_dict()}


def _piece_back(kept: dict):
    """Intention: the same piece back."""
    return Taken(kept["modality"], Shape(int(kept["space"]), bool(kept["timed"]),
                                         tuple(kept.get("detail", ()))),
                 kept["data"], Metadata.from_dict(kept["metadata"]))


def _finder_kept(finder) -> dict:
    """Intention: a hidden finder's usual likeness, its spread and the groups it is watching."""
    return {"usual": finder.usual, "spread": finder.spread, "pieces_seen": list(finder.pieces_seen),
            "usual_pieces": finder.usual_pieces,
            "groups": [{"mean": g.mean.clone(), "count": g.count,
                        "members": {p: [m.clone() for m in ms] for p, ms in g.members.items()},
                        "notes": {p: list(ns) for p, ns in g.notes.items()}}
                       for g in finder.groups]}


def _finder_back(finder, kept: dict) -> None:
    """Intention: a hidden finder given back exactly what it was watching."""
    finder.usual, finder.spread = kept["usual"], float(kept["spread"])
    finder.pieces_seen = list(kept["pieces_seen"])
    finder.usual_pieces = int(kept.get("usual_pieces", len(finder.pieces_seen)))
    finder.groups = [Group(g["mean"], int(g["count"]), {p: list(ms) for p, ms in g["members"].items()},
                           {p: list(ns) for p, ns in g.get("notes", {}).items()})
                     for g in kept["groups"]]


def kept(eye, apart: bool = False) -> dict:
    """Intention: the whole Eye as plain data and tensors, ready for `torch.save`; with `apart`, each concept pair is named by its own file instead of held inline (`save`)."""
    return {
        "form": KEPT_FORM,
        "slots": eye.prime.slots,
        "pieces": eye.pieces,
        "history": list(eye.history),
        "adapters": {k: _space_pair_kept(p) for k, p in eye.adapters.pairs.items()},
        # Intention: THE BIG PARTS THAT SELDOM CHANGE GET THEIR OWN FILES
        # (#128). The master and the two activation layers are most of
        # eye.pt — 212 MB rewritten every turn whether or not they had
        # learned, measured at 75 to 80 seconds a save on the live Eye. Held
        # apart, each is written only when it has learned.
        "master": {"apart_file": APART["master"]} if apart else _space_pair_kept(eye.master),
        "concepts": {name: {"kind": c.kind, "definition": c.definition, "defined_by": c.defined_by,
                            "found_in": list(c.found_in), "pattern": list(c.pattern),
                            "signature": dict(c.signature), "holds": dict(c.holds), "near": dict(c.near), "born": c.born,
                            "scaled": c.scale is not None, "balance": c.balance.kept() if c.balance is not None else None,
                            **({"pair_file": pair_file(name)} if apart else {"pair": c.pair.kept()})}
                     for name, c in eye.concepts.pairs.items()},
        "hidden_made": eye.concepts.hidden_made,
        "synthetic_made": eye.concepts.synthetic_made,
        "picture_scale": eye.concepts.picture_scale.kept(),
        "actions": {name: {"choices": list(a.choices), "pair": a.pair.kept()}
                    for name, a in eye.actions.pairs.items()},
        "concept_activation": _layer_kept(eye.concept_activation, "concept_activation", apart),
        "action_activation": _layer_kept(eye.action_activation, "action_activation", apart),
        "prime": _prime_kept(eye.prime),
        "action_prime": _prime_kept(eye.action_prime),
        "concept_dependencies": [[a, b, w] for (a, b), w in eye.concept_dependencies.weights.items()],
        "action_dependencies": [[a, b, w] for (a, b), w in eye.action_dependencies.weights.items()],
        # Intention: what the Eye has — its relations — and the hierarchy
        # that arose from them, both sides (relations/, hierarchy/).
        "concept_relations": eye.concept_relations.kept(),
        "action_relations": eye.action_relations.kept(),
        "concept_hierarchy": eye.concept_hierarchy.kept(),
        "action_hierarchy": eye.action_hierarchy.kept(),
        "concept_link": eye.concept_link.kept(),
        "action_link": eye.action_link.kept(),
        "token_concepts": eye.token_concepts.kept(),
        "tasks": eye.tasks.kept(),
        "settings": dict(eye.settings),
        # Intention (BUILD_LOG 891): the order each cycle learned (eye/loops.py OrderBook).
        "loop_order": {"concepts": eye.concept_cycle.order.kept(), "actions": eye.action_cycle.order.kept()},
        "knowledge": dict(eye.knowledge),
        "stats": {k: dict(v) for k, v in eye.stats.items()},
        "together": [[a, b, n] for (a, b), n in eye.together.items()],
        "aliases": dict(eye.aliases),
        "taught": dict(eye.taught),
        "held": {name: [[_piece_kept(t), bool(i)] for t, i in pieces] for name, pieces in eye.held.items()},
        "retired": sorted(eye.concept_activation.retired),
        "receipts": list(eye.growth.receipts),
        "meta": {s: p.kept() for s, p in eye.meta.pairs.items()},
        "counts": {"made": [list(m) for m in eye.counts.made],
                   "pieces_seen": list(eye.counts.pieces_seen),
                   "watching": [[list(shape), {p: [x.clone() for x in xs] for p, xs in by.items()}]
                                for shape, by in eye.counts.watching.items()]},
        "needs": eye.needs.kept(),
        "finder": _finder_kept(eye.finder),
        "overlaps": _finder_kept(eye.overlaps),
        "convergence": eye.convergence.kept(),
        "token_pieces": {t: _piece_kept(p) for t, p in eye.token_pieces.items()},
        "untrained": sorted(eye.untrained),
        # Intention: what each holder's training has bought — its gain a
        # second and what each amount of made data bought (#121).
        "paces": {name: dict(row) for name, row in eye.paces.items()},
        "graduation": eye.graduation.kept(),
    }


def where_to_load(device: str = "") -> str:
    """Intention: deserialize mixed model/metadata checkpoints on CPU.

    PopNet.restore moves network parameters and optimizer state to the
    requested training device. Prime-space vectors, held examples and
    set-aside readings are CPU data, including when training uses CUDA.
    Mapping the entire checkpoint to CUDA silently moves this metadata too.
    """
    return "cpu"



def restored(saved: dict, device: str = "", folder=None):
    """Intention: an Eye built fresh at the saved size, then every part given back; concept pairs kept apart are read from `folder`."""
    from .eye import HELD_PIECES, Eye
    if saved.get("form") not in READABLE_FORMS:
        raise ValueError(f"not a saved Eye of a form this reads: {READABLE_FORMS}")
    eye = Eye(slots=int(saved["slots"]), device=device)
    eye.pieces, eye.history = int(saved["pieces"]), list(saved["history"])
    eye.adapters.pairs = {k: _space_pair_back(v, device) for k, v in saved["adapters"].items()}
    eye.master = _space_pair_back(_whole(saved["master"], device, folder), device)
    for name, c in saved["concepts"].items():
        loader = None
        if "pair" in c:
            pair = PopPair.restore(c["pair"], device)
            loader = None
        else:
            pair = None
            pair_path = Path(folder) / c["pair_file"]
        made = ConceptPair(name, c["kind"], pair,
                           c["definition"], c["defined_by"], list(c["found_in"]),
                           tuple(c["pattern"]), dict(c.get("signature", {})),
                           dict(c.get("holds", {})), dict(c.get("near", {})),
                           int(c.get("born", 0)), _pair_loader=loader)
        if "pair" not in c:
            made._pair_loader = _lazy(eye, Path(folder), name, made, device)
        eye.concepts.pairs[name] = made
    # Intention (build log 243): the shared picture scale back, and each
    # picture concept reading through it again, with its balance.
    from .concept_scale import Balance, Scale
    eye.concepts.picture_scale = Scale.restore(saved.get("picture_scale")) or Scale()
    for name, c in saved["concepts"].items():
        if c.get("scaled"):
            eye.concepts.pairs[name].scale = eye.concepts.picture_scale
        eye.concepts.pairs[name].balance = Balance.restore(c.get("balance"))
    eye.concepts.hidden_made = int(saved["hidden_made"])
    eye.concepts.synthetic_made = int(saved.get("synthetic_made", 0))
    for name, a in saved["actions"].items():
        eye.actions.pairs[name] = ActionPair(name, list(a["choices"]), PopPair.restore(a["pair"], device))
    for layer, key in ((eye.concept_activation, "concept_activation"),
                       (eye.action_activation, "action_activation")):
        whole = _whole(saved[key], device, folder)
        if whole is not None:
            layer.pair = PopPair.restore(whole, device)
    _prime_back(eye.prime, saved["prime"])
    if "action_prime" in saved and eye.action_prime is not eye.prime:
        _prime_back(eye.action_prime, saved["action_prime"])
    eye.action_prime = eye.prime
    eye.concept_dependencies.weights = {(a, b): float(w) for a, b, w in saved["concept_dependencies"]}
    eye.action_dependencies.weights = {(a, b): float(w) for a, b, w in saved["action_dependencies"]}
    # Intention: an Eye saved before it had relations starts them empty and
    # grows them from its next cascades.
    eye.concept_relations = RelationBook.restore(saved.get("concept_relations"), device)
    eye.action_relations = RelationBook.restore(saved.get("action_relations"), device)
    eye.concept_hierarchy = Hierarchy.restore(saved.get("concept_hierarchy"), "concepts")
    eye.action_hierarchy = Hierarchy.restore(saved.get("action_hierarchy"), "actions")
    eye.concept_link = Link.restore(saved.get("concept_link"))
    eye.action_link = Link.restore(saved.get("action_link"))
    eye.token_concepts = TokenConcepts.restore(saved.get("token_concepts"))
    eye.tasks = Tasks.restore(saved.get("tasks"), device)
    eye.settings.clear()
    eye.settings.update(saved["settings"])
    from .loops import OrderBook
    orders = dict(saved.get("loop_order") or {})
    eye.concept_cycle.order = OrderBook(orders.get("concepts"))
    eye.action_cycle.order = OrderBook(orders.get("actions"))
    # Intention: a setting added since the Eye was saved starts where a new
    # Eye's does.
    from .eye import SETTINGS
    for name, value in SETTINGS.items():
        eye.settings.setdefault(name, value)
    # Intention: a frozen Eye comes back frozen (Eye.freeze_small).
    if float(eye.settings.get("small_frozen", 0.0)) > 0.0:
        eye.freeze_small(True)
    eye.stats = {k: dict(v) for k, v in saved["stats"].items()}
    eye.knowledge = dict(saved.get("knowledge", {}))
    eye.together = {(a, b): int(n) for a, b, n in saved["together"]}
    eye.aliases = dict(saved["aliases"])
    eye.taught = dict(saved["taught"])
    eye.held = {name: deque(((_piece_back(t), bool(i)) for t, i in pieces), maxlen=HELD_PIECES)
                for name, pieces in saved["held"].items()}
    eye.concept_activation.retired = set(saved["retired"])
    eye.growth.receipts = list(saved["receipts"])
    for setting, pair in saved["meta"].items():
        eye.meta.pairs[setting] = PopPair.restore(pair, device)
    counts = saved["counts"]
    eye.counts.made = {tuple(m) for m in counts["made"]}
    eye.counts.pieces_seen = list(counts["pieces_seen"])
    eye.counts.watching = {tuple(shape): {p: list(xs) for p, xs in by.items()}
                           for shape, by in counts["watching"]}
    eye.needs.restore(saved["needs"])
    _finder_back(eye.finder, saved["finder"])
    if "overlaps" in saved:
        _finder_back(eye.overlaps, saved["overlaps"])
    eye.convergence.restore(saved.get("convergence", {}))
    eye.token_pieces = {t: _piece_back(p) for t, p in saved.get("token_pieces", {}).items()}
    eye.untrained = set(saved.get("untrained", []))
    eye.paces = {name: dict(row) for name, row in saved.get("paces", {}).items()}
    eye.graduation.restore(saved.get("graduation", {}))
    eye.rewired()
    return eye


# Intention: the folder, beside the saved Eye, each concept pair is kept in.
PAIRS = "pairs"

# Intention (2026-10-17, build log 321; Muse, muse-31: "worth logging
# evictions per hour next to crash times"): what this process's room-making
# has done since it started — pairs let go, pairs read back from their files,
# and pairs written on the way out because they had learned. Only counted
# here; a picture child's size line reads it each minute, so the counts are
# on the record before any crash.
ROOM = {"let_go": 0, "read_back": 0, "written_on_leaving": 0,
        # Intention (2026-10-17, build log 322): whether letting a pair go
        # actually gave memory back. 321's lines showed a picture child at
        # 17.5 -> 20.2 GB private while 1,136 pairs were let go; make_room
        # stops after a release that did not lower what is held, so these say
        # how often that happened and how much the releases that did lower it
        # gave back, in KB (a pair can be under a megabyte).
        "no_drop": 0, "freed_kb": 0,
        # Intention (2026-10-18, build log 325): 322's lines showed about 7 of
        # every 10 releases gave nothing back (905 of 1,303 in child 12688).
        # A pair made new in the sitting sits in a reference cycle and waits
        # for the garbage collector, so a release that gave nothing back runs
        # it once and measures again. collected counts those runs, collect_ms
        # their time (what this costs per pair), collected_kb what they gave.
        "collected": 0, "collect_ms": 0, "collected_kb": 0}


def _lazy(eye, folder: Path, name: str, concept, device: str):
    """A concept pair's deferred load: room is made on the card first, then the pair is read from its file.

    Intention (2026-10-17, build log 319): a pair read back stayed on the card
    for the rest of the sitting, so one sitting of Eye turns brought back
    every pair it touched (2,084 pairs, 10 GB on disk) until train_eye ran
    out of card memory with 13.91 GiB held on an 8 GiB card — the rest spilt
    into the machine's memory. Before a pair is read, pairs used longest ago
    leave the card (make_room) while the card is over its own size.
    """
    path = folder / pair_file(name)

    def load():
        make_room(eye, folder, device)  # Intention: on the card or off it (build log 320: room).
        if path.is_file():
            ROOM["read_back"] += 1  # Intention: counted (build log 321).
            return PopPair.restore(
                torch.load(path, weights_only=False, map_location=where_to_load(device)), device)
        return PopPair(f"{concept.kind}:{concept.name}", [IS, IS_NOT], VECTOR,
                       device, width=CONCEPT_INPUT)
    return load


def card(device: str):
    """How much the card holds now and how big it is, in bytes, or None off the card.

    Intention (build log 319): the card's own size is the line — no number is
    set here. torch's own counter of what it holds is read; it never starts a
    card that is not already in use.
    """
    if not str(device).startswith("cuda") or not torch.cuda.is_available():
        return None
    try:
        index = torch.device(device).index
        index = torch.cuda.current_device() if index is None else index
        return torch.cuda.memory_allocated(index), torch.cuda.get_device_properties(index).total_memory
    except Exception:
        return None


def _private_bytes():
    """This process's own private memory in bytes, or None when the platform cannot say.

    Intention (build log 320): private memory is what the process holds for
    itself, kept in RAM or in the page file — the processor-side match of
    what torch holds on a card.
    """
    try:
        import psutil
        info = psutil.Process().memory_info()
        return int(getattr(info, "private", 0) or info.rss)
    except Exception:
        pass
    try:
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            """Intention: the Windows record K32GetProcessMemoryInfo fills in, field by field."""
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                        ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t),
                        ("PrivateUsage", ctypes.c_size_t)]
        counters = Counters()
        counters.cb = ctypes.sizeof(Counters)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        kernel32.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        kernel32.K32GetProcessMemoryInfo.restype = wintypes.BOOL
        if kernel32.K32GetProcessMemoryInfo(kernel32.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
            return int(counters.PrivateUsage)
    except Exception:
        pass
    try:
        with open("/proc/self/statm") as statm:
            return int(statm.read().split()[1]) * os.sysconf("SC_PAGE_SIZE")
    except Exception:
        return None


def _machine_bytes():
    """The machine's own physical memory in bytes, or None when the platform cannot say.

    Intention (build log 320): the machine's size is the line, as the card's
    own size is on the card — no number is set here.
    """
    try:
        import psutil
        return int(psutil.virtual_memory().total)
    except Exception:
        pass
    try:
        import ctypes

        class Status(ctypes.Structure):
            """Intention: the Windows MEMORYSTATUSEX layout, so GlobalMemoryStatusEx can say the machine's size."""
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
        status = Status()
        status.dwLength = ctypes.sizeof(Status)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return int(status.ullTotalPhys)
    except Exception:
        pass
    try:
        return int(os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE"))
    except Exception:
        return None


def machine(device: str):
    """How much this process holds and how big the machine's memory is, in bytes, or None on a card.

    Intention (2026-10-17, build log 320): a picture child on the processor
    grew from 1.6 GB to 24 GB private on a 16 GB machine in 40 minutes,
    reading Eye pairs back (pop_net restore) that never left; picture
    children have died natively under low memory. The card's rule (319)
    held only on the card. Off it, the same rule: while the process holds
    more than the machine's own memory, the pair used longest ago leaves.
    """
    if str(device).startswith("cuda"):
        return None
    held, size = _private_bytes(), _machine_bytes()
    if held is None or not size:
        return None
    return held, size


def room(device: str):
    """What is held against its own size where the pairs live: the card on a card, the machine off it.

    Intention (build log 320): one measure for make_room, so a pair leaves a
    full card and a full machine by the same rule.
    """
    held = card(device)
    return held if held is not None else machine(device)


def release(eye, folder: Path, name: str, device: str) -> None:
    """One concept pair off the card: written to its file when it learned since, then read back only when next used.

    Intention (build log 319): nothing it learned is lost — a pair that
    changed since it was last written is written first, exactly as a save
    writes it, and the Eye's record of what was written says so; the next
    use reads it back from that file.
    """
    concept = eye.concepts.pairs[name]
    pair = concept.peek_pair()
    if pair is None:
        return
    written = getattr(eye, "written", None)
    if written is None:
        written = eye.written = {}
    target = Path(folder) / pair_file(name)
    now = _fingerprint(pair)
    if written.get(name) != now or not target.is_file():
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(target.name + ".tmp")
        torch.save(pair.kept(), temporary)
        os.replace(temporary, target)
        written[name] = now
        ROOM["written_on_leaving"] += 1  # Intention: counted (build log 321).
    object.__setattr__(concept, "pair", None)
    object.__setattr__(concept, "_pair_loader", _lazy(eye, Path(folder), name, concept, device))


def make_room(eye, folder: Path, device: str, measure=None) -> list:
    """While the card (or, off it, the machine) holds more than its own size, the pair used longest ago leaves; the names let go.

    Intention (build log 319): a pair in use now was marked last
    (ConceptPair._used), so it is the last to go. It stops when the card is
    back within its size, when nothing more is on it, or when letting a pair
    go did not lower what the card holds (something else still holds it) —
    so it never empties the card for nothing. Off the card the measure is
    the machine (build log 320: room).
    """
    if measure is None:
        measure = room
        if str(device).startswith("cuda"):
            # CUDA allocations can spill into host memory on Windows. A card
            # below its own capacity does not mean the host still has room.
            host, gpu = machine("cpu"), card(device)
            if (host is not None and host[0] > host[1]
                    and (gpu is None or host[0] / host[1] > gpu[0] / gpu[1])):
                # Keep the same measure throughout this release pass, so the
                # before/after byte counts cannot switch between host and GPU.
                measure = lambda _device: machine("cpu")
    gone: list = []
    held = measure(device)
    while held is not None and held[0] > held[1]:
        resident = [(object.__getattribute__(c, "_used"), n) for n, c in eye.concepts.pairs.items()
                    if c.peek_pair() is not None]
        if not resident:
            break
        name = min(resident)[1]
        release(eye, folder, name, device)
        gone.append(name)
        ROOM["let_go"] += 1  # Intention: counted (build log 321).
        after = measure(device)
        if after is not None and after[0] >= held[0]:
            after = _collected(measure, device, after)
        if after is None or after[0] >= held[0]:
            ROOM["no_drop"] += 1  # Intention: a release that gave nothing back (build log 322).
            break
        ROOM["freed_kb"] += (held[0] - after[0]) // 1024  # Intention: what it gave back (build log 322).
        held = after
    if gone and str(device).startswith("cuda") and torch.cuda.is_available():
        torch.cuda.empty_cache()
    return gone


def _collected(measure, device: str, before):
    """Runs the garbage collector once and measures again; the new reading.

    Intention (2026-10-18, build log 325): a released pair still caught in a
    reference cycle is freed only when the collector runs; without this,
    make_room stopped at such a release and the process stayed over the
    machine's size. Its count, time and what it gave back go into ROOM, so
    the size lines say whether it helps and what it costs.
    """
    started = time.perf_counter()
    gc.collect()
    ROOM["collected"] += 1
    ROOM["collect_ms"] += int((time.perf_counter() - started) * 1000)
    after = measure(device)
    if after is not None and after[0] < before[0]:
        ROOM["collected_kb"] += (before[0] - after[0]) // 1024
    return after


def pair_file(name: str) -> str:
    """Intention: a concept pair's own file name — from its name, the same every time, safe on any disk."""
    return hashlib.sha256(str(name).encode("utf-8")).hexdigest()[:24] + ".pt"


def _fingerprint(pair) -> tuple:
    """Intention: save after learning or helper resets; skip unchanged pairs. Not an identity proof."""
    return (pair.normal.batches, pair.inverse.batches, pair.seen, tuple(pair.classes), len(pair.set_aside),
            getattr(pair.normal, "checkpoint_revision", 0),
            getattr(pair.inverse, "checkpoint_revision", 0))


# Intention: the parts held in their own files beside eye.pt, by the name
# each is kept under (#128).
APART = {"master": "master.pt",
         "concept_activation": "concept_activation.pt",
         "action_activation": "action_activation.pt"}


def _layer_kept(layer, key: str, apart: bool):
    """Intention: an activation layer's pair — inline, by file, or nothing at all when it has none."""
    if layer.pair is None:
        return None
    return {"apart_file": APART[key]} if apart else layer.pair.kept()


def _whole(kept, device: str, folder):
    """Intention: a part read back — from beside eye.pt when it was held apart, or from inside it."""
    if isinstance(kept, dict) and "apart_file" in kept:
        return torch.load(Path(folder) / kept["apart_file"], weights_only=False,
                          map_location=where_to_load(device))
    return kept


def _apart(eye) -> dict:
    """Intention: the parts written beside eye.pt, and what each is when it has learned."""
    parts = {"master": (eye.master.pair, lambda: _space_pair_kept(eye.master))}
    for key, layer in (("concept_activation", eye.concept_activation),
                       ("action_activation", eye.action_activation)):
        if layer.pair is not None:
            parts[key] = (layer.pair, lambda p=layer.pair: p.kept())
    return parts


# Intention (the dehydration rule: an original is never deleted unverified):
# a pair that retired or merged away leaves its file here, not deleted.
RETIRED = "pairs_retired"


def put_away(leftover: Path, into: Path) -> None:
    """Intention: a pair file no pair names any more, moved aside with the time it went; a file that will not move stays."""
    try:
        into.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%dT%H%M%S", time.gmtime())
        os.replace(leftover, into / f"{leftover.stem}.{stamp}{leftover.suffix}")
    except OSError:
        pass


def save(eye, path) -> None:
    """The whole Eye: its own file, and each concept pair in its own file beside it.

    Intention: a pair is written only when it has learned since it was last
    written; a pair file no concept names any more is taken away. Measured
    2026-09-20: every pair is 4 to 8 MB, and writing all of them every turn
    was most of the time of a save. Each pair file is written whole under a
    temporary name and moved into place.
    """
    path = Path(path)
    folder = path.parent / PAIRS
    folder.mkdir(parents=True, exist_ok=True)
    written = getattr(eye, "written", {})
    for name, c in eye.concepts.pairs.items():
        target = folder / pair_file(name)
        pair = c.peek_pair()
        # An untouched lazy model keeps its existing checkpoint byte-for-byte,
        # or stays an absent (never-used) part. Saving the Eye must not wake it.
        if pair is None:
            continue
        now = _fingerprint(pair)
        if written.get(name) != now or not target.is_file():
            temporary = target.with_name(target.name + ".tmp")
            torch.save(pair.kept(), temporary)
            os.replace(temporary, target)
            written[name] = now
    # Intention: the master and the activation layers, each written only when
    # it has learned since it was last written (#128).
    for key, (pair, as_data) in _apart(eye).items():
        target = folder / APART[key]
        now = _fingerprint(pair)
        if written.get(key) != now or not target.is_file():
            temporary = target.with_name(target.name + ".tmp")
            torch.save(as_data(), temporary)
            os.replace(temporary, target)
            written[key] = now
    named = {pair_file(n) for n in eye.concepts.pairs} | set(APART.values())
    for leftover in folder.glob("*.pt"):
        if leftover.name not in named:
            # Intention: A FILE THAT WILL NOT GO IS NOT WORTH LOSING THE SAVE
            # OVER (#128). Tidying up belongs to saving, but it is the least
            # of what saving is for; one locked or read-only leftover used to
            # raise here and the Eye's whole turn was lost with it.
            put_away(leftover, path.parent / RETIRED)
    eye.written = {n: f for n, f in written.items()
                   if n in eye.concepts.pairs or n in APART}
    torch.save(kept(eye, apart=True), str(path))


def save_pairs(eye, path, names) -> list:
    """Intention (BUILD_LOG 816): only the named concepts' pair files written now, beside the Eye's file at `path`, the
    way `save` writes each (whole, under a temporary name, then moved in) — for lessons that change only these pairs
    and must not wait for a paced save of the whole Eye."""
    folder = Path(path).parent / PAIRS
    folder.mkdir(parents=True, exist_ok=True)
    written = getattr(eye, "written", {})
    done = []
    for name in names:
        concept = eye.concepts.pairs.get(name)
        pair = concept.peek_pair() if concept is not None else None
        if pair is None:
            continue
        target = folder / pair_file(name)
        temporary = target.with_name(target.name + ".tmp")
        torch.save(pair.kept(), temporary)
        os.replace(temporary, target)
        written[name] = _fingerprint(pair)
        done.append(name)
    eye.written = written
    return done


def load(path, device: str = ""):
    """Intention: the whole Eye back from its file and its pairs' files (an Eye saved whole in one file is read too)."""
    path = Path(path)
    eye = restored(torch.load(str(path), weights_only=False, map_location=where_to_load(device)),
                   device, path.parent / PAIRS)
    # The pair files are the authoritative saved copies.  Unknown baselines
    # make a resident (and potentially trained) pair get written once; lazy
    # pairs remain untouched and need no restore merely to establish a hash.
    eye.written = {n: None for n in eye.concepts.pairs}
    return eye
