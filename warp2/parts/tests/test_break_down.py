# WARP3/warp2/parts/tests/test_break_down.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/parts/tests/test_break_down.py
#  Used by   : pytest.
#  Uses      : warp2/parts/{atoms,patterns,web,fold}.py, warp2/work/{sources,
#              truth}.py, warp2/store/store.py.
#  Description:
#    The breakdown held to its promises: every part down to one statement,
#    the same shape for the same structure whatever the names, the tree's
#    parts and shapes kept in the KG and cleaned when they go, a part's
#    connection web read from what it really touches, and a split raised
#    for a part past the best proven size and closed when it fits.
#  User intention (Andrew, 2026-09-23): "start with the smallest parts of
#    everything"; the part worked on "should have a connection web".
# ============================================================================
from __future__ import annotations

from warp2.parts.atoms import atoms
from warp2.parts.patterns import PART_SIZE, Patterns
from warp2.parts.web import PartWeb
from warp2.store.store import Store

SOURCE = ("LIMIT = 3\n\n\n"
          "def grow(n):\n    total = n + LIMIT\n    return total\n\n\n"
          "def raise_up(m):\n    amount = m + LIMIT\n    return amount\n\n\n"
          "def use(x):\n    if x:\n        return grow(x)\n    return raise_up(x)\n")


def test_every_part_down_to_one_statement_and_one_shape_for_one_structure():
    """Intention: `grow` and `raise_up` do the same with different names — one shape."""
    found = {a.place: a for a in atoms(SOURCE, "p.py")}
    assert {"grow", "grow/0", "grow/1", "use/0", "use/0/0"} <= set(found)
    assert found["grow"].shape == found["raise_up"].shape != found["use"].shape


def test_the_tree_is_kept_in_the_kg_and_cleaned_when_parts_go(tmp_path):
    (tmp_path / "projects" / "a").mkdir(parents=True)
    path = tmp_path / "projects" / "a" / "p.py"
    path.write_text(SOURCE, encoding="utf-8")
    store = Store(tmp_path / "state", run="bd", view_path=tmp_path / "v.sqlite3")
    patterns = Patterns(tmp_path, tmp_path / "state", store=store)
    assert patterns.refresh()["read"] == 1 and patterns.refresh()["read"] == 0
    sized = dict(store.attributed(PART_SIZE))
    assert "projects/a/p.py::grow" in sized
    assert patterns.siblings(atoms(SOURCE)[1].shape, besides="projects/a/p.py::grow") == ["projects/a/p.py::raise_up"]
    path.write_text(SOURCE.replace("def raise_up", "def lifted").replace("raise_up(x)", "lifted(x)") + "\n",
                    encoding="utf-8")
    import os
    os.utime(path, (1, 1))
    patterns.refresh()
    sized = dict(store.attributed(PART_SIZE))
    assert "projects/a/p.py::raise_up" not in sized and "projects/a/p.py::lifted" in sized


def test_the_web_names_what_the_part_touches():
    web = PartWeb().of(SOURCE, "p.py", "grow")
    assert web["used_by"] == ["use"] and web["reads"] == ["LIMIT"]
    assert "used in this file by: use" in PartWeb.says(web)
    assert PartWeb().of(SOURCE, "p.py", "use")["uses"] == ["grow", "raise_up"]


class Fleet:
    """Intention: one model, proven to 100 characters."""

    def names(self, kind=""):
        return ["m"]

    def answer_room(self, name):
        return 0


def test_a_part_past_the_best_proven_size_is_split_and_closed_when_it_fits(tmp_path, monkeypatch):
    from warp2.parts import reliable_size
    from warp2.work.sources import parts_to_split
    from warp2.work.truth import _split_done
    monkeypatch.setattr(reliable_size.ReliableSize, "chars", lambda self, name: 100)
    (tmp_path / "projects" / "a").mkdir(parents=True)
    big = "def big(n):\n" + "".join(f"    n += {i}\n" for i in range(20)) + "    return n\n"
    path = tmp_path / "projects" / "a" / "b.py"
    path.write_text(big, encoding="utf-8")
    store = Store(tmp_path / "state", run="bd", view_path=tmp_path / "v.sqlite3")
    store.assert_fact("warp2:root", "has", attr="path", value=str(tmp_path))
    Patterns(tmp_path, tmp_path / "state", store=store).refresh()
    work = parts_to_split(store, Fleet())
    assert [w["id"] for w in work] == ["split:100:projects/a/b.py::big"] and work[0]["weight"] > 1
    handle = work[0]["id"].split(":", 1)[1]
    assert _split_done(store, "projects/a/b.py", key=handle)[0] is False
    path.write_text("def step(n):\n    return n + 1\n\n\ndef big(n):\n    return step(n)\n", encoding="utf-8")
    assert _split_done(store, "projects/a/b.py", key=handle)[0] is True
