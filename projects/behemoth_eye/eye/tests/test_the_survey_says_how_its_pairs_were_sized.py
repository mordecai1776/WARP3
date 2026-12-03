# WARP3/projects/behemoth_eye/eye/tests/test_the_survey_says_how_its_pairs_were_sized.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_survey_says_how_its_pairs_were_sized.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/grown.py (Grown), projects/behemoth_eye/eye/concepts.py (ConceptPair),
#              warp2/capability/components.py (ComponentBook), warp2/capability/trial.py (EyeTrial),
#              warp2/capability/notes.py (TaskNotes).
#  Description:
#    BUILD_LOG 2453. try_eye_on_tasks' growth survey ("grown", 137-705 s a turn) said only its seconds, so whether
#    the time went on reading pairs back from disk had to be guessed. Codex 717 asked that the number of pairs
#    loaded versus sized without loading be kept beside those seconds. Now Grown.nodes can fill a tally (noted,
#    in_memory, read_back, read_back_seconds), ComponentBook.saw passes it on, and a try's note keeps it in
#    took["grown_pairs"].
#  User intention (Andrew, 2026-11-09): "All work on the warp should use a set amount of compute and be built to
#    do so." - a cost is measured before it is cut.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from projects.behemoth_eye.eye.concepts import ConceptPair  # noqa: E402
from projects.behemoth_eye.eye.grown import Grown  # noqa: E402


def _pair(normal: int, inverse: int):
    """Intention: a stand-in pair whose two networks say their sizes."""
    return SimpleNamespace(normal=SimpleNamespace(nodes=lambda: normal), inverse=SimpleNamespace(nodes=lambda: inverse))


def _kept(name: str, path: Path, sizes: tuple):
    """Intention: a kept concept whose pair is deferred, read from `path` only when asked for."""
    def load():
        return _pair(*sizes)
    load.path = path
    return ConceptPair(name, "picture", None, _pair_loader=load)


def test_the_tally_says_noted_held_and_read_back(tmp_path):
    """Intention: one pair read back (no note yet), one held in memory; on the next look the read one is noted."""
    pairs = tmp_path / "pairs"
    pairs.mkdir()
    path = pairs / "dress.pt"
    path.write_bytes(b"x" * 10)
    eye = lambda: SimpleNamespace(concepts=SimpleNamespace(pairs={  # noqa: E731
        "dress": _kept("dress", path, (7, 3)), "hat": SimpleNamespace(pair=_pair(2, 2))}))
    first = {}
    Grown.nodes(eye(), first)
    assert (first["noted"], first["in_memory"], first["read_back"]) == (0, 1, 1)
    assert first["read_back_seconds"] >= 0.0
    second = {}
    Grown.nodes(eye(), second)
    assert (second["noted"], second["in_memory"], second["read_back"]) == (1, 1, 0)


def test_the_sizes_are_the_same_with_or_without_a_tally(tmp_path):
    """Intention: asking for the tally changes nothing about the sizes returned."""
    eye = SimpleNamespace(concepts=SimpleNamespace(pairs={"a": SimpleNamespace(pair=_pair(9, 2))}))
    assert Grown.nodes(eye, {}) == Grown.nodes(eye) == {"a": {"normal": 9, "inverse": 2}}


def test_a_try_keeps_how_its_survey_sized_the_pairs(tmp_path):
    """Intention: a try's note says, beside the survey's seconds, how many pairs were noted, held and read back."""
    from warp2.capability.notes import TaskNotes
    from warp2.capability.trial import EyeTrial

    class _Rows:
        def read(self, dataset, wanted, seed):
            rows = [{"sentence": f"good {i}" if i % 2 else f"bad {i}", "label": i % 2} for i in range(20)]
            return {"features": [{"name": "sentence", "type": {"_type": "Value", "dtype": "string"}},
                                 {"name": "label", "type": {"_type": "ClassLabel", "names": ["bad", "good"]}}],
                    "rows": rows, "split": "default/train"}

    class _Book:
        warp = SimpleNamespace(eye=SimpleNamespace(concepts=SimpleNamespace(pairs={
            "a": SimpleNamespace(pair=_pair(6, 1)), "b": SimpleNamespace(pair=_pair(2, 1))})), parts={})

        def learn(self, part, x, y, classes, kind):
            pass

        def read(self, part, x):
            return [{"good": 1.0, "bad": 0.0} if "good" in row[0]["says"] else {"good": 0.0, "bad": 1.0} for row in x]

        def save(self):
            pass

    note = EyeTrial(tmp_path, TaskNotes(tmp_path), rows=_Rows(), book=_Book()).run(
        {"id": "text-classification"}, "d", 20, 1)
    took = note["took"]
    assert "grown" in took
    assert took["grown_pairs"]["in_memory"] == 2
    assert took["grown_pairs"]["read_back"] == 0
