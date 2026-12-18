# WARP3/projects/behemoth_eye/eye/tests/test_a_put_back_pass_is_read_on_the_same_rows.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_put_back_pass_is_read_on_the_same_rows.py
#  Used by   : pytest.
#  Uses      : eye/master_practice.py, eye/space_pair.py, eye/keep_if_better.py, eye/warp_eye.py.
#  Description:
#    That the master's pass is read before and after on the rows kept before
#    it; that a put-back pass leaves the master and its kept rows exactly as
#    they were; and that each class of a part is given its share of the
#    part's time, the block inside the class's end.
#  Intention (Andrew, 2026-11-01): "If there is no improvement from training
#    there is a problem." Measured on the 20:39 turn: vector's pass was put
#    back exactly, yet its score read 0.2115 -> 0.1975 (rows added by the
#    pass); out-of-time blocks ran 1-17 s past their part's end.
# ============================================================================
from __future__ import annotations

import contextlib
from types import SimpleNamespace

import torch


def test_a_score_on_the_rows_before_is_unchanged_by_rows_added():
    from projects.behemoth_eye.eye.master_practice import MasterPractice
    from projects.behemoth_eye.eye.space import SPACE_WIDTH
    from projects.behemoth_eye.eye.space_pair import SpacePair
    master = SpacePair("master", 8, "cpu")
    g = torch.Generator().manual_seed(0)
    practice = MasterPractice()
    for i in range(20):
        practice.add(torch.randn(8, generator=g), torch.rand(SPACE_WIDTH, generator=g) * 2 - 1, "ab"[i % 2])
    before = practice.measure(master)
    for i in range(10):
        practice.add(torch.randn(8, generator=g), torch.rand(SPACE_WIDTH, generator=g) * 2 - 1, "abc"[i % 3])
    assert practice.measure(master, upto=20) == before
    assert practice.forget_after(20) == 10 and len(practice.inputs) == 20 and practice.measure(master) == before


def test_a_put_back_pass_leaves_the_master_and_its_rows_as_they_were(monkeypatch):
    from projects.behemoth_eye.eye import keep_if_better, warp_eye
    from projects.behemoth_eye.eye.master_practice import MasterPractice
    from projects.behemoth_eye.eye.space import SPACE_WIDTH
    from projects.behemoth_eye.eye.space_pair import SpacePair
    from projects.behemoth_eye.eye.training import stages
    g = torch.Generator().manual_seed(1)
    master = SpacePair("master", 8, "cpu")
    practice = MasterPractice()
    for i in range(20):
        practice.add(torch.randn(8, generator=g), torch.rand(SPACE_WIDTH, generator=g) * 2 - 1, "ab"[i % 2])
    probe = torch.randn(5, 8, generator=g)
    read_before = master.read(probe).clone()
    monkeypatch.setattr(keep_if_better, "worse", lambda before, after, noise: True)
    monkeypatch.setattr(stages, "pooled_conclusion", lambda seen: seen.wanted)
    monkeypatch.setattr(stages, "teach_master",
                        lambda eye, seen: master.learn(seen.master_input.reshape(1, -1), seen.wanted.reshape(1, -1),
                                                       holdable=[False]))
    warp = object.__new__(warp_eye.WarpEye)
    warp.parts = {"everything: vector": {"held_out_changes": {"n": 3, "mean": 0.01, "square": 0.001}}}
    warp.pending = {"everything: vector": [(f"x{i}", "web", "abc"[i % 3]) for i in range(10)]}
    warp.sync_from_kg_blocks = lambda **kwargs: 0
    warp.used_by_master = SimpleNamespace(owed=lambda names: [], paid=lambda name: None, saw=lambda seen: None)
    warp._replay = SimpleNamespace(beside=lambda part, n: [], let_go=lambda part, item, room=0: None)
    warp.piece = lambda data, modality, not_dehydrated=False: data   # BUILD_LOG 2658: the stand-in takes the flag the real piece() now takes
    warp.answer_with_actions = lambda seen, wanted: None
    warp.master_practice = practice
    rows = {f"x{i}": (torch.randn(8, generator=g) * 3, torch.rand(SPACE_WIDTH, generator=g) * 2 - 1)
            for i in range(10)}
    warp.eye = SimpleNamespace(within=lambda s: contextlib.nullcontext(), master=master,
                               see=lambda piece: SimpleNamespace(master_input=rows[piece][0], wanted=rows[piece][1]),
                               grow=lambda seconds=0.0: [], record_outside_action=lambda seen, wanted, by: None)
    monkeypatch.setattr(practice, "practice", lambda master, seconds=0.0: {}, raising=False)
    done = warp.train_pending(made=1, limit=1, seconds=None)
    row = next(d for d in done if d.get("part") == "everything: vector")
    assert row["held_out_gate"] == "rolled_back" and row["master taught"] == 10
    assert row["held_out_after"] == row["held_out_before"]
    assert row["rows_put_back"] == 10 and len(practice.inputs) == 20
    assert torch.equal(master.read(probe), read_before)


