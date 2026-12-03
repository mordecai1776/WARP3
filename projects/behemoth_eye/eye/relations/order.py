# WARP3/projects/behemoth_eye/eye/relations/order.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/relations/order.py
#  Used by   : eye/relations/book.py (RelationBook — load order), eye/
#              hierarchy/tree.py and influence.py (which side loads first),
#              eye/tests/test_relations.py.
#  Uses      : torch.
#  Description:
#    LOAD ORDER, from the cascades. In one cascade each name first fires at
#    some cycle; for every two that both fired, the one that fired first
#    loaded first. Kept as running sums: for every two names, how often A
#    came before B less how often after, and how often both fired. The order
#    of A over B is that sum over the count: 1, A always loads first; -1, B
#    always does; 0, no order. Each two are counted at how strongly both
#    fired. On the action side the step an action was taken at is its
#    cycle. `stages` says how alike every two names' places in the order
#    are — the Eye's hierarchy is read mostly from it.
#  User intention (Andrew, 2026-09-25): "The models tag the data which
#    creates a load order and from there an influence over time that is the
#    main part to build off of." (2026-09-26) "Their order of firing in
#    activation when accounting for strengthen of concepts. That is where most
#    of it should come form."
# ============================================================================
"""Which of every two names loads first, over every cascade."""
from __future__ import annotations

import torch


class Order:
    """Running sums of which name fired first, for every two names."""

    def __init__(self, device: str = "") -> None:
        """Intention: no order known until a cascade shows one."""
        self.device = str(device) or "cpu"
        self.names: list = []
        self.index: dict = {}
        self.before = torch.zeros(0, 0, device=self.device)
        self.both = torch.zeros(0, 0, device=self.device)

    def _join(self, names) -> torch.Tensor:
        """Intention: new names get a row and column of nothing — grown only as names are seen."""
        new = [str(n) for n in dict.fromkeys(names) if str(n) not in self.index]
        for name in new:
            self.index[name] = len(self.names)
            self.names.append(name)
        if new:
            grow = len(new)
            self.before = torch.nn.functional.pad(self.before, (0, grow, 0, grow))
            self.both = torch.nn.functional.pad(self.both, (0, grow, 0, grow))
        return torch.tensor([self.index[str(n)] for n in names], dtype=torch.long, device=self.device)

    def saw(self, first: dict, weight: float = 1.0, strength: dict = None) -> None:
        """One cascade's first cycle for each name that fired — each two compared once.

        Intention: ORDER COUNTED BY HOW STRONGLY BOTH FIRED (Andrew,
        2026-09-26: "Their order of firing in activation when accounting for
        strengthen of concepts"). Two names that fired weakly say little
        about which loads first; two that fired strongly say a lot. Each two
        are counted at the product of their strengths at first firing (1
        each when no strengths are given).
        """
        if len(first) < 2:
            return
        names = list(first)
        where = self._join(names)
        at = torch.tensor([float(first[n]) for n in names], device=self.device)
        sure = torch.tensor([abs(float((strength or {}).get(n, 1.0))) for n in names], device=self.device)
        pair = torch.outer(sure, sure) * (1.0 - torch.eye(len(names), device=self.device))
        sign = torch.sign(at.unsqueeze(0) - at.unsqueeze(1))
        rows, cols = where.unsqueeze(1), where.unsqueeze(0)
        self.before[rows, cols] += float(weight) * sign * pair
        self.both[rows, cols] += float(weight) * pair

    def stages(self) -> torch.Tensor:
        """How alike every two names' places in the firing order are: -1..1.

        Intention: A NAME'S STAGE is its whole row of the order — what it
        loads before and after. Two names at the same stage (loaded after the
        same things, before the same things) are alike in how the Eye builds
        its answer, whatever they fire on; this is where the hierarchy is
        mostly read from. The cosine of the two rows, each read without the
        two names themselves.
        """
        rows = self.of()
        n = rows.shape[0]
        if n < 2:
            return torch.zeros(n, n, device=self.device)
        norms = rows.norm(dim=1)
        # Intention: each two compared without their order to each other —
        # a row's own place is always 0, so only the norms need it taken out.
        dots = rows @ rows.T
        own = (norms.unsqueeze(1) ** 2 - rows ** 2).clamp(min=0.0).sqrt()
        spread = own * own.T
        out = torch.where(spread > 1e-12, dots / spread.clamp(min=1e-12), torch.zeros_like(dots))
        out.fill_diagonal_(0.0)
        return out.clamp(-1.0, 1.0)

    def of(self) -> torch.Tensor:
        """Intention: -1..1 for every two names — how surely the row name loads before the column name."""
        return torch.where(self.both > 0, self.before / self.both.clamp(min=1e-12), torch.zeros_like(self.before))

    def rename(self, old: str, new: str) -> None:
        """Intention: a graduated pair keeps its order under its new name."""
        old, new = str(old), str(new)
        if old in self.index and new not in self.index:
            at = self.index.pop(old)
            self.index[new] = at
            self.names[at] = new

    def block(self, names: list) -> "Order":
        """Intention: the order sums of only these names (all already seen), as a small order of their own."""
        out = Order(self.device)
        at = torch.tensor([self.index[str(n)] for n in names], dtype=torch.long, device=self.device)
        out.names = [str(n) for n in names]
        out.index = {n: i for i, n in enumerate(out.names)}
        out.before = self.before.index_select(0, at).index_select(1, at)
        out.both = self.both.index_select(0, at).index_select(1, at)
        return out

    def kept(self) -> dict:
        """Intention: the sums as plain data."""
        return {"names": list(self.names), "before": self.before.detach().cpu(), "both": self.both.detach().cpu()}

    @classmethod
    def restore(cls, kept: dict, device: str = "") -> "Order":
        """Intention: the sums back as kept."""
        order = cls(device)
        if kept:
            order.names = [str(n) for n in kept.get("names", [])]
            order.index = {n: i for i, n in enumerate(order.names)}
            order.before = kept["before"].to(order.device)
            order.both = kept["both"].to(order.device)
        return order
