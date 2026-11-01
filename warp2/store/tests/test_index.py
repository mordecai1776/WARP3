# WARP2/warp2/store/tests/test_index.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/store/tests/test_index.py
#  Used by   : pytest.
#  Uses      : warp2/store/index.py, warp2/store/store.py.
#  Description:
#    Holds the structural index to the four things that make it worth having:
#    it finds where a symbol lives, it links a caller to what it calls, it
#    re-reads only what changed, and it never states an edge it is not sure of.
#  User intention (Andrew):
#    WARP knew 30,446 things and still could not find the file to change. In
#    the 2026 study an index of exactly this shape moved localisation from
#    44.3% to 84.5%. These tests are what keep it honest as it grows.
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.store.index import Indexer, read_structure, symbol_id
from warp2.store.store import Store


def _tree(tmp_path):
    root = tmp_path / "src"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "engine.py").write_text(
        "import json\n"
        "from pkg.util import helper\n"
        "\n"
        "class Engine:\n"
        "    def start(self):\n"
        "        return helper()\n"
        "\n"
        "def run():\n"
        "    return Engine().start()\n",
        encoding="utf-8",
    )
    (root / "pkg" / "util.py").write_text(
        "def helper():\n    return 1\n", encoding="utf-8"
    )
    return root


def _store(tmp_path):
    return Store(tmp_path / "state", run="r1")


def test_it_finds_where_a_symbol_is_defined(tmp_path):
    store = _store(tmp_path)
    Indexer(store, _tree(tmp_path)).index()
    defined = {f["object"] for f in store.current(relation="defines")}
    assert symbol_id("pkg/engine.py", "Engine.start") in defined
    assert symbol_id("pkg/util.py", "helper") in defined


def test_a_caller_is_linked_to_what_it_calls_at_symbol_grain(tmp_path):
    # Intention: "what calls this" is only useful at the grain a person edits
    # at, so a call is attributed to the function it sits in, not to the file.
    store = _store(tmp_path)
    Indexer(store, _tree(tmp_path)).index()
    edges = {(f["subject"], f["object"]) for f in store.current(relation="depends_on")}
    assert (symbol_id("pkg/engine.py", "Engine.start"),
            symbol_id("pkg/util.py", "helper")) in edges


def test_what_would_break_is_the_same_edges_read_backwards(tmp_path):
    store = _store(tmp_path)
    Indexer(store, _tree(tmp_path)).index()
    callers = {f["subject"] for f in store.related(
        symbol_id("pkg/util.py", "helper"), ("depends_on",), backward=True)}
    assert symbol_id("pkg/engine.py", "Engine.start") in callers


def test_imports_and_containment_are_stated(tmp_path):
    store = _store(tmp_path)
    Indexer(store, _tree(tmp_path)).index()
    imports = {f["object"] for f in store.current(subject="pkg/engine.py", relation="depends_on")}
    assert "json" in imports and "pkg.util" in imports
    contained = {f["object"] for f in store.current(subject="pkg", relation="contains")}
    assert contained == {"pkg/engine.py", "pkg/util.py"}


def test_only_the_files_that_changed_are_read_again(tmp_path):
    # Intention: the whole incremental mechanism, and the reason an index stays
    # current in practice — a re-index that costs a full re-read gets skipped.
    root = _tree(tmp_path)
    store = _store(tmp_path)
    indexer = Indexer(store, root)
    first = indexer.index()
    assert first["changed"] == 2

    second = indexer.index()
    assert second["changed"] == 0 and second["unchanged"] == 2 and second["stated"] == 0

    (root / "pkg" / "util.py").write_text(
        "def helper():\n    return 2\n\ndef extra():\n    return 3\n", encoding="utf-8")
    third = indexer.index()
    assert third["changed"] == 1 and third["unchanged"] == 1


def test_what_a_changed_file_used_to_say_stops_being_true_without_being_lost(tmp_path):
    root = _tree(tmp_path)
    store = _store(tmp_path)
    indexer = Indexer(store, root)
    indexer.index()
    (root / "pkg" / "util.py").write_text("def renamed():\n    return 1\n", encoding="utf-8")
    indexer.index()

    current = {f["object"] for f in store.current(subject="pkg/util.py", relation="defines")}
    assert current == {symbol_id("pkg/util.py", "renamed")}
    # Intention: the old symbol is not deleted — it is ended, with a reason, so
    # "what did this file define last week" is still answerable.
    ever = {(f["object"], f["reason"]) for f in store.history("pkg/util.py")
            if f["relation"] == "defines"}
    assert (symbol_id("pkg/util.py", "helper"), "file changed") in ever


def test_an_edge_it_cannot_be_sure_of_is_not_stated(tmp_path):
    # Intention: a wrong edge is worse than a missing one. A missing edge makes
    # someone look; a wrong one makes them stop looking.
    root = tmp_path / "src"
    (root).mkdir()
    (root / "a.py").write_text("def run():\n    return 1\n", encoding="utf-8")
    (root / "b.py").write_text("def run():\n    return 2\n", encoding="utf-8")
    (root / "c.py").write_text("def go():\n    return run()\n", encoding="utf-8")
    store = _store(tmp_path)
    report = Indexer(store, root).index()
    assert report["ambiguous_calls"] >= 1
    edges = {(f["subject"], f["object"]) for f in store.current(relation="depends_on")}
    assert not any(target.endswith("::run") for _, target in edges)


