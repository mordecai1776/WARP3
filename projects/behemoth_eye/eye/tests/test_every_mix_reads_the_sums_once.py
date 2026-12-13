# WARP3/projects/behemoth_eye/eye/tests/test_every_mix_reads_the_sums_once.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_every_mix_reads_the_sums_once.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/relations/ (RelationBook, Gram, mixes, sparse_sums.pack); torch.
#  Description:
#    Every mix the window's hierarchy summary asks of the book comes from ONE
#    read of the relation sums (until something new is written), and gives
#    the same mixes as reading them afresh for each name.
#    On the old code each name read both sets of sums again (and the whole
#    correlation table again on every step of its mix), so a
#    teach_eye_what_was_made save sat in the summary for over two hours
#    (2026-11-09 00:00-02:00 UTC, 5.6 times its usual, every other step held).
#    And the cause of the hours: one set where two names ("blocks: game:
#    right/wrong") answered not-a-number spoiled the sums, every mix read
#    NaN, and a NaN never failed "did it help", so each mix took in all
#    1,893 names. Now such an answer is left out, spoiled sums are started
#    over when read back, and a NaN share ends a mix.
#  User intention (Andrew, 2026-10-16): get everything in working order;
#    (2026-09-25) "combined opposites and weighted opposites ... in all sorts
#    of combinations" - the mixes themselves stay exactly as they were.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.relations import Gram, RelationBook  # noqa: E402
from behemoth_eye.eye.relations import mixes as mixes_module  # noqa: E402
from behemoth_eye.eye.relations.sparse_sums import pack  # noqa: E402


def _book(names: int = 30, sets: int = 60, seed: int = 0) -> RelationBook:
    """Intention: a book fed strengths with real synonyms, opposites and mixes among many names."""
    torch.manual_seed(seed)
    book = RelationBook()
    base = 6
    mixing = torch.randn(names, base)
    for _ in range(sets):
        looks = torch.randn(base, 20)
        strengths = torch.tanh(mixing @ looks + 0.3 * torch.randn(names, 20))
        book.saw({f"n{i}": strengths[i] for i in range(names)})
    return book


def test_every_mix_is_the_same_as_asking_each_name_alone():
    """Intention: one read of the sums gives exactly the mixes each name gets alone."""
    book = _book()
    alone = {n: mixes_module.mix(book.train, book.held, n) for n in book.train.names}
    alone = {n: f for n, f in alone.items() if f}
    each = book.mix_each()
    assert alone, "the made book should have proven mixes"
    assert set(each) == set(alone)
    for name, found in alone.items():
        got = each[name]
        assert list(got["parts"]) == list(found["parts"])
        for part, weight in found["parts"].items():
            assert abs(got["parts"][part] - weight) < 1e-9
        assert abs(got["held"] - found["held"]) < 1e-9
        assert abs(got["explained"] - found["explained"]) < 1e-9


def test_every_mix_asked_of_the_book_reads_the_sums_once(monkeypatch):
    """Intention: the summary asks the book for each name's mix in turn; all those asks read the sums once, and again only after something new is written."""
    book = _book(names=25)
    reads = {"n": 0}
    real = mixes_module.signed_cov

    def counted(gram):
        reads["n"] += 1
        return real(gram)
    monkeypatch.setattr(mixes_module, "signed_cov", counted)
    found = [book.mix(n) for n in book.train.names]
    assert any(found)
    assert reads["n"] <= 2, f"the sums were read {reads['n']} times for {len(book.train.names)} names"
    book.saw({f"n{i}": torch.rand(20) * 2 - 1 for i in range(25)})
    book.mix("n1")
    assert reads["n"] <= 4, "a new set must be read once more, then shared"


def test_a_not_a_number_answer_is_left_out_of_the_sums():
    """Intention: a name that answered NaN says nothing in that set; the others are written in, and every sum stays a number."""
    book = _book(names=6, sets=10)
    bad = {f"n{i}": torch.rand(20) for i in range(6)}
    bad["n0"][3] = float("nan")
    gap = book.saw(bad)
    assert gap == gap
    for gram in (book.train, book.held):
        for m in list(gram.pairwise.values()) + list(gram.single.values()):
            assert bool(torch.isfinite(m).all())


def test_sums_spoiled_before_are_started_over_when_read_back():
    """Intention: a kept book with NaN sums (written before the guard) reads back with only the spoiled names begun again."""
    book = _book(names=8, sets=30)
    kept = book.kept()
    spoiled = kept["train"]
    at = spoiled["names"].index("n2")
    # Intention (BUILD_LOG 2922): the sums are kept by pair - the NaN goes into n2's pair with the name at place 4
    # ("ii", the first sum); every name of a set meets every other, so the pair is there.
    key = int(pack(torch.tensor([at]), torch.tensor([4]))[0])
    where = (spoiled["sparse"]["key"] == key).nonzero().reshape(-1)
    assert where.numel() == 1
    spoiled["sparse"]["val"][0, where] = float("nan")
    spoiled["single"]["si"][at] = float("nan")
    gram = Gram.restore(spoiled)
    # Intention: the NaN sits where n2 meets the name at place 4, so those two begin again — no other.
    assert set(gram.cleared) == {"n2", spoiled["names"][4]}
    for m in list(gram.pairwise.values()) + list(gram.single.values()):
        assert bool(torch.isfinite(m).all())


def test_a_mix_read_from_nan_ends_at_once(monkeypatch):
    """Intention: a NaN share never helps, so a mix over spoiled sums ends at once instead of taking in every name."""
    book = _book(names=40)
    calls = {"n": 0}
    real = mixes_module._weights

    def counted(r, parts, t, noise):
        calls["n"] += 1
        return real(r, parts, t, noise)
    monkeypatch.setattr(mixes_module, "_weights", counted)
    # Intention (BUILD_LOG 2808): the target's OWN sums are spoiled. A
    # combination now reads only its own columns, so a NaN in another name's
    # sums no longer spoils this name's mix (it stops only when it reaches
    # that name); a NaN in its own sums still ends it at once.
    book.train.single["si"][book.train.index["n5"]] = float("nan")
    found = mixes_module.mix(book.train, book.held, "n5")
    assert found == {}
    assert calls["n"] <= 1, f"a NaN mix tried {calls['n']} sets of parts"
