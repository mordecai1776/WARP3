# WARP3/warp2/mines/compression/dig.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/mines/compression/dig.py
#  Used by   : warp2/room/compression_mine_job.py (the odd job that digs it);
#              run by hand: python -m warp2.mines.compression.dig <state> [seconds];
#              the tests.
#  Uses      : warp2/mines/compression/{home,knobs,best,samples,space}.py;
#              warp2/corpus/convert/memory.py (room_for_a_lift - how much the
#              mine may hold at once); warp2/record/kept_file.py;
#              (stdlib) json, time, pathlib.
#  Description:
#    ONE READING AT A TIME, AND WHAT IT PROVED. A reading is of ONE FORM AT
#    ONE POINT (BUILD_LOG 2436): every knob of that form at a value, which is
#    one knob moved from the best, or several moved together once each of them
#    has won on its own (space.py walks it). The mine takes the next point it
#    has not yet read on today's samples, reads EVERY sample at the best point
#    and at that point, and writes the row. When every sample came back the very same bytes at the new value and
#    the whole is smaller, the best is moved (best.py) and the live code starts
#    writing that way. When it is not smaller, the reading still stays: that
#    the value was tried and lost is worth as much as that it won, and it is
#    what keeps the mine from reading it again.
#    The mine holds no more than the room allows: the samples it reads are
#    only the ones that fit in what a lift may take now (BUILD_LOG 2426), and
#    one reading reads one sample at a time.
#    Every reading is kept in readings.jsonl, in order, for ever - the Eye
#    learns from them (BUILD_LOG 2428).
#  User intention (Andrew, 2026-11-29 15:19): "There should also be a mine for
#    the internal compression." 2026-11-27 23:02: "a continued space to mine
#    for better configurations the future continuous improvement."
#    BUILD_LOG 2427.
# ============================================================================
"""The compression mine: one reading of one form at one point of its knobs, on the warp's own files."""
from __future__ import annotations

import json
import time
from pathlib import Path

from warp2.mines.compression import best as best_file
from warp2.mines.compression import samples as samples_file
from warp2.mines.compression.home import READINGS, mine_home
from warp2.mines.compression import space
from warp2.mines.compression.knobs import FORMS, KNOBS


def rows(home) -> list:
    """Intention: every reading taken so far, oldest first; a line that cannot be read is passed over, never
    thrown away."""
    path = Path(home) / READINGS
    if not path.is_file():
        return []
    out = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:  # fault: ok a half-written line is passed over; the file is never rewritten
            continue
    return out


def _read_already(seen: list) -> set:
    """Intention: which (form, point, the samples it was read on) have been read - so no reading is taken twice.
    A row from before points were read (BUILD_LOG 2436) said one knob and one value; it is read as the point it
    was, so the mine does not take it again."""
    out = set()
    for row in seen:
        on = str(row.get("on", ""))
        if row.get("point"):
            out.add((str(row.get("form", "")), str(row["point"]), on))
        elif row.get("knob"):
            name = str(row["knob"])
            out.add((str(KNOBS.get(name, {}).get("form", "")),
                     space.words({name: row.get("value")}), on))
    return out


def _on(chosen: list) -> str:
    """Intention: the samples a reading was taken on, said in one word - the names, the times they were written
    and HOW MUCH OF EACH was read, so a reading on other bytes is a different reading. (BUILD_LOG 2432) The size
    is in it because the mine reads more of a sample as its own measured pace lets it: the same knob on more bytes
    is a new reading, and worth taking, not one already done."""
    return "|".join(f"{name}@{stamp}+{size}" for name, _path, size, stamp in chosen)


# Intention (BUILD_LOG 2432): how long ONE whole reading may take - a reading is one knob at one value against
# the best on every sample, and the mine takes many of them over the days. Pace only: what is read is the same
# whatever it is. Measured 2026-11-29: with the samples sized by the room instead (a tenth of what a lift may
# take, about 100 MB), the first reading was still running after six minutes, because the function book tries
# every digit width on every piece - about 70 KB a second.
SECONDS_A_READING = 60.0   # fault: ok how long one reading of one knob may take, from which the sample size comes
FIRST_BYTES = 65536        # fault: ok how big a sample is before the mine has measured its own rate


def rate_now(home) -> float:
    """Intention (BUILD_LOG 2432): how many bytes a second the readings have actually managed, from the record -
    the mine's own measured pace, which is what says how big a sample may be. Nothing read yet: nought."""
    for row in reversed(rows(home)):
        read = float(row.get("sample_bytes") or 0)
        took = float(row.get("seconds_at_best") or 0) + float(row.get("seconds_at_value") or 0)
        if read > 0 and took > 0:
            return read / took
    return 0.0


