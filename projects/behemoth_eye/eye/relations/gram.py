# WARP3/projects/behemoth_eye/eye/relations/gram.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/relations/gram.py
#  Used by   : eye/relations/book.py (RelationBook — one Gram for what is
#              learned from, one for what is held back), eye/relations/
#              four_way.py and mixes.py (read from it), eye/keeping.py
#              (through the book); eye/tests/test_relations.py,
#              eye/tests/test_relations_grow_only_with_what_fires_together.py.
#  Uses      : eye/relations/sparse_sums.py (SparseSums); torch.
#  Description:
#    The running sums every relation is read from. Every pair's strength on
#    a look is -1..1: its "is" part is how far above 0 it is, its "is not"
#    part how far below. For every two names seen on the same looks it adds
#    up how their "is" and "is not" parts went together — is with is, is
#    with is not, is not with is not — and how many looks they shared; for
#    every name alone, the sums and sums of squares of both parts and its
#    looks. Nothing is kept of the looks themselves, so it costs the same
#    after a million looks as after one. The sums of two names are kept only
#    once the two are written together (relations/sparse_sums.py, BUILD_LOG
#    2922): nothing grows with how many names there are, only with how many
#    pairs fired together - so millions of names cost what their firing
#    costs. A name whose
#    answer is not a number is left out of that set, and sums spoiled that
#    way before are started over when read back (2026-11-09).
#  User intention (Andrew, 2026-09-25): "we need to be able to do combined
#    opposites and weighted opposites as well along with synonyms and other
#    differentiations in all sorts of combinations."
# ============================================================================
"""Running sums of how every two names' is and is-not parts go together."""
from __future__ import annotations

import torch

# Intention: the sums kept for every two names (n × n) and for every name (n).
PAIRWISE = ("ii", "in", "nn", "c")
SINGLE = ("si", "sn", "qi", "qn", "n")
# Intention (BUILD_LOG 2931): the pairwise sums that are the same whichever of the two names is named first.
SAME_BOTH_WAYS = ("ii", "nn", "c")


from .sparse_sums import SparseSums, pack, unpack  # noqa: E402


def parts_of(strengths: torch.Tensor) -> tuple:
    """Intention: a strength's "is" part (how far above 0) and "is not" part (how far below)."""
    s = strengths.float()
    return s.clamp(min=0.0), (-s).clamp(min=0.0)


