from __future__ import annotations

import math
import zlib

import numpy as np

from spot import solids, patterns, noise, motion
from spot.config import SpotConfig
from spot.determinism import counter_rng

# Compression level 9 everywhere. The measure is only meaningful if every
# domain is squeezed by the same amount of effort.
_LEVEL = 9

# The size every figure is rasterised at for its complexity reading. Fixed, so
# a figure's number describes the FIGURE and not how large it happened to be
# drawn on some canvas.
FIGURE_PX = 128
STROKE_PX = 3.0


def _bits(data: bytes) -> float:
    """Compressed size in bits. The description length of this exact object."""
    return 8.0 * len(zlib.compress(data, _LEVEL))


def _raw_bits(arr: np.ndarray) -> float:
    return 8.0 * arr.nbytes


def _quantise(arr: np.ndarray) -> np.ndarray:
    """To 8-bit, which is the precision a screen and a stored image have.

    Measuring float32 would report the noise in the low mantissa bits as
    structure, and every domain would read near the ceiling for a reason that
    has nothing to do with the experiment.
    """
    return np.clip((np.asarray(arr) + 1.0) * 127.5, 0, 255).astype(np.uint8)


def figure_bits(name: str, samples: int = 8) -> dict:
    """Description length of a figure's drawn strokes, averaged over rotations.

    ROTATIONS ARE AVERAGED because a wireframe seen edge-on is a simpler
    picture than the same wireframe seen corner-on, and the figure's complexity
    should not depend on which way it happened to be facing.
    """
    raw, comp = [], []
    for i in range(samples):
        rot = solids.random_rotation(np.random.default_rng(5000 + i),
                                     solids.orientation_dimension(name))
        pts, edges = solids.project(name, rot, FIGURE_PX, 0.80)
        m = solids.stroke_mask(pts, edges, FIGURE_PX, STROKE_PX)
        b = np.packbits(m).tobytes()
        raw.append(8.0 * len(b))
        comp.append(_bits(b))
    c = solids.counts(name)
    return {"name": name, "dimension": c["dimension"],
            "vertices": c["vertices"], "edges": c["edges"],
            "faces": c["faces"], "bits": round(float(np.mean(comp)), 1),
            "raw_bits": round(float(np.mean(raw)), 1),
            "ratio": round(float(np.mean(comp)) / float(np.mean(raw)), 4)}


def surface_bits(cfg, samples: int = 8, size: int = 128) -> dict:
    """Bits per pixel of rendered patterns, overall and by material scale."""
    by_scale = {}
    all_vals = []
    for si, scale in enumerate(patterns.SCALE_NAMES):
        vals = []
        for i in range(samples):
            rng = counter_rng(
                cfg.seed, 6000 + si * 1000 + i, "complexity-surface")
            tile, _info = patterns.build(
                rng, size, size, channels=cfg.channels, scale=scale)
            q = _quantise(tile)
            vals.append(_bits(q.tobytes()) / q.size)
        by_scale[scale] = round(float(np.mean(vals)), 3)
        all_vals.extend(vals)
    return {"name": "surface",
            "bits_per_pixel": round(float(np.mean(all_vals)), 3),
            "bits_per_pixel_by_scale": by_scale}


def void_bits(cfg, samples: int = 8, size: int = 128) -> dict:
    """Bits per pixel of a void canvas. This one should sit at the ceiling."""
    vals = []
    for i in range(samples):
        c, _f = noise.void(cfg, 7000 + i, "complexity-void",
                           (cfg.channels, size, size))
        q = _quantise(c)
        vals.append(_bits(q.tobytes()) / q.size)
    return {"name": "void", "bits_per_pixel": round(float(np.mean(vals)), 3)}


def ceiling_bits(cfg, samples: int = 4, size: int = 128) -> dict:
    """Uniform random bytes — incompressible by construction.

    THE CEILING HAS TO BE MEASURED, not assumed to be 8.0. zlib adds a header
    and cannot compress random data, so it comes out slightly ABOVE the raw
    size; quoting a theoretical 8.0 would make the void look like it fell short
    when it had in fact reached the top.
    """
    rng = np.random.default_rng(12345)
    vals = []
    for _ in range(samples):
        q = rng.integers(0, 256, size=(cfg.channels, size, size),
                         dtype=np.uint8)
        vals.append(_bits(q.tobytes()) / q.size)
    return {"name": "ceiling (uniform random)",
            "bits_per_pixel": round(float(np.mean(vals)), 3)}