def test_a_call_to_something_outside_the_tree_is_counted_not_guessed(tmp_path):
    root = tmp_path / "src"
    root.mkdir()
    (root / "a.py").write_text("def go():\n    return len([1])\n", encoding="utf-8")
    store = _store(tmp_path)
    report = Indexer(store, root).index()
    assert report["unresolved_calls"] >= 1
    assert report["ambiguous_calls"] == 0


def test_a_file_that_does_not_parse_is_reported_and_does_not_stop_the_index(tmp_path):
    # Intention: an index that dies on one broken file indexes nothing — and a
    # tree being built by a model always has a broken file in it.
    root = tmp_path / "src"
    root.mkdir()
    (root / "broken.py").write_text("def (:\n", encoding="utf-8")
    (root / "fine.py").write_text("def ok():\n    return 1\n", encoding="utf-8")
    store = _store(tmp_path)
    report = Indexer(store, root).index()
    assert report["unparsed"] == 1 and report["seen"] == 2
    assert {f["object"] for f in store.current(subject="fine.py", relation="defines")} == {
        symbol_id("fine.py", "ok")}


def test_reading_structure_is_separable_from_writing_facts():
    # Intention: parsing and storing are two jobs, so each can be wrong on its
    # own and be found on its own.
    structure = read_structure("class A:\n    def m(self):\n        return q()\n", "x.py")
    assert structure["defines"] == ["A", "A.m"]
    assert structure["calls"] == [("A.m", "q")]
    assert structure["parsed"] is True


def test_a_big_tree_can_be_indexed_in_bites(tmp_path):
    """A first pass over an enormous tree must not be one action that will be
    cancelled — and taking it in bites has to actually FINISH the tree.

    Intention: THE BITES MUST ADVANCE. This asserted `seen == 4` twice and
    passed, which looked like taking a tree in pieces and was really the same
    four files being re-read forever: bounding on files SEEN filled the count
    on the unchanged ones and never reached file five. A tree larger than the
    limit could never be indexed however many passes ran. The bound is on what
    is CHANGED now — the part that writes — so each pass skips what is already
    known and moves on.
    """
    root = tmp_path / "src"
    root.mkdir()
    for i in range(10):
        (root / f"m{i}.py").write_text(f"def f{i}():\n    return {i}\n", encoding="utf-8")
    store = _store(tmp_path)
    indexer = Indexer(store, root)

    first = indexer.index(limit=4)
    assert first["changed"] == 4 and first["more_to_index"] is True

    second = indexer.index(limit=4)
    assert second["changed"] == 4, "the next four, not the same four"
    assert second["unchanged"] == 4, "and it walked past the ones already done"

    third = indexer.index(limit=4)
    assert third["changed"] == 2, "the last two"
    assert third["more_to_index"] is False, "and it says the tree is finished"

    # THE PROPERTY THAT WAS MISSING: every file is indexed in the end.
    fourth = indexer.index(limit=4)
    assert fourth["changed"] == 0 and fourth["unchanged"] == 10


def test_a_folder_set_aside_is_not_indexed(tmp_path):
    """RETIRED CODE STAYS RETIRED.

    Intention: the 2026-09-07 vault recovery left seven `_retired_phantom_tests`
    folders and a `_staging` folder under `projects/`. Those files were retired
    precisely BECAUSE they import names that have never existed in this tree.
    Indexing them states `imports` facts about ghosts, and sourcing then raises
    `revise` work on files somebody already decided were dead — a model call
    each, to repair something nobody wants repaired.
    """
    from warp2.store.index import Indexer
    from warp2.store.store import Store

    root = tmp_path / "tree"
    (root / "live").mkdir(parents=True)
    (root / "live" / "real.py").write_text("def hold(n):\n    return n\n", encoding="utf-8")
    (root / "_retired_phantom_tests").mkdir(parents=True)
    (root / "_retired_phantom_tests" / "test_ghost.py").write_text(
        "from artifact import Artifact\n", encoding="utf-8")
    (root / "live" / "_staging").mkdir(parents=True)
    (root / "live" / "_staging" / "half.py").write_text("def x():\n    return 1\n", encoding="utf-8")

    store = Store(tmp_path / "state")
    Indexer(store, root).index()

    known = {fact["subject"] for fact in store.current(attr="content_digest")}
    assert "live/real.py" in known
    assert not [name for name in known if "_retired" in name or "_staging" in name]


