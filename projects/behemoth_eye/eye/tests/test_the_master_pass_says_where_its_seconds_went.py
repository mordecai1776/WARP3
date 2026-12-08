# WARP3/projects/behemoth_eye/eye/tests/test_the_master_pass_says_where_its_seconds_went.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_master_pass_says_where_its_seconds_went.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : eye/warp_eye.py (WarpEye.train_pending, the master's pass), eye/master_practice.py.
#  Description:
#    BUILD_LOG 2681 (Codex 2680): a master pass given 35 s used 1,404 s and taught 1 of 21 pieces, and its
#    receipt could not say where the time went. The pass's receipt row now carries "phases": the seconds of the
#    reading before, the look, the teaching, the actions' answers, the batch and the reading after, apart.
#    On the old code the row has no "phases" and this test fails.
#  User intention (Andrew, 2026-10-02): "long waits for a possible failure are not acceptable" - the wait has to
#    be seen to be cut.
# ============================================================================
from __future__ import annotations

import contextlib
from types import SimpleNamespace

import torch


def test_the_master_pass_row_names_each_phase_and_they_add_up(monkeypatch):
    """Intention: the master's row says how long each phase took; the phases add up to the pass's total."""
    from projects.behemoth_eye.eye import warp_eye
    from projects.behemoth_eye.eye.master_practice import MasterPractice
    from projects.behemoth_eye.eye.space import SPACE_WIDTH
    from projects.behemoth_eye.eye.space_pair import SpacePair
    from projects.behemoth_eye.eye.training import stages
    g = torch.Generator().manual_seed(3)
    master = SpacePair("master", 8, "cpu")
    practice = MasterPractice()
    for i in range(20):
        practice.add(torch.randn(8, generator=g), torch.rand(SPACE_WIDTH, generator=g) * 2 - 1, "ab"[i % 2])
    monkeypatch.setattr(stages, "pooled_conclusion", lambda seen: seen.wanted)
    monkeypatch.setattr(stages, "teach_master",
                        lambda eye, seen: master.learn(seen.master_input.reshape(1, -1), seen.wanted.reshape(1, -1),
                                                       holdable=[False]))
    warp = object.__new__(warp_eye.WarpEye)
    warp.parts = {"everything: vector": {}}
    warp.pending = {"everything: vector": [(f"x{i}", "web", "abc"[i % 3]) for i in range(6)]}
    warp.sync_from_kg_blocks = lambda **kwargs: 0
    warp.used_by_master = SimpleNamespace(owed=lambda names: [], paid=lambda name: None, saw=lambda seen: None)
    warp._replay = SimpleNamespace(beside=lambda part, n: [], let_go=lambda part, item, room=0: None)
    # Intention (BUILD_LOG 2807, as 2715 did for the turn test): since 2697 a kept piece is looked at with its label
    # as a concept of the Eye, on a taken piece with a data side, so the stand-ins answer as the real ones do.
    warp.piece = lambda data, modality, not_dehydrated=False: SimpleNamespace(data=torch.zeros(1, 4), key=data)
    warp.answer_with_actions = lambda seen, wanted: None
    warp.master_practice = practice
    rows = {f"x{i}": (torch.randn(8, generator=g), torch.rand(SPACE_WIDTH, generator=g) * 2 - 1) for i in range(6)}
    warp.eye = SimpleNamespace(within=lambda s: contextlib.nullcontext(), master=master,
                               see=lambda piece, person_tags=None, quiet=False: SimpleNamespace(
                                   master_input=rows[piece.key][0], wanted=rows[piece.key][1]),
                               grow=lambda seconds=0.0: [], record_outside_action=lambda seen, wanted, by: None,
                               named=lambda label: str(label), concepts=SimpleNamespace(pairs={}),
                               lesson=lambda taken: {"inputs": torch.zeros(1, 4)},
                               teach=lambda name, taken, it, holdable=True: True)
    monkeypatch.setattr(practice, "practice", lambda master, seconds=0.0: {}, raising=False)
    done = warp.train_pending(made=1, limit=1, seconds=None)
    row = next(d for d in done if d.get("part") == "everything: vector")
    assert "phases" in row, "the master's receipt row does not say where its seconds went"
    said = row["phases"]
    for phase in ("reading_before", "looking", "teaching", "answering_actions", "batch_learning", "reading_after"):
        assert phase in said["phases"], phase
    assert abs(sum(said["phases"].values()) - said["total"]) < 0.05
    assert said["ended_in"] == "reading_after"
