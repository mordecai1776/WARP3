# WARP2/warp2/webs/tests/test_the_practice_web.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/webs/tests/test_the_practice_web.py
#  Used by   : pytest (RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : warp2/webs/practice.py, warp2/webs/practice_sources.py,
#              warp2/webs/reader.py (WebReader), warp2/webs/home.py (db),
#              warp2/webs/web_tags.py (note), warp2/store/webs.py (WebFormer),
#              warp2/work/loop.py (read as text: the credit call).
#  Description:
#    The practice web (BUILD_LOG 1075): Andrew's design tests become given
#    practices on the files they guard; an undone build becomes a "do not
#    repeat" practice and a build proven by a test that failed on the old
#    code becomes a proven one, warmer when newer; the base takes as many
#    new practices as it holds plus one each turn, through the arbiter; a
#    practice no longer found is closed, not deleted; and a model's focus on
#    a file, or on a part of it, is offered that file's practices.
#    (BUILD_LOG 1076) Neighbours from the headers bring their practices,
#    shared; each practice keeps its own use record (rebuilt from its log)
#    and a recorded one moves with it while given ones stay; what the oracle
#    set apart stays apart; the practice webs cross the other webs in
#    web_cross; they are noted into the KG and listed with the web systems.
#  User intention (Andrew, 2026-11-02): "the best practice for a code part in
#    the warp to be obvious to models ... a system or web in the kg."
# ============================================================================
"""Tests that each code file's practices are found from the record and offered to a model working on it."""
from __future__ import annotations

from contextlib import contextmanager

import inspect
from pathlib import Path

from warp2.webs import practice
from warp2.webs.home import db
from warp2.webs.practice import PracticeUse, Strengths
from warp2.webs.practice_sources import AndrewsWords, BuildRecord, Neighbours
from warp2.webs.reader import WebReader

DESIGN = '''"""Andrew's design."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EYE = ROOT / "projects" / "behemoth_eye" / "eye"


def _text(path):
    return path.read_text(encoding="utf-8")


def test_one_node_at_birth():
    """Andrew (muse-540): "It should never start off with more than a single node." """
    from warp2.grow import born
    assert born.NODES == 1, "one node"
    assert "flower=True" in _text(EYE / "painter.py")


def test_no_words_is_no_practice():
    assert True
'''

LOG = """# Build log

## 10. First try at the painter - 2026-10-01 (Codex)

Changed projects/behemoth_eye/eye/painter.py to paint in halves.

## 11. Painter paints flowers - 2026-10-02 (Claude)

This reverted build 10. projects/behemoth_eye/eye/painter.py now lays flower points.
Test: projects/behemoth_eye/eye/tests/test_flowers.py fails on the old code, passes on the new.
Header checks of warp2/grow/checker.py clean.

## 12. Hourly check - 2026-10-03 (Antigravity)

Ran projects/behemoth_eye/eye/tests/test_flowers.py: passed. Read warp2/grow/born.py.

## 13. Born with one node, said again - 2026-10-04 (Claude)

warp2/grow/born.py keeps NODES = 1. Test: warp2/grow/tests/test_born.py failed on the old code, passes on the new.
"""


BORN = """# WARP2/warp2/grow/born.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/grow/born.py
#  Used by   : warp2/grow/{seedling,gone}.py,
#              eye/ladder/flower.py.
#  Uses      : (stdlib) nothing.
#  Description:
#    Mentions projects/behemoth_eye/eye/painter.py in passing, which is not a neighbour.
#  User intention (Andrew): one node.
# ============================================================================
NODES = 1
"""


GLIMPSE = """# WARP2/projects/behemoth_eye/eye/ladder/glimpse.py
#  Used by   : ladder/flower.py (named from its own package).
#  Uses      : numpy.
"""


