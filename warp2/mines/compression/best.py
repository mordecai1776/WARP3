# WARP3/warp2/mines/compression/best.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/mines/compression/best.py
#  Used by   : warp2/mines/compression/dig.py; warp2/equation_book/
#              kept_files.py (the piece it keeps at once); the tests.
#  Uses      : warp2/mines/compression/{home,knobs}.py;
#              warp2/record/kept_file.py (read_kept, write_kept).
#  Description:
#    WHAT THE COMPRESSION MINE HAS PROVEN, WHICH THE LIVE CODE READS. One
#    value a knob, with the reading that won it: how many bytes the samples
#    came to at that value against what they came to at the value before it,
#    and when. The code that writes things asks `value(state, name)` and gets
#    that - or, until the mine has proven anything, the value the code itself
#    is written with. So a finding is USED, not filed: that is the whole point
#    of mining it.
#    A value is only moved when every sample read back the very same bytes at
#    it and the whole came out smaller. Nothing is ever thrown away: every
#    reading stays in readings.jsonl.
#  User intention (Andrew, 2026-11-29 15:19): "There should also be a mine for
#    the internal compression." 2026-10-24: put it in and judge it in place.
#    BUILD_LOG 2427.
# ============================================================================
"""What the compression mine has proven, read by the code that writes things."""
from __future__ import annotations

from pathlib import Path

from warp2.mines.compression.home import BEST, mine_home
from warp2.mines.compression.knobs import KNOBS, as_written
from warp2.record.kept_file import read_kept, write_kept

_HELD: dict = {}   # Intention: the best read once a process, so the writers do not read a file for every piece


def read(state) -> dict:
    """Intention: the best of every knob - what the mine has proven, else what the code is written with. A knob
    that is a WAY (BUILD_LOG 2436) holds one of its own ways; a knob that is a number is kept inside what its
    form can say, so a file written by hand cannot put the warp outside its own form."""
    held = read_kept(mine_home(state) / BEST, dict) or {}
    out = dict(as_written())
    for name, row in (held.get("knobs") or {}).items():
        if name not in KNOBS or not isinstance(row, dict) or row.get("value") is None:
            continue
        knob, value = KNOBS[name], row["value"]
        if knob["kind"] == "way":
            if str(value) in tuple(knob["ways"]):
                out[name] = str(value)
        elif isinstance(value, int) and not isinstance(value, bool):
            out[name] = max(int(knob["at_least"]), min(int(knob["at_most"]), int(value)))
    return out


def value(state, name: str):
    """Intention: one knob's best, read once a process (the writers ask for it a great many times). A process that
    wants the file again asks `forget()` - the mine does, after it moves a best. A number comes back a number and
    a way comes back its word, each as the knob is."""
    key = str(Path(state))
    if key not in _HELD:
        _HELD[key] = read(state)
    return _HELD[key].get(str(name), as_written()[str(name)])


def forget() -> None:
    """Intention: what was read is let go, so the next ask reads the file again (the mine calls this when it moves
    a best; a long-running writer picks the new value up on its next piece)."""
    _HELD.clear()


def moved(state, name: str, to: int, said: dict) -> dict:
    """Intention: a knob's best moved to a value the readings proved, with the reading that proved it kept beside
    it; what the file now holds. A way is kept as its word, a number as a number."""
    home = mine_home(state)
    held = read_kept(home / BEST, dict) or {}
    knobs = dict(held.get("knobs") or {})
    moved_to = str(to) if KNOBS[str(name)]["kind"] == "way" else int(to)
    knobs[str(name)] = {"value": moved_to, **{key: said[key] for key in said if key != "knob"}}
    held["knobs"] = knobs
    write_kept(home / BEST, held, indent=1)
    forget()
    return held
