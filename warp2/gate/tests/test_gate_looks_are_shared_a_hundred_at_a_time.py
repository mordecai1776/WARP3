# WARP3/warp2/gate/tests/test_gate_looks_are_shared_a_hundred_at_a_time.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/gate/tests/test_gate_looks_are_shared_a_hundred_at_a_time.py
#  Used by   : pytest (RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : warp2/gate/calls_exist.py (BOOK, missing, SHARED_LOOK, _ask, _patience), warp2/gate/owed.py (Owed),
#              warp2/models/patience.py (Patience - an in-memory book, so no test writes the live one).
#  Description:
#    BUILD_LOG 2998. The gate's sweep judged the 1,227 files of the project tree one by one and every judgement
#    started its own look (a Python child): 4 to 37 s each on Andrew's machine, so weigh_the_gate held the
#    runner's pass for hours after each change to the gate. Now the looks are shared a hundred files at a time:
#      * the answer the book gives a file is the very answer missing() gives it alone;
#      * a sweep starts a few looks, not one per file;
#      * two rows of different modules that could write the same missing name are not answered from the book -
#        their files keep their own look;
#      * the book is empty again after the run that filled it.
#  User intention (Andrew, 2026-09-24): "is their output not slop?" - the gate must know whether the code works,
#    not only how it looks. (And 2026-10-16: get everything in working order, most valuable fix by cost per return.)
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.gate import calls_exist
from warp2.models.patience import Patience

CODES = [
    "import os\n\ndef hold(n):\n    return os.path.join(str(n), 'x')\n",
    "import os\n\ndef hold(n):\n    return os.pathx.join(str(n), 'x') + os.pathx.sep\n",
    "import json as j\n\ndef read(s):\n    return j.loadz(s)\n",
    "def broken(:\n",
    "def plain(n):\n    return n + 1\n",
    "from os import path\n\ndef where(p):\n    return path.nothere(p)\n",
]


class _Counted:
    """Intention: count every look that would start a child, and still run it for real."""

    def __init__(self, real) -> None:
        """Intention: keep the real _ask and start the count at nothing."""
        self.real = real
        self.times = 0

    def __call__(self, command, name):
        """Intention: one more look, then the real one."""
        self.times += 1
        return self.real(command, name)


def _quiet_patience(monkeypatch) -> None:
    """Intention: an in-memory patience book, so the live state/models/patience.json is never written."""
    monkeypatch.setattr(calls_exist, "_patience", lambda: Patience(None))


def test_the_books_answer_is_the_one_a_file_gets_alone(monkeypatch):
    """Intention: shared looks change how many children start, never what any file is told."""
    _quiet_patience(monkeypatch)
    alone = [calls_exist.missing(code) for code in CODES]
    assert alone[1] == ["os.pathx", "os.pathx"] and alone[2] == ["j.loadz"]   # the looks really ran
    with calls_exist.BOOK.filled(CODES) as book:
        for code, said in zip(CODES, alone):
            assert book.answer(code) == said
            assert calls_exist.missing(code) == said
    assert calls_exist.BOOK.by_code == {}


def test_a_sweep_starts_a_few_looks_not_one_a_file(monkeypatch, tmp_path):
    """Intention: twelve files with calls in them are looked up in one look, not twelve."""
    _quiet_patience(monkeypatch)
    counted = _Counted(calls_exist._ask)
    monkeypatch.setattr(calls_exist, "_ask", counted)
    home = tmp_path / "projects" / "thing"
    home.mkdir(parents=True)
    for i in range(12):
        (home / f"part_{i}.py").write_text(CODES[i % 3], encoding="utf-8")
    from warp2.gate.owed import Owed

    class Store:
        """Intention: the least of a store the sweep reads and writes."""

        def __init__(self) -> None:
            """Intention: no debts held to start."""
            self.facts = []

        def attributed_like(self, _prefix):
            """Intention: nothing is owed yet."""
            return []

        def assert_fact(self, subject, _rel, attr="", value=""):
            """Intention: keep each debt the sweep states."""
            self.facts.append((subject, attr, value))

    store = Store()
    Owed(tmp_path, store).sweep()
    assert counted.times <= 2, counted.times
    assert calls_exist.SHARED_LOOK >= 12
    stated = {(s, a) for s, a, _ in store.facts if a == "owes:its_calls_exist"}
    assert ("projects/thing/part_1.py", "owes:its_calls_exist") in stated
    assert ("projects/thing/part_0.py", "owes:its_calls_exist") not in stated
    assert calls_exist.BOOK.by_code == {}


def test_a_name_two_modules_could_write_is_not_answered_from_the_book(monkeypatch):
    """Intention: "m.nothere" from os and from json cannot be told apart, so neither file is answered here."""
    _quiet_patience(monkeypatch)
    one = "import os as m\n\ndef f():\n    return m.nothere\n"
    two = "import json as m\n\ndef g():\n    return m.nothere\n"
    calls_exist.BOOK.fill([one, two, CODES[1]])
    try:
        assert calls_exist.BOOK.answer(one) is None
        assert calls_exist.BOOK.answer(two) is None
        assert calls_exist.BOOK.answer(CODES[1]) == ["os.pathx", "os.pathx"]
        assert calls_exist.missing(one) == ["m.nothere"]   # looked at alone, as before
    finally:
        calls_exist.BOOK.clear()


def test_a_look_that_cannot_tell_leaves_its_files_to_their_own_look(monkeypatch):
    """Intention: a shared look that says nothing answers nothing - "could not tell" is never "nothing missing"."""
    _quiet_patience(monkeypatch)
    monkeypatch.setattr(calls_exist, "_look", lambda rows, inside: None if rows else {"missing": [], "unknown": []})
    calls_exist.BOOK.fill(CODES)
    try:
        assert calls_exist.BOOK.answer(CODES[1]) is None
        assert calls_exist.BOOK.answer(CODES[4]) == []      # no calls at all: nothing to look up
        assert calls_exist.BOOK.answer(CODES[3]) == []      # does not parse: missing() says [] too
    finally:
        calls_exist.BOOK.clear()
