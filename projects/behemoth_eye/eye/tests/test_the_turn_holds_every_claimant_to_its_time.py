# WARP3/projects/behemoth_eye/eye/tests/test_the_turn_holds_every_claimant_to_its_time.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_turn_holds_every_claimant_to_its_time.py
#  Used by   : pytest.
#  Uses      : eye/warp_eye.py (WarpEye.train_pending, _in_order).
#  Description:
#    That no claimant asks for more than the turn; that a master is held to
#    what is left after the masters still to come, never below nothing; that
#    a master's look is clocked piece by piece, so one piece cannot take the
#    master's whole time; that a master whose passes lowered its held-back
#    score is taught its pass as one batch; that the longest-waiting part
#    that does not fit is given the room there is; and that an overrunning
#    part's unclocked block is skipped when the masters' time is all that is
#    left.
#  Intention (Andrew, 2026-11-01): "If there is no improvement from training
#    there is a problem." Measured on the 18:33 turn: the picture master was
#    given 411 s for one piece, three masters went below nothing, and fifteen
#    parts waited.
# ============================================================================
from __future__ import annotations

import contextlib
from types import SimpleNamespace

import torch


class _Clock:
    def __init__(self):
        self.now = 1000.0

    def monotonic(self):
        return self.now


def _warp(monkeypatch, parts: dict, pending: dict, part_costs: dict, raises=False):
    import time as real_time
    from projects.behemoth_eye.eye import warp_eye
    from projects.behemoth_eye.eye.training import stages
    clock = _Clock()
    monkeypatch.setattr(warp_eye, "time", SimpleNamespace(monotonic=clock.monotonic, time=real_time.time,
                                                          sleep=lambda s: None))
    taught_one = []
    monkeypatch.setattr(stages, "teach_master", lambda eye, seen: taught_one.append(seen))
    monkeypatch.setattr(stages, "pooled_conclusion", lambda seen: torch.zeros(3))
    warp = object.__new__(warp_eye.WarpEye)
    warp.parts, warp.pending = parts, pending
    warp.sync_from_kg_blocks = lambda **kwargs: 0
    warp.used_by_master = SimpleNamespace(owed=lambda names: [], paid=lambda name: None, saw=lambda seen: None)
    warp._replay = SimpleNamespace(beside=lambda part, n: [], let_go=lambda part, item, room=0: None)
    # Intention (BUILD_LOG 2715): the real piece(...) is a taken piece with a data side; the label is put on it
    # as a whole tag (lesson_look.WholeTag), which reads the data side's shape.
    warp.piece = lambda data, modality, not_dehydrated=False: SimpleNamespace(data=torch.zeros(1, 4))
    warp.answer_with_actions = lambda seen, wanted: None
    warp.master_practice = SimpleNamespace(practice=lambda master, seconds=0.0: {}, add=lambda i, c, w: False,
                                           _measured_on=lambda: ([], False))
    clocks, given, batches, blocks = [], {}, [], []
    held = {"clock": None}

    @contextlib.contextmanager
    def within(seconds):
        held["clock"] = seconds
        yield

    def see(piece, person_tags=None, quiet=False):
        # Intention: a look fills its clock, as a picture's cascade measurably does.
        clocks.append(held["clock"])
        clock.now += held["clock"] or 0.0
        return SimpleNamespace(master_input=torch.zeros(4))

    def train_set(concept, pairs, made=1, limit=0, seconds=0.0):
        given[concept] = seconds
        clock.now += part_costs.get(concept.split(":")[0], 0.0)
        if raises:
            from projects.behemoth_eye.eye.tensegrity.trainable import TrainingBudgetExpired
            raise TrainingBudgetExpired("out of time")
        return {"examples": len(pairs), "watched": 0, "chosen": len(pairs), "goal_before": 1.0, "goal_after": 0.5,
                "right_before": 0.5, "right_after": 0.6, "map": {"together_differs": 0.0},
                "keep": [True] * len(pairs), "pieces": [{"loss": 1.0}] * len(pairs)}

    def block_set(concept, pairs, made=1):
        blocks.append(concept)
        clock.now += part_costs.get("block", 0.0)
        return {"examples": len(pairs), "watched": 0, "chosen": len(pairs), "goal_before": 1.0, "goal_after": 0.5,
                "right_before": 0.5, "right_after": 0.6, "map": {"together_differs": 0.0},
                "keep": [True] * len(pairs), "pieces": [{"loss": 1.0}] * len(pairs)}

    master = SimpleNamespace(learn=lambda inputs, wanted, holdable=None: batches.append(inputs.shape[0]), pair=None)
    # Intention (BUILD_LOG 2715): since 2697 a kept piece is looked at with its label as a concept of the Eye
    # (named, concepts.pairs, lesson, teach), so the stand-in Eye answers those as the real one does.
    warp.eye = SimpleNamespace(train_set=train_set, block_set=block_set, within=within, see=see, master=master,
                               grow=lambda seconds=0.0: [], record_outside_action=lambda seen, wanted, by: None,
                               named=lambda label: str(label), concepts=SimpleNamespace(pairs={}),
                               lesson=lambda taken: {"inputs": torch.zeros(1, 4)},
                               teach=lambda name, taken, it, holdable=True: True)
    return warp, SimpleNamespace(clocks=clocks, given=given, batches=batches, blocks=blocks, taught_one=taught_one)


