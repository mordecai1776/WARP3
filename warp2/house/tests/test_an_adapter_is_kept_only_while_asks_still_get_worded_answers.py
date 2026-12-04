# WARP3/warp2/house/tests/test_an_adapter_is_kept_only_while_asks_still_get_worded_answers.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/tests/test_an_adapter_is_kept_only_while_asks_still_get_worded_answers.py
#  Used by   : pytest (run_tests.py), CHECK_FIXES.bat.
#  Uses      : warp2/house/{worded_check,adapter_aside,text_runner}.py.
#  Description:
#    A house model's tag adapter is kept only while the warp's own held-back
#    asks still get worded answers: a code, a bare token or nothing is not
#    worded; the keep rule needs the loss no worse AND no fewer asks worded;
#    an adapter that reads worse than no adapter by more than one standard
#    error is moved aside whole (never deleted), and the house then sees no
#    adapter and loads the model bare. No model is needed: the answers are
#    handed in.
#  User intention (Andrew, 2026-11-15 13:59): the LoRAs are "to make the
#    models work with the dehydrated tag system". BUILD_LOG 2616.
# ============================================================================
"""An adapter is kept only while real asks still get worded answers; worse than bare, it is set aside."""
from __future__ import annotations

from warp2.house import worded_check
from warp2.house.adapter_aside import set_aside
from warp2.house.worded_check import BareKept, Tally, WordedCheck, WordedReading, asks_of, keeps, share, worded

GOOD = '[[say "the store reads the lane"] answer]'
CODE = "#decide:_gate_accepts:_accept"


def _held(count: int) -> list:
    """Intention: held-back lessons - door asks with worded answers, and one tag lesson that is no ask."""
    door = [{"key": f"k{n}", "prompt": f'[[say "what does part {n} do"] prompt]', "answer": GOOD,
             "kind": worded_check.DOOR} for n in range(count)]
    return door + [{"key": "t", "prompt": "tags: #cat ->parts", "answer": "#paw #fur", "kind": "tags to tags"}]


def test_a_code_a_bare_token_and_nothing_are_not_worded():
    """Intention: only an answer the door takes that says something counts."""
    assert worded("p", GOOD)
    for said in (CODE, '#"', "", "<wt:709033>", "[]", "plain words outside any tag"):
        assert not worded("p", said), said


def test_the_asks_are_the_warps_own_worded_door_asks():
    """Intention: tag lessons are not asks; as many asks as the turn checks, and one when it checks none."""
    held = _held(5)
    assert [a["key"] for a in asks_of(held, 3)] == ["k0", "k1", "k2"]
    assert [a["key"] for a in asks_of(held, 0)] == ["k0"]
    assert asks_of([held[-1]], 3) == []


def test_the_rule_needs_the_loss_no_worse_and_no_fewer_worded():
    """Intention: each half of the rule refuses on its own; with no asks read the loss decides, as before."""
    two = {"a": True, "b": True}
    assert keeps(1.0, 0.9, two, two)
    assert not keeps(1.0, 1.1, two, two)
    assert not keeps(1.0, 0.9, two, {"a": True, "b": False})
    assert not keeps(1.0, 0.9, two, {"a": True}), "an ask not read again after teaching is not kept"
    assert keeps(1.0, 0.9, {"a": False}, {"a": True})
    assert keeps(1.0, 1.0, {}, {}) and not keeps(1.0, 1.1, {}, {})


def test_reading_stops_when_the_turn_is_over_but_reads_one():
    """Intention: the first ask is always read; the rest wait when the turn has ended."""
    check = WordedCheck(asks_of(_held(4), 4), lambda lesson, bare: GOOD, over=lambda: True)
    assert check.read() == {"k0": True}


def test_a_bare_reading_is_asked_once_and_kept(tmp_path):
    """Intention: the bare model never changes, so an ask already read bare is not asked again."""
    asked = []

    def say(lesson, bare):
        asked.append((lesson["key"], bare))
        return GOOD

    check = WordedCheck(asks_of(_held(2), 2), say)
    kept = BareKept(tmp_path)
    assert check.read_bare(kept) == {"k0": True, "k1": True}
    assert check.read_bare(kept) == {"k0": True, "k1": True}
    assert asked == [("k0", True), ("k1", True)]


