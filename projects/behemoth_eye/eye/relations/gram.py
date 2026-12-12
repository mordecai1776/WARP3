# WARP3/projects/behemoth_eye/eye/relations/gram.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/relations/gram.py
#  Used by   : eye/relations/book.py (RelationBook — one Gram for what is
#              learned from, one for what is held back), eye/relations/
#              four_way.py and mixes.py (read from it), eye/keeping.py
#              (through the book); eye/tests/test_relations.py.
#  Uses      : torch.
#  Description:
#    The running sums every relation is read from. Every pair's strength on
#    a look is -1..1: its "is" part is how far above 0 it is, its "is not"
#    part how far below. For every two names seen on the same looks it adds
#    up how their "is" and "is not" parts went together — is with is, is
#    with is not, is not with is not — and how many looks they shared; for
#    every name alone, the sums and sums of squares of both parts and its
#    looks. Nothing is kept of the looks themselves, so it costs the same
#    after a million looks as after one. It grows by one row and column when
#    a new name is seen, and never before (grown by need). A name whose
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


from .spilled import SpilledTables  # noqa: E402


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
        # Intention (BUILD_LOG 2299; Andrew 2026-11-26 21:36: memory "adaptive moment to moment"): the pairwise
        # sums are as wide as the names squared (86 MB each at 4,700 concepts, four to a Gram). They are held as
        # tables that can leave memory and come back (relations/spilled.py), and the warp's room is told of them:
        # when memory is short, sums nobody is using are written to this process's own folder and read back,
        # exactly, when next touched. The Eye stays whole on its own: with no warp beside it nothing is told.
        self.pairwise = SpilledTables({k: torch.zeros(0, 0, device=self.device) for k in PAIRWISE})
        try:
            from warp2.room.lets_go import HOLDINGS
            HOLDINGS.hold(self, lambda g: g.pairwise.bytes_idle(), lambda g: g.pairwise.spill(), "relation sums")
        except ImportError:
            pass
        self.single = {k: torch.zeros(0, device=self.device) for k in SINGLE}
        # Intention: the names whose spoiled (NaN) sums were started over when read back (clear_unreadable).
        self.cleared: list = []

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
                for k, m in list(self.pairwise.items()):
                    self.pairwise[k] = torch.nn.functional.pad(m, (0, grow, 0, grow))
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
            # Intention: every two names' sums added in one step per sum — the
            # places in the flat matrix, and the amounts, all at once.
            size = len(self.names)
            flat = (where.unsqueeze(1) * size + where.unsqueeze(0)).reshape(-1)
            for key, amount in (("ii", i @ i.T), ("in", i @ n.T), ("nn", n @ n.T),
                                ("c", torch.full((len(names), len(names)), looks, device=self.device))):
                # Intention (BUILD_LOG 2880): added where the table is - in memory, or in its spilled file.
                self.pairwise.add_at(key, flat, (w * amount).reshape(-1))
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
        # Intention (BUILD_LOG 2880): only these names' rows and columns are read - from memory or from the spilled
        # files - never every table brought back for them.
        out.pairwise = SpilledTables({k: self.pairwise.block(k, at) for k in PAIRWISE})
        out.single = {k: v[at] for k, v in self.single.items()}
        return out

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
                "pairwise": {k: m.detach().cpu() for k, m in self.pairwise.items()},
                "single": {k: v.detach().cpu() for k, v in self.single.items()}}

    @classmethod
    def restore(cls, kept: dict, device: str = "") -> "Gram":
        """Intention: the sums back exactly as kept, on this machine's device."""
        gram = cls(device)
        if not kept:
            return gram
        gram.names = [str(n) for n in kept.get("names", [])]
        gram.index = {n: i for i, n in enumerate(gram.names)}
        for k in PAIRWISE:
            gram.pairwise[k] = kept["pairwise"][k].to(gram.device)
        for k in SINGLE:
            gram.single[k] = kept["single"][k].to(gram.device)
        gram.cleared = gram.clear_unreadable()
        return gram

    def clear_unreadable(self) -> list:
        """The names whose sums held not-a-number, each started over from nothing; [] when all were readable.

        Intention (2026-11-09, Claude): sums already spoiled by a NaN answer
        (before `add` left such answers out) cannot be read back to what they
        were; the spoiled names begin again, so every other name's relations
        read true again. Their names are kept, and they are said (`cleared`).
        """
        bad = torch.zeros(len(self.names), dtype=torch.bool, device=self.device)
        for m in self.pairwise.values():
            if m.numel():
                bad |= ~torch.isfinite(m).all(dim=1) | ~torch.isfinite(m).all(dim=0)
        for v in self.single.values():
            if v.numel():
                bad |= ~torch.isfinite(v)
        if not bool(bad.any()):
            return []
        with self.pairwise.busy:
            for k, m in list(self.pairwise.items()):
                m[bad, :] = 0.0
                m[:, bad] = 0.0
        for k, v in self.single.items():
            v[bad] = 0.0
        return [self.names[i] for i in bad.nonzero().reshape(-1).tolist()]
