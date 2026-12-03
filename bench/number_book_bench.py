# WARP3/bench/number_book_bench.py
#
# ============================================================================
#  Pathway   : WARP3/bench/number_book_bench.py
#  Used by   : run by hand: python bench/number_book_bench.py [state] [how many]
#  Uses      : warp2/numbers/book.py; (stdlib) json, sys, time, pathlib.
#  Description:
#    WHAT THE NUMBER BOOK DOES ON THE WARP'S OWN NUMBERS. Real number sets are
#    taken out of the live record - the tag numbers of the lane, the times, the
#    hashes, the sizes of real files - and each set is put through the book.
#    What is said for each: how many numbers, what they cost written plainly
#    (each in as few bytes as it needs, which is what the lane writes), what
#    they cost as least forms, what the book's own file came to in the warp's
#    own compression, and which ways won.
#    IT IS EXPECTED TO LOSE ON SOME OF THEM. Small numbers cost more in a book
#    than plainly, and a set of hashes is random, which nothing makes smaller.
#    Saying so is the point of a bench.
#  User intention (Andrew, 2026-11-29 18:36): "we also need to save the least
#    to generate a number." 2026-11-17 09:24: the measure he wants is what is
#    covered, measured, not projections. BUILD_LOG 2437.
# ============================================================================
"""What the number book does on real numbers of the warp."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from warp2.numbers.book import Book   # noqa: E402


def _lane_numbers(state: Path, how_many: int) -> dict:
    """Intention: real sets out of the live tag lane - the tag numbers, the hashes as numbers, the sequence
    numbers - each a set the warp really writes."""
    path = state / "store" / "tags" / "tags.jsonl"
    tags, hashes, seqs = [], [], []
    if not path.is_file():
        return {}
    with path.open("r", encoding="utf-8", errors="replace") as lines:
        for line in lines:
            if len(tags) >= how_many:
                break
            try:
                said = json.loads(line)
            except ValueError:
                continue
            for tag in said.get("tags") or []:
                for part in tag:
                    if isinstance(part, int):
                        tags.append(int(part))
            if said.get("hash"):
                hashes.append(int(str(said["hash"]), 16))
            if said.get("seq") is not None:
                seqs.append(int(said["seq"]))
    return {"lane tag numbers": tags[:how_many], "lane hashes": hashes[:how_many // 20 or 1],
            "lane sequence numbers": seqs[:how_many // 10 or 1]}


def _file_sizes(state: Path, how_many: int) -> list:
    """Intention: the sizes of real files under the state - a set of numbers the warp writes everywhere."""
    out = []
    for path in state.rglob("*"):
        if len(out) >= how_many:
            break
        try:
            if path.is_file():
                out.append(int(path.stat().st_size))
        except OSError:
            continue
    return out


def one_set(name: str, numbers: list, home: Path, seconds_each: float) -> dict:
    """Intention: one set through its own book; what it came to, measured."""
    book = Book(home / name.replace(" ", "_"))
    began = time.monotonic()
    for number in numbers:
        book.keep(int(number), seconds=seconds_each)
    took = time.monotonic() - began
    said = book.says()
    on_disk = book.write()
    return {"set": name, "numbers": said["numbers"], "plain": said["plain_bytes"], "book": said["book_bytes"],
            "share": round(said["share"], 4), "kept_file": on_disk["kept_bytes"],
            "file_share": round(on_disk["kept_bytes"] / max(1, said["book_bytes"]), 4),
            "seconds": round(took, 1), "ways": said["ways"]}


def main(state, how_many: int = 2000, seconds_each: float = 0.01) -> list:
    """Intention: every set measured and said in one line each."""
    state = Path(state)
    home = Path(sys.argv[3]) if len(sys.argv) > 3 else Path("/dev/shm/number_book_bench")
    sets = dict(_lane_numbers(state, how_many))
    sets["file sizes"] = _file_sizes(state, how_many)
    out = []
    for name, numbers in sets.items():
        if not numbers:
            continue
        row = one_set(name, numbers, home, seconds_each)
        out.append(row)
        print(f"{row['set']}: {row['numbers']} numbers, {row['plain']} bytes plainly -> {row['book']} in the book "
              f"({row['share']}), its file {row['kept_file']} ({row['file_share']} of the book) in "
              f"{row['seconds']} s; ways {row['ways']}", flush=True)
    return out


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "state",
         int(sys.argv[2]) if len(sys.argv) > 2 else 2000)
