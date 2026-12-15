# WARP3/projects/behemoth_eye/eye/relations/book.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/relations/book.py
#  Used by   : eye/eye.py (Eye.concept_relations, Eye.action_relations —
#              fed by both cascades, read when a part is used alone),
#              eye/concept_cycle.py and eye/action_cycle.py (what fired how
#              strongly, together), eye/hierarchy/ (the tree is built from
#              it), eye/keeping.py, warp2/app/pages/eye_tree.py (through the
#              kept Eye), eye/tests/test_relations.py.
#  Uses      : eye/relations/{gram,four_way,order,mixes,pair_table}.py; torch.
#  Description:
#    WHAT THE EYE HAS: every relation between every two of its names, kept
#    and reaffirmed as it goes. Every set of looks the cascades read is
#    written into it (`saw`): the pairs that were active and how strongly
#    each answered on each look. Every fifth set is held back — written into
#    a second set of sums — so a split or a mix is proven on looks it never
#    learned from (the same "every fifth" each pair holds back).
#    WHAT IS THERE vs WHAT IT HAS: before a set is written in, its own
#    relations are read and compared with the kept ones on the same names,
#    weighted by how much each kept relation rests on. That difference is
#    the set's `gap`: 0, the Eye already knew this; 1, it is all new. The
#    kept relations then take the set in, so a relation that keeps being
#    seen is reaffirmed and one that is contradicted moves. The gap is also
#    what the piece is worth to training (Eye.see gives it back).
#    Reading: `table` (every relation, recomputed only when something new
#    was written - held for the pairs that have sums, each kind a PairTable,
#    BUILD_LOG 2931), `relation(a, b)`, `related(name)` (the relations that
#    stand, strongest first), `mix(name)` (a proven weighted mix),
#    `mix_each()` (every name's mix; all mixes share one read of the sums
#    until something new is written) and
#    `order` (which loads first). And for combinations of models:
#    `combined(a, b)` (how one combination goes with another) and
#    `with_combination(c)` (every name against one combination); `mix`
#    takes a combination as its target too.
#    `strongest(names, others)` reads, for each other name, its strongest
#    relation to any of the names, from one read of the table (2026-11-08,
#    BUILD_LOG 1465: asked pair by pair, with the whole load-order table
#    worked out again for every pair, it held the runner 90 minutes in
#    try_eye_on_tasks).
#    BUILD_LOG 2946 (muse-3766): a name dropped for answering not-a-number is
#    counted in the gap record (`dropped_nan`), apart from the partial.
#  User intention (Andrew, 2026-09-25): "It needs to be able to represent
#    the logic of what is there with the logic of what it has and learn and
#    reaffirm that through the training of the master then individual thing
#    cycle."
# ============================================================================
"""Every relation between every two of the Eye's names — kept, reaffirmed, and compared with what is there now."""
from __future__ import annotations

import torch

from .four_way import pair_readings, readings
from .gram import Gram
from .mixes import Readings, between, combined_corr, mix, opposite_of
from .order import Order
from .pair_table import block_of

# Intention: every fifth set of looks is held back for proving — the same
# rule the Eye's pairs use for their own examples (eye.py HOLD_EVERY).
HOLD_EVERY = 5