def _tree(root):
    """Intention: a small warp tree — the design test, the log, and the files they name."""
    for rel, text in {
        "design/tests/test_andrews_design.py": DESIGN,
        "docs/BUILD_LOG.md": LOG,
        "projects/behemoth_eye/eye/painter.py": "# painter\n",
        "projects/behemoth_eye/eye/tests/test_flowers.py": "# test\n",
        "warp2/grow/born.py": BORN,
        "warp2/grow/seedling.py": "# seedling\n",
        "projects/behemoth_eye/eye/ladder/flower.py": "# flower\n",
        "projects/behemoth_eye/eye/ladder/glimpse.py": GLIMPSE,
        "warp2/grow/checker.py": "# the tree's checker\n",
        "warp2/grow/tests/test_born.py": "# test\n",
    }.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")
    (root / "state").mkdir(exist_ok=True)
    return root


class _Store:
    """Intention: a stand-in base — keeps asserted facts, answers current(subject=), and knows its speaker."""

    def __init__(self):
        self.facts = []
        self.spoke = []

    def assert_fact(self, subject, relation, obj=None, attr=None, value=None, **_):
        self.facts.append({"subject": subject, "relation": relation, "object": obj, "attr": attr, "value": value})
        return f"k{len(self.facts)}"

    def current(self, subject=None, **_):
        return [f for f in self.facts if subject is None or f["subject"] == subject]

    @contextmanager
    def as_source(self, level):
        self.spoke.append(level)
        yield


def test_andrews_design_tests_are_given_practices_on_the_files_they_guard(tmp_path):
    """Intention: the docstring is the practice, the first assert its example, the files read and imported its parts;
    a test with no words gives none."""
    root = _tree(tmp_path)
    found = AndrewsWords(root).practices()
    assert [p.pid for p in found] == ["practice:andrew:test_one_node_at_birth"]
    p = found[0]
    assert "It should never start off with more than a single node." in p.says
    assert p.example == 'assert born.NODES == 1, "one node"'
    assert p.on == {"warp2/grow/born.py": 1.0, "projects/behemoth_eye/eye/painter.py": 1.0}
    assert p.origin == "given"


def test_builds_undone_and_proven_become_practices_warmer_when_newer(tmp_path):
    """Intention: build 10 (undone by 11) is a do-not-repeat; 11 and 13 are proven; the hourly check is nothing;
    a test file is the example, not a part; a file named only in the Test: part is no part; on painter.py the newer
    practice is the warmer."""
    root = _tree(tmp_path)
    found = {p.pid: p for p in BuildRecord(root, root / "state").practices()}
    assert set(found) == {"practice:build:10:undone", "practice:build:11:proven", "practice:build:13:proven"}
    undone = found["practice:build:10:undone"]
    assert undone.says == "Undone by build 11; do not repeat: First try at the painter"
    assert undone.example == "What replaced it (build 11): Painter paints flowers"
    proven = found["practice:build:11:proven"]
    assert list(proven.on) == ["projects/behemoth_eye/eye/painter.py"]
    assert proven.example == "Proved by projects/behemoth_eye/eye/tests/test_flowers.py"
    assert all("warp2/grow/checker.py" not in p.on for p in found.values()), "named only in Test: is no part"
    painter = "projects/behemoth_eye/eye/painter.py"
    # painter.py: builds 10 (undone) and 11 named it -> held 1 of 2 -> rate (1+1)/(2+2) = 0.5;
    # two practices on it, oldest 1/2, newest 2/2.
    assert undone.on[painter] == 0.25 and proven.on[painter] == 0.5


def test_a_turn_writes_a_growing_number_of_practices_and_makes_the_webs(tmp_path):
    """Intention: turn one puts 1 practice in the base (his words first), turn two 2 more, and so on; only written
    practices are web members; every write goes through the arbiter at the practice's own level."""
    root = _tree(tmp_path)
    state, store = root / "state", _Store()
    first = practice.write(state, store, root)
    assert first["found"] == 5 and first["written"] == 1
    said = {f["attr"]: f["value"] for f in store.current("practice:andrew:test_one_node_at_birth")}
    assert said["kind"] == "practice" and said["practice_kind"] == "andrew" and "single node" in said["says"]
    assert store.spoke == [5]
    con = db(state)
    members = {s for (s,) in con.execute("SELECT subject FROM member WHERE web = 'practice:warp2/grow/born.py'")}
    con.close()
    assert members == {"warp2/grow/born.py", "practice:andrew:test_one_node_at_birth"}
    second = practice.write(state, store, root)
    assert "found" not in second and second["written"] == 2
    third = practice.write(state, store, root)
    assert third["written"] == 2 and third["webs"] == 4, "born, painter, and born's two neighbours"


