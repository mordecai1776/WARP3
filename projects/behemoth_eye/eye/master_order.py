# WARP3/projects/behemoth_eye/eye/master_order.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/master_order.py
#  Used by   : eye/eye.py (the Eye owns one MasterOrder and teaches it), eye/action_cycle.py (asks it what goes
#              next), eye/keeping.py (kept with the Eye).
#  Uses      : eye/space.py (SPACE_WIDTH, identity, names_vector), eye/activation.py (REST); torch.
#  Description:
#    The order of the action side, built by the master. From the master's answer and what has gone so far, it gives
#    a PLACE in the shared space for "what comes next"; the member of the action side whose own place is nearest
#    goes next (an action, a concept, a hidden or a synthetic network - "rest" is a member too: nothing next).
#    It has no output for any one member, so a new member changes nothing here. It is taught the orders that
#    worked, one exact step for each place in an order. When its place is far from every member (measured against
#    how near its picks usually are) and that far place comes back, there is a gap: the Eye makes a hidden network
#    there.
#  User intention (Andrew, 2026-11-26 15:05): "the eye should have the master network build out the order of the
#    action side with the concept models in there and the concept modes on that side should have no activation node
#    in them and on the other side they should"; 15:08: "the action side should also have hidden and synthetic
#    networks like this"; 15:09: "those should also have their own activation node as well".
# ============================================================================
"""The master's order of the action side: what comes next, as a place in the shared space."""
from __future__ import annotations

import torch

from .activation import REST
from .space import SPACE_WIDTH, identity, names_vector


class NextPlace:
    """Intention: what is read (the master's answer and what has gone) mapped to a place in the shared space. One
    line of weights for each number of the place, and a bias; taught by one exact step (the normalised least-squares
    step), so after a lesson the same reading gives exactly the taught place. What is read is taken as it differs
    from the mean of the readings taught, and the bias is learned as one more input as large as the readings usually
    differ (the same reasons as the activation nodes, eye/activation.py NodeStore)."""

    def __init__(self, reads: int, gives: int = SPACE_WIDTH) -> None:
        """Intention: nothing learned - every reading gives the empty place."""
        self.w = torch.zeros(int(gives), int(reads))
        self.b = torch.zeros(int(gives))
        self.mean = torch.zeros(int(reads))
        self.seen, self.square = 0, 0.0

    def read(self, x: torch.Tensor) -> torch.Tensor:
        """Intention: the place for one reading."""
        return self.w @ (x.float().reshape(-1).cpu() - self.mean) + self.b

    def teach(self, x: torch.Tensor, place: torch.Tensor) -> float:
        """Intention: this reading gives this place from now on - one exact step. Gives how far off it was."""
        raw = x.float().reshape(-1).cpu()
        self.seen += 1
        self.mean += (raw - self.mean) / self.seen
        c = raw - self.mean
        self.square += (float(c @ c) - self.square) / self.seen
        bias_in = self.square if self.square > 0.0 else 1.0
        off = place.float().reshape(-1).cpu() - (self.w @ c + self.b)
        step = off / (float(c @ c) + bias_in)
        self.w += torch.outer(step, c)
        self.b += step * bias_in
        return float(off.norm())

    def kept(self) -> dict:
        """Intention: plain data and tensors to keep."""
        return {"w": self.w.clone(), "b": self.b.clone(), "mean": self.mean.clone(), "seen": self.seen,
                "square": self.square}

    @classmethod
    def restore(cls, kept: dict) -> "NextPlace":
        """Intention: back as kept."""
        w = torch.as_tensor(kept["w"]).float()
        out = cls(w.shape[1], w.shape[0])
        out.w, out.b = w.clone(), torch.as_tensor(kept["b"]).float().clone()
        out.mean = torch.as_tensor(kept["mean"]).float().clone()
        out.seen, out.square = int(kept.get("seen", 0)), float(kept.get("square", 0.0))
        return out


