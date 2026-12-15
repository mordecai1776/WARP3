# WARP3/projects/behemoth_eye/eye/tests/test_a_concept_is_asked_only_when_it_is_fed.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_concept_is_asked_only_when_it_is_fed.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : eye/fed.py (Fed, given_with); eye/dependencies.py (Dependencies.feeds, fed);
#              eye/prerequisites.py (PrerequisiteBook); eye/activation.py (ActivationNodes.shares among);
#              eye/tags.py (TagLayer.given); the Eye and its web head (one look, end to end); torch.
#  Description:
#    The trees decide who may be asked (BUILD_LOG 2924). Checked: a token's pair is asked only when its token is
#    on the piece; a holder when a token it holds is; a concept when what it fired on top of, a named part, or a
#    sub-concept of its name is on the piece or has fired - a layer at a time; a concept nothing feeds yet is
#    asked until its first link and waits for its feeders after; the nodes read only the names asked; and a real
#    look at a piece with two tokens never asks another token's pair.
#  User intention (Andrew, 2026-12-13 13:51): "The concepts should fire in layers and they should feed into each
#    other. That should narrow them down because they should form trees that funnel into bigger concepts."
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye.activation import ActivationNodes  # noqa: E402
from behemoth_eye.eye.dependencies import Dependencies  # noqa: E402
from behemoth_eye.eye.fed import Fed, given_with  # noqa: E402
from behemoth_eye.eye.prerequisites import PrerequisiteBook  # noqa: E402
from behemoth_eye.eye.warp_eye import WEB  # noqa: E402

MANY = 1000  # fault: ok stand-in token pairs, far more than any piece gives


def _pair(kind: str, holds=()) -> SimpleNamespace:
    """Intention: just what the gate reads of a pair - its kind and the tokens it holds."""
    return SimpleNamespace(kind=kind, holds={t: 0 for t in holds})


def _book(extra: dict) -> SimpleNamespace:
    """Intention: a book of many token pairs, and the pairs a test adds."""
    pairs = {f"t{i}": _pair("synthetic") for i in range(MANY)}
    pairs.update(extra)
    return SimpleNamespace(pairs=pairs)


def test_a_tokens_pair_is_asked_only_when_its_token_is_on_the_piece():
    """Intention: of a thousand token pairs, the two whose tokens were given are the only ones asked."""
    fed = Fed(_book({}), Dependencies())
    assert set(fed.askable({"t3", "t7"})) == {"t3", "t7"}
    assert fed.askable(set()) == []


def test_a_holder_is_asked_when_a_token_it_holds_is_given():
    """Intention: a numbered holder has no token of its own name; the tokens it holds feed it."""
    fed = Fed(_book({"synthetic 1": _pair("synthetic", ["loose"])}), Dependencies())
    assert fed.askable({"loose"}) == ["synthetic 1"]
    assert "synthetic 1" not in fed.askable({"t1"})


def test_the_cascade_climbs_a_layer_at_a_time():
    """Intention: tokens feed `word`, `word` feeds `phrase`; `phrase` is not asked until `word` has fired, and a
    piece without their tokens asks neither."""
    deps, book = Dependencies(), _book({"word": _pair("concept"), "phrase": _pair("concept")})
    deps.saw("word", {"t1": 1.0, "t2": 1.0})
    deps.saw("phrase", {"word": 1.0})
    fed = Fed(book, deps)
    first = fed.askable({"t1", "t2"})
    assert "word" in first and "phrase" not in first
    assert "phrase" in fed.askable({"t1", "t2", "word"}, fired={"t1", "t2", "word"})
    elsewhere = fed.askable({"t8"})
    assert "word" not in elsewhere and "phrase" not in elsewhere and elsewhere == ["t8"]


def test_a_named_part_and_a_sub_concept_feed_their_whole():
    """Intention: the prerequisite book's part feeds its whole; "cat paw" feeds "cat"."""
    book = _book({"dress": _pair("concept"), "collar": _pair("concept"), "cat": _pair("concept"),
                  "cat paw": _pair("concept")})
    deps, parts = Dependencies(), PrerequisiteBook()
    parts.link("dress", ["collar"])
    for name in ("collar", "cat", "cat paw"):
        deps.saw(name, {"t1": 1.0})
    fed = Fed(book, deps, lambda: parts)
    assert fed.askable({"t5"}) == ["t5"]
    assert "dress" in fed.askable({"collar"}) and "cat" in fed.askable({"cat paw"})


