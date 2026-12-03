# WARP3/projects/behemoth_eye/eye/tests/test_a_refined_pair_is_taken_in_only_if_it_holds.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_refined_pair_is_taken_in_only_if_it_holds.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/refined_intake.py, pairs/pop_pair.py (a small vector pair on the CPU).
#  Description:
#    No proposal: nothing happens. A proposal as good as the pair is taken: the pair's network object stays the
#    same one, its name and held rows are kept, the old network is written beside, the ledger says so and the
#    inbox is empty. A proposal that answers worse past the noise is refused and the pair is untouched. A
#    proposal taught on every held row waits. A file that cannot be read is refused and nothing breaks.
#  User intention (Andrew, 2026-11-27 22:51): "have the internals of the eyes concept pairs update with the
#    current best from the lab".
# ============================================================================
"""The Eye takes a lab-refined network in only if it holds on rows it never saw."""
from __future__ import annotations

import json

import pytest

torch = pytest.importorskip("torch")

from behemoth_eye.eye.refined_intake import LEDGER, REPLACED, inbox, mark_of, right_on, row_mark, take
from behemoth_eye.pairs.fronts import VECTOR
from behemoth_eye.pairs.pop_pair import PopPair

WIDTH = 8


def _rows(count: int, seed: int) -> tuple:
    draw = torch.Generator().manual_seed(seed)
    x = torch.randn(count, WIDTH, generator=draw)
    t = torch.nn.functional.one_hot((x[:, 0] <= 0).long(), 2).float()      # "is" where the first number is high
    return x, t


def _pair(name: str, seed: int, turned: bool = False) -> PopPair:
    """A small pair taught the rule (or its opposite), holding 40 rows it was not taught."""
    torch.manual_seed(seed)
    pair = PopPair(name, ["is", "is not"], VECTOR, "cpu", width=WIDTH)
    x, t = _rows(256, seed)
    for _ in range(60):
        pair.normal.learn(x, t.flip(1) if turned else t)
    held_x, held_t = _rows(40, 999)
    pair.normal.held_x.clear()
    pair.normal.held_t.clear()
    for row, want in zip(held_x, held_t):
        pair.normal.held_x.append(row)
        pair.normal.held_t.append(want)
    return pair


def _propose(home, pair_name: str, net, taught=()) -> None:
    inbox(home).mkdir(parents=True, exist_ok=True)
    torch.save({"pair": pair_name, "way": "a test", "net": net.kept(), "taught": list(taught)}, inbox(home) / mark_of(pair_name))


def _ledger(home) -> list:
    return [json.loads(line) for line in (home / LEDGER).read_text(encoding="utf-8").splitlines()]


def test_with_no_proposal_nothing_happens(tmp_path):
    pair = _pair("concept:thing", 1)
    assert take(tmp_path, pair) is None and not (tmp_path / LEDGER).exists()


def test_a_proposal_that_holds_is_taken_the_old_network_is_kept_and_the_pair_stays_the_same_object(tmp_path):
    pair, other = _pair("concept:thing", 1), _pair("concept:other", 2)
    held = list(pair.normal.held_x)
    same_object, name = pair.normal, pair.normal.name
    _propose(tmp_path, "concept:thing", other.normal)
    line = take(tmp_path, pair)
    assert line["done"] == "taken" and line["rows"] == 40 and pair.normal is same_object and pair.normal.name == name
    assert len(pair.normal.held_x) == 40 and all(torch.equal(a, b) for a, b in zip(pair.normal.held_x, held))
    assert right_on(pair.normal, list(pair.normal.held_x), list(pair.normal.held_t)) == pytest.approx(line["after"])
    assert len(list((tmp_path / REPLACED).glob("*.pt"))) == 1 and not list(inbox(tmp_path).glob("*.pt"))
    assert len(list((inbox(tmp_path) / "taken").glob("*.pt"))) == 1 and _ledger(tmp_path)[-1]["done"] == "taken"
    assert take(tmp_path, pair) is None                                    # judged once


def test_a_proposal_that_is_worse_past_the_noise_is_refused_and_the_pair_is_untouched(tmp_path):
    pair, wrong = _pair("concept:thing", 1), _pair("concept:wrong", 3, turned=True)
    before = right_on(pair.normal, list(pair.normal.held_x), list(pair.normal.held_t))
    batches = pair.normal.batches
    _propose(tmp_path, "concept:thing", wrong.normal)
    line = take(tmp_path, pair)
    assert line["done"].startswith("refused") and line["after"] < line["before"] == before
    assert pair.normal.batches == batches and right_on(pair.normal, list(pair.normal.held_x), list(pair.normal.held_t)) == before
    assert not (tmp_path / REPLACED).exists() and len(list((inbox(tmp_path) / "refused").glob("*.pt"))) == 1