def action_bits(cfg, figure: str = "cube") -> dict:
    """Entropy of one movement draw, in bits, BROKEN OUT BY FIELD.

    THE NUMBERS COME FROM spot/motion.py AND ARE NOT RECOMPUTED HERE. They used
    to be, and a second copy of a formula is a second thing to update: while the
    figures were being confined to their own dimensions, this file would have
    gone on charging every figure three rotation angles because that is what its
    own copy said.

    The domain is a CHOICE, not a picture, so the count is analytic rather than
    compressed — asking how many bits it takes to SAY which movement was used.
    Compressing the resulting canvas would measure the picture a second time.
    """
    terms = motion.bits(cfg, figure)
    return {"name": "action", "figure": figure,
            "dimension": solids.dimension(figure),
            "bits_per_draw": round(float(sum(terms.values())), 1),
            "terms": terms}


def sol_dimension(figure: str) -> int:
    return solids.dimension(figure)


def survey(cfg=None) -> dict:
    """Every domain, one call. This is what the record is generated from."""
    cfg = cfg or SpotConfig()
    return {
        "figures": [figure_bits(n) for n in solids.ALL_FIGURES],
        "probes": [figure_bits(n) for n in solids.PROBES],
        "surface": surface_bits(cfg),
        "void": void_bits(cfg),
        "ceiling": ceiling_bits(cfg),
        "action": action_bits(cfg),
    }


def main() -> int:
    """Print the survey. Regenerates the numbers in docs/COMPLEXITY.md."""
    s = survey(SpotConfig())
    print("FIGURES — description length of the drawn strokes")
    print("  * = trained on.  F is 3D only: Euler's V-E+F=2 describes a")
    print("  surface, and in 4D the analogue is V-E+F-C=0, so a single face")
    print("  count stops meaning anything rather than being quietly wrong.")
    print(f'{"figure":<14s}{"d":>2s}{"V":>5s}{"E":>5s}{"F":>5s}{"bits":>9s}{"of raw":>9s}')
    for f in s["figures"]:
        mark = "*" if f["name"] in solids.TRAIN_FIGURES else " "
        faces = "-" if f["faces"] is None else str(f["faces"])
        print(f'{mark}{f["name"]:<13s}{f["dimension"]:>2d}{f["vertices"]:>5d}'
              f'{f["edges"]:>5d}{faces:>5s}{f["bits"]:>9.0f}'
              f'{f["ratio"] * 100:>8.1f}%')
    print("\nBITS PER PIXEL")
    for k in ("surface", "void", "ceiling"):
        print(f'  {s[k]["name"]:<26s}{s[k]["bits_per_pixel"]:>8.3f}')
    for scale, value in s["surface"]["bits_per_pixel_by_scale"].items():
        print(f'    surface {scale:<17s}{value:>8.3f}')
    v = s["void"]["bits_per_pixel"]
    c = s["ceiling"]["bits_per_pixel"]
    print(f"  -> the void is at {v / c * 100:.1f}% of the incompressible ceiling")
    print("\nACTION — bits per draw (a choice, not a picture)")
    print("  Orientation is per figure: the intrinsic 1D segment has one canvas")
    print("  angle; higher-dimensional figures rotate in SO(d). Everything else")
    print("  is shared.")
    rows = [action_bits(SpotConfig(), f) for f in solids.TRAIN_FIGURES]
    keys = list(rows[0]["terms"])
    print(f'{"figure":<13s}{"d":>2s}' + "".join(f"{k:>12s}" for k in keys)
          + f'{"total":>9s}')
    for a in rows:
        print(f'{a["figure"]:<13s}{a["dimension"]:>2d}'
              + "".join(f'{a["terms"][k]:>12.1f}' for k in keys)
              + f'{a["bits_per_draw"]:>9.1f}')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
