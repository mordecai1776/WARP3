# WARP3/projects/behemoth_eye/eye/tests/test_pairs_leave_a_full_machine.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_pairs_leave_a_full_machine.py
#  Used by   : pytest (or the plain runner).
#  Uses      : projects/behemoth_eye/eye/keeping.py (machine, room,
#              make_room, the deferred load); torch.
#  Description:
#    Off the card, the concept pair used longest ago leaves memory while this
#    process holds more than the machine's own memory — the same rule the
#    card has (build log 319). A stand-in machine counts pairs in place of
#    bytes; one test reads the real machine.
#  User intention (Andrew): the Eye grows to many concepts; only what is used
#    is loaded. 2026-10-16 standing grant: get everything in working order
#    (build log 320: a picture child on the processor grew to 24 GB private
#    on a 16 GB machine; picture children die natively under low memory).
# ============================================================================
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye import keeping  # noqa: E402


def _saved_eye(names="abcd"):
    """Intention: an Eye saved and read back on the processor, so every pair waits on disk."""
    home = Path(tempfile.mkdtemp()) / "eye"
    home.mkdir()
    eye = Eye(slots=4, device="cpu")
    for n in names:
        eye.concepts.add_synthetic(n, "a test")
    keeping.save(eye, home / "eye.pt")
    return keeping.load(home / "eye.pt", "cpu"), home / keeping.PAIRS


def _machine_of(eye, size):
    """Intention: a stand-in machine — what the process holds is how many pairs are in memory; its size is `size`."""
    return lambda device: (sum(c.peek_pair() is not None for c in eye.concepts.pairs.values()), size)


def test_over_the_machine_the_oldest_pair_leaves():
    """Intention: on a processor, past the machine's size, the pair used longest ago goes, by the real measure path."""
    eye, folder = _saved_eye()
    pairs = eye.concepts.pairs
    old = keeping.machine
    keeping.machine = _machine_of(eye, 2)
    try:
        pairs["a"].pair, pairs["b"].pair, pairs["c"].pair
        gone = keeping.make_room(eye, folder, "cpu")
    finally:
        keeping.machine = old
    assert gone == ["a"]
    assert pairs["b"].peek_pair() is not None and pairs["c"].peek_pair() is not None


def test_reading_a_pair_back_on_the_processor_makes_room_first():
    """Intention: the deferred load lets the oldest pair go before it reads, when the process is over the machine."""
    eye, _ = _saved_eye()
    pairs = eye.concepts.pairs
    old = keeping.machine
    keeping.machine = _machine_of(eye, 2)
    try:
        pairs["a"].pair, pairs["b"].pair, pairs["c"].pair
        pairs["d"].pair
    finally:
        keeping.machine = old
    assert pairs["a"].peek_pair() is None
    assert all(pairs[n].peek_pair() is not None for n in "bcd")


def test_the_real_machine_is_measured_off_the_card_only():
    """Intention: off the card the real measure gives what the machine uses plus the room kept for the rest of it
    (warp2/work/background_room.py; this process alone when the WARP is not there), and the machine's size; on a card
    it says nothing. The first may pass the size: that is a full machine, which make_room answers."""
    held = keeping.machine("cpu")
    assert held is not None
    assert 0 <= held[0] and 0 < held[1]
    assert keeping.machine("cuda:0") is None
    assert keeping.room("cpu") == keeping.machine("cpu") or keeping.room("cpu")[1] == held[1]


def test_cuda_releases_pairs_when_the_host_is_full_even_with_gpu_room(monkeypatch):
    """CUDA must not bypass host pressure; stand-in bytes avoid needing a GPU."""
    from types import SimpleNamespace
    concepts = {name: SimpleNamespace(_used=i, peek_pair=lambda: True)
                for i, name in enumerate("abc")}
    eye = SimpleNamespace(concepts=SimpleNamespace(pairs=concepts))
    monkeypatch.setattr(keeping, "machine", lambda device: (len(concepts) * 10, 20))
    monkeypatch.setattr(keeping, "card", lambda device: (5, 100))
    monkeypatch.setattr(keeping, "release", lambda eye, folder, name, device: concepts.pop(name))
    assert keeping.make_room(eye, Path("unused"), "cuda:0") == ["a"]
    assert set(concepts) == {"b", "c"}
