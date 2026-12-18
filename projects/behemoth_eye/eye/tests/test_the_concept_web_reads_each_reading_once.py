# WARP3/projects/behemoth_eye/eye/tests/test_the_concept_web_reads_each_reading_once.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_concept_web_reads_each_reading_once.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : eye/eye.py (Eye.concept_web), eye/relations/web_edges.py
#              (edges_of); torch.
#  Description:
#    Eye.concept_web runs in the runner after every Eye child saves. It
#    walked every two names and read each of six readings one tensor index
#    at a time; on the PC that held the runner for over two minutes
#    (state/diagnostics/stuck_stacks-20261105-235405.txt, eye.py line 773).
#    These tests hold that (1) no reading is read one element at a time any
#    more, and (2) the edges are exactly the ones the old walk gave: same
#    twos, same numbers, same order.
#  User intention (Andrew, 2026-10-16): fix what is slow, keep what it does.
# ============================================================================
"""The concept web reads each relation table once, and gives the same edges."""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye  # noqa: E402


class _Counted:
    """Intention: a table that counts reads of single elements, and hands the whole tensor out uncounted."""

    def __init__(self, tensor: torch.Tensor, reads: list) -> None:
        """Intention: the tensor and the shared read counter."""
        self.tensor, self.reads = tensor, reads

    def __getitem__(self, at):
        """Intention: one element read the old way: counted."""
        self.reads.append(at)
        return self.tensor[at]

    def detach(self):
        """Intention: the whole tensor, as a single read."""
        return self.tensor.detach()


class _Order:
    """Intention: a load order over the names, with one name missing from it."""

    def __init__(self, names: list, reads: list) -> None:
        """Intention: a fixed -1..1 order for every name but the last."""
        g = torch.Generator().manual_seed(3)
        kept = names[:-1]
        self.index = {n: i for i, n in enumerate(kept)}
        self._of = _Counted(torch.rand(len(kept), len(kept), generator=g) * 2 - 1, reads)

    def of(self):
        """Intention: the order table."""
        return self._of


def _book(n: int, reads: list) -> SimpleNamespace:
    """Intention: a relation book of n names: a few strong twos, a few that stand, most faint."""
    g = torch.Generator().manual_seed(7)
    names = [f"c{i}" for i in range(n)]
    value = torch.rand(n, n, generator=g) * 2 - 1
    value = (value + value.T) / 2
    stands = torch.rand(n, n, generator=g) > 0.8
    table = {
        "value": value,
        "synonym": torch.rand(n, n, generator=g),
        "opposite": torch.rand(n, n, generator=g),
        "broader": torch.rand(n, n, generator=g),
        "shared": torch.rand(n, n, generator=g) * 40,
        "stands": stands,
    }
    counted = {k: _Counted(v, reads) for k, v in table.items()}
    return SimpleNamespace(train=SimpleNamespace(names=names), table=lambda: counted,
                           order=_Order(names, reads), plain=table, sets=3, gaps={"mean": 0.1})


def _eye(concepts, actions) -> SimpleNamespace:
    """Intention: only what concept_web reads besides the relation books: no pairs, no tree, no tasks."""
    none = SimpleNamespace(tree=None)
    return SimpleNamespace(concepts=SimpleNamespace(pairs={}), actions=SimpleNamespace(pairs={}),
                           concept_hierarchy=none, action_hierarchy=none,
                           tasks=SimpleNamespace(tasks={}),
                           concept_relations=concepts, action_relations=actions)


def _walked(book, side: str, min_weight: float) -> list:
    """Intention: the old two-loop walk, element by element, as the answer to match."""
    t, names, order = book.plain, book.train.names, book.order.of().tensor
    out = []
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            val = float(t["value"][i, j])
            stands = bool(t["stands"][i, j])
            if abs(val) >= min_weight or stands:
                a, b = names[i], names[j]
                edge = {"source": a, "target": b, "side": side, "value": round(val, 4),
                        "synonym": round(float(t["synonym"][i, j]), 4),
                        "opposite": round(float(t["opposite"][i, j]), 4),
                        "broader": round(float(t["broader"][i, j]), 4),
                        "shared": round(float(t["shared"][i, j]), 1), "stands": stands}
                if a in book.order.index and b in book.order.index:
                    edge["order"] = round(float(order[book.order.index[a], book.order.index[b]]), 4)
                out.append(edge)
    return out


def test_no_reading_is_read_one_element_at_a_time():
    """Old code: six reads per two of 40 names (thousands). New: none."""
    reads: list = []
    eye = _eye(_book(40, reads), _book(12, reads))
    Eye.concept_web(eye, side="both", min_weight=0.5)
    assert len(reads) == 0, f"read the relation tables {len(reads)} times one element at a time"


def test_the_edges_are_the_ones_the_old_walk_gave():
    """Same twos, same numbers, same order, for both sides and for several weights."""
    for weight in (0.0, 0.3, 0.9, 2.0):
        reads: list = []
        concepts, actions = _book(30, reads), _book(9, reads)
        web = Eye.concept_web(_eye(concepts, actions), side="both", min_weight=weight)
        want = _walked(concepts, "concepts", weight) + _walked(actions, "actions", weight)
        assert web["edges"] == want
        assert web["stats"]["edges"] == len(want)
        assert web["stats"]["standing_edges"] == sum(1 for e in want if e["stands"])
