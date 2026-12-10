# WARP3/warp2/ask/volume_clips.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/ask/volume_clips.py
#  Used by   : warp2/work/side/media_lessons.py (lessons_of("volume") - the 3-D lessons, as change forms);
#              warp2/work/side/tests/test_volumes_are_taught_as_change_forms.py.
#  Uses      : warp2/ask/media_clips.py (ClipList - the list, the place, held apart); projects/single_point_of_truth/
#              spot/solids.py (geometry, dimension, random_rotation, ALL_FIGURES - read from its file, it needs only
#              numpy); numpy;
#              (stdlib) importlib, io, pathlib.
#  Description:
#    3-D VOLUMES TO LEARN FROM. The warp had a 3-D door ("volume changes", BUILD_LOG 2826) and no 3-D data. These are
#    the single point of truth study's own 3-D figures - tetrahedron, octahedron, cube, icosahedron, dodecahedron,
#    sphere - each drawn as a solid wire frame in a cube of points at a turn of its own (the study's own random
#    turns), one channel of bytes: (1, side, side, side). A figure a label; each clip is drawn the first time it is
#    asked for and kept as a .npy file, then read from there. The last turns of each figure are held apart.
#  User intention (Andrew, 2026-12-08 23:47): "We need to set dehydration as a universal input" - a sound, a video and
#    a 3-D volume as their change forms. (2026-12-09 15:01): "Quit leaveing tings not done get it done" (closes 2832.9).
# ============================================================================
"""The study's 3-D figures as volumes, a figure a label, for the Eye's 3-D lessons."""
from __future__ import annotations

import importlib.util
import io
from pathlib import Path

import numpy as np

from warp2.ask.media_clips import ClipList

SIDE = 24          # fault: ok how many points along each axis a volume has - small enough that a turn teaches several
TAUGHT_EACH = 20   # fault: ok how many turns of each figure are taught
HELD_EACH = 4      # fault: ok how many turns of each figure are held apart, never taught


def solids_module():
    """Intention: the study's solids, read from its own file (it needs only numpy, and the study is not a package
    of the warp)."""
    path = Path(__file__).resolve().parents[2] / "projects" / "single_point_of_truth" / "spot" / "solids.py"
    spec = importlib.util.spec_from_file_location("spot_solids_for_volumes", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def drawn(figure: str, turn: int, side: int = SIDE) -> np.ndarray:
    """Intention: the figure's wire frame at its turn, every edge drawn point by point into a cube of `side` points,
    as (1, side, side, side) bytes."""
    solids = solids_module()
    vertices, edges = solids.geometry(figure)
    rot = np.asarray(solids.random_rotation(np.random.default_rng(int(turn)), 3), dtype=float)
    placed = (np.asarray(vertices, dtype=float)[:, :3] @ rot.T)
    placed = (placed / max(1e-9, np.abs(placed).max()) * 0.45 + 0.5) * (side - 1)   # fault: ok nine tenths of the cube, centred
    volume = np.zeros((side, side, side), dtype=np.uint8)
    for a, b in np.asarray(edges, dtype=int):
        steps = int(np.ceil(np.linalg.norm(placed[b] - placed[a]) * 2)) + 1
        line = np.rint(placed[a] + np.linspace(0.0, 1.0, steps)[:, None] * (placed[b] - placed[a])).astype(int)
        volume[line[:, 0], line[:, 1], line[:, 2]] = 255
    return volume[None]


def figures() -> list:
    """Intention: the study's figures that live in three dimensions."""
    solids = solids_module()
    return [f for f in solids.ALL_FIGURES if solids.dimension(f) == 3]


class VolumeClips(ClipList):
    """The study's 3-D figures as volumes; the last turns of each held apart."""

    def __init__(self, state) -> None:
        """Intention: kept in state/volume_learning/solids."""
        super().__init__(Path(state) / "volume_learning" / "solids")

    def make_list(self, split: str) -> list:
        """Intention: [address, name, label] - "<figure>:<turn>" - the first turns taught, the last held apart."""
        turns = range(TAUGHT_EACH, TAUGHT_EACH + HELD_EACH) if split == "held" else range(TAUGHT_EACH)
        return [[f"{figure}:{turn}", f"{figure}_{turn}.npy", figure] for figure in figures() for turn in turns]

    def fetched(self, address: str, name: str) -> Path:
        """Intention: the volume on disk - drawn the first time it is asked for."""
        path = self.home / "clips" / name
        if not path.is_file():
            figure, turn = address.rsplit(":", 1)
            out = io.BytesIO()
            np.save(out, drawn(figure, int(turn)), allow_pickle=False)
            path.parent.mkdir(parents=True, exist_ok=True)
            part = path.with_name(path.name + ".part")
            part.write_bytes(out.getvalue())
            part.replace(path)
        return path

    def reading(self, progress: dict) -> "VolumeReading":
        """Intention: how a lesson turn reads these clips - from the file each was drawn into."""
        return VolumeReading(progress)


class VolumeReading:
    """Intention: a volume clip read from the file it was drawn into, (1, side, side, side) - as the Eye's volume
    head takes it; counted as the lessons count."""

    def __init__(self, progress: dict) -> None:
        """Intention: the kept counts, as ClipReading keeps them."""
        self.counts = progress.setdefault("read", {"from_files": 0})

    def read(self, path, label: str):
        """Intention: the volume's array, as the Eye's volume head gives it."""
        del label
        data = np.load(io.BytesIO(Path(path).read_bytes()), allow_pickle=False)
        self.counts["from_files"] = int(self.counts.get("from_files", 0)) + 1
        return np.asarray(data)