def _part(each: float, **more) -> dict:
    return {"classes": ["right"], "last_each": each,
            "pace": {"rounds": 3, "mean": 0.5, "square": 0.0, "each": each, "rest": 0, "waited": 0}, **more}


def _master(each: float, **more) -> dict:
    return {"last_each": each, "pace": {"rounds": 3, "mean": 0.0, "square": 0.0, "each": each, "rest": 0,
                                        "waited": 0}, **more}


def _items(n: int, label="right"):
    return [(f"x{i}", "web", label) for i in range(n)]


def test_masters_are_held_to_their_time_and_a_piece_to_its_part(monkeypatch):
    # Intention: "p" overruns by 50 s; the masters after it are still given no less than nothing, and the picture
    # master (592 s a piece measured) cannot take more than the turn.
    warp, seen = _warp(monkeypatch, {"p": _part(1.0), "everything: picture": _master(592.0),
                                     "everything: vector": _master(1.0)},
                       {"p": _items(9), "everything: picture": _items(16), "everything: vector": _items(9)},
                       {"p": 50.0})
    done = warp.train_pending(made=1, limit=1, seconds=200.0)
    masters = [d for d in done if "master taught" in d]
    assert len(masters) == 2
    assert all(d["seconds_given"] >= 0.0 for d in masters)
    picture = next(d for d in masters if d["part"] == "everything: picture")
    # Intention: a picture piece is clocked to its master's time over the square root of its backlog (4 of 16).
    assert picture["master taught"] >= 4
    assert max(c for c in seen.clocks) <= (picture["seconds_given"] + 0.05) / 4
    assert sum(d["seconds_used"] for d in done if "seconds_used" in d) <= 200.0 + 50.0 + 1e-6


def test_a_master_whose_passes_lowered_its_score_is_taught_as_one_batch(monkeypatch):
    lowered = {"n": 3, "mean": -0.006, "square": 0.0}
    warp, seen = _warp(monkeypatch, {"everything: picture": _master(1.0, held_out_changes=lowered),
                                     "everything: vector": _master(1.0)},
                       {"everything: picture": _items(4), "everything: vector": _items(4)}, {})
    done = warp.train_pending(made=1, limit=1, seconds=None)
    picture = next(d for d in done if d.get("part") == "everything: picture")
    vector = next(d for d in done if d.get("part") == "everything: vector")
    assert picture["taught_as_one_batch"] and not vector["taught_as_one_batch"]
    assert seen.batches == [4] and len(seen.taught_one) == 4


def test_the_longest_waiting_part_is_given_the_room_there_is(monkeypatch):
    warp, seen = _warp(monkeypatch, {"small": _part(1.0, waited_for_time=1), "big": _part(50.0, waited_for_time=2)},
                       {"small": _items(9), "big": _items(9)}, {"small": 3.0})
    assert warp._in_order(["small", "big"]) == ["big", "small"]
    warp.parts["big"]["waited_for_time"] = 1
    # Intention: as long waited, the one whose batch costs least goes first.
    assert warp._in_order(["big", "small"]) == ["small", "big"]
    done = warp.train_pending(made=1, limit=1, seconds=100.0)
    big = [d for d in done if d.get("part") == "big" and "class" in d]
    assert big and 0.0 < big[0]["seconds_given"] <= 100.0
    assert not any(d.get("waits_for_time") for d in done)


def test_an_overrun_part_does_not_take_the_masters_time_in_an_unclocked_block(monkeypatch):
    warp, seen = _warp(monkeypatch, {"a": _part(1.0, waited_for_time=1), "b": _part(1.0),
                                     "everything: vector": _master(1.0)},
                       {"a": _items(4), "b": _items(4), "everything: vector": _items(20)},
                       {"a": 1.0, "b": 200.0, "block": 1.0}, raises=True)
    done = warp.train_pending(made=1, limit=1, seconds=300.0)
    # Intention: the turn's first part still always teaches; the second, once the masters' time is all that is
    # left, skips the block and waits.
    assert len(seen.blocks) == 1
    assert any(d.get("out_of_time") for d in done)