class RelationBook:
    """The relations one side of the Eye has, and how steady they are."""

    def __init__(self, device: str = "") -> None:
        """Intention: two sets of sums (learned from, held back), the load order, and the running gap."""
        self.device = str(device) or "cpu"
        self.train = Gram(self.device)
        self.held = Gram(self.device)
        # Intention: THE MODELS' OWN ANSWERS, apart from the activation
        # layer's. The layer's answers for names it has not learned move all
        # together (measured on the real Eye, 2026-09-26: 687 real concepts
        # read exactly alike through it); whether two MODELS are one concept
        # held twice is read from what the models themselves answered.
        self.own = Gram(self.device)
        self.order = Order(self.device)
        self.sets = 0
        # Intention (BUILD_LOG 2940; muse-3748/3749 "never met is not zero"): `mean` is over the sets whose gap was
        # measured; a set with nothing kept to compare it with is counted in `not_measured`, never as a gap of 0.
        self.gaps = {"sets": 0, "mean": 0.0, "measured": 0, "not_measured": 0}
        # Intention (BUILD_LOG 2948; muse-3769 "the record should say it on its face"): the gap set from which the
        # three dropped-not-a-number counts (dropped_nan, dropped_nan_sets, dropped_nan_whole_sets) are counted. A new
        # book counts from set 0; a book kept before the counting began gets the set count at its restore.
        self.gaps["dropped_nan_counted_from_set"] = 0
        self._table = None
        # Intention (2026-11-09): one read of both sets of sums for every mix
        # asked until something new is written (mixes.Readings).
        self._read = None
        # Intention (BUILD_LOG 2296; Andrew 2026-11-26 21:36: memory "adaptive moment to moment"): the table and the
        # readings are worked out from the sums and can be worked out again - 86 MB to 171 MB each at 4,700
        # concepts, dozens in an open Eye (measured). The warp's room is told of them, so they are let go the
        # moment memory is short. The Eye stays whole on its own: with no warp beside it, nothing is told.
        try:
            from warp2.room.lets_go import HOLDINGS
            HOLDINGS.hold(self, RelationBook.worked_out_bytes, RelationBook.let_go_worked_out, "relation tables")
        except ImportError:
            pass

    def saw(self, strengths: dict, weight: float = 1.0, own: bool = False) -> float:
        """One set of looks: each active name's strength on each look. Its gap to what the Eye has, 0..1.

        Intention: THERE, THEN HAD — the gap is read before the set is
        taken in, so it says how new this was; then the set is taken in.
        A single name alone says nothing about relations and is still
        counted (its own spread is part of every correlation). `own` marks
        a set of the models' own answers (not the activation layer's): it is
        kept apart as well, for telling models that are one concept apart.
        """
        names = [str(n) for n in strengths]
        if not names:
            return 0.0
        rows = torch.stack([torch.as_tensor(strengths[n], dtype=torch.float32).reshape(-1).to(self.device)
                            for n in names])
        # Intention (2026-11-09): a name that answered not-a-number says
        # nothing in this set — left out of the gap and of every set of sums.
        finite = torch.isfinite(rows).all(dim=1)
        if not bool(finite.all()):
            self._count_dropped(len(names) - int(finite.sum()), whole=not bool(finite.any()))
            names = [n for n, ok in zip(names, finite.tolist()) if ok]
            rows = rows[finite]
            if not names:
                return 0.0
        gap = self.measured_gap(names, rows)
        part = self.part_met(names, rows)
        self.sets += 1
        into = self.held if self.sets % HOLD_EVERY == 0 else self.train
        into.add(names, rows, weight)
        if own:
            self.own.add(names, rows, weight)
        self._table = None
        self._read = None
        self._count_gap(gap, part)
        return 0.0 if gap is None else gap

    def saw_many(self, sets: list, weight: float = 1.0, own: bool = False) -> list:
        """Many sets of looks at once - one cascade's cycles - each counted as `saw` counts it; (gap, looks) for
        each run of sets that had the same names. The gap is None for a run that could not be measured (BUILD_LOG
        2941; muse-3760 "same rule one level up"), so a caller that weighs runs together leaves it out, never as 0.

        Intention (BUILD_LOG 2880): ONE WRITE FOR A RUN OF SETS, NOT ONE A SET. Every cycle's set names every pair
        the Eye has (about 7,000 now), and each `saw` read and wrote sums as wide as the names squared - four tables
        of 49 million numbers - once a cycle. Measured 2026-12-11: a 3-D lesson's one look spent 10 of its minutes
        there, one cycle at a time. Sets that follow each other with the same names are put in together, one look a
        set: the sums are the same sums (a sum over looks is the sum of the sums of each look); each set still goes to
        the held-back sums or the learned-from ones by its own number (every HOLD_EVERY-th held back); the gap is read
        once for the run, as the gap of all its looks, and counted once for each set in it.
        """
        runs = []
        for one in sets:
            names = [str(n) for n in one]
            if not names:
                continue
            rows = torch.stack([torch.as_tensor(one[n], dtype=torch.float32).reshape(-1).to(self.device)
                                for n in one])
            finite = torch.isfinite(rows).all(dim=1)
            if not bool(finite.all()):
                self._count_dropped(len(names) - int(finite.sum()), whole=not bool(finite.any()))
                names = [n for n, ok in zip(names, finite.tolist()) if ok]
                rows = rows[finite]
                if not names:
                    continue
            if runs and runs[-1][0] == names:
                runs[-1][1].append(rows)
            else:
                runs.append((names, [rows]))
        said = []
        for names, parts in runs:
            together = torch.cat(parts, dim=1)
            gap = self.measured_gap(names, together)
            to_train, to_held = [], []
            for rows in parts:
                # Intention (BUILD_LOG 2944; muse-3763): each set's part-met record, read before the run is written in.
                part = self.part_met(names, rows)
                self.sets += 1
                (to_held if self.sets % HOLD_EVERY == 0 else to_train).append(rows)
                self._count_gap(gap, part)
            if to_train:
                self.train.add(names, torch.cat(to_train, dim=1), weight)
            if to_held:
                self.held.add(names, torch.cat(to_held, dim=1), weight)
            if own:
                self.own.add(names, together, weight)
            said.append((gap, int(together.numel())))
        self._table = None
        self._read = None
        return said

    def saw_order(self, first: dict, weight: float = 1.0, strength: dict = None) -> None:
        """Intention: the cycle each name first fired at in one cascade, and how strongly — the load order."""
        self.order.saw({str(k): v for k, v in first.items()}, weight,
                       {str(k): v for k, v in (strength or {}).items()})

    def part_met(self, names: list, rows: torch.Tensor):
        """A set where some names are kept and some were never kept: its kept count, left-out count, and the left-out
        names' share of the looks tried in THIS set. None for a set that is not part-met (all kept, or none kept).

        Intention (BUILD_LOG 2944; muse-3749 "part met is not whole", muse-3763 "this set only"): the gap of such a
        set is read over the kept names only, so beside it is filed how much of the set was left out. A name's looks
        in this set are the looks it answered on (strength not 0). The share is left-out looks / all looks tried in
        this set; when no look in the set answered, the share is not measured (None), never 0.
        """
        kept = [n in self.train.index for n in names]
        held, left = sum(kept), len(names) - sum(kept)
        if held == 0 or left == 0:
            return None
        answered = (rows != 0).sum(dim=1)
        tried = int(answered.sum())
        out_looks = int(answered[torch.tensor([not k for k in kept], device=answered.device)].sum())
        return {"kept": held, "left_out": left, "left_out_looks": out_looks, "looks": tried,
                "left_out_look_share": (out_looks / tried) if tried else None}

    def _count_dropped(self, dropped: int, whole: bool) -> None:
        """Intention (BUILD_LOG 2946; muse-3766 "not measured must be filed as not measured, never as absent"): names
        that answered not-a-number are dropped before anything is read, so they are neither kept nor left out. They are
        counted here, at the drop, apart from the partial counts and its share: `dropped_nan` names, `dropped_nan_sets`
        sets that lost any, and `dropped_nan_whole_sets` sets that lost every name (those are filed nowhere else)."""
        g = self.gaps
        g["dropped_nan"] = g.get("dropped_nan", 0) + int(dropped)
        g["dropped_nan_sets"] = g.get("dropped_nan_sets", 0) + 1
        if whole:
            g["dropped_nan_whole_sets"] = g.get("dropped_nan_whole_sets", 0) + 1

    def _count_part(self, gap, part: dict) -> None:
        """Intention (BUILD_LOG 2944; muse-3763): a part-met set filed under `partial` - its counts beside its gap,
        labelled partial, no cut-off (its gap still stands in the mean). The looks are each set's own, summed over
        the part-met sets; a set whose looks could not be counted is counted apart, never as 0."""
        g = self.gaps
        g["partial"] = g.get("partial", 0) + 1
        g["partial_kept"] = g.get("partial_kept", 0) + part["kept"]
        g["partial_left_out"] = g.get("partial_left_out", 0) + part["left_out"]
        if part["left_out_look_share"] is None:
            g["partial_share_not_measured"] = g.get("partial_share_not_measured", 0) + 1
        else:
            g["partial_left_out_looks"] = g.get("partial_left_out_looks", 0) + part["left_out_looks"]
            g["partial_looks"] = g.get("partial_looks", 0) + part["looks"]
        if gap is not None:
            g["partial_measured"] = g.get("partial_measured", 0) + 1
            g["partial_mean"] = g.get("partial_mean", 0.0) + (gap - g.get("partial_mean", 0.0)) / g["partial_measured"]

    def _count_gap(self, gap, part: dict = None) -> None:
        """Intention (BUILD_LOG 2940; muse-3749 "part met is not whole", "never met is not zero"): one set counted in
        the gap record. A measured gap moves the mean of the measured sets; a set that could not be measured is
        counted apart and moves nothing, so the mean is never pulled toward 0 by sets that were never compared.
        A part-met set is also filed under `partial` (BUILD_LOG 2944)."""
        if part:
            self._count_part(gap, part)
        self.gaps["sets"] = self.gaps.get("sets", 0) + 1
        if gap is None:
            self.gaps["not_measured"] = self.gaps.get("not_measured", 0) + 1
            return
        self.gaps["measured"] = self.gaps.get("measured", 0) + 1
        # Intention (BUILD_LOG 2941; muse-3760): sets from a book kept before the split stand in the mean by their
        # count, but are filed as `measured_unknown`, never relabelled as measured.
        self.gaps["mean"] += (gap - self.gaps["mean"]) / (self.gaps["measured"] + self.gaps.get("measured_unknown", 0))

    def gap_of(self, names: list, rows: torch.Tensor) -> float:
        """How far this set's own relations are from the kept ones; 0.0 when it could not be measured.

        Intention: the plain number for callers that take one (eye.Eye._gap_of, the look's report). Whether it was
        measured at all is `measured_gap`'s answer, and the book's own record keeps the two apart (BUILD_LOG 2940).
        """
        gap = self.measured_gap(names, rows)
        return 0.0 if gap is None else gap

    def measured_gap(self, names: list, rows: torch.Tensor):
        """How far this set's own relations are from the kept ones, weighted by what the kept ones rest on; None
        when it cannot be measured.

        Intention: None - not 0 - when there is nothing to compare (fewer than two names or looks, fewer than two
        of these names kept, or none of the kept ones ever shared a look). A never-met pair has shared count 0 and so
        weight 0 here: it never reaches the gap (BUILD_LOG 2940; muse-3749).
        """
        if len(names) < 2 or rows.shape[1] < 2:
            return None
        now = Gram(self.device)
        now.add(names, rows)
        here = readings(now)["value"]
        kept = [n for n in names if n in self.train.index]
        if len(kept) < 2:
            return None
        # Intention: only the kept names' own block is read — the cost is the
        # size of what is there, not of everything the Eye has.
        table = readings(self.train.block(kept))
        mine = torch.tensor([now.index[n] for n in kept], device=self.device)
        had = table["value"]
        rest = table["shared"]
        diff = (here[mine][:, mine] - had).abs() / 2.0
        weight = rest.clamp(min=0.0)
        total = float(weight.sum())
        return float((diff * weight).sum() / total) if total > 0 else None

    def table(self) -> dict:
        """Intention: every relation, read again only when something new has been written - or after it was let go
        for memory (BUILD_LOG 2296). The table is taken once into a name of its own, so letting it go from another
        thread in the middle never hands back nothing."""
        table = self._table
        if table is None:
            # Intention (BUILD_LOG 2931): read for the pairs that have sums, each kind a PairTable - the same
            # numbers as the full tables, which took 14.5 GB at 14,721 names and ended the Eye's save.
            table = pair_readings(self.train)
            self._table = table
        return table

    def worked_out_bytes(self) -> int:
        """Intention (BUILD_LOG 2296): the bytes of what this book has worked out from its sums and can work out
        again - the table of relations and the two readings."""
        def size(thing, depth: int = 0) -> int:
            """Intention: the tensor bytes in one thing, looking at most four levels into dicts, lists and objects."""
            if torch.is_tensor(thing):
                return thing.element_size() * thing.nelement()
            if depth > 3:
                return 0
            if isinstance(thing, dict):
                return sum(size(v, depth + 1) for v in thing.values())
            if isinstance(thing, (list, tuple)):
                return sum(size(v, depth + 1) for v in thing)
            return sum(size(v, depth + 1) for v in vars(thing).values()) if hasattr(thing, "__dict__") else 0
        return size(self._table) + size(self._read)

    def let_go_worked_out(self) -> None:
        """Intention (BUILD_LOG 2296): what was worked out is dropped; the sums it came from are kept, and it is
        worked out again the next time it is asked for."""
        self._table = None
        self._read = None

    def relation(self, a: str, b: str) -> dict:
        """Intention: every reading of how A goes with B, and which loads first; {} when they never shared a look."""
        a, b = str(a), str(b)
        if a not in self.train.index or b not in self.train.index:
            return {}
        t = self.table()
        i, j = self.train.index[a], self.train.index[b]
        if float(t["shared"][i, j]) <= 0.0:
            return {}
        out = {k: float(t[k][i, j]) for k in ("value", "synonym", "opposite", "broader", "shared")}
        out["stands"] = bool(t["stands"][i, j])
        if a in self.order.index and b in self.order.index:
            # Intention (BUILD_LOG 1465): the one entry of the load order, not the whole table worked out again.
            k, m = self.order.index[a], self.order.index[b]
            both = float(self.order.both[k, m])
            out["first"] = float(self.order.before[k, m]) / both if both > 0.0 else 0.0
        return out

    def strongest(self, names, others) -> dict:
        """{other: how strongly it is tied to any of `names`} - the largest |value| of its relations to them that
        rest on a shared look; 0.0 for one that shares none.

        Intention (2026-11-08, BUILD_LOG 1465): the same as asking `relation` for every two and keeping the largest,
        from one read of the table - asked pair by pair it was the runner's longest wait.
        """
        others = [str(m) for m in others]
        index = self.train.index
        mine = [index[str(n)] for n in names if str(n) in index]
        theirs = [index[m] for m in others if m in index]
        out = {m: 0.0 for m in others}
        if not mine or not theirs:
            return out
        t = self.table()
        rows = torch.tensor(mine, device=t["value"].device)
        cols = torch.tensor(theirs, device=t["value"].device)
        value = block_of(t["value"], rows, cols).abs()
        shared = block_of(t["shared"], rows, cols) > 0.0
        best = torch.where(shared, value, torch.zeros_like(value)).max(dim=0).values
        for m, v in zip([m for m in others if m in index], best.tolist()):
            out[m] = float(v)
        return out

    def related(self, name: str) -> list:
        """Every relation of one name that stands, strongest first: [(other, value)].

        Intention: a relation that stands is further from 0 than its own
        standard error — nothing else is shown or used, and no number of
        them is set.
        """
        name = str(name)
        if name not in self.train.index:
            return []
        t = self.table()
        i = self.train.index[name]
        values, stands = t["value"][i], t["stands"][i]
        out = [(self.train.names[j], float(values[j])) for j in torch.nonzero(stands).reshape(-1).tolist()]
        return sorted(out, key=lambda kv: -abs(kv[1]))

    def mix(self, target, opposite: bool = False) -> dict:
        """Intention: a name — or a combination of names {name: weight} — as a proven weighted mix of others; or the opposite of that mix."""
        found = mix(self.train, self.held, target, read=self.reading())
        return opposite_of(found) if opposite else found

    def reading(self) -> tuple:
        """Intention: both sets of sums read once (learned from, held back), kept until something new is written in.

        The window's summary asks every name's mix in turn; before, each ask
        read both sets of sums again (2026-11-09).
        """
        read = self._read
        if read is None:
            read = (Readings(self.train), Readings(self.held))
            self._read = read
        return read

    def mix_each(self) -> dict:
        """Intention: every name's proven mix at once, from one read of the sums."""
        out = {}
        for name in self.train.names:
            found = self.mix(name)
            if found:
                out[name] = found
        return out

    def combined(self, a, b) -> dict:
        """How one combination of names goes with another: learned, and on the held-back looks.

        Intention: COMBINATIONS OF MODELS (Andrew, 2026-09-25: "it should be
        able to do this with combinations of models as well"). Each side is a
        name or {name: weight} — a few pairs, or a whole group of the
        hierarchy at equal weight. The value is -1 (opposite) .. 1 (the
        same); it stands when the held-back looks give it the same sign.
        """
        value, held = between(self.train, a, b), between(self.held, a, b)
        return {"value": value, "held": held, "stands": value * held > 0.0}

    def with_combination(self, target) -> list:
        """Intention: every name's relation to a combination, strongest first: [(name, value)] — its synonyms and opposites among single names."""
        values = combined_corr(self.train, target)
        members = set(target) if isinstance(target, dict) else {str(target)}
        out = [(n, float(values[i])) for i, n in enumerate(self.train.names) if n not in members and float(values[i]) != 0.0]
        return sorted(out, key=lambda kv: -abs(kv[1]))

    def rename(self, old: str, new: str) -> None:
        """Intention: a graduated pair keeps every relation under its new name."""
        for part in (self.train, self.held, self.own, self.order):
            part.rename(old, new)
        self._table = None
        self._read = None

    def only(self, names) -> list:
        """Intention (BUILD_LOG 2292): the book holds only these names from now on; the names let go are given back.
        Every relation among the names kept is kept exactly. For a side whose members changed: between BUILD_LOG
        2253 and 2279 the action side's activation read every concept, so the action side's relations grew a row
        and a column for each of ~4,700 concepts - 8 tables of 86 MB in every open Eye (measured in the runner,
        2026-11-26) - for names that are not of that side."""
        keep = {str(n) for n in names}
        gone: list = []
        for name in ("train", "held", "own", "order"):
            part = getattr(self, name)
            kept = [n for n in part.names if n in keep]
            if len(kept) != len(part.names):
                gone += [n for n in part.names if n not in keep]
                setattr(self, name, part.block(kept))
        if gone:
            self._table = None
            self._read = None
        return sorted(set(gone))

    def kept(self) -> dict:
        """Intention: the whole book as plain data."""
        return {"train": self.train.kept(), "held": self.held.kept(), "own": self.own.kept(),
                "order": self.order.kept(),
                "sets": self.sets, "gaps": dict(self.gaps)}

    @classmethod
    def restore(cls, kept: dict, device: str = "") -> "RelationBook":
        """Intention: the book back as kept; an Eye saved before it had one starts with an empty book."""
        book = cls(device)
        if kept:
            # Intention (BUILD_LOG 2922): the models' own answers first - their pairs are what fired together, and
            # sums kept before as full tables keep only those pairs (relations/gram.py restore).
            book.own = Gram.restore(kept.get("own"), device)
            fired = book.own if book.own.names else None
            book.train = Gram.restore(kept.get("train"), device, fired)
            book.held = Gram.restore(kept.get("held"), device, fired)
            book.order = Order.restore(kept.get("order"), device)
            book.sets = int(kept.get("sets", 0))
            book.gaps = dict(kept.get("gaps") or book.gaps)
            # Intention (BUILD_LOG 2941; muse-3760 "mark them legacy, or measured unknown"): a book kept before
            # measured sets were counted apart had its mean over every set, measured or not. Those sets are filed as
            # `measured_unknown` - they keep their weight in the mean, but are not called measured.
            if "measured" not in book.gaps:
                book.gaps["measured_unknown"] = int(book.gaps.get("sets", 0))
                book.gaps["measured"] = 0
            book.gaps.setdefault("not_measured", 0)
            book.gaps.setdefault("measured_unknown", 0)
            # Intention (BUILD_LOG 2948; muse-3769): a book kept without the counting start had no drops counted
            # before now, so its dropped counts read "from this set on; before it, not counted" - never a plain 0.
            book.gaps.setdefault("dropped_nan_counted_from_set", int(book.gaps.get("sets", 0)))
        return book