def test_a_model_on_a_file_or_a_part_of_it_is_offered_the_files_practices(tmp_path):
    """Intention: the reader offers practices for "born.py" and for "born.py::grow", never the focus or file itself."""
    root = _tree(tmp_path)
    state, store = root / "state", _Store()
    for _ in range(4):
        practice.write(state, store, root)
    reader = WebReader(state)
    whole = {s for s, _w, web in reader.offer("warp2/grow/born.py")}
    part = {s for s, _w, web in reader.offer("warp2/grow/born.py::grow")}
    assert "practice:andrew:test_one_node_at_birth" in whole and "practice:build:13:proven" in whole
    assert whole == part and "warp2/grow/born.py" not in part
    webs = {web for _s, _w, web in reader.offer("warp2/grow/born.py::grow")}
    assert webs == {"practice:warp2/grow/born.py"}


def test_a_practice_no_longer_found_is_closed_with_the_date_not_deleted(tmp_path):
    """Intention: when the log says build 13 was undone, its proven practice closes and a do-not-repeat takes its
    place; the closed row stays, and the base is told when it closed."""
    root = _tree(tmp_path)
    state, store = root / "state", _Store()
    for _ in range(4):
        practice.write(state, store, root)
    with (root / "docs" / "BUILD_LOG.md").open("a", encoding="utf-8") as log:
        log.write("\n## 14. Born rule moved - 2026-10-05 (Claude)\n\nThis reverted build 13; warp2/grow/born.py moved.\n")
    said = practice.write(state, store, root)
    assert said["closed"] == 1
    con = db(state)
    row = con.execute("SELECT closed FROM practice WHERE id = 'practice:build:13:proven'").fetchone()
    new = con.execute("SELECT closed FROM practice WHERE id = 'practice:build:13:undone'").fetchone()
    con.close()
    assert row is not None and row[0]
    assert new is not None and new[0] is None
    assert any(f["attr"] == "closed_at" for f in store.current("practice:build:13:proven"))


def test_a_header_names_the_files_next_to_it_both_ways(tmp_path):
    """Intention: "Used by" with braces across names and an eye/ path; only files that exist; both ways; the
    Description is not read."""
    root = _tree(tmp_path)
    near = Neighbours(root).of(["warp2/grow/born.py"])
    assert near["warp2/grow/born.py"] == {"warp2/grow/seedling.py", "projects/behemoth_eye/eye/ladder/flower.py"}
    assert near["warp2/grow/seedling.py"] == {"warp2/grow/born.py"}
    glimpse = "projects/behemoth_eye/eye/ladder/glimpse.py"
    assert Neighbours(root).named(glimpse) == ["projects/behemoth_eye/eye/ladder/flower.py"], "from its own package"


def test_a_neighbour_brings_its_practices_shared_and_the_tree_rule_comes_whole():
    """Intention: f has 2 neighbours with practices -> each brings at its strength / 3; f's own copy is not lowered;
    the tree rule is whole on every .py web; a given practice is not moved by use, a recorded one is."""
    on = {"a.py": [("practice:build:1:proven", 0.9, "proven", "done"), ("practice:tree:x", 1.0, "tree", "given")],
          "b.py": [("practice:andrew:t", 1.0, "andrew", "given")],
          "f.py": [("practice:build:2:proven", 0.5, "proven", "done")]}
    near = {"f.py": {"a.py", "b.py", "z.py"}}
    members = Strengths(on, near, {"practice:build:1:proven": (0.0, 2.0), "practice:andrew:t": (0.0, 9.0)}).of()
    f = members["f.py"]
    assert f["practice:build:2:proven"] == 0.5
    assert f["practice:build:1:proven"] == round((0.9 + 0.0) / 3.0 / 3.0, 6)
    assert f["practice:andrew:t"] == round(1.0 / 3.0, 6)
    assert f["practice:tree:x"] == 1.0 and members["b.py"]["practice:tree:x"] == 1.0
    assert members["a.py"]["practice:build:1:proven"] == round(0.9 / 3.0, 6)


