# WARP2/warp2/train/tests/test_the_weigher_is_kept_in_the_warps_eye.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/tests/test_the_weigher_is_kept_in_the_warps_eye.py
#  Used by   : pytest (and the plain runner on a machine without pytest).
#  Uses      : warp2/train/weigher.py (Weigher), warp2/train/learned_weight.py
#              (LearnedWeight); stand-ins for the Eye so no torch is needed.
#  Description:
#    The code weigher lives in the state folder's own Eye and asks it to save,
#    so what it learned is there at the next round. Before BUILD_LOG 318 it
#    lived in an Eye kept in memory only, and every round said "it had 0
#    already" and taught every lesson again (5,093 s in one live round).
#  User intention (Andrew, 2026-10-16): "get everything in working order";
#    cost per return first.
# ============================================================================
from __future__ import annotations

import sys
import types

EYE_MODULE = "projects.behemoth_eye.eye.warp_eye"
FRONTS_MODULE = "projects.behemoth_eye.pairs.fronts"


class _FakeWarp:
    """Intention: the Eye a part lives in — its parts and how often it was asked to save."""

    def __init__(self, home) -> None:
        """Intention: `home` None is an Eye kept in memory only."""
        self.home = home
        self.parts = {}
        self.saves = 0

    def save(self) -> list:
        """Intention: count the save and name the parts, as the real one does."""
        self.saves += 1
        return sorted(self.parts)


class _FakePair:
    """Intention: a part of the fake Eye, carrying the name `had` and `mark` look for."""

    def __init__(self, warp: _FakeWarp, name: str) -> None:
        """Intention: the part's Eye and name."""
        self.warp = warp
        self.name = name
        warp.parts.setdefault(name, {"classes": [], "kind": "vector"})


class _FakeBook:
    """Intention: EyeBook's stand-in; records which state folder it was opened for."""

    opened = []

    def __init__(self, state_dir=None, device: str = "") -> None:
        """Intention: remember the folder, and make the Eye an on-disk one only when a folder is given."""
        _FakeBook.opened.append(state_dir)
        self.warp = _FakeWarp(state_dir)

    def pair(self, task, classes, kind="vector", fresh=False):
        """Intention: the task's part."""
        return _FakePair(self.warp, task)


class _Swap:
    """Intention: put stand-in Eye modules into sys.modules for one test and put the old ones back."""

    NAMES = ("projects.behemoth_eye", "projects.behemoth_eye.eye", EYE_MODULE,
             "projects.behemoth_eye.pairs", FRONTS_MODULE)

    def __enter__(self):
        """Intention: stand-ins in, old entries kept."""
        self.old = {name: sys.modules.get(name) for name in self.NAMES}
        for name in self.NAMES:
            sys.modules[name] = types.ModuleType(name)
        sys.modules[EYE_MODULE].EyeBook = _FakeBook
        sys.modules[FRONTS_MODULE].VECTOR = "vector"
        _FakeBook.opened = []
        return self

    def __exit__(self, *exc) -> None:
        """Intention: the real modules (or nothing) back exactly as they were."""
        for name, module in self.old.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module


def test_the_weigher_opens_the_eye_of_its_state_folder(tmp_path):
    """Intention: given a state folder, the part is made in that folder's Eye."""
    from warp2.train.weigher import Weigher
    with _Swap():
        weigher = Weigher("code", fresh=False, state_dir=tmp_path)
        assert weigher.ready
        assert _FakeBook.opened == [tmp_path]


def test_with_no_folder_it_stays_in_memory(tmp_path):
    """Intention: callers that give no folder keep the old in-memory Eye, and keep() writes nothing."""
    from warp2.train.weigher import Weigher
    with _Swap():
        weigher = Weigher("image")
        assert _FakeBook.opened == [None]
        assert weigher.keep() == []
        assert weigher.pair.warp.saves == 0


def test_keep_asks_the_eye_to_save_with_the_lessons_marked(tmp_path):
    """Intention: what was marked is in the parts the Eye saves."""
    from warp2.train.weigher import Weigher
    with _Swap():
        weigher = Weigher("code", fresh=False, state_dir=tmp_path)
        weigher.mark(7, "abc", scored=[])
        assert weigher.keep() == ["worth: code"]
        assert weigher.pair.warp.saves == 1
        assert weigher.pair.warp.parts["worth: code"]["lessons"]["count"] == 7


class _RecordingWeigher:
    """Intention: Weigher's stand-in for LearnedWeight — records how it was made and whether it was kept."""

    made = []

    def __init__(self, kind, learning_rate=0.2, fresh=True, state_dir=None) -> None:
        """Intention: remember the folder it was given."""
        _RecordingWeigher.made.append({"kind": kind, "fresh": fresh, "state_dir": state_dir})
        self.ready = True
        self.kept = 0

    def had(self) -> dict:
        """Intention: a part that has had nothing yet."""
        return {}

    def learn_many(self, lessons, doing=0.5) -> dict:
        """Intention: nothing to teach in this test."""
        return {"taught": len(lessons), "scored": []}

    def mark(self, count, digest, **more) -> None:
        """Intention: marking is not what is under test."""

    def keep(self) -> list:
        """Intention: count the keep."""
        self.kept += 1
        _RecordingWeigher.last = self
        return []


class _NoFeatures:
    """Intention: an example reader that reads every example as nothing."""

    def of(self, one, model) -> dict:
        """Intention: no features."""
        return {}


class _EmptyLedger:
    """Intention: a round ledger with no finished rounds."""

    def __init__(self, state_dir) -> None:
        """Intention: the folder is not read."""

    def lessons_keyed(self) -> list:
        """Intention: no lessons."""
        return []


def test_learned_weight_keeps_the_weigher_in_its_state_folder(tmp_path, monkeypatch):
    """Intention: the code rounds' weigher is made in the runner's state folder, and kept after marking."""
    import warp2.train.round_ledger as round_ledger
    import warp2.train.weigher as weigher_module
    from warp2.train.learned_weight import LearnedWeight
    _RecordingWeigher.made = []
    monkeypatch.setattr(weigher_module, "Weigher", _RecordingWeigher)
    monkeypatch.setattr(round_ledger, "RoundLedger", _EmptyLedger)
    monkeypatch.setattr(LearnedWeight, "_features", lambda self, model: (_NoFeatures(), 0.5))
    got = LearnedWeight(tmp_path, None, None).over([{"kind": "test"}], "tiny")
    assert got["weights"] == [1.0]
    # A part that had nothing is made once kept, then once fresh: both in the folder.
    assert _RecordingWeigher.made
    assert all(one["state_dir"] == tmp_path for one in _RecordingWeigher.made)
    assert _RecordingWeigher.last.kept == 1
