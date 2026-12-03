# Path: WARP3/projects/adaptive_layers_by_attention/front_rig/matrix.py
#
# Intention: the first pass over the choices, one after another on the one GPU,
# each under its own dated id, so a cut pass can be picked up where it stopped
# (ids already recorded are skipped). The stem goes first: it is the standard the
# others are read against, re-measured on this rig with the same head and loop.
#
# Usage: python -m front_rig.matrix --id mx_1108_0900 [--pass second]

from __future__ import annotations

import argparse
import sys
import traceback
from pathlib import Path

from front_rig import run

FIRST_PASS = [
    ("stem", ["--front", "stem"]),
    ("fixed_none_stacked", ["--centre", "fixed", "--carried", "none", "--reading", "stacked"]),
    ("fixed_beside_stacked", ["--centre", "fixed", "--carried", "beside", "--reading", "stacked"]),
    ("fixed_bound_stacked", ["--centre", "fixed", "--carried", "bound", "--reading", "stacked"]),
    ("fixed_harmonic", ["--centre", "fixed", "--reading", "harmonic"]),
    ("predicted_beside_stacked", ["--centre", "predicted", "--carried", "beside", "--reading", "stacked"]),
    ("predicted_harmonic", ["--centre", "predicted", "--reading", "harmonic"]),
]

# Intention (BUILD_LOG 1367): the second pass - the grid reader on the circles, at the
# first pass's flower and at a finer one, with a fixed and a predicted centre, and
# the any-size training (shown at 32/24/16, scored at sizes never seen) for both fronts.
SECOND_PASS = [
    ("polar_fixed", ["--centre", "fixed", "--reading", "polar"]),
    ("polar_fixed_fine", ["--centre", "fixed", "--reading", "polar", "--rings", "12", "--spokes", "32"]),
    ("polar_predicted_fine", ["--centre", "predicted", "--reading", "polar", "--rings", "12", "--spokes", "32"]),
    ("polar_fixed_fine_anysize", ["--centre", "fixed", "--reading", "polar", "--rings", "12", "--spokes", "32",
                                  "--train-sizes", "32", "24", "16", "--test-sizes", "32", "20", "28", "48"]),
    ("stem_anysize", ["--front", "stem", "--train-sizes", "32", "24", "16", "--test-sizes", "32", "20", "28", "48"]),
]
# Intention (BUILD_LOG 1368): the third pass - the flower itself. The finer flower did not
# help (12 rings at ratio 1.5 crowd the centre: the inner ring sits inside one pixel), so
# the step between rings, even spacing, the overlap, and whether the eight views earn
# their keep against one, all on the grid reader with a fixed centre.
THIRD_PASS = [
    ("polar_ratio_1_25", ["--reading", "polar", "--rings", "8", "--ratio", "1.25"]),
    ("polar_even_8", ["--reading", "polar", "--rings", "8", "--spacing", "even"]),
    ("polar_even_12_32", ["--reading", "polar", "--rings", "12", "--spokes", "32", "--spacing", "even"]),
    ("polar_overlap_2", ["--reading", "polar", "--rings", "8", "--spacing", "even", "--overlap", "2.0"]),
    ("polar_one_view", ["--reading", "polar", "--rings", "8", "--spacing", "even", "--views", "one"]),
]
# Intention (BUILD_LOG 1368): the fourth pass - the third said detail is what the circles
# were short of (even 12x32 beat even 8x16 by five points), so finer even flowers up to
# about the picture's own pixel count, the stem shrunk to the circles' parameter count
# (apples to apples on size), and the finest flower trained at mixed sizes.
FOURTH_PASS = [
    ("polar_even_16_48", ["--reading", "polar", "--rings", "16", "--spokes", "48", "--spacing", "even"]),
    ("polar_even_24_64", ["--reading", "polar", "--rings", "24", "--spokes", "64", "--spacing", "even"]),
    ("stem_small", ["--front", "stem", "--stem-widths", "16", "32", "64", "--hidden", "256"]),
    ("polar_even_16_48_anysize", ["--reading", "polar", "--rings", "16", "--spokes", "48", "--spacing", "even",
                                  "--train-sizes", "32", "24", "16", "--test-sizes", "32", "20", "28", "48"]),
]
PASSES = {"first": FIRST_PASS, "second": SECOND_PASS, "third": THIRD_PASS, "fourth": FOURTH_PASS}


def main(argv: list[str] | None = None) -> None:
    # Intention: every choice set gets its run; a failure is written down and the next one still runs.
    p = argparse.ArgumentParser(description="run the first pass of front choices, one after another")
    p.add_argument("--id", required=True, help="dated pass id; each run is <id>_<choice>")
    p.add_argument("--pass", dest="which", default="first", choices=sorted(PASSES))
    # anything else on the line (e.g. --epochs 30 --seeds 7 8 9) is passed to every run
    a, rest = p.parse_known_args(argv)
    a.rest = rest
    out = Path(run.HERE.parent / "runs" / "front_rig")
    for name, args in PASSES[a.which]:
        run_id = f"{a.id}_{name}"
        if (out / f"{run_id}.json").exists():
            print(f"{run_id}: already recorded, skipped", flush=True)
            continue
        try:
            run.main(["--id", run_id, *args, *a.rest])
        except SystemExit as stop:
            print(f"{run_id}: stopped - {stop}", flush=True)
        except Exception:
            print(f"{run_id}: failed\n{traceback.format_exc()}", flush=True)
    print("pass done", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
