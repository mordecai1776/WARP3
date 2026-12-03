# WARP3/projects/behemoth_eye/eye/tests/test_tokens_and_tasks.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_tokens_and_tasks.py
#  Used by   : pytest.
#  Uses      : projects/behemoth_eye/eye (Eye, token_concepts.py, tasks.py,
#              warp_eye.py WarpEye and its parts); torch.
#  Description:
#    A token the Eye keeps seeing becomes a concept of its own, and a hub
#    does not; each part is a task with its own concept and its own action
#    thing, both sides counted when it is taught, the action thing answering
#    only once proven; everything a task uses is kept under it; and it all
#    comes back from a save.
#  User intention (Andrew, 2026-09-26): "It should try to spawn new concepts
#    from the tokens they see ... to all be under the concept of that task."
#    "the smaller ones should be just the concept thing and the action thing"
#    — each part's action thing its own choice.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye.tasks import Tasks, concept_of  # noqa: E402
from behemoth_eye.eye.warp_eye import WEB, WarpEye  # noqa: E402


def _piece(eye, tags):
    data, meta = eye.heads.readers[WEB].read(tags)
    return eye.heads.take(WEB, data, meta)


def test_a_token_gets_its_own_synthetic_pair_at_once_and_coming_back_makes_no_second_one():
    """Intention (Andrew, 2026-11-10 18:10: "Anything that is given a token gets a synthetic pair. It's a universal
    concept"; BUILD_LOG 1508): every token has its own pair from the first sight - "the" too. The fault this guards
    (2026-11-11 11:16, state/diagnostics/late_train_eye_1794416785.txt): when the token came back, the spawn tried to
    make its pair a second time and train_eye died with "there is already a pair for 's5'"."""
    eye = Eye(slots=2, device="cpu")
    eye.see(_piece(eye, {"gear": 1.0, "the": 1.0}))
    assert eye.concepts.pairs["gear"].kind == "synthetic" and eye.concepts.pairs["the"].kind == "synthetic"
    synthetic = lambda: {n for n, p in eye.concepts.pairs.items() if p.kind == "synthetic"}  # noqa: E731
    pairs = synthetic()
    eye.concept_hierarchy.spread = {"gear": 0.1, "the": 0.99, "x": 0.5}
    seen = eye.see(_piece(eye, {"gear": 1.0, "the": 1.0}))
    again = eye.see(_piece(eye, {"gear": 1.0, "the": 1.0}))
    assert synthetic() == pairs == {"gear", "the"}, "coming back makes no second synthetic pair"
    assert "gear" not in seen.made and "gear" not in again.made and eye.token_concepts.spawned == 0
    print("\n  [OK] gear and 'the' each have their own synthetic pair; coming back twice made nothing new")


def test_each_part_is_a_task_with_a_concept_and_an_action_thing(tmp_path):
    warp = WarpEye(tmp_path / "eye")
    part = warp.part("decide: go", ["yes", "no"])
    part.ensure()
    tasks = warp.eye.tasks
    assert concept_of("decide: go") in warp.eye.concepts.pairs and "decide: go" in tasks.actions
    rows = torch.rand(6, 8)
    part.learn(rows, ["yes", "no", "yes", "no", "yes", "no"], holdable=[False] * 6)
    record = tasks.record["decide: go"]
    assert record["times"] == 6 and 0 <= record["action"] <= 6
    part.read(rows[:1])
    assert any(n.startswith("decide: go: ") for n in tasks.used["decide: go"])
    warp.save()
    back = WarpEye(tmp_path / "eye")
    assert back.eye.tasks.record["decide: go"] == record
    assert "decide: go" in back.eye.tasks.actions
    print(f"\n  [OK] the task has its concept and action thing; taught 6 times "
          f"(concepts right {record['concepts']}, action thing right {record['action']}); kept through a save")


def test_the_action_thing_answers_only_once_proven():
    tasks = Tasks()
    tasks.record["t"] = {"times": 40, "concepts": 20, "action": 21}
    assert not tasks.proven("t"), "a hair better is not surely better"
    tasks.record["t"] = {"times": 40, "concepts": 20, "action": 36}
    assert tasks.proven("t")
    print("\n  [OK] the action thing answers only when surely right more often than the concepts")
