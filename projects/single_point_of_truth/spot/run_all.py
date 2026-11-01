# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/run_all.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/run_all.py
#  Used by   : RUN_SPOT.bat.
#  Uses      : spot/{config,deep,device,ensemble,figures,gui,paths,
#              expressible,motion}; (stdlib) threading, pathlib.
#  Description:
#    The generated-figure experiment behind one door. The GUI opens
#    immediately while a worker resumes the adaptive node x batch x complexity
#    grid. Nothing is downloaded.
#  User intention (Andrew 2026-07-20): "a simple test ... run from a bat."
# ============================================================================
from __future__ import annotations

import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


# NO FLAGS. Andrew 2026-07-26: "remove all flags do not leave them in there".
# The run shape lives in named constants at the top of spot/deep.py, where it
# is visible in the code rather than in whatever was typed at a prompt once.


def _worker():
    import traceback
    from datetime import datetime
    # NOTHING IS FETCHED AT STARTUP ANY MORE. The figures and the surfaces are
    # generated (spot/solids.py, spot/patterns.py), so the run no longer depends
    # on a dataset server being reachable, on a mask surviving JPEG
    # re-encoding, or on which pictures happened to come back. spot/cutouts.py
    # is kept whole in _retired_code/.
    try:
        # ---- A NEW CONFIGURATION GETS A CLEAN DIRECTORY, BEFORE ANY READ ----
        #
        # Retirement used to live inside `run_deep`, which runs AFTER the
        # combined-map refresh below. So on a config change the PREVIOUS run's
        # ensemble_viz.json was still on disk when the refresh read it. The
        # CONCEPT tab caught it live on 2026-08-02 and said so out loud:
        #
        #   CONCEPT: refusing a map from another configuration
        #     it was built by f46bb1937aee   this run is f42641030197
        #
        # The guard did its job and nothing false was ever drawn — but a stale
        # file should not have been REACHABLE, and a guard is a second line, not
        # the first. Retiring before anything in this worker reads the directory
        # is the first line. run_deep still calls it; it is idempotent, and the
        # second call finds nothing foreign left to move.
        #
        # A FAILURE HERE STOPS THE RUN. If the old configuration's data cannot
        # be moved aside, the alternative is training this configuration on top
        # of it, which is the exact mixture this mechanism exists to prevent.
        # Nothing is deleted — it goes to _retired/ intact.
        try:
            from spot import deep as _deep, paths as _paths
            from spot.config import SpotConfig as _Cfg
            _n = _deep.retire_foreign_data(_paths.resolve_run_dir(),
                                           _Cfg().sha256()[:8])
            if _n:
                print(f"[spot] NEW CONFIGURATION — {_n} item(s) from the "
                      f"previous system moved to _retired/ (intact)")
        except Exception as _exc:                     # noqa: BLE001
            print(f"[spot] retirement FAILED, run stopped: {_exc!r}")
            raise

        # ---- THE SCALE TABLE IS BUILT BEFORE ANYTHING DRAWS A SCENE ---------
        #
        # It decides what a POSITIVE IS: every figure's trained size range is
        # its own measured readable band (spot/expressible.py). Nothing that
        # draws a scene can be allowed to run before it.
        #
        # IT HAS TO BE HERE, NOT MERELY BEFORE `run_deep`. It sat after the
        # combined-map refresh for a while, and that was wrong in a way that
        # would not have shown: `refresh_view` builds scenes, building a scene
        # asks for a figure's size band, and asking for the band BUILDS THE
        # TABLE. So the 35 second cost landed inside the combined-map step with
        # no line saying why, and — far worse — it landed inside that step's
        # `except Exception`, which prints "combined-model map skipped" and
        # carries on. A preflight failure that is supposed to STOP THE RUN
        # would have been swallowed and the run would have trained on the
        # fallback floor.
        #
        # A FAILURE HERE STOPS THE RUN. It is raised, not absorbed: the outer
        # handler prints it and writes error.txt, which the GUI surfaces.
        #
        # The GUI is already open while this happens — see `main`.
        print("[spot] building the scale table (~35 s on a cold cache)...")
        scale_preflight()

        # THE RULER OVER HISTORY IS INTERLEAVED INTO THE RUN, not run before
        # it. Blocking training for a ten-to-twenty minute backfill was the
        # wrong shape: the experiment must start immediately and the history
        # fills in beside it, one snapshot per trained cell. See deep.py.
        # THE COMBINED-MODEL MAP IS BUILT BEFORE TRAINING STARTS, from whatever
        # snapshots already exist. Otherwise the CONCEPT tab is empty every time
        # the program opens and only fills at the first pass boundary — which,
        # on a resumed run with models already on disk, means showing nothing
        # while having everything needed to show it. A few seconds, and a
        # failure here must never stop the run from starting.
        try:
            from spot import device as device_mod, ensemble
            if ensemble.refresh_view(device=device_mod.resolve()):
                print("[spot] combined-model map ready — CONCEPT tab")
        except Exception as exc:
            print(f"[spot] combined-model map skipped: {exc!r}")

        # THE GPU IS THE COMPUTE TARGET, AND A FALLBACK MUST BE LOUD.
        # Andrew 2026-08-02: "The program should mainly run on the gpu." The
        # only symptom of a bad CUDA build this project has ever had is
        # SLOWNESS — a pip resolution once swapped in a +cpu torch and nothing
        # said so for hours. device.probe runs a real matmul and reads the
        # result back, so if this prints CPU the reason is in the banner.
        from spot import device as device_mod
        print(device_mod.banner())
        if device_mod.resolve() == "cpu":
            print("  " + "!" * 68)
            print("  RUNNING ON CPU. This run is the GPU's job; on the CPU a"
                  " pass takes days,")
            print("  not hours. The line above says why CUDA was refused —"
                  " read it before")
            print("  letting this continue.")
            print("  " + "!" * 68)

        from spot.deep import run_deep
        run_deep()

        # THE PAPER'S PLATES, FROM THE ROWS THAT WERE JUST WRITTEN. Drawn after
        # the run rather than during it: they are downstream of the data and
        # regenerating them mid-run would only ever show a partial curve as if
        # it were the result. Deterministic, so re-running produces the same
        # files and any change in them means a change in the data.
        try:
            from spot import figures
            made = figures.write_all()
            if made:
                print(f"[spot] {len(made)} figures written to figures/")
        except Exception as exc:
            print(f"[spot] figures skipped: {exc!r}")
    except Exception as exc:
        # FULL traceback, stamped. repr(exc) alone gave "NameError: name 'np'
        # is not defined" with no file and no line, and the file then SAT THERE
        # after the bug was fixed, so a stale error read as a current one. It is
        # cleared at startup and always carries the time it happened.
        from spot import paths
        rd = paths.resolve_run_dir()
        text = (f"{datetime.now().isoformat(timespec='seconds')}\n"
                f"{repr(exc)}\n\n" + traceback.format_exc())
        (rd / "error.txt").write_text(text, encoding="utf-8")
        # AND INTO THE MIRROR. The run directory moved to local disk so the
        # churn would stop corrupting OneDrive, and that quietly took the
        # ERRORS out of reach too — the project tree is the only thing anyone
        # not sitting at this machine can read, which is the same argument
        # paths.mirror_dir was created for. One small file, written once, at
        # the moment the run has already failed.
        try:
            (paths.mirror_dir() / "error.txt").write_text(text,
                                                          encoding="utf-8")
        except OSError:
            pass
        print("[spot] worker error:", exc)
        traceback.print_exc()