def test_each_class_is_given_its_share_and_the_block_its_class_end(monkeypatch):
    import time as real_time
    from projects.behemoth_eye.eye import warp_eye
    from projects.behemoth_eye.eye.tensegrity.trainable import TrainingBudgetExpired
    now = [1000.0]
    monkeypatch.setattr(warp_eye, "time", SimpleNamespace(monotonic=lambda: now[0], time=real_time.time,
                                                          sleep=lambda s: None))
    warp = object.__new__(warp_eye.WarpEye)
    warp.parts = {"p": {"classes": ["right", "wrong"], "last_each": 1.0, "block_each": 2.0,
                        "pace": {"rounds": 3, "mean": 0.5, "square": 0.0, "each": 1.0, "rest": 0, "waited": 0}}}
    warp.pending = {"p": [(f"x{i}", "web", "right" if i % 2 else "wrong") for i in range(16)]}
    warp.sync_from_kg_blocks = lambda **kwargs: 0
    warp.used_by_master = SimpleNamespace(owed=lambda names: [], paid=lambda name: None, saw=lambda seen: None)
    warp._replay = SimpleNamespace(beside=lambda part, n: [], let_go=lambda part, item, room=0: None)
    warp.piece = lambda data, modality, not_dehydrated=False: data   # BUILD_LOG 2658: the stand-in takes the flag the real piece() now takes
    warp.master_practice = SimpleNamespace(practice=lambda master, seconds=0.0: {})
    given, clocks = {}, []

    @contextlib.contextmanager
    def within(seconds):
        clocks.append(seconds)
        yield

    def said(pairs):
        return {"examples": len(pairs), "watched": 0, "chosen": len(pairs), "goal_before": 1.0, "goal_after": 0.5,
                "right_before": 0.5, "right_after": 0.6, "map": {"together_differs": 0.0},
                "keep": [True] * len(pairs), "pieces": [{"loss": 1.0}] * len(pairs)}

    def train_set(concept, pairs, made=1, limit=0, seconds=0.0):
        given[concept] = seconds
        now[0] += seconds
        raise TrainingBudgetExpired("out of time")

    def block_set(concept, pairs, made=1):
        now[0] += clocks[-1]
        return said(pairs)

    warp.eye = SimpleNamespace(train_set=train_set, block_set=block_set, within=within, master=None,
                               grow=lambda seconds=0.0: [])
    done = warp.train_pending(made=1, limit=1, seconds=40.0)
    # Intention: 40 s for two classes: 20 s each, 2 s of each kept for its measured block; both classes trained.
    assert abs(given["p: right"] - 18.0) < 1e-6 and abs(given["p: wrong"] - 18.0) < 1e-6
    rows = [d for d in done if d.get("part") == "p" and "class" in d]
    assert len(rows) == 2 and all(d["seconds_used"] <= 40.0 + 1e-6 for d in rows)