def test_what_the_tree_no_longer_contains_is_forgotten(tmp_path):
    """A DELETED FILE STOPS DEFINING THINGS.

    Intention: indexing stated what the tree contains and nothing ever retired
    what it stopped containing. A file a person deleted kept its `defines` and
    `depends_on` facts for ever, so sourcing could raise `connect` or `revise`
    work about code that is not there. The same hole left 67 already-indexed
    `_retired_*` and `_staging` files in the graph when those folders were set
    aside on 2026-09-07.
    """
    from warp2.store.index import Indexer
    from warp2.store.store import Store

    root = tmp_path / "tree"
    (root / "live").mkdir(parents=True)
    (root / "live" / "here.py").write_text("def hold(n):\n    return n\n", encoding="utf-8")
    (root / "live" / "leaving.py").write_text("def gone(n):\n    return n\n", encoding="utf-8")

    store = Store(tmp_path / "state")
    indexer = Indexer(store, root)
    indexer.index()
    assert store.current(subject="live/leaving.py", relation="defines")

    (root / "live" / "leaving.py").unlink()
    swept = indexer.forget_what_is_gone()

    assert swept["gone"] == ["live/leaving.py"]
    assert not store.current(subject="live/leaving.py", relation="defines")
    assert not store.current(subject="live/leaving.py", attr="content_digest")
    # And the file that is still there is untouched.
    assert store.current(subject="live/here.py", relation="defines")


def test_a_bounded_index_pass_never_forgets_what_it_simply_did_not_visit(tmp_path):
    """THE TRAP IN THE OBVIOUS VERSION OF THAT SWEEP.

    Intention: indexing is bounded to a few files a pass, so most known files
    are not visited on any given pass. A sweep written as "retire whatever I
    did not see" would erase the whole index the first time it ran on a large
    tree. It asks the filesystem instead.
    """
    from warp2.store.index import Indexer
    from warp2.store.store import Store

    root = tmp_path / "tree"
    root.mkdir()
    for n in range(6):
        (root / f"part{n}.py").write_text(f"def thing{n}():\n    return {n}\n", encoding="utf-8")

    store = Store(tmp_path / "state")
    indexer = Indexer(store, root)
    indexer.index()
    indexer.index(limit=1)
    swept = indexer.forget_what_is_gone()

    assert swept["gone"] == [] and swept["retired"] == 0
    assert len(store.current(attr="content_digest")) == 6


def test_a_web_page_research_read_is_never_a_gone_file(tmp_path):
    """Intention: found in the 2026-09-24 run — every arxiv page research had
    read was retired as "the file is gone", because its digest looked like a
    file's. A page was never in the tree, so the sweep leaves it alone."""
    from warp2.store.index import Indexer
    from warp2.store.store import Store

    root = tmp_path / "tree"
    root.mkdir()
    store = Store(tmp_path / "state")
    store.assert_fact("https://arxiv.org/abs/1234.5678", "has", attr="content_digest", value="d")
    swept = Indexer(store, root).forget_what_is_gone()
    assert swept["gone"] == [] and swept["retired"] == 0
    assert store.current(subject="https://arxiv.org/abs/1234.5678", attr="content_digest")


def test_the_set_aside_rule_is_about_the_tree_not_the_machine(tmp_path):
    """A TREE UNDER A FOLDER NOBODY CHOSE MUST STILL BE INDEXED.

    Intention: the rule was asked of the absolute path, so a checkout living
    under `/_work/`, or in a home directory called `_me`, would have set aside
    every file it contained and indexed nothing — silently, reporting success.
    The rule is about where a file sits in the PROJECT.
    """
    from warp2.store.index import Indexer, _set_aside
    from warp2.store.store import Store

    assert _set_aside(Path("projects/x/_staging/a.py")) is True
    assert _set_aside(Path("projects/x/live/a.py")) is False

    root = tmp_path / "_awkward" / "tree"
    (root / "live").mkdir(parents=True)
    (root / "live" / "real.py").write_text("def hold(n):\n    return n\n", encoding="utf-8")

    store = Store(tmp_path / "state")
    Indexer(store, root).index()
    assert "live/real.py" in {f["subject"] for f in store.current(attr="content_digest")}


def test_qualified_attribute_calls_and_imports_disambiguate_same_name(tmp_path):
    """When multiple modules define the same function name, qualified calls resolve accurately."""
    root = tmp_path / "src"
    (root / "pkg").mkdir(parents=True)
    # mod_a defines verify
    (root / "pkg" / "mod_a.py").write_text("def verify():\n    return 'a'\n", encoding="utf-8")
    # mod_b defines verify
    (root / "pkg" / "mod_b.py").write_text("def verify():\n    return 'b'\n", encoding="utf-8")
    # caller imports mod_a and calls mod_a.verify()
    (root / "pkg" / "caller.py").write_text(
        "from pkg import mod_a\n"
        "def check():\n"
        "    return mod_a.verify()\n",
        encoding="utf-8"
    )

    store = _store(tmp_path)
    report = Indexer(store, root).index()
    assert report["ambiguous_calls"] == 0
    edges = {(f["subject"], f["object"]) for f in store.current(relation="depends_on")}
    assert (symbol_id("pkg/caller.py", "check"),
            symbol_id("pkg/mod_a.py", "verify")) in edges
    assert (symbol_id("pkg/caller.py", "check"),
            symbol_id("pkg/mod_b.py", "verify")) not in edges

