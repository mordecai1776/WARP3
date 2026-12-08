# WARP3/warp2/corpus/kinds/attempts.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/corpus/kinds/attempts.py
#  Used by   : warp2/corpus/kinds/keep.py (KindsTurn - every way tried on every file is written here);
#              python -m warp2.corpus.kinds.attempts <state> (the analysis, read by hand).
#  Uses      : (stdlib) collections, statistics, sys, time, pathlib.
#  Description:
#    EVERY ATTEMPT TO KEEP A FILE SMALL, KEPT SMALL ITSELF, AND READ FOR WHAT IT SAYS.
#    The book (state/corpus/kinds/attempts.bin) is a run of numbers, seven bits a byte (the top bit says more
#    follow), appended once a turn:
#      a NAME   (0, length, the letters)                - each kind's or step's name once; after, it is its number
#      a FILE   (1, kind, bytes, minute)                - a file begun (minute: whole minutes since 1970)
#      a WAY    (2, way, outcome, bytes out, ms)        - one way tried on it: outcome 0 a form, 1 no form, 2 the
#                                                         form did not give the bytes back, 3 the turn died inside it
#    A way tried costs about eight bytes, where the same as a line of JSON costs about a hundred.
#    The analysis (Analysis) reads it back: for each kind and way - how often it was tried, how often it came out
#    smallest of its file and smaller than the file, the bytes it kept against the file's, the seconds a megabyte,
#    the bytes it saved a second, and how often it died or did not give the bytes back.
#  User intention (Andrew, 2026-12-07 22:30): "We need to make system to analyze these attempts and put that data in a
#    thing that takes up less space."
# ============================================================================
from __future__ import annotations

import collections
import statistics
import sys
import time
from pathlib import Path

BOOK = "attempts.bin"
NAME, FILE, WAY = 0, 1, 2
FORM, NO_FORM, NOT_BACK, DIED = 0, 1, 2, 3
OUTCOMES = ("form", "no form", "not back", "died")


class Numbers:
    """Intention: numbers written seven bits a byte, the top bit saying more follow."""

    @staticmethod
    def put(out: bytearray, value: int) -> None:
        """Intention: one whole number of zero or more added to `out`."""
        held = int(value)
        while True:
            byte, held = held & 0x7F, held >> 7
            out.append(byte | 0x80 if held else byte)
            if not held:
                return

    @staticmethod
    def get(data: bytes, at: int) -> tuple:
        """Intention: (the number starting at `at`, where the next begins)."""
        value, shift = 0, 0
        while True:
            byte = data[at]
            at += 1
            value |= (byte & 0x7F) << shift
            if byte < 0x80:
                return value, at
            shift += 7


