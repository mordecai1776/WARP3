# WARP3/projects/behemoth_eye/eye/tests/test_a_clips_pieces_are_read_once_for_all_its_smaller_things.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_clips_pieces_are_read_once_for_all_its_smaller_things.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/sides_read_once.py (SidesOnce, sides_once), eye/made_of/build_up.py (BuildUp),
#              eye/made_of/web_tags.py, eye/made_of/spread.py, eye/turn_clock.py; numpy. No torch: the Eye is a
#              stand-in that reads its pieces' sides the way concept_cycle.sides_of does.
#  Description:
#    While a SidesOnce is open a piece's sides are built once and handed out again as a fresh dict; closed, they
#    are built every time, as before. A clip's smaller things are taught on the same pieces, so each piece's sides
#    are built once for all of them, not once per smaller thing. A turn whose time is already out teaches each
#    smaller thing as one weighted block (the design), not with no time limit. sides_of goes through sides_once.
#    BUILD_LOG 2617; measured 2026-12-04: a picture turn spent 36 minutes in BuildUp.teach, mostly building sides.
#  User intention (Andrew, 2026-10-02): "one would be enough"; "long waits for a possible failure are not
#    acceptable".
# ============================================================================
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from projects.behemoth_eye.eye import sides_read_once, turn_clock  # noqa: E402
from projects.behemoth_eye.eye.made_of import build_up, spread, web_tags  # noqa: E402


class _Counted:
    """Intention: a stand-in for building a piece's sides, counting how often it is done."""

    def __init__(self) -> None:
        self.times = 0

    def __call__(self, taken, alongside, prefix):
        self.times += 1
        return {"data": ("sides of", id(taken))}


def test_a_piece_is_built_once_while_open_and_every_time_when_closed():
    """Intention: open, the second read is handed out; closed, each read builds."""
    build, piece = _Counted(), object()
    sides_read_once.sides_once(piece, False, "", build)
    sides_read_once.sides_once(piece, False, "", build)
    assert build.times == 2
    with sides_read_once.SidesOnce() as once:
        for _ in range(5):
            sides_read_once.sides_once(piece, False, "", build)
        sides_read_once.sides_once(piece, True, "before", build)
    assert build.times == 4 and once.built == 2 and once.handed == 4
    assert not once.kept, "closed, nothing is kept"


def test_each_read_is_a_fresh_dict_so_a_caller_adding_to_it_changes_nothing_kept():
    """Intention: eye.py adds alongside sides to what sides_of gives; that must not reach the next reader."""
    build, piece = _Counted(), object()
    with sides_read_once.SidesOnce():
        first = sides_read_once.sides_once(piece, False, "", build)
        first["extra"] = 1
        assert "extra" not in sides_read_once.sides_once(piece, False, "", build)


def test_sides_of_goes_through_sides_once():
    """Intention: the Eye's one door to a piece's sides asks the open SidesOnce first (read as text: no torch)."""
    text = (ROOT / "projects" / "behemoth_eye" / "eye" / "concept_cycle.py").read_text(encoding="utf-8")
    body = text.split("def sides_of(", 1)[1].split("\ndef ", 1)[0]
    assert "sides_once(taken, alongside, prefix, _sides_built)" in body


class _Pairs(dict):
    pass


class _Eye:
    """Intention: a stand-in Eye: train_set and block_set read every piece's sides, as the real ones do."""

    def __init__(self, build) -> None:
        self.build = build
        self.trained, self.blocked = [], []
        self.concepts = type("C", (), {})()
        self.concepts.pairs = _Pairs()
        self.concepts.define = lambda name, what, where: self.concepts.pairs.__setitem__(name, object())
        self.prerequisites = type("P", (), {"link": staticmethod(lambda a, b: list(b)),
                                            "of": staticmethod(lambda a: [])})()

    def named(self, name):
        return name

    def _read(self, rows):
        for taken, _is_it in rows:
            sides_read_once.sides_once(taken, False, "", self.build)

    def train_set(self, name, rows, limit=1, seconds=0.0):
        self.trained.append((name, seconds))
        self._read(rows)

    def block_set(self, name, rows):
        self.blocked.append(name)
        self._read(rows)


class _Warp:
    def __init__(self, eye) -> None:
        self.eye = eye

    def piece(self, window, kind):
        return ("piece", tuple(window))

    def save_prerequisites(self):
        return None


def _two_halves() -> np.ndarray:
    """Intention: a sound of four different waves in turn, so its windows hold different web tags."""
    rng = np.random.default_rng(0)
    parts = [np.tile(rng.integers(0, 12, 3 + i), 1800 // (3 + i) + 1)[:1800] * 256 for i in range(4)]
    whole = np.concatenate(parts)
    return (whole + rng.integers(0, 256, whole.size)).astype(np.int16)


def _teach(monkeypatch, eye):
    """Intention: one clip's smaller things taught through BuildUp with the stand-in Eye."""
    from warp2.capability import components
    monkeypatch.setattr(components.ComponentSearch, "rows_again", staticmethod(lambda book, whole: None))
    book = web_tags.WebBook()
    written = book.write(_two_halves())
    windows = spread.spread(spread.windows(written["entries"]))
    eye_book = type("B", (), {})()
    eye_book.warp = _Warp(eye)
    given = [list(window) for window in windows]
    return build_up.BuildUp(eye_book, book).teach(written, windows, given, "a class"), len(given)


def test_a_clips_pieces_are_built_once_for_all_its_smaller_things(monkeypatch):
    """Intention: built once per piece, not once per piece per smaller thing."""
    build = _Counted()
    eye = _Eye(build)
    said, pieces = _teach(monkeypatch, eye)
    assert said["smaller"] >= 2, "the clip must have several smaller things for this test to mean anything"
    assert len(eye.trained) == said["smaller"]
    assert build.times == said["sides_built"] <= pieces
    assert said["sides_read_again"] == said["smaller"] * pieces - build.times


def test_a_turn_whose_time_is_out_teaches_each_smaller_thing_as_a_block(monkeypatch):
    """Intention: before, nought seconds left reached train_set as 'no limit'; now the design's weighted block."""
    eye = _Eye(_Counted())
    clock = turn_clock.TurnClock(0.001)
    time.sleep(0.05)
    with turn_clock.inside(clock):
        said, _pieces = _teach(monkeypatch, eye)
    assert not eye.trained, f"trained with no limit after the turn's end: {eye.trained}"
    assert len(eye.blocked) == said["smaller"] and said["taught_as"] == {"block": said["smaller"]}


def test_no_turn_open_is_still_no_limit(monkeypatch):
    """Intention: outside a turn (a test, a person's ask) the smaller things train as before, no limit."""
    eye = _Eye(_Counted())
    said, _pieces = _teach(monkeypatch, eye)
    assert eye.trained and all(seconds == 0.0 for _name, seconds in eye.trained)
    assert said["taught_as"] == {"map": said["smaller"]}