def test_worse_than_bare_needs_more_than_one_ask_and_a_clear_gap(tmp_path):
    """Intention: one ask has no spread, so no verdict; a steady gap is a verdict; a mixed one is not."""
    tally = Tally(tmp_path)
    one = tally.add({"a": True}, {"a": False})
    assert one["asks"] == 1 and not Tally.worse_than_bare(one)
    two = tally.add({"b": True}, {"b": False})
    assert Tally.worse_than_bare(two)
    mixed = Tally(tmp_path / "other").add({"a": True, "b": False, "c": True, "d": False},
                                          {"a": False, "b": True, "c": True, "d": False})
    assert not Tally.worse_than_bare(mixed)
    same = Tally(tmp_path / "same").add({"a": True, "b": True}, {"a": True, "b": True})
    assert not Tally.worse_than_bare(same)


def _adapter(folder) -> None:
    """Intention: an adapter folder as a teaching turn leaves it."""
    folder.mkdir(parents=True)
    for name, text in (("adapter_config.json", "{}"), ("adapter_model.safetensors", "weights"),
                       ("taught.json", '["k"]'), ("turns.jsonl", "{}\n"), ("turn_cost.json", "{}")):
        (folder / name).write_text(text, encoding="utf-8")


def test_set_aside_moves_the_adapter_whole_and_deletes_nothing(tmp_path):
    """Intention: the weights, config and taught list are in the set-aside folder with why; the log and costs stay."""
    adapter = tmp_path / "house" / "adapters" / "tiny"
    _adapter(adapter)
    said = set_aside(tmp_path, adapter, "worse than no adapter")
    assert sorted(said["moved"]) == ["adapter_config.json", "adapter_model.safetensors", "taught.json"]
    home = tmp_path / "house" / "adapters_set_aside" / "tiny"
    (there,) = list(home.iterdir())
    assert (there / "adapter_model.safetensors").read_text(encoding="utf-8") == "weights"
    assert "worse than no adapter" in (there / "WHY.txt").read_text(encoding="utf-8")
    assert sorted(f.name for f in adapter.iterdir()) == ["turn_cost.json", "turns.jsonl"]
    assert set_aside(tmp_path, adapter, "again")["moved"] == []


class _Sayer:
    """Intention: a stand-in for the model - the adapter says a code, the bare model says words."""

    def __init__(self, model, tokenizer, tokens) -> None:
        """Intention: same shape as worded_check.Sayer."""
        self.said = []

    def can_be_bare(self) -> bool:
        """Intention: this model can answer bare."""
        return True

    def __call__(self, lesson, bare=False) -> str:
        """Intention: words bare, a code with the adapter."""
        self.said.append((lesson["key"], bare))
        return GOOD if bare else CODE


def test_a_turn_whose_adapter_answers_in_codes_is_not_kept_and_is_set_aside(tmp_path, monkeypatch):
    """Intention: the whole turn - the collapsed adapter read before and after, tallied against bare, moved aside."""
    monkeypatch.setattr(worded_check, "Sayer", _Sayer)
    adapter = tmp_path / "house" / "adapters" / "tiny"
    _adapter(adapter)
    reading = WordedReading(tmp_path, adapter, None, None, 8, _held(3), 3)
    before = reading.before()
    assert before == {"k0": False, "k1": False, "k2": False}
    kept = keeps(1.0, 0.9, before, reading.after())
    assert kept, "no fewer worded than before (none), and the loss fell - the keep rule alone lets it stand"
    said = reading.settle(kept)
    assert said["worded_before"] == 0.0 and said["worded_bare"] == 1.0 and said["asks_read"] == 3
    assert "adapter_config.json" in said["set_aside"]["moved"]
    assert not (adapter / "adapter_config.json").exists()
    assert BareKept(adapter).read() == {"k0": True, "k1": True, "k2": True}


def test_a_turn_with_no_asks_to_read_changes_nothing(tmp_path):
    """Intention: lessons with no door asks (the Eye's own tags only) leave the old rule and touch no file."""
    reading = WordedReading(tmp_path, tmp_path / "a", None, None, 8, [_held(0)[-1]], 3)
    assert reading.before() == {} and reading.after() == {}
    said = reading.settle(True)
    assert said["asks_read"] == 0 and said["worded_bare"] is None and said["set_aside"] == {}
    assert share({}) is None and not (tmp_path / "a").exists()


def test_the_house_loads_again_when_the_adapter_is_gone(tmp_path):
    """Intention: an adapter moved aside since it was loaded makes the runner stale, so the model is loaded bare."""
    from warp2.house.text_runner import TextRunner, adapter_mark
    folder = tmp_path / "adapter"
    folder.mkdir()
    (folder / "adapter_config.json").write_text("{}", encoding="utf-8")
    runner = TextRunner(tmp_path / "model", folder)
    runner.adapter_at = adapter_mark(folder)
    assert not runner.stale()
    (folder / "adapter_config.json").rename(tmp_path / "moved.json")
    assert runner.stale()
    bare = TextRunner(tmp_path / "model", folder)
    assert not bare.stale()