def ceiling_now(state, home) -> int:
    """Intention (BUILD_LOG 2432): how big the samples of one reading may be - what the mine's own measured pace
    can read in SECONDS_A_READING, and never more than a tenth of what a lift may take (so it never competes with
    the warp's own keeping for the room). Before the first reading, a small sample, which measures the pace."""
    from warp2.corpus.convert.memory import room_for_a_lift
    room = max(1024, int(room_for_a_lift() // 10))
    rate = rate_now(home)
    by_time = int(rate * SECONDS_A_READING) if rate > 0 else FIRST_BYTES
    return max(1024, min(room, by_time))


def one_reading(state, say=print, ceiling: int | None = None) -> dict:
    """Intention: the mine's next step - the next form and point it has not read on these samples, read against
    that form's best point; the row it wrote. {kind: "read"|"moved"|"nothing left"}."""
    state = Path(state)
    home = mine_home(state)
    ceiling = ceiling_now(state, home) if ceiling is None else int(ceiling)
    # Intention: a sample is read whole, so one bigger than the ceiling is not read today - the ceiling grows as
    # the mine measures what it can read in the time one reading may take.
    chosen = [(name, path, min(size, ceiling), stamp) for name, path, size, stamp in samples_file.chosen(state)]
    if not chosen:
        return {"kind": "nothing left", "why": "no sample of the state fits the room now"}
    on, seen = _on(chosen), rows(home)
    read_already = _read_already(seen)
    held = best_file.read(state)
    for form in sorted(FORMS):
        best = space.best_point(held, form)
        for point, moved in space.to_read(form, best, seen):
            if (form, space.words(point), on) in read_already:
                continue
            return _read(state, home, form, point, best, moved, chosen, on, say)
    return {"kind": "nothing left", "why": "every point the walk offers is read on these samples"}


def _moves(point: dict, best: dict, moved: list) -> list:
    """Intention: what this reading turned, said one by one - the knob, what it was, what it became. The Eye's
    part is taught from these (warp2/mines/lessons.py), so a reading that moved three things teaches three."""
    return [{"setting": str(name), "from": best.get(name), "to": point.get(name),
             "where": KNOBS[str(name)]["where"]} for name in moved]


def _said_point(point: dict, best: dict, moved: list) -> str:
    """Intention: the reading said in one line - what moved, from what to what."""
    return ", ".join(f"{name} {best.get(name)} -> {point.get(name)}" for name in moved)


def _read(state, home: Path, form: str, point: dict, best: dict, moved: list, chosen: list, on: str, say) -> dict:
    """Intention: one form read at one point against its best point, on every sample; the row written and every
    knob that moved kept as the new best when it won. A sample that does not come back the very same bytes at a
    point is the end of that point: it is said, written and never made the best."""
    taking = FORMS[form]["reading"]
    was = {"bytes": 0, "seconds": 0.0}
    now = {"bytes": 0, "seconds": 0.0}
    read_bytes = 0
    for sample_name, path, size, _stamp in chosen:
        try:
            # Intention (BUILD_LOG 2432): only as much of a sample as the ceiling allows is read - the first part
            # of a file is as real as the whole of it for measuring how a knob writes, and it keeps one reading
            # inside the seconds a reading may take.
            with path.open("rb") as handle:
                raw = handle.read(int(size))
        except OSError:  # fault: ok a sample in use or gone now: this reading is taken on the rest
            continue
        read_bytes += len(raw)
        for into, at in ((was, best), (now, point)):
            got = taking(at, raw)
            if not got["same"]:
                row = {"when": time.strftime("%Y-%m-%d %H:%M:%S"), "form": form, "point": space.words(at),
                       "at_best": space.words(best), "moved": _moves(point, best, moved), "on": on,
                       "kind": "not the same bytes back", "sample": sample_name, "size": size}
                _write(home, row)
                say(f"the mine: {form} at {space.words(at)} did not give {sample_name} back the same - said, "
                    f"and never made best")
                return {**row, "kind": "read", "result": "not the same bytes back"}
            into["bytes"] += int(got["bytes"])
            into["seconds"] += float(got["seconds"])
    moves = _moves(point, best, moved)
    row = {"when": time.strftime("%Y-%m-%d %H:%M:%S"), "form": form, "point": space.words(point),
           "at_best": space.words(best), "moved": moves, "on": on,
           "samples": len(chosen), "sample_bytes": read_bytes,
           "bytes_at_best": was["bytes"], "bytes_at_value": now["bytes"],
           "seconds_at_best": round(was["seconds"], 3), "seconds_at_value": round(now["seconds"], 3),
           "kind": "won" if now["bytes"] < was["bytes"] else "lost",
           "where": FORMS[form]["kind"]}
    # Intention: a reading that moved exactly one knob also says it the way the first readings did (knob, value,
    # best), so the record reads as one record from its first line to its last and nothing already taught moves.
    if len(moves) == 1:
        row.update(knob=moves[0]["setting"], value=moves[0]["to"], best=moves[0]["from"],
                   where=KNOBS[moves[0]["setting"]]["where"])
    _write(home, row)
    share = now["bytes"] / max(1, was["bytes"])
    say(f"the mine: {_said_point(point, best, moved)}: {now['bytes']:,} against {was['bytes']:,} bytes "
        f"({share:.4f}) on {len(chosen)} real files, {now['seconds']:.1f} s against {was['seconds']:.1f} s "
        f"- {row['kind']}")
    # Intention: the row says what the READING showed (won or lost) and is kept that way for ever; what comes
    # back here says what the MINE DID with it - read, or read and the best moved.
    if row["kind"] == "won":
        for move in moves:
            best_file.moved(state, move["setting"], move["to"], row)
        say(f"the mine: {_said_point(point, best, moved)} - the warp writes that way from here on")
        return {**row, "kind": "moved", "result": "won"}
    return {**row, "kind": "read", "result": "lost"}


def _write(home: Path, row: dict) -> None:
    """Intention: one reading added to the record, never rewritten."""
    with (Path(home) / READINGS).open("a", encoding="utf-8") as out:
        out.write(json.dumps(row) + "\n")


def main(state, seconds: float = 60.0, say=print) -> list:
    """Intention: readings until the time given is used or there is nothing left to read; what each one came to."""
    began, done = time.monotonic(), []
    while time.monotonic() - began < float(seconds):
        got = one_reading(state, say=say)
        done.append(got)
        if got["kind"] == "nothing left":
            say(f"the mine: nothing left to read now - {got['why']}")
            break
    return done


if __name__ == "__main__":
    import sys
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "state"),
         float(sys.argv[2]) if len(sys.argv) > 2 else 60.0,
         say=lambda line: print(line, flush=True))
