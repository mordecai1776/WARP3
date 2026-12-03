# WARP3/warp2/number_mine/kept.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/number_mine/kept.py
#  Used by   : warp2/number_mine/{mine,run}.py; tests.
#  Uses      : warp2/record/kept_file.py; numpy; stdlib pathlib.
#  Description:
#    WHAT THE MINE KEEPS ON DISK, in the vault: state/vault/mined/number_mine/setting_NN/seed_digits_N/. The
#    seeds that were skipped because an earlier run had already made them, with the place that
#    made them. For each part of a few seeds, two files. numbers_NNNNNN: the list of whole
#    numbers the starters make - for each seed, every box of every row written out, for as many
#    rows as the room given to a seed holds; the starter of row r is the seed, the settings and
#    r. part_NNNNNN: for each seed its run length, crash row and how many of its rows cost half
#    or less as starters; a 16-byte mark of every row's whole number out to the end of the run;
#    the size of every box of every row; and the shortest paying read from every row for every
#    pick of boxes. A summary is written when a seed size is finished; a part or a size already
#    kept is not done again.
#  User intention (Andrew, 2026-11-17 16:51):
#    "save those results so it doesn't double its work."
#    (2026-11-20 03:35): "It should be using the vault as storage for the mine" - HOME is in the
#    vault's folder (BUILD_LOG 0345v).
# ============================================================================
"""The mine's parts and summaries on disk; a finished seed size is never mined again."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from warp2.record.kept_file import read_kept, write_kept

HOME = Path(__file__).resolve().parents[2] / "state" / "vault" / "mined" / "number_mine"


def _folder(home: Path, setting: int, digits: int) -> Path:
    """Intention: where one combination of settings keeps one seed size."""
    return Path(home) / ("setting_%02d" % setting) / ("seed_digits_%d" % digits)


def save_part(home: Path, setting: int, digits: int, index: int, arrays: dict) -> None:
    """Intention: write one part whole under a new name, then move it into place."""
    folder = _folder(home, setting, digits)
    folder.mkdir(parents=True, exist_ok=True)
    new = folder / ("part_%06d.new.npz" % index)
    with open(new, "wb") as out:
        np.savez_compressed(out, **arrays)
    new.replace(folder / ("part_%06d.npz" % index))


def part(home: Path, setting: int, digits: int, index: int):
    """Intention: one kept part read back, or None if it was never written."""
    file = _folder(home, setting, digits) / ("part_%06d.npz" % index)
    if not file.is_file():
        return None
    with np.load(file) as held:
        return {key: held[key] for key in held.files}


def save_skipped(home: Path, setting: int, digits: int, skipped: np.ndarray) -> None:
    """Intention: keep the seeds that were not run because an earlier run made them: the seed, the seed that made it, the row."""
    folder = _folder(home, setting, digits)
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / "skipped.new.npy", "wb") as out:
        np.save(out, skipped)
    (folder / "skipped.new.npy").replace(folder / "skipped.npy")


def skipped(home: Path, setting: int, digits: int) -> np.ndarray:
    """Intention: the kept list of skipped seeds for a seed size."""
    return np.load(_folder(home, setting, digits) / "skipped.npy")


def save_numbers(home: Path, setting: int, digits: int, index: int, seeds: np.ndarray, rows: np.ndarray, sizes: np.ndarray, boxes: bytes) -> None:
    """Intention: keep the whole numbers a part's starters make: the seeds, how many rows are kept for each, how many bytes each
    box takes, and every box written out one after another (little end first, signed). Written whole, then moved into place."""
    folder = _folder(home, setting, digits)
    folder.mkdir(parents=True, exist_ok=True)
    new = folder / ("numbers_%06d.new.npz" % index)
    with open(new, "wb") as out:
        np.savez_compressed(out, seeds=seeds, rows=rows, box_bytes=sizes, boxes=np.frombuffer(boxes, dtype=np.uint8))
    new.replace(folder / ("numbers_%06d.npz" % index))


def has_numbers(home: Path, setting: int, digits: int, index: int) -> bool:
    """Intention: whether a part's whole numbers are already kept."""
    return (_folder(home, setting, digits) / ("numbers_%06d.npz" % index)).is_file()


def save_summary(home: Path, setting: int, digits: int, summary: dict) -> None:
    """Intention: mark a seed size finished for a combination, with what it found."""
    write_kept(_folder(home, setting, digits) / "summary.json", summary, indent=1)


def summary(home: Path, setting: int, digits: int):
    """Intention: the summary of a finished seed size, or None if it is not finished."""
    return read_kept(_folder(home, setting, digits) / "summary.json", None)
