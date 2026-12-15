# WARP3/projects/behemoth_eye/eye/tests/test_a_pair_reads_its_own_tree_in_a_look.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_pair_reads_its_own_tree_in_a_look.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : eye/tree_read.py (TreeRead); eye/space.py (names_vector); eye/lesson_look.py (Fired, WholeTag);
#              eye/eye.py (Eye.see); eye/warp_eye.py (WEB); torch.
#  Description:
#    In a look a pair above the tokens reads the piece's tokens and its own tree, and an answer is read where a
#    lesson's label is given (BUILD_LOG 2947). Checked: a token's pair reads the rows as they are; a label does not
#    read its own tag or a concept that does not feed it, and still reads a token and a concept under it; rows
#    with nothing to take off are the same tensor; an answer counts a label's firing on the whole data side and
#    not on a part of the piece or its metadata, and falls back to any firing when none is on the whole side;
#    and a real quiet look runs with the reader in place.
#  User intention (Andrew, 2026-12-13 13:51): "The concepts should fire in layers and they should feed into each
#    other. That should narrow them down because they should form trees that funnel into bigger concepts."
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye.lesson_look import Fired, WholeTag  # noqa: E402
from behemoth_eye.eye.space import SPACE_WIDTH, names_vector  # noqa: E402
from behemoth_eye.eye.tree_read import TreeRead  # noqa: E402
from behemoth_eye.eye.warp_eye import WEB  # noqa: E402

WIDE = 4  # fault: ok a stand-in look's width


def _pair(kind: str, by: str = "") -> SimpleNamespace:
    """Intention: just what the trees read of a pair - its kind and who gave it."""
    return SimpleNamespace(kind=kind, defined_by=by, holds={})


def _rows(who: dict) -> tuple:
    """Intention: one look's row and what it sees - the look's own part, then the tags' part made of `who`."""
    inputs = torch.cat([torch.ones(1, WIDE), names_vector(who).reshape(1, -1)], dim=1)
    return inputs, [(names_vector(who), dict(who))]


PAIRS = {"tail": _pair("synthetic", "the WARP"), "cat": _pair("synthetic", "lesson"),
         "fish": _pair("synthetic", "lesson"), "paw": _pair("hidden"), "pet": _pair("hidden")}
UNDER = {"cat": ["tail", "paw"], "pet": ["cat"]}


def _reader(seen) -> TreeRead:
    """Intention: a reader over the stand-in pairs and their trees, for one cycle's looks."""
    return TreeRead(PAIRS, lambda name: UNDER.get(name, []), seen)


def test_a_tokens_pair_reads_the_rows_as_they_are():
    """Intention: a token's pair is its token being there - nothing is taken off its rows."""
    inputs, seen = _rows({"tail": 1.0, "cat": 0.8, "fish": 0.7})
    assert _reader(seen).rows("tail", inputs, WIDE) is inputs


def test_a_label_reads_its_tokens_and_its_tree_and_nothing_else():
    """Intention: asked with its own tag, another label's tag and a concept above it on the place, the label
    reads what it would read with only the token and the concept under it there."""
    inputs, seen = _rows({"tail": 1.0, "paw": 0.5, "cat": 0.8, "fish": 0.7, "pet": 0.6})
    wanted, _ = _rows({"tail": 1.0, "paw": 0.5})
    rows = _reader(seen).rows("cat", inputs, WIDE)
    assert rows is not inputs and torch.allclose(rows, wanted, atol=1e-6)
    assert torch.equal(rows[:, :WIDE], inputs[:, :WIDE]) and rows.shape[1] == WIDE + SPACE_WIDTH


def test_rows_with_nothing_to_take_off_are_handed_back_as_they_are():
    """Intention: only its token and its own tree on the place - the same tensor, no copy."""
    inputs, seen = _rows({"tail": 1.0, "paw": 0.5})
    assert _reader(seen).rows("cat", inputs, WIDE) is inputs


def test_an_answer_counts_a_firing_on_the_whole_data_side():
    """Intention: a wrong label that fired strongly on a part of the piece and on its metadata does not outweigh
    the right label's firing on the whole data side; with no firing on the whole side, any firing stands."""
    whole = (5, 5)  # fault: ok a stand-in data side
    seen = SimpleNamespace(tags=[
        {"name": "cat", "side": "data", "span": (6.0, 6.0), "strength": 0.4},
        {"name": "fish", "side": "data", "span": (1.5, 1.5), "strength": 0.9},
        {"name": "fish", "side": "metadata", "span": (659.0,), "strength": 0.95}])
    assert Fired.of(seen, ["cat", "fish"], whole=whole) == {"cat": 0.4}
    assert Fired.of(seen, ["cat", "fish"]) == {"cat": 0.4, "fish": 0.95}
    assert Fired.of(seen, ["fish"], whole=whole) == {"fish": 0.95}


def test_a_real_quiet_look_is_read_on_the_whole_data_side():
    """Intention: after a label's lessons, a quiet look at its piece runs with the reader in place, and its answer
    read on the whole data side names no label but the one asked for, with a strength a firing can have."""
    eye = Eye(slots=2, device="cpu")

    def piece(tokens):
        """Intention: a web piece with these tokens on it."""
        data, meta = eye.heads.readers[WEB].read({t: 1.0 for t in tokens})
        return eye.heads.take(WEB, data, meta)

    for _ in range(2):  # fault: ok Andrew's own number - "AND IT COULD GROW FROM TWO"
        taken = piece(["ear", "tail"])
        eye.see(taken, person_tags=[WholeTag.of("cat", taken)])
    taken = piece(["ear", "tail"])
    seen = eye.see(taken, quiet=True)
    whole = tuple(int(n) for n in taken.data.shape[1:])
    said = Fired.of(seen, ["cat"], whole=whole)
    assert set(said) <= {"cat"} and all(0.0 <= v <= 1.0 for v in said.values())
