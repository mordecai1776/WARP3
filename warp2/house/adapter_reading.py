# WARP3/warp2/house/adapter_reading.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/adapter_reading.py
#  Used by   : a builder or a person, from the command line:
#              python -m warp2.house.adapter_reading <root> <state> [asks] [model ...]
#  Uses      : warp2/house/{shelf,tag_lora,tag_lessons,worded_check}.py,
#              warp2/room/split_load.py (placement).
#  Description:
#    A READING OF EVERY HOUSE MODEL'S ADAPTER, OUTSIDE A TEACHING TURN. For
#    each language model in the house that has an adapter: the held-back asks
#    are answered with the adapter and bare, the tally is added to, and an
#    adapter that reads worse than no adapter by more than one standard error
#    is set aside (not deleted). Nothing is taught. Each model's line is
#    printed as soon as it is read, so the run shows where it is.
#  User intention (Andrew, 2026-11-09): "things like this need visuals as
#    they run"; 2026-11-15: the LoRAs are "to make the models work with the
#    dehydrated tag system". BUILD_LOG 2616.
# ============================================================================
"""Every house model's adapter read against the bare model on the warp's own held-back asks."""
from __future__ import annotations

import json
import sys


class AdapterReading:
    """One model's adapter read now."""

    def __init__(self, root, state, entry: dict, lessons=None) -> None:
        """Intention: the model's roster entry; the same lessons and loading a teaching turn uses."""
        from warp2.house.tag_lora import TagLora
        self.lora = TagLora(root, state, entry, lessons)

    def now(self, count: int) -> dict:
        """Intention: what the adapter and the bare model said to `count` held-back asks, and what was done."""
        from warp2.house.tag_lessons import TagLessons
        from warp2.house.worded_check import WordedReading
        name = self.lora.entry["name"]
        if not (self.lora.adapter / "adapter_config.json").is_file():
            return {"model": name, "did": "nothing", "why": "no adapter to read"}
        _learn, held = TagLessons.halves(self.lora.lessons.lessons())
        from warp2.room.split_load import placement
        from pathlib import Path
        placed = placement(self.lora.entry["path"], self.lora._type(),
                           Path(self.lora.entry["path"]).parent / "warp2_offload")
        if placed["where"] == "split to disk":
            return {"model": name, "did": "nothing", "why": "too big to load whole in this room"}
        from warp2.house.worded_check import asks_of
        if not asks_of(held, count):
            return {"model": name, "did": "nothing", "why": "no worded held-back asks to read"}
        model, tokenizer = self.lora._load(placed["where"])
        reading = WordedReading(self.lora.state, self.lora.adapter, model, tokenizer, self.lora.answer_room(), held,
                                count)
        reading.before()
        return {"model": name, "did": "read", "where": placed["where"], **reading.settle(kept=False)}


def main(argv: list) -> int:
    """Intention: every house language model read in turn, each line printed as it is done."""
    from warp2.house.shelf import Shelf
    root, state = argv[0], argv[1]
    count = int(argv[2]) if len(argv) > 2 else 0
    # Intention (BUILD_LOG 2641): names after the count read only those models.
    only = set(argv[3:])
    shelf = Shelf(root, state)
    for name in shelf.names("text"):
        if only and name not in only:
            continue
        print(json.dumps({"reading": name}), flush=True)
        print(json.dumps(AdapterReading(root, state, shelf.find(name)).now(count), default=str), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