class AttemptBook:
    """Intention: the attempts of one turn gathered, then appended to the book in one write."""

    def __init__(self, folder) -> None:
        """Intention: the book's place, the names it already holds (read once), and nothing gathered yet."""
        self.path = Path(folder) / BOOK
        self.names = {name: at for at, name in enumerate(Names.of(self.path))}
        self.out = bytearray()

    def _name(self, name: str) -> int:
        """Intention: a name's number - a new name written once, here, before its first use."""
        if name not in self.names:
            letters = str(name).encode("utf-8")
            self.out.append(NAME)
            Numbers.put(self.out, len(letters))
            self.out += letters
            self.names[name] = len(self.names)
        return self.names[name]

    def file(self, kind: str, size: int) -> None:
        """Intention: a file begun - its kind and bytes, and the minute."""
        number = self._name(kind)
        self.out.append(FILE)
        for value in (number, size, int(time.time() // 60)):
            Numbers.put(self.out, value)

    def way(self, way: int, outcome: int, bytes_out: int, seconds: float) -> None:
        """Intention: one way tried on the file begun last."""
        self.out.append(WAY)
        for value in (way, outcome, bytes_out, round(seconds * 1000)):
            Numbers.put(self.out, value)

    def died(self, kind: str, size: int, way: int) -> None:
        """Intention: a turn that died inside a way, written as that file and that way, outcome died."""
        self.file(kind, size)
        self.way(way, DIED, 0, 0.0)

    def close(self) -> None:
        """Intention: what this turn gathered appended in one write."""
        if self.out:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path, "ab") as book:
                book.write(bytes(self.out))
            self.out = bytearray()


class Names:
    """Intention: the names a book holds, in the order they were written."""

    @staticmethod
    def of(file) -> list:
        """Intention: every name in the book, in order."""
        return [row["name"] for row in Rows.of(file) if row["is"] == NAME]


class Rows:
    """Intention: the book read back, record by record."""

    @staticmethod
    def of(file) -> list:
        """Intention: every record as a dict; a book cut off mid-record ends at its last whole one."""
        try:
            data = Path(file).read_bytes()
        except FileNotFoundError:  # fault: ok - no book yet: nothing has been tried
            return []
        rows, at = [], 0
        try:
            while at < len(data):
                tag, at = data[at], at + 1
                if tag == NAME:
                    length, at = Numbers.get(data, at)
                    rows.append({"is": NAME, "name": data[at:at + length].decode("utf-8")})
                    at += length
                    continue
                values = []
                for _ in range(3 if tag == FILE else 4):
                    value, at = Numbers.get(data, at)
                    values.append(value)
                rows.append({"is": tag, "values": values})
        except IndexError:  # fault: ok - a write cut off mid-record: the whole records before it stand
            pass
        return rows


class Analysis:
    """Intention: what the attempts say, kind by kind and way by way."""

    def __init__(self, rows: list) -> None:
        """Intention: the rows grouped into files, each with its ways."""
        names, self.files = [], []
        for row in rows:
            if row["is"] == NAME:
                names.append(row["name"])
            elif row["is"] == FILE:
                kind, size, minute = row["values"]
                self.files.append({"kind": names[kind], "size": size, "minute": minute, "ways": []})
            elif self.files:
                way, outcome, out, ms = row["values"]
                self.files[-1]["ways"].append({"way": way, "outcome": outcome, "out": out, "ms": ms})

    def table(self) -> dict:
        """Intention: {kind: {way: what it came to}} - tried, smallest of its file, smaller than the file, the
        bytes kept over the file's (when smaller), seconds a megabyte, bytes saved a second, died, not back."""
        tally = collections.defaultdict(lambda: collections.defaultdict(lambda: {
            "tried": 0, "best": 0, "smaller": 0, "kept_over_file": [], "ms_a_mb": [], "saved": 0, "ms": 0,
            "died": 0, "not_back": 0}))
        for one in self.files:
            forms = [w for w in one["ways"] if w["outcome"] == FORM and w["out"] < one["size"]]
            best = min(forms, key=lambda w: w["out"])["way"] if forms else None
            for w in one["ways"]:
                t = tally[one["kind"]][w["way"]]
                t["tried"] += 1
                t["died"] += int(w["outcome"] == DIED)
                t["not_back"] += int(w["outcome"] == NOT_BACK)
                t["best"] += int(w["way"] == best)
                t["ms"] += w["ms"]
                if one["size"]:
                    t["ms_a_mb"].append(w["ms"] * (1 << 20) / one["size"])
                if w["outcome"] == FORM and w["out"] < one["size"]:
                    t["smaller"] += 1
                    t["kept_over_file"].append(w["out"] / one["size"])
                    t["saved"] += one["size"] - w["out"]
        out = {}
        for kind, ways in tally.items():
            out[kind] = {}
            for way, t in sorted(ways.items()):
                out[kind][way] = {
                    "tried": t["tried"], "best": t["best"], "smaller": t["smaller"],
                    "kept_over_file": round(statistics.median(t["kept_over_file"]), 3) if t["kept_over_file"] else None,
                    "seconds_a_mb": round(statistics.median(t["ms_a_mb"]) / 1000, 2) if t["ms_a_mb"] else None,
                    "saved_a_second": round(t["saved"] * 1000 / t["ms"]) if t["ms"] else None,
                    "died": t["died"], "not_back": t["not_back"]}
        return out

    def said(self) -> str:
        """Intention: the table as lines to read."""
        lines = [f"{len(self.files)} files tried"]
        for kind, ways in sorted(self.table().items()):
            lines.append(kind)
            for way, t in ways.items():
                lines.append(f"  way {way}: tried {t['tried']}, best {t['best']}, smaller {t['smaller']}, kept "
                             f"{t['kept_over_file']} of the file, {t['seconds_a_mb']} s a MB, saved "
                             f"{t['saved_a_second']} bytes a second, died {t['died']}, not back {t['not_back']}")
        return "\n".join(lines)


if __name__ == "__main__":
    folder = Path(sys.argv[1]).joinpath("corpus", "kinds")
    book = folder / BOOK
    print(Analysis(Rows.of(book)).said())
    print(f"book: {book.stat().st_size if book.exists() else 0:,} bytes")