def test_a_concept_nothing_feeds_yet_is_asked_until_its_first_link():
    """Intention: with no tree to wait for it reads the raw piece; once it has fired on top of something it waits
    for that."""
    deps, book = Dependencies(), _book({"new": _pair("hidden")})
    fed = Fed(book, deps)
    assert fed.askable({"t1"}) == ["t1", "new"] and fed.base == {"new"}
    deps.saw("new", {"t4": 1.0})
    assert fed.askable({"t1"}) == ["t1"] and fed.base == set()
    assert "new" in fed.askable({"t4"})


def test_a_tokens_own_pair_is_never_asked_because_another_token_feeds_it():
    """Intention (BUILD_LOG 2929): a link into a token's own pair (a line that crossed where it fired) does not
    make the trees ask it - only its own token does."""
    deps, book = Dependencies(), _book({})
    deps.saw("t9", {"t1": 5.0})
    fed = Fed(book, deps)
    assert fed.askable({"t1"}) == ["t1"] and fed.askable({"t9"}) == ["t9"]


def test_what_a_pair_feeds_is_what_fired_on_it_at_least_as_much_as_usual():
    """Intention: a strong feeder counts, a far weaker one does not; weights put in whole (a loaded Eye) are read."""
    deps = Dependencies()
    deps.saw("x", {"often": 9.0, "once": 1.0})
    assert deps.feeds("often") == ["x"] and deps.feeds("once") == [] and deps.fed("x") and not deps.fed("often")
    deps.weights = {("a", "y"): 2.0, ("b", "y"): 2.0}
    assert deps.feeds("a") == ["y"] and deps.feeds("often") == []


def test_the_nodes_read_only_the_names_asked():
    """Intention: asked for two of its pairs, the side answers for those two and no other."""
    side = ActivationNodes("concepts", 16)
    for name in ("a", "b", "c", "d"):
        side.join(name)
    said = side.shares(torch.rand(16), ["b", "d", "not one of mine"])
    assert set(said) == {"b", "d"} and set(side.shares(torch.rand(16))) == {"a", "b", "c", "d"}


def test_a_pairs_line_is_not_a_token_given_with_the_piece():
    """Intention: only tokens and a person's tags are `given`; a line (put on every piece for every pair) is not."""
    eye = Eye(slots=2, device="cpu")
    data, meta = eye.heads.readers[WEB].read({"gear": 1.0})
    taken = eye.heads.take(WEB, data, meta)
    tags, _ = eye.token_layer(taken)
    assert given_with(tags) == {"gear"}


def test_a_real_look_never_asks_another_tokens_pair(monkeypatch):
    """Intention: the Eye has met twelve tokens, each on its own piece; a look at a piece with two of them asks
    those two tokens' pairs and none of the other ten, in every cycle."""
    eye = Eye(slots=2, device="cpu")

    def piece(tokens):
        """Intention: a web piece with these tokens on it."""
        data, meta = eye.heads.readers[WEB].read({t: 1.0 for t in tokens})
        return eye.heads.take(WEB, data, meta)

    names = [f"w{i}" for i in range(12)]  # fault: ok twelve stand-in tokens
    for name in names:
        eye.see(piece([name]))
    assert all(eye.concepts.pairs[n].kind == "synthetic" for n in names)
    # Intention (BUILD_LOG 2950): the tree is the activation now - the names the trees ask each cycle go to the
    # waker (eye/tree_wake.py), not to an activation node, so that is where the asking is read.
    asked, real = [], eye.concept_cycle.wake.asked

    def spy(names, here, given):
        """Intention: keeps which names each cycle asked, then asks as before."""
        asked.append(list(names))
        return real(names, here, given)

    monkeypatch.setattr(eye.concept_cycle.wake, "asked", spy)
    eye.see(piece(["w3", "w7"]))
    cascade = [set(a) for a in asked]
    assert cascade, "the cascade asks through the trees"
    for one in cascade:
        assert one & set(names) <= {"w3", "w7"}
