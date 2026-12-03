# WARP3/warp2/pieces_book/tests/test_the_warp_s_turn_of_the_pieces_book.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/tests/test_the_warp_s_turn_of_the_pieces_book.py
#  Used by   : pytest.
#  Uses      : warp2/pieces_book/{warp_turn,by_cut,cut}.py; warp2/work/side/{pieces_book,turns}.py; warp2/store/store.py; numpy.
#  Description:
#    A made state folder with two dehydrated files: each turn keeps the next
#    one on a shelf and leaves the file itself as it was; with none waiting a
#    shelf has its own turn; the step says what was kept and is in the warp's
#    order of turns.
#  User intention (Andrew, 2026-11-18 16:03): "The idea is to have it mine a little each run and a
#    little each time it saves something and for it to try to do better when
#    it has not saved a file in a while." (17:45): "it also covers itself and
#    the kg". (2026-11-19 15:41): "well lets get the rest of it in there".
#    BUILD_LOG 1600w.
# ============================================================================
"""The warp's turn keeps the next file on a shelf, never touches the file, and is one of the warp's steps."""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np

from warp2.pieces_book.by_cut import back_any
from warp2.pieces_book.cut import bytes_of
from warp2.pieces_book.warp_turn import HOME, SOURCE, one_turn, waiting
from warp2.store.store import store_home
from warp2.work.side.pieces_book import PiecesBookStep


def _records(seed: int, count: int) -> np.ndarray:
    """Intention: records of steady fields with a counting field and a noisy one between them."""
    rng = np.random.default_rng(seed)
    rows = [[7, 1000 + k, int(rng.integers(0, 1 << 20)), 3, k % 5] for k in range(count)]
    return np.array(rows, dtype=np.int64).reshape(-1)


def test_each_turn_keeps_the_next_file_and_leaves_it_as_it_was(tmp_path):
    state = tmp_path / "state"
    folder = store_home(state).joinpath(*SOURCE)
    folder.mkdir(parents=True)
    made = {f"entries-000{k}.bin": bytes_of(_records(k, 600)) for k in (1, 2)}
    for name, raw in made.items():
        (folder / name).write_bytes(raw)
    assert [p.name for p in waiting(state)] == sorted(made)
    first = one_turn(state)
    assert first["did"] == "kept" and first["file"] == "entries-0001.bin" and first["kept"] < first["plain"] and first["waiting"] == 1
    told = []
    step = PiecesBookStep(SimpleNamespace(state=state, root=tmp_path, loop=None, tell=told.append))
    assert step.body()["file"] == "entries-0002.bin" and "entries-0002.bin" in told[0] and "xz" in told[0]
    assert waiting(state) == [] and all((folder / name).read_bytes() == raw for name, raw in made.items())
    assert all(back_any(store_home(state) / HOME, name, lambda *a, **k: None) == raw for name, raw in made.items())
    third = one_turn(state)
    assert third["did"] == "a shelf's own turn" and third["waiting"] == 0
    assert type(step.child()).__name__ == "PiecesTurn"


def test_the_step_is_one_of_the_warp_s_turns():
    from warp2.work.side import turns
    assert PiecesBookStep in turns.ORDER
