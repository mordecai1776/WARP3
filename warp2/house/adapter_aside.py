# WARP3/warp2/house/adapter_aside.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/adapter_aside.py
#  Used by   : warp2/house/tag_lora.py (TagLora.teach), warp2/house/
#              adapter_reading.py.
#  Uses      : stdlib os, time, pathlib.
#  Description:
#    AN ADAPTER WORSE THAN NO ADAPTER IS MOVED ASIDE, NEVER DELETED. Its
#    weights, its config and its list of taught lessons are moved whole into
#    state/house/adapters_set_aside/<model>/<when>/, with a line saying why.
#    The model's adapter folder is then empty of an adapter, so the house
#    loads the model bare (warp2/house/text_runner.py) and the next teaching
#    turn starts a new adapter and teaches every lesson again. The turn log
#    and the measured costs stay where they are. A file that cannot be moved
#    (held open) stops the move and is said; nothing is half moved back.
#  User intention (Andrew, 2026-11-06): "Clean is nothing left behind"; and
#    his standing rule that nothing is deleted - old parts go to their own
#    folder. BUILD_LOG 2616.
# ============================================================================
"""An adapter that reads worse than no adapter is moved to its own folder, with why."""
from __future__ import annotations

import os
import time
from pathlib import Path

# Intention: what stays with the model's folder - the log of turns, the measured costs, the bare model's readings.
STAYS = ("turns.jsonl", "turn_cost.json", "worded_bare.json")


def set_aside(state, adapter, why: str) -> dict:
    """Intention: every file of the adapter but STAYS moved to its set-aside folder; what was moved and where."""
    adapter = Path(adapter)
    if not (adapter / "adapter_config.json").is_file():
        return {"moved": [], "why": "no adapter there to set aside"}
    home = Path(state) / "house" / "adapters_set_aside" / adapter.name / time.strftime("%Y-%m-%d_%H%M%S", time.gmtime())
    home.mkdir(parents=True, exist_ok=True)
    moved = []
    # Intention: the config goes first, then the list of taught lessons - with no config the house sees no adapter
    # and answers bare, and with no list every lesson is taught again. So a move that stops part way never leaves
    # a config pointing at weights that are gone.
    files = sorted((f for f in adapter.iterdir() if f.is_file() and f.name not in STAYS),
                   key=lambda f: (f.name != "adapter_config.json", f.name != "taught.json", f.name))
    for file in files:
        try:
            os.replace(file, home / file.name)
        except OSError as exc:  # fault: ok a file held open stops the move; it is said and the rest stays
            (home / "WHY.txt").write_text(f"{why}\nstopped at {file.name}: {exc}\n", encoding="utf-8")
            return {"moved": moved, "to": str(home), "stopped_at": file.name, "why": f"{type(exc).__name__}: {exc}"}
        moved.append(file.name)
    (home / "WHY.txt").write_text(f"{why}\n", encoding="utf-8")
    return {"moved": moved, "to": str(home), "why": why}