def scale_preflight(verbose: bool = True) -> str:
    """BUILD THE DUAL SCALE TABLE BEFORE ANYTHING TRAINS, AND PRINT IT.

    It has to happen here rather than lazily inside the first scene draw, for
    two reasons that are both about honesty rather than speed.

    THE TRAINED RANGE COMES OUT OF IT. Every figure's band A is its own derived
    floor to ten times that floor (spot/expressible.py), so this table decides
    what the positives ARE. A run whose training distribution is computed
    silently on the first batch is a run nobody can check; printed at startup,
    beside the config sha, it is part of the record.

    AND IT IS WHERE A BROKEN MEASUREMENT ANNOUNCES ITSELF. The anomaly list
    prints with it — a figure with no readable size, a containment curve that
    rises, a figure that stays distinguishable out where everything should have
    converged. Those are findings, and finding them three days into a run
    instead of before it starts is the difference this project keeps paying for.

    Cached on disk and keyed by everything that defines it, so the cost is paid
    once per definition and never again.
    """
    from spot import expressible as ex
    from spot import motion as mo
    from spot.config import SpotConfig
    frame = mo.canvas_side(SpotConfig())
    t0 = time.time()

    def prog(side, kind, peak):
        if verbose:
            print(f"[spot]   scale {side:>12.5g}px {kind:>8}  "
                  f"peak {peak:.3f}   {time.time() - t0:6.1f}s", flush=True)

    t = ex.table(frame, progress=prog if verbose else None)
    text = ex.render(t) + f"\n  built {time.strftime('%Y-%m-%dT%H:%M:%S')}"
    # WHICH CONFIG THIS TABLE BELONGS TO, written beside it. The table is a
    # property of the figures and the raster, not of a run — but the roster,
    # the canvas and the trained band all come out of the config, and a table
    # sitting in a run directory with no idea which experiment produced it is
    # exactly the kind of orphaned number this project keeps having to chase.
    text += f"\n  config sha {SpotConfig().sha256()[:12]}   curve v{ex.CURVE_VERSION}"
    if verbose:
        print(text, flush=True)
    try:
        from spot import paths
        (paths.mirror_dir() / "SCALE.txt").write_text(text, encoding="utf-8")
    except OSError:
        pass
    return text


def main() -> int:
    from spot import paths
    rd = paths.resolve_run_dir()
    # RUN STATE IS NOT IN THE PROJECT TREE. The tree is on OneDrive, and this
    # run creates 80 directories then writes into each of them every rung for
    # days. See spot/paths.py for the incident that moved it.
    print(f"[spot] run state -> {rd}")
    # CLEAR LAST RUN'S ERROR before starting — a stale error.txt from a fixed
    # bug must never be mistaken for this run's failure (it was, and it cost an
    # exchange). Same rule as the GUI refusing a stale viz.json.
    _err = rd / "error.txt"
    if _err.exists():
        _err.unlink()
    # THE GUI OPENS FIRST. IT ALWAYS HAS, AND THAT IS THE POINT OF IT.
    #
    # The scale preflight went HERE for a while — a blocking ~35 second table
    # build ahead of `launch`, so double-clicking the bat gave a black screen
    # and no window until it finished. This module's whole shape is "the GUI
    # opens immediately while a worker resumes the grid" (see the header), and
    # putting a computation in front of that took the GUI away in the only
    # sense that matters to somebody looking at it.
    #
    # The preflight belongs to the WORKER, which is where every other thing the
    # run has to do before it trains already lives — see `_worker`. It still
    # runs before the first batch, still prints, still writes SCALE.txt, and a
    # failure there still stops the run instead of falling back to a size range
    # nobody chose. The difference is that the window is up while it happens.
    threading.Thread(target=_worker, name="spot-worker", daemon=True).start()
    from spot.gui import launch
    launch(ROOT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
