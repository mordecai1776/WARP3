# WARP3/projects/behemoth_eye/eye/tests/test_a_concept_wakes_by_its_own_tree.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_concept_wakes_by_its_own_tree.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : eye/tree_wake.py (TreeWake); eye/dependencies.py (Dependencies.share); eye/prerequisites.py
#              (PrerequisiteBook); eye/eye.py (Eye.see, Eye.save, Eye.load); eye/lesson_look.py (WholeTag, Fired);
#              eye/warp_eye.py (WEB).
#  Description:
#    The tree is the activation (BUILD_LOG 2950). Checked: how much of what a concept usually rests on is on a
#    piece; a token's pair and a concept whose own name is given wake; a concept nothing feeds does not wake where the piece
#    comes with tokens, and on a raw piece the trees do not say; a
#    concept wakes with the whole of its tree until it has fired, then with at least the least share it has fired
#    with; a named part or a sub-concept on the piece wakes its whole; what it fired with is kept and put back;
#    in a real look no activation node is asked; a label's tree is written only where the label is given and
#    never holds a label that was not given there; and after two labelled looks a quiet look at the piece wakes
#    the label by its tree and a piece with none of its tree does not.
#  User intention (Andrew, 2026-12-14 17:49): "We should also sit there and figure out a better system than the
#    node activation system for actually activating the concept pairs, since we're doing it in trees." (17:59, to
#    "The tree is the activation. A concept wakes by how much of its own tree has fired, measured against its own
#    usual. The pair then says is or is not. No learned node."): "lets go with one".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye.dependencies import Dependencies  # noqa: E402
from behemoth_eye.eye.lesson_look import Fired, WholeTag  # noqa: E402
from behemoth_eye.eye.prerequisites import PrerequisiteBook  # noqa: E402
from behemoth_eye.eye.tree_bottom import given_label  # noqa: E402
from behemoth_eye.eye.tree_wake import TreeWake  # noqa: E402
from behemoth_eye.eye.warp_eye import WEB  # noqa: E402


def _pair(kind: str, by: str = "") -> SimpleNamespace:
    """Intention: just what the trees read of a pair - its kind and who gave it."""
    return SimpleNamespace(kind=kind, defined_by=by, holds={})


def _wake(deps=None, book=None) -> TreeWake:
    """Intention: a waker over stand-in pairs - three tokens, a label, a hidden concept and a sub-concept."""
    pairs = {"ear": _pair("synthetic", "the WARP"), "tail": _pair("synthetic", "the WARP"),
             "fin": _pair("synthetic", "the WARP"), "cat": _pair("synthetic", "lesson"), "shape": _pair("hidden"),
             "dress": _pair("concept"), "collar": _pair("concept"), "cat paw": _pair("concept")}
    return TreeWake(SimpleNamespace(pairs=pairs), deps or Dependencies(), lambda: book)


def test_how_much_of_what_a_concept_usually_rests_on_is_here():
    """Intention: only the feeders it rests on at least as much as its usual feeder count; all of them here is 1,
    half of them (by weight) is a half, none is 0, and a concept nothing feeds has no share."""
    deps = Dependencies()
    deps.saw("cat", {"ear": 4.0, "tail": 4.0, "odd": 1.0})
    assert deps.share("cat", {"ear", "tail"}) == 1.0 and deps.share("cat", {"ear", "tail", "odd"}) == 1.0
    assert deps.share("cat", {"tail", "odd"}) == 0.5 and deps.share("cat", {"odd"}) == 0.0
    assert deps.share("nothing feeds this", {"ear"}) is None


def test_a_tokens_pair_and_a_given_label_wake_and_an_unfed_concept_does_not_where_there_are_tokens():
    """Intention: the token's pair by its token; the label because the lesson gave it; a concept nothing feeds
    cannot fire without previous concepts on a piece that comes with tokens."""
    wake = _wake()
    said = wake.asked(["ear", "cat", "shape"], {"ear", "cat"}, {"ear", "cat"})
    assert said["ear"] == 1.0 and said["cat"] == 1.0 and said["shape"] < 0.0
    assert TreeWake.pick(said, set()) == ["ear", "cat"] and TreeWake.pick(said, {"ear"}) == ["cat"]


def test_on_a_raw_piece_the_trees_do_not_say_for_a_concept_nothing_feeds():
    """Intention: a piece that comes with no tokens (nothing, or only a label) has nothing for a tree to rest on -
    a concept nothing feeds is not answered for there, and is listed for whoever can say; where the piece comes
    with a token it is answered: it does not wake."""
    wake = _wake()
    assert wake.asked(["shape"], set(), set()) == {} and wake.bare == ["shape"]
    assert wake.asked(["shape"], {"cat"}, {"cat"}) == {} and wake.bare == ["shape"]
    assert wake.asked(["shape"], {"ear"}, {"ear"})["shape"] < 0.0 and wake.bare == []