def test_each_practice_keeps_its_own_use_record_and_it_rebuilds_from_the_log(tmp_path):
    """Intention: only practice facts brought by a practice web count, shared by weight; the log rebuilds the same."""
    state = tmp_path / "state"
    items = [{"subject": "practice:andrew:t", "via": "practice:a.py", "weight": 0.3},
             {"subject": "practice:build:1:proven", "via": "practice:a.py", "weight": 0.1},
             {"subject": "practice:build:1:proven", "via": "use:x", "weight": 5.0},
             {"subject": "a.py", "via": "", "weight": 1.0}]
    use = PracticeUse(state)
    assert use.credit(items, passed=True) == {"practices": 2}
    use.credit(items, passed=False)
    con = db(state)
    before = {r[0]: (round(r[1], 6), round(r[2], 6)) for r in con.execute("SELECT practice, got, n FROM practice_use")}
    con.close()
    assert before == {"practice:andrew:t": (0.75, 1.5), "practice:build:1:proven": (0.25, 0.5)}
    assert use.rebuild() == 2
    con = db(state)
    after = {r[0]: (round(r[1], 6), round(r[2], 6)) for r in con.execute("SELECT practice, got, n FROM practice_use")}
    con.close()
    assert after == before
    assert use.credit([{"subject": "a.py", "via": "use:x", "weight": 1.0}], passed=True) == {"practices": 0}


def test_the_practice_webs_cross_the_other_webs_and_keep_the_oracles_apart(tmp_path):
    """Intention: a task web holding born.py crosses its practice web in web_cross; a practice the oracle set apart
    from born.py's web is not put back."""
    root = _tree(tmp_path)
    state, store = root / "state", _Store()
    con = db(state)
    with con:
        con.execute("INSERT INTO web VALUES ('task:t1', 'task', 't1', 2, 0.5, 0, 0, 0)")
        con.executemany("INSERT INTO member VALUES (?, ?, ?)",
                        [("task:t1", "warp2/grow/born.py", 1.0), ("task:t1", "something", 1.0)])
        con.execute("INSERT INTO decision VALUES (?, ?, ?, ?, ?, ?)",
                    ("apart:warp2/grow/born.py|practice:build:13:proven", "out", 2, "", 0, 0))
    con.close()
    for _ in range(4):
        said = practice.write(state, store, root)
    assert said["left_apart"] == 1 and "task" in said["crosses_kinds"]
    con = db(state)
    cross = con.execute("SELECT shared FROM web_cross WHERE a = 'practice:warp2/grow/born.py' AND b = 'task:t1'").fetchone()
    members = {s for (s,) in con.execute("SELECT subject FROM member WHERE web = 'practice:warp2/grow/born.py'")}
    seedling = {s for (s,) in con.execute("SELECT subject FROM member WHERE web = 'practice:warp2/grow/seedling.py'")}
    con.close()
    assert cross == (1,)
    assert "practice:build:13:proven" not in members and "practice:andrew:test_one_node_at_birth" in members
    assert "practice:andrew:test_one_node_at_birth" in seedling, "a neighbour with no practices of its own gets them"


def test_the_practice_web_is_joined_to_the_kg_and_the_web_systems():
    """Intention: the web tags note practice webs with their members by default; the KG's web systems list it; the
    loop credits each practice in a slice."""
    from warp2.store.webs import WebFormer
    from warp2.webs import web_tags
    assert "practice" in inspect.signature(web_tags.note).parameters["noted_kinds"].default
    assert WebFormer().get_web("practice") is not None
    loop = (Path(__file__).resolve().parents[2] / "work" / "loop.py").read_text(encoding="utf-8")
    assert "PracticeUse(self.state).credit(items, passed)" in loop
