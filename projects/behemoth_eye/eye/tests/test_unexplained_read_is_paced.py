# Pathway: WARP2/projects/behemoth_eye/eye/tests/test_unexplained_read_is_paced.py
# Used by: pytest, CHECK_FIXES.bat.
# Uses: ConceptCycle (eye/concept_cycle.py), torch, unittest.mock.
# Intention: the long unexplained read at the end of a cascade offers the paced
#   capture inside it (so a deadline cut there still keeps learning), and the
#   kept birth setting is read from pop_config.toml, not typed in.
"""The unexplained read is paced, and the birth setting is read."""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

import torch

from projects.behemoth_eye.eye import concept_cycle as cc


class _Look:
    """Intention: the least a look needs for the unexplained read."""

    def __init__(self, n: int) -> None:
        self.n, self.side = n, "a"

    def key(self):
        return ("a", self.n)


def _cycle() -> cc.ConceptCycle:
    return cc.ConceptCycle(adapters=MagicMock(), concepts=MagicMock(), activation=MagicMock(),
                           prime=MagicMock(), dependencies=MagicMock(),
                           settings={"activation_point": 0.5, "fire_point": 0.0})


def test_unexplained_read_offers_paced_captures():
    cycle, calls = _cycle(), []
    cycle._in_flight_capture_hook = lambda run, tags, boundary, cursor, force=False: calls.append(boundary)
    looks = [_Look(n) for n in range(4001)]
    adapted = [torch.zeros(2) for _ in looks]
    # 2026-10-25: the read is batched (seen_by_many); the stand-in answers both ways.
    tags = SimpleNamespace(seen_by=lambda look, shape: (torch.zeros(1), None),
                           seen_by_many=lambda many, shapes: [(torch.zeros(1), None) for _ in many])
    run = SimpleNamespace(unexplained=[])
    cycle._unexplained(run, looks, adapted, {"a": SimpleNamespace(shape=(1,))}, tags, set())
    assert calls.count("in_unexplained_paced") == 2
    assert calls[-1] == "after_unexplained_look"
    assert len(run.unexplained) == 4001


def test_birth_config_is_read_from_the_file(tmp_path):
    path = tmp_path / "pop_config.toml"
    path.write_text("[graph]\ninitial_active_nodes = 5\n", encoding="utf-8")
    got = cc.birth_config(path)
    assert got["initial_active_nodes"] == 5 and got["read"] is True


def test_birth_config_says_when_it_could_not_read(tmp_path):
    got = cc.birth_config(tmp_path / "missing.toml")
    assert got["initial_active_nodes"] is None and got["read"] is False