def test_a_proposal_that_only_says_one_answer_is_refused_however_poor_the_pair(tmp_path):
    pair = _pair("concept:thing", 1, turned=True)                           # a poor pair: it answers the wrong way round
    torch.manual_seed(5)
    one = PopPair("concept:one answer", ["is", "is not"], VECTOR, "cpu", width=WIDTH)
    x, _t = _rows(256, 5)
    always = torch.tensor([[1.0, 0.0]]).repeat(256, 1)
    for _ in range(60):
        one.normal.learn(x, always)                                         # it learns to say "is" of everything
    before = right_on(pair.normal, list(pair.normal.held_x), list(pair.normal.held_t))
    _propose(tmp_path, "concept:thing", one.normal)
    line = take(tmp_path, pair)
    assert line["after"] > line["before"] == before                         # better than the poor pair...
    assert line["done"].startswith("refused: no more right than always saying the commoner answer") and line["after"] <= line["one_answer"]
    assert right_on(pair.normal, list(pair.normal.held_x), list(pair.normal.held_t)) == before and not (tmp_path / REPLACED).exists()


def test_what_waits_in_the_inbox_is_known_from_one_look_at_the_folder(tmp_path):
    from behemoth_eye.eye.refined_intake import waiting
    assert waiting(tmp_path) == frozenset()                                 # no inbox folder: nothing waits
    pair, other = _pair("concept:thing", 1), _pair("concept:other", 2)
    _propose(tmp_path, "concept:thing", other.normal)
    assert waiting(tmp_path) == frozenset({mark_of("concept:thing")})
    assert take(tmp_path, pair)["done"] == "taken"
    assert waiting(tmp_path) == frozenset()                                 # it left the inbox; the folder changed, so it is looked at again


def test_a_proposal_taught_on_every_held_row_waits_and_a_file_that_cannot_be_read_is_refused(tmp_path):
    pair, other = _pair("concept:thing", 1), _pair("concept:other", 2)
    _propose(tmp_path, "concept:thing", other.normal, taught=[row_mark(x) for x in pair.normal.held_x])
    assert take(tmp_path, pair) is None and (inbox(tmp_path) / mark_of("concept:thing")).exists()      # it waits
    (inbox(tmp_path) / mark_of("concept:thing")).write_bytes(b"not a network")
    line = take(tmp_path, pair)
    assert line["done"].startswith("refused") and not (inbox(tmp_path) / mark_of("concept:thing")).exists()


def test_every_proposal_for_a_pair_the_eye_holds_is_judged_even_when_that_pair_is_not_taught(tmp_path):
    # Intention (BUILD_LOG 2407): the Eye used to ask for a proposal only for the pair it was teaching, so a
    # proposal for a pair not taught again waited for ever - three waited 23 hours on the live warp. The walk here
    # judges every proposal whose pair this Eye holds, and leaves alone the one whose pair it does not.
    from types import SimpleNamespace

    from behemoth_eye.eye.eye import Eye
    mine, other, far = _pair("concept:mine", 1), _pair("concept:other", 2), _pair("concept:far", 4)
    for name, net in (("concept:mine", other.normal), ("concept:other", mine.normal),
                      ("concept:nobodys", far.normal)):
        _propose(tmp_path, name, net)
    pairs = {"concept:mine": SimpleNamespace(kind="concept", name="mine", pair=mine),
             "concept:other": SimpleNamespace(kind="concept", name="other", pair=other)}
    eye = SimpleNamespace(concept_cycle=SimpleNamespace(observation_home=tmp_path),
                          concepts=SimpleNamespace(pairs=pairs))
    said = Eye.take_every_refined_waiting(eye)
    assert said["waiting"] == 3 and said["left"] == 1                      # the one for a pair this Eye has not got
    assert said["judged"] == 2                                            # both of its own judged in this one walk
    assert len(_ledger(tmp_path)) == 2 and {line["pair"] for line in _ledger(tmp_path)} == {"concept:mine",
                                                                                            "concept:other"}
    assert (inbox(tmp_path) / mark_of("concept:nobodys")).exists()         # left where it is, for whoever holds it
    again = Eye.take_every_refined_waiting(eye)
    assert again["judged"] == 0                                           # judged once
