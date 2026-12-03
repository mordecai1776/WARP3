# WARP3/warp2/house/tests/test_a_house_load_says_where_its_seconds_went.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/tests/test_a_house_load_says_where_its_seconds_went.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : warp2/house/{keeper,house,server,text_runner}.py.
#  Description:
#    A house load says where its seconds went: making room in memory and on
#    the card (with the names put down), the making itself, measuring the
#    model's need, and the text model's own stages (placement, tokenizer,
#    base, adapter). The split rides on the residency line's "took". (Fails
#    on the old code: 2268's lines said coder loads took 369-431 s and
#    granite 1,131 s, while reading every coder tensor from the book took
#    21 s on the PC - nothing said where the rest went.)
#  User intention (Andrew, 2026-10-16): get everything in working order.
#    BUILD_LOG 2269.
# ============================================================================
from __future__ import annotations

import pytest

from warp2.house import server
from warp2.house.house import House
from warp2.house.keeper import Keeper
from warp2.house.text_runner import Stages


class _Budget:
    """Intention: a machine whose room for new work is `room` bytes, plus what is put down."""

    def __init__(self, room):
        self.room = room

    def reading(self, held=False):
        return {"new": self.room}


class _Clock:
    """Intention: a clock moved by hand."""

    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def test_keeper_load_says_room_card_room_and_making_seconds():
    """Intention: room takes 2 s (putting 'old' down), the card 0, the making 5 -> parts say so."""
    clock, budget = _Clock(), _Budget(10)
    keeper = Keeper(budget=budget, own=lambda: 0, clock=clock)
    keeper.held["old"] = {"thing": object(), "bytes": 50, "need": 50, "used": -1.0}

    def put_down(name):
        clock.now += 2.0
        budget.room += 50
        keeper.held.pop(name)
        return name
    keeper.put_down = put_down

    def make():
        clock.now += 5.0
        return "model"
    assert keeper.load("new", 40, make) == "model"
    # BUILD_LOG 2342: and how long the load waited for room that was coming (none here)
    assert keeper.parts == {"room_seconds": 2.0, "card_room_seconds": 0.0, "make_seconds": 5.0, "put_down": ["old"],
                            "wait_for_room_seconds": 0.0}


def test_stages_mark_each_stage_seconds():
    """Intention: marks at 1.5 s and 4 s -> placement 1.5, base 2.5."""
    clock, into = _Clock(), {}
    stages = Stages(into, clock=clock)
    clock.now = 1.5
    stages.mark("placement")
    clock.now = 4.0
    stages.mark("base")
    assert into == {"placement_seconds": 1.5, "base_seconds": 2.5}


class _Shelf:
    def find(self, name):
        return {"kind": "text", "path": "p", "adapter": ""}


class _Made:
    """Intention: a text model whose own stages are already said."""
    parts = {"base_seconds": 3.0}

    def need(self):
        return 1

    def load(self):
        return self


class _Keeper:
    """Intention: a keeper holding nothing, whose load says its own parts."""
    parts = {"room_seconds": 7.0, "put_down": ["granite"]}

    def get(self, name):
        return None

    def load(self, name, need, make):
        return "loaded"


def test_house_last_and_line_carry_the_load_parts(tmp_path, monkeypatch):
    """Intention: a loaded model -> House.last has load_parts from the keeper and the model; took_from keeps them."""
    import warp2.house.text_runner as text_runner
    monkeypatch.setattr(text_runner, "TextRunner", lambda *a, **k: _Made())
    house = House(tmp_path, tmp_path, shelf=_Shelf(), keeper=_Keeper())
    assert house.runner("m") == "loaded"
    parts = house.last["load_parts"]
    assert parts["room_seconds"] == 7.0 and parts["put_down"] == ["granite"] and parts["base_seconds"] == 3.0
    assert "need_seconds" in parts
    took = server.took_from(20.0, {"loaded": True, "load_seconds": 12.0, "load_parts": parts})
    assert took["load_parts"] == parts and took["work_seconds"] == 8.0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
