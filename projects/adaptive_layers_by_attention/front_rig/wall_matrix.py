# Path: WARP2/projects/adaptive_layers_by_attention/front_rig/wall_matrix.py
#
# Intention (Andrew, 16:36): every grid x every fixed front x every reader, at every
# data amount, one after another on the one GPU under one dated id. All-data runs go
# first (they take longest and anchor the table), then 1000, 500 and 100 pictures per
# class. Completed repeats are reused, so a cut pass picks up where it stopped.
# After each run the report is rebuilt, so the table is always current.
#
# Usage: python -m front_rig.wall_matrix --id wall_1108_1700

from __future__ import annotations

import argparse
import sys
import traceback

from front_rig import report, wall_run

GRIDS = ["pixels", "circles"]
FIXED = ["none", "scattering", "random"]
READERS = ["conv", "rotated", "flex"]
AMOUNTS = [0, 1000, 500, 100]  # pictures per class; 0 = all


def two_reads_plan() -> list[tuple[str, list[str]]]:
    # Intention (BUILD_LOG 1371): the two reads together, fixed and found centre, at every amount,
    # beside the circles alone with a found centre - the build Andrew asked for, measured the same way.
    runs = []
    for per_class in AMOUNTS:
        amount = "all" if per_class == 0 else str(per_class)
        for centre in ("fixed", "predicted"):
            runs.append((f"both_none_conv_{centre}_{amount}", ["--grid", "both", "--fixed", "none", "--reader", "conv",
                                                               "--centre", centre, "--per-class", str(per_class)]))
        runs.append((f"circles_none_conv_predicted_{amount}", ["--grid", "circles", "--fixed", "none", "--reader", "conv",
                                                               "--centre", "predicted", "--per-class", str(per_class)]))
        # the pixel reader widened to the two reads' parameter count, so size is not the reason
        runs.append((f"pixels_none_conv_wide_{amount}", ["--grid", "pixels", "--fixed", "none", "--reader", "conv",
                                                         "--widths", "48", "96", "192", "--per-class", str(per_class)]))
    return runs


def two_reads_2_plan() -> list[tuple[str, list[str]]]:
    # Intention (BUILD_LOG 1372): the plain join leaned on pixels and lost the circles' steadiness, so:
    # the gated join (each read answers, mixed by how sure it is), and training that shows the
    # circumstances - for pixels alone, for the plain join and for the gated join - at all data and 1000.
    runs = []
    for per_class in (0, 1000):
        amount = "all" if per_class == 0 else str(per_class)
        base = ["--fixed", "none", "--reader", "conv", "--per-class", str(per_class)]
        runs.append((f"both_gated_{amount}", ["--grid", "both", "--join", "gated", *base]))
        runs.append((f"pixels_shown_{amount}", ["--grid", "pixels", "--augment", "circumstances", *base]))
        runs.append((f"circles_shown_{amount}", ["--grid", "circles", "--augment", "circumstances", *base]))
        runs.append((f"both_concat_shown_{amount}", ["--grid", "both", "--join", "concat", "--augment", "circumstances", *base]))
        runs.append((f"both_gated_shown_{amount}", ["--grid", "both", "--join", "gated", "--augment", "circumstances", *base]))
    return runs


PLANS = {"wall": None, "two_reads": two_reads_plan, "two_reads_2": two_reads_2_plan}


def plan() -> list[tuple[str, list[str]]]:
    # Intention: the order the wall is thrown in; the name says the combination.
    runs = []
    for per_class in AMOUNTS:
        for grid in GRIDS:
            for fixed in FIXED:
                for reader in READERS:
                    name = f"{grid}_{fixed}_{reader}_{'all' if per_class == 0 else per_class}"
                    runs.append((name, ["--grid", grid, "--fixed", fixed, "--reader", reader, "--per-class", str(per_class)]))
    return runs


def main(argv: list[str] | None = None) -> None:
    # Intention: every combination gets its run; a failure is written down and the next one still runs.
    p = argparse.ArgumentParser(description="throw every combination at the wall, in order")
    p.add_argument("--id", required=True, help="dated pass id; each run is <id>_<combination>_<amount>")
    p.add_argument("--plan", default="wall", choices=sorted(PLANS))
    a, rest = p.parse_known_args(argv)
    out = wall_run.HERE.parent / "runs" / "front_rig"
    chosen = plan() if PLANS[a.plan] is None else PLANS[a.plan]()
    for name, args in chosen:
        run_id = f"{a.id}_{name}"
        try:
            wall_run.main(["--id", run_id, *args, *rest], resume=True)
        except SystemExit as stop:
            print(f"{run_id}: stopped - {stop}", flush=True)
        except Exception:
            print(f"{run_id}: failed\n{traceback.format_exc()}", flush=True)
        try:
            report.write(out, a.id)
        except Exception:
            print(f"report failed\n{traceback.format_exc()}", flush=True)
    print("pass done", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