def test_a_concept_wakes_with_the_whole_of_its_tree_until_it_has_fired_then_by_the_least_it_fired_with():
    """Intention: before it has fired with its tree, only the whole of what it usually rests on wakes it; a
    lesson that gives it on a piece with half of its tree wakes it there all the same, and having fired with
    half, half wakes it from then on."""
    deps = Dependencies()
    deps.saw("cat", {"ear": 4.0, "tail": 4.0})
    wake = _wake(deps)
    assert wake.asked(["cat"], {"ear", "tail"}, {"ear", "tail"})["cat"] >= 0.0
    assert wake.asked(["cat"], {"tail"}, {"tail"})["cat"] < 0.0
    assert wake.asked(["cat"], {"fin"}, {"fin"})["cat"] < 0.0
    wake.asked(["cat"], {"ear", "tail"}, {"ear", "tail"})
    wake.fired("cat")
    assert wake.least == {"cat": 1.0} and wake.asked(["cat"], {"tail"}, {"tail"})["cat"] < 0.0
    assert wake.asked(["cat"], {"tail", "cat"}, {"tail", "cat"})["cat"] == 1.0
    wake.fired("cat")
    assert wake.least == {"cat": 0.5} and wake.asked(["cat"], {"tail"}, {"tail"})["cat"] >= 0.0


def test_a_named_part_and_a_sub_concept_wake_their_whole():
    """Intention: the book's part wakes its whole and "cat paw" wakes "cat", whatever their own trees say."""
    book = PrerequisiteBook()
    book.link("dress", ["collar"])
    wake = _wake(book=book)
    said = wake.asked(["dress", "cat"], {"collar", "cat paw"}, set())
    assert said["dress"] == 1.0 and said["cat"] == 1.0
    assert wake.asked(["dress", "cat"], {"fin"}, {"fin"}) == {"dress": -1.0, "cat": -1.0}


def test_what_a_concept_fired_with_is_kept_and_put_back():
    """Intention: the least shares go out as plain data and come back; an Eye kept before this has none."""
    wake = _wake()
    wake.least = {"cat": 0.75}
    other = _wake()
    other.restore(wake.kept())
    assert other.least == {"cat": 0.75}
    other.restore(None)
    assert other.least == {}


def _piece(eye, tokens):
    """Intention: a web piece with these tokens on it."""
    data, meta = eye.heads.readers[WEB].read({t: 1.0 for t in tokens})
    return eye.heads.take(WEB, data, meta)


def test_in_a_real_look_no_activation_node_is_asked_and_the_tree_wakes_the_label(monkeypatch, tmp_path):
    """Intention: two labels each taught two looks. No look asks an activation node. Each label's tree holds
    its own piece's tokens and no label. A quiet look at one label's piece wakes that label; the other label,
    none of whose tree is there, does not wake. Saved and loaded, the Eye still knows what each fired with."""
    eye = Eye(slots=2, device="cpu")
    asked_nodes = []
    monkeypatch.setattr(eye.concept_activation, "shares",
                        lambda state, among=None: asked_nodes.append(among) or {})
    kinds = {"animal: cat": ["ear", "whisker"], "animal: bird": ["wing", "beak"]}
    for _ in range(2):  # fault: ok Andrew's own number - "AND IT COULD GROW FROM TWO"
        for label, tokens in kinds.items():
            taken = _piece(eye, tokens)
            eye.see(taken, person_tags=[WholeTag.of(label, taken)])
    assert asked_nodes == []
    pairs = eye.concepts.pairs
    for label, tokens in kinds.items():
        under = set(eye.concept_dependencies.under(label))
        assert under & set(tokens), (label, under)
        assert not [n for n in under if n in pairs and given_label(pairs[n])], (label, under)
    woke = []
    real = eye.concept_cycle.wake.pick
    monkeypatch.setattr(eye.concept_cycle.wake, "pick", lambda said, fired: woke.append(real(said, fired)) or woke[-1])
    taken = _piece(eye, kinds["animal: cat"])
    seen = eye.see(taken, quiet=True)
    names = {name for cycle in woke for name in cycle}
    assert "animal: cat" in names and "animal: bird" not in names
    assert set(Fired.of(seen, list(kinds), whole=tuple(int(n) for n in taken.data.shape[1:]))) <= {"animal: cat"}
    least = dict(eye.concept_cycle.wake.least)
    eye.save(tmp_path / "eye.pt")
    assert Eye.load(tmp_path / "eye.pt", device="cpu").concept_cycle.wake.least == least