class Gram:
    """The sums, over looks, of every two names' is and is-not parts together."""

    def __init__(self, device: str = "") -> None:
        """Intention: nothing seen yet — no names, no sums."""
        self.device = str(device) or "cpu"
        self.names: list = []
        self.index: dict = {}
        # Intention (Andrew 2026-12-13 11:21: "It should have millions of concepts in the end and only a few should
        # be tought or fire at any given time"; BUILD_LOG 2922): the pairwise sums are kept only for two names
        # written together (relations/sparse_sums.py). Before, they were tables as wide as the names squared -
        # 865 MB each at 14,704 names, forty of them in the Eye's book (24 GB, measured 2026-12-13) - which no
        # machine holds at millions of names. The spilled tables (relations/spilled.py) that let them leave memory
        # are not needed for sums this size.
        self.pairwise = SparseSums(PAIRWISE, self.device, lambda: len(self.names))
        self.single = {k: torch.zeros(0, device=self.device) for k in SINGLE}
        # Intention: the names whose spoiled (NaN) sums were started over when read back (clear_unreadable).
        self.cleared: list = []
        # Intention (BUILD_LOG 2931): how many pairs were given their other way round when read back (restore).
        self.mirrored = 0

    def join(self, names) -> torch.Tensor:
        """Where each name is, new names given a row and column of nothing first.

        Intention: GROWN BY NEED — a name has sums only once it has been
        seen, so the sums are as big as what the Eye has actually met.
        """
        new = [str(n) for n in dict.fromkeys(names) if str(n) not in self.index]
        if new:
            with self.pairwise.busy:
                for name in new:
                    self.index[name] = len(self.names)
                    self.names.append(name)
                grow = len(new)
                # Intention (BUILD_LOG 2922): the pairwise sums need no widening - a new name has no pair yet.
                for k, v in self.single.items():
                    self.single[k] = torch.nn.functional.pad(v, (0, grow))
        return torch.tensor([self.index[str(n)] for n in names], dtype=torch.long, device=self.device)

    def add(self, names: list, strengths: torch.Tensor, weight: float = 1.0) -> None:
        """One set of looks: each name's strength on each (names × looks), counted at `weight`.

        Intention: every two names on these looks shared all of them, so
        their shared count grows by the looks, at the weight they are
        trusted with (a part's competence, when a part reads alone).
        """
        if not names or strengths.numel() == 0:
            return
        s = strengths.float().to(self.device).reshape(len(names), -1)
        # Intention (2026-11-09, Claude): A NAME THAT ANSWERED NOT-A-NUMBER
        # SAYS NOTHING. One such set made "blocks: game: right/wrong" NaN in
        # the sums, every correlation and mix read from them went NaN, and
        # each mix then took in every name (a NaN never fails "did it help"):
        # saves sat in the hierarchy summary for hours. Such a name is left
        # out of this set; the rest are written in.
        finite = torch.isfinite(s).all(dim=1)
        if not bool(finite.all()):
            names = [n for n, ok in zip(names, finite.tolist()) if ok]
            s = s[finite]
            if not names:
                return
        i, n = parts_of(s)
        w = float(weight)
        looks = float(s.shape[1])
        # Intention (BUILD_LOG 2299): the sums are changed in place, so the tables are held busy from the join to
        # the last sum - they are never written out of memory half changed.
        with self.pairwise.busy:
            where = self.join(names)
            # Intention (BUILD_LOG 2922): a name seen alone has no pair - its own sums (below) say all it said.
            if len(names) == 1:
                self._single(where, i, n, w, looks)
                return
            # Intention: every two of these names' sums added in one step - the pairs, and the four amounts each,
            # all at once (BUILD_LOG 2922: into the pairs kept, never a table as wide as every name).
            k = len(names)
            rows = where.unsqueeze(1).expand(k, k).reshape(-1)
            cols = where.unsqueeze(0).expand(k, k).reshape(-1)
            amounts = torch.stack([(i @ i.T).reshape(-1), (i @ n.T).reshape(-1), (n @ n.T).reshape(-1),
                                   torch.full((k * k,), looks, device=self.device)])
            self.pairwise.add(rows, cols, w * amounts)
        self._single(where, i, n, w, looks)

    def _single(self, where: torch.Tensor, i: torch.Tensor, n: torch.Tensor, w: float, looks: float) -> None:
        """Intention: each name's own sums - its is and is-not parts, their squares, and its looks."""
        self.single["si"][where] += w * i.sum(dim=1)
        self.single["sn"][where] += w * n.sum(dim=1)
        self.single["qi"][where] += w * (i * i).sum(dim=1)
        self.single["qn"][where] += w * (n * n).sum(dim=1)
        self.single["n"][where] += w * looks

    def block(self, names: list) -> "Gram":
        """Intention: the sums of only these names (all already seen), as a small gram of their own — what is read when only they matter."""
        out = Gram(self.device)
        at = torch.tensor([self.index[str(n)] for n in names], dtype=torch.long, device=self.device)
        out.names = [str(n) for n in names]
        out.index = {n: i for i, n in enumerate(out.names)}
        # Intention (BUILD_LOG 2922): only the pairs among these names are taken, renumbered to their order.
        out.pairwise = self.pairwise.block(at, lambda: len(out.names))
        out.single = {k: v[at] for k, v in self.single.items()}
        return out

    def company(self, name: str) -> list:
        """Intention (BUILD_LOG 2925): the names written together with this one (never itself) - who ran with it
        before; what the explorer reads as "closest to what is here" (eye/tree_explore.py)."""
        at = self.index.get(str(name))
        if at is None:
            return []
        return [self.names[c] for c in self.pairwise.row(at) if c != at]

    def rename(self, old: str, new: str) -> None:
        """Intention: a pair that graduates keeps every sum under its new name."""
        old, new = str(old), str(new)
        if old in self.index and new not in self.index:
            at = self.index.pop(old)
            self.index[new] = at
            self.names[at] = new

    def kept(self) -> dict:
        """Intention: the sums as plain data, on the CPU."""
        return {"names": list(self.names),
                "sparse": self.pairwise.kept(),
                "single": {k: v.detach().cpu() for k, v in self.single.items()}}

    @classmethod
    def restore(cls, kept: dict, device: str = "", fired=None) -> "Gram":
        """Intention: the sums back exactly as kept, on this machine's device.

        Intention (BUILD_LOG 2922): sums kept before as full tables (as wide as every name squared) are read back
        as pairs. Only the pairs that fired together are taken: `fired` names them (a gram of the models' own
        answers - relations/book.py restore) or, when not given, the pairs whose is and is-not sums are not all
        nothing. The rest were the activation layer's answer for every name on every cycle - never fired,
        and not what the Eye is to keep at millions of names.
        """
        gram = cls(device)
        if not kept:
            return gram
        gram.names = [str(n) for n in kept.get("names", [])]
        gram.index = {n: i for i, n in enumerate(gram.names)}
        if "sparse" in kept:
            gram.pairwise.take(kept["sparse"])
        else:
            tables = kept["pairwise"]
            gram.pairwise.take_where(tables, gram.fired_keys(tables, fired))
        # Intention (BUILD_LOG 2931): a pair read back one way round only has its other way round too - what both
        # were on, what both were off and the looks they shared are the same either way (sparse_sums.py mirror).
        gram.mirrored = gram.pairwise.mirror(SAME_BOTH_WAYS)
        for k in SINGLE:
            gram.single[k] = kept["single"][k].to(gram.device)
        gram.cleared = gram.clear_unreadable()
        return gram

    def fired_keys(self, tables: dict, fired) -> torch.Tensor:
        """Intention: the pairs (as keys in this gram's numbering) to take from old full tables. `fired` is another
        gram (the models' own answers) whose pairs say what fired together: its pairs of names this gram also has.
        With none given, the pairs whose is and is-not sums are not all nothing (or not numbers, so clear_unreadable
        still finds them)."""
        if fired is not None:
            keys, _ = fired.pairwise.entries()
            if not keys.numel():
                return torch.zeros(0, dtype=torch.long)
            mine = torch.tensor([self.index.get(n, -1) for n in fired.names] + [-1], dtype=torch.long)
            rows, cols = unpack(keys.cpu())
            r, c = mine[rows], mine[cols]
            ok = (r >= 0) & (c >= 0)
            return torch.unique(pack(r[ok], c[ok]))
        said = None
        for k in ("ii", "in", "nn"):
            m = tables[k]
            here = (m != 0) if m.numel() else torch.zeros(0, 0, dtype=torch.bool)
            said = here if said is None else said | here
        where = said.nonzero() if said is not None and said.numel() else torch.zeros(0, 2, dtype=torch.long)
        return pack(where[:, 0], where[:, 1])

    def clear_unreadable(self) -> list:
        """The names whose sums held not-a-number, each started over from nothing; [] when all were readable.

        Intention (2026-11-09, Claude): sums already spoiled by a NaN answer
        (before `add` left such answers out) cannot be read back to what they
        were; the spoiled names begin again, so every other name's relations
        read true again. Their names are kept, and they are said (`cleared`).
        """
        bad = self.pairwise.unreadable_rows(len(self.names))
        for v in self.single.values():
            if v.numel():
                bad |= ~torch.isfinite(v)
        if not bool(bad.any()):
            return []
        self.pairwise.drop_names(bad)
        for k, v in self.single.items():
            v[bad] = 0.0
        return [self.names[i] for i in bad.nonzero().reshape(-1).tolist()]
