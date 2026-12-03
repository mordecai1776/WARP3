# WARP3/projects/behemoth_eye/eye/tests/test_a_temporary_write_splits_its_stages.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_temporary_write_splits_its_stages.py
#  Used by   : CHECK_FIXES.bat (BUILD_LOG 2542).
#  Uses      : eye/save_pace.py (ChangedFiles, TemporaryStages); stdlib hashlib, pathlib.
#  Description:
#    A file made as it goes (written through its own temporary file) gives
#    on the save line the seconds of each stage of its one pass: making the
#    pieces, writing them, fingerprinting, comparing and placing. On the old
#    code there is no TemporaryStages and the outcome has no "inside", so
#    these tests fail there and pass now.
#  User intention (Andrew, 2026-10-16: "get everything to a working state";
#    measure first). Codex 744 via Muse 2953: tell piece making from
#    digest/write time in the real pass before blaming the disk for the swing.
# ============================================================================
import hashlib
from pathlib import Path

from behemoth_eye.eye.save_pace import ChangedFiles, TemporaryStages


def _atomic(path, write):
    """Intention: the plainest writer - straight to the path."""
    write(Path(path))


class _Made:
    """Intention: a value made as it goes, whose pieces cost time to make (a stand-in clock moves on each)."""

    once = True

    def __init__(self, clock, texts):
        """Intention: the pieces it will give and the clock that each making moves forward."""
        self.clock, self.texts = clock, texts

    def pieces(self):
        """Intention: each piece costs two seconds of making."""
        for text in self.texts:
            self.clock.now += 2.0
            yield text


class _Clock:
    """Intention: a clock that only moves when told, so seconds are exact."""

    def __init__(self):
        """Intention: starts at nought."""
        self.now = 0.0

    def __call__(self):
        """Intention: the time now."""
        return self.now


def test_the_stages_part_making_from_writing():
    """Intention: two pieces at two seconds each are four seconds of making, none of it writing."""
    clock = _Clock()
    stages = TemporaryStages(clock)
    import tempfile
    with tempfile.TemporaryDirectory() as room:
        made = Path(room) / "x.pieces"
        taking = hashlib.sha256()
        stages.run(_Made(clock, [b"ab", b"cd"]).pieces(), made, taking)
        assert made.read_bytes() == b"abcd"
    assert stages.seconds["making"] == 4.0
    assert stages.seconds["writing"] == 0.0
    assert stages.pieces == 2 and stages.size == 4
    assert taking.hexdigest() == hashlib.sha256(b"abcd").hexdigest()


def test_a_temporary_write_carries_its_stages(tmp_path):
    """Intention: written, then skipped as the same bytes - both outcomes carry the five stages and the pieces."""
    changed = ChangedFiles()
    target = tmp_path / "hierarchy.json"
    clock = _Clock()
    assert changed.write_pieces(target, _Made(clock, [b"{", b"}"]), _atomic) is True
    assert target.read_bytes() == b"{}"
    first = changed.take_outcomes()["hierarchy.json"]
    assert first["way"] == "temporary" and first["written"] is True
    for stage in ("making", "writing", "fingerprinting", "comparing", "placing"):
        assert first["inside"][stage] >= 0
    assert first["inside"]["pieces"] == 2
    assert changed.write_pieces(target, _Made(clock, [b"{", b"}"]), _atomic) is False
    again = changed.take_outcomes()["hierarchy.json"]
    assert again["written"] is False and again["inside"]["pieces"] == 2
    assert not list(tmp_path.glob("*.pieces"))


def test_a_failed_temporary_write_leaves_nothing(tmp_path):
    """Intention: a piece that cannot be made still leaves no half file and no outcome."""
    class _Broken:
        once = True

        def pieces(self):
            yield b"{"
            raise RuntimeError("cannot make")

    changed = ChangedFiles()
    target = tmp_path / "concept_web.json"
    try:
        changed.write_pieces(target, _Broken(), _atomic)
    except RuntimeError:
        pass
    else:
        raise AssertionError("the failure must pass through")
    assert not target.exists() and not list(tmp_path.glob("*.pieces*"))
    assert changed.take_outcomes() == {}


def test_a_pieces_write_has_no_inside(tmp_path):
    """Intention: a file fingerprinted from its pieces first keeps its line as before - no stages."""
    from behemoth_eye.eye.piece_json import PieceJson
    changed = ChangedFiles()
    changed.write_pieces(tmp_path / "maps.json", PieceJson({"a": 1}), _atomic)
    assert "inside" not in changed.take_outcomes()["maps.json"]