class Nearness:
    """Intention: how near the master's place usually is to the member it picks - the running mean, and how far
    from it the nearness usually falls. "Far" is below that usual spread: measured, never a set number."""

    def __init__(self, kept: dict | None = None) -> None:
        """Intention: nothing seen, or back as kept."""
        kept = dict(kept or {})
        self.n, self.mean, self.spread = int(kept.get("n", 0)), float(kept.get("mean", 0.0)), float(kept.get("spread", 0.0))

    def saw(self, near: float) -> None:
        """Intention: one more pick's nearness."""
        self.n += 1
        self.mean += (float(near) - self.mean) / self.n
        self.spread += (abs(float(near) - self.mean) - self.spread) / self.n

    def far(self, near: float) -> bool:
        """Intention: is this nearness below what is usual (needs more than one pick seen to say)."""
        return self.n > 1 and float(near) < self.mean - self.spread

    def kept(self) -> dict:
        """Intention: plain data to keep."""
        return {"n": self.n, "mean": self.mean, "spread": self.spread}


class Gaps:
    """Intention: the far places the master's order has pointed to. A far place that comes back - nearer to one
    kept here than to any member - is a gap that keeps being pointed at: it is given out once, for a hidden network
    to be made there, and let go."""

    def __init__(self, kept: list | None = None) -> None:
        """Intention: none, or back as kept."""
        self.places = [[torch.as_tensor(p).float().clone(), int(n)] for p, n in (kept or [])]

    def landed(self, place: torch.Tensor, nearest_member: float):
        """Intention: a far place - the first time it is kept; when it comes back, the gap's place is given."""
        unit = place.float().reshape(-1).cpu()
        unit = unit / max(float(unit.norm()), 1e-12)
        best, at = -2.0, -1
        for i, (kept, _) in enumerate(self.places):
            near = float(torch.dot(unit, kept / max(float(kept.norm()), 1e-12)))
            if near > best:
                best, at = near, i
        if at < 0 or best <= float(nearest_member):
            self.places.append([unit, 1])
            return None
        kept, _ = self.places.pop(at)
        both = kept + unit
        return both / max(float(both.norm()), 1e-12)

    def kept(self) -> list:
        """Intention: plain data to keep."""
        return [[p.clone(), n] for p, n in self.places]


class MasterOrder:
    """Intention: the order of the action side, learned by the master's side - see the file's description."""

    def __init__(self) -> None:
        """Intention: nothing learned; the reading's width is known at the first lesson."""
        self.next = None
        self.nearness, self.gaps = Nearness(), Gaps()

    @staticmethod
    def reading(master: torch.Tensor, done: list) -> torch.Tensor:
        """Intention: what the order is read from - the master's answer, and every member that has gone (each once)."""
        master = master.float().reshape(-1).cpu()
        return torch.cat([master, names_vector({str(n): 1.0 for n in done}).cpu()])

    @property
    def taught(self) -> bool:
        """Intention: has it had a lesson."""
        return self.next is not None and self.next.seen > 0

    def place(self, master: torch.Tensor, done: list):
        """Intention: the place for what comes next; None before any lesson."""
        if not self.taught:
            return None
        x = self.reading(master, done)
        return self.next.read(x) if x.numel() == self.next.w.shape[1] else None

    @staticmethod
    def nearest(place: torch.Tensor, names: list, places: torch.Tensor) -> tuple:
        """Intention: the member whose own place is nearest (by direction), and every member's nearness."""
        unit = place / max(float(place.norm()), 1e-12)
        rows = places.float().cpu()
        near = (rows @ unit) / rows.norm(dim=1).clamp_min(1e-12)
        at = int(torch.argmax(near))
        return names[at], {n: float(v) for n, v in zip(names, near.tolist())}

    def teach(self, master: torch.Tensor, names: list, place_of) -> int:
        """Intention: one order that worked - each member is what comes next after the ones before it, and after
        the last comes rest. Gives how many places were taught."""
        done: list = []
        for name in list(names) + [REST]:
            x = self.reading(master, done)
            if self.next is None:
                self.next = NextPlace(x.numel())
            if x.numel() != self.next.w.shape[1]:
                return len(done)
            self.next.teach(x, identity(REST) if name == REST else place_of(name))
            done.append(name)
        return len(done)

    def kept(self) -> dict:
        """Intention: plain data and tensors to keep."""
        return {"next": self.next.kept() if self.next is not None else None,
                "nearness": self.nearness.kept(), "gaps": self.gaps.kept()}

    @classmethod
    def restore(cls, kept: dict | None) -> "MasterOrder":
        """Intention: back as kept; nothing kept, nothing learned."""
        out = cls()
        if isinstance(kept, dict):
            out.next = NextPlace.restore(kept["next"]) if kept.get("next") is not None else None
            out.nearness, out.gaps = Nearness(kept.get("nearness")), Gaps(kept.get("gaps"))
        return out
