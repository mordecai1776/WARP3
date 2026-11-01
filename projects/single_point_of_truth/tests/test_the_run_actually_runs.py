# WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_the_run_actually_runs.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_the_run_actually_runs.py
#  Used by   : pytest.
#  Uses      : spot/{train,config,run_all,solids}.py.
#  Description:
#    THE ENTRY POINT IS EXERCISED, NOT ASSERTED.
#
#    THE GAP THIS FILLS, AND IT COST A FALSE ALL-CLEAR. On 2026-08-02 the whole
#    suite passed — 378 tests — and `spot.train.train` crashed on its first
#    call with `ValueError: unknown solid ''`. Removing the partner pairing left
#    `partner = ""`, and the checkpoint metadata still did
#    `counts(partner)["edges"]`. Nothing caught it because every test either
#    called a helper BELOW `train` or supplied a partner name by hand
#    (`_train(cfg, steps, truth="cube", partner="octahedron")`), so the one path
#    the bat actually takes was the one path nothing walked.
#
#    "The tests pass" was reported as "the program runs". It is not the same
#    claim, and this file is what makes it one.
#
#    IT IS DELIBERATELY TINY, AND ONLY ONE CELL IS TRAINED. A 48 px canvas and
#    40 examples proves nothing about learning — tests/test_it_actually_learns.py
#    does that — and is not trying to. It proves the run STARTS, completes a
#    rung, and hands back a row with the measurements in it.
#
#    ONE cell because the cost is the UNTRAINED BASELINE, not the training:
#    every cell measures nine fresh networks before it starts, so a second
#    figure roughly doubles the file. The batch-building check below covers all
#    twenty-three figures at a fraction of the price, which is where the
#    per-figure risk actually lives.
#  User intention (Andrew 2026-08-02): "is the bat ready to run and it the
#    program built correctly".
# ============================================================================
from __future__ import annotations

import dataclasses

from spot import solids
from spot.config import SpotConfig
from spot.train import train


def _worker_source() -> str:
    import inspect
    from spot import run_all
    return inspect.getsource(run_all._worker)


def _code(src: str) -> str:
    """The source with comments and docstrings stripped.

    THESE TESTS ASSERT ORDER, AND ORDER IS A PROPERTY OF THE CODE. Reading raw
    source got this wrong immediately: the comment explaining why the preflight
    must precede `refresh_view` contains the words "refresh_view", so a plain
    `str.index` found the prose at character 924 and the call at 1777 and
    reported the ordering backwards. A test that a well-written comment can
    fail is not testing the thing it names.
    """
    out = []
    for line in src.split("\n"):
        body = line.split("#", 1)[0]
        if body.strip():
            out.append(body)
    return "\n".join(out)


def _tiny(**kw):
    """The smallest config that still walks every stage of a real cell."""
    return dataclasses.replace(SpotConfig(), image_size=16,
                               aug_context_canvas_multiplier=3, **kw)


def test_a_cell_runs_end_to_end_and_returns_a_measured_row(tmp_path):
    """THE TEST THAT WOULD HAVE CAUGHT THE CRASH. No partner is supplied,
    because the run does not supply one."""
    row = train(_tiny(), tmp_path / "cell", steps=40,
                figure="dodecahedron", seed_index=0)
    assert isinstance(row, dict), type(row)
    assert row["truth"] == "dodecahedron"
    assert row["step"] == 40
    assert row["edges"] == solids.counts("dodecahedron")["edges"]
    # THERE IS NO PARTNER, and the schema says so rather than omitting it.
    assert not row["partner"]
    assert row["partner_edges"] is None
    # every headline is present and is a number, not a None that a later
    # report would silently render as a blank cell
    for k in ("mem_finds_image_sigma", "reform", "test_false_alarm_ratio"):
        assert k in row, k
        assert isinstance(row[k], (int, float)), (k, row[k])


def test_the_gui_opens_before_any_computation():
    """THE GUI OPENS IMMEDIATELY. That is the shape of this module and it is in
    its header, and the scale preflight was put in front of `launch` for a
    while — a blocking ~35 second table build, so double-clicking the bat gave
    a black screen and no window. Nothing failed; the program simply appeared
    not to start.

    `main` must do no measurement. It starts the worker and opens the window,
    in that order, and nothing slow may sit between them.
    """
    from spot import run_all
    import inspect
    src = _code(inspect.getsource(run_all.main))
    assert "scale_preflight" not in src, "the preflight is blocking the window"
    assert src.index("Thread(") < src.index("launch(")


def test_the_preflight_is_the_first_thing_the_worker_does():
    """FIRST, not merely before `run_deep`.

    It sat after the combined-map refresh for a while, and that was wrong in a
    way that would not have shown up in any output. `refresh_view` builds
    scenes; building a scene asks a figure for its size band; asking for the
    band BUILDS THE TABLE. So the whole cost landed inside the combined-map
    step with no line saying why — and, far worse, inside that step's
    `except Exception`, which prints "combined-model map skipped" and carries
    on. A preflight failure that is supposed to STOP THE RUN would have been
    swallowed and the run would have trained on the fallback floor.

    So: nothing that can draw a scene may precede it.
    """
    src = _code(_worker_source())
    assert "scale_preflight()" in src
    first = src.index("scale_preflight()")
    for later in ("refresh_view", "run_deep()", "banner()"):
        assert first < src.index(later), f"{later} runs before the preflight"


def test_the_retirement_precedes_every_read_of_the_run_directory():
    """A GUARD IS THE SECOND LINE. RETIRING FIRST IS THE FIRST.

    Retirement lived inside `run_deep`, which runs AFTER the combined-map
    refresh. So on a configuration change the PREVIOUS run's ensemble_viz.json
    was still sitting on disk when `refresh_view` read it. Nothing false was
    ever drawn — the viewer guard refused the map and named both shas — but
    that is a guard catching something that should not have been reachable.

    This is what it looked like on 2026-08-02, in the CONCEPT tab of a live run:

        CONCEPT: refusing a map from another configuration
          it was built by f46bb1937aee   this run is f42641030197

    So: NOTHING IN THE WORKER MAY TOUCH THE RUN DIRECTORY BEFORE IT IS CLEAN.
    Not the map refresh, not the preflight, not the device banner. run_deep
    still calls the retirement — it is idempotent and the second call finds
    nothing foreign left — so the protection holds on either path.
    """
    src = _code(_worker_source())
    assert "retire_foreign_data" in src, (
        "the worker no longer retires foreign data before it reads the "
        "run directory — a map from another configuration can be read again")
    first = src.index("retire_foreign_data")
    for later in ("scale_preflight()", "refresh_view", "run_deep()",
                  "banner()"):
        assert first < src.index(later), (
            f"{later} runs before the run directory has been retired")


def test_a_failed_retirement_stops_the_run():
    """MIXING TWO CONFIGURATIONS' DATA IS WORSE THAN NOT STARTING.

    If the previous system's cells cannot be moved aside, the only alternative
    is training this configuration on top of them, which is the exact mixture
    the whole mechanism exists to prevent. So the failure is raised, not
    printed and stepped over. The outer handler writes error.txt and the GUI
    surfaces it.
    """
    src = _worker_source()
    seg = src[src.index("retire_foreign_data"):src.index("scale_preflight()")]
    assert "raise" in seg, (
        "a retirement failure is swallowed — the run would continue and train "
        "this configuration on top of another one's data")


def test_a_failing_preflight_stops_the_run(monkeypatch, tmp_path):
    """Raised, not absorbed. Training on a size range nobody chose is the
    quiet wrongness this project keeps paying for."""
    src = _code(_worker_source())
    between = src[src.index("scale_preflight()"):src.index("refresh_view")]
    assert "except" not in between, "the preflight is inside a swallowing try"

    from spot import run_all
    monkeypatch.setenv("SPOT_RUN_DIR", str(tmp_path))
    boom = RuntimeError("the scale table is broken")

    def fail(verbose=True):
        raise boom
    monkeypatch.setattr(run_all, "scale_preflight", fail)
    started = []
    import spot.deep as deep
    monkeypatch.setattr(deep, "run_deep", lambda: started.append(True))
    run_all._worker()
    assert not started, "the run trained after the preflight failed"


def test_every_trained_figure_can_be_drawn_and_measured():
    """Twenty-three figures, and a cell for each. A figure that cannot build a
    batch would fail hours into the run, on its own cell, with everything
    before it already spent."""
    from spot import train as T
    cfg = _tiny()
    for fig in solids.TRAIN_FIGURES:
        xs, zs = T._build_batch(cfg, fig, "", 0, 1)
        assert len(xs) == len(zs) and len(xs) >= 2, fig
        assert any((z == 3).any() for z in zs), f"{fig}: no positive"
        # the void is the only negative: no PATTERN, no PARTNER zone anywhere
        for z in zs:
            assert not (z == 1).any() and not (z == 2).any(), fig


# --------------------------------------------------------------------------
#  A PROTOCOL CHANGE RETIRES THE WHOLE PREVIOUS EXPERIMENT
#
#  Andrew 2026-08-02, after launching the bat on a changed protocol: "I ran the
#  bat and all of the data was not arcived or reset" / "it was still there".
#
#  It was. `_retire_previous_experiment` moved `rung_report.jsonl` and
#  `experiment.json` and left everything else exactly where it was — every cell
#  directory with its checkpoints and viz payload, the cached untrained
#  baselines, the common-depth snapshots, the deep-architecture selection, the
#  ensemble view. A function that reports "RETIRED previous experiment" while
#  retiring two files of it is worse than no function: the run looks reset and
#  is not.
# --------------------------------------------------------------------------

def _plant(deep_dir, old_sha="deadbeef", new_sha="0badcafe"):
    """A previous protocol's run directory, as it actually looks on disk."""
    deep_dir.mkdir(parents=True, exist_ok=True)
    (deep_dir / "rung_report.jsonl").write_text('{"old": 1}\n', encoding="utf-8")
    (deep_dir / "experiment.json").write_text('{"session": "OLD"}',
                                              encoding="utf-8")
    (deep_dir / "deep_selection.json").write_text("{}", encoding="utf-8")
    (deep_dir / "common_depth_010000.jsonl").write_text("{}\n", encoding="utf-8")
    (deep_dir / "_baselines").mkdir(exist_ok=True)
    (deep_dir / "_baselines" / "b.json").write_text("{}", encoding="utf-8")
    (deep_dir / "ensemble_view").mkdir(exist_ok=True)
    (deep_dir / "ensemble_view" / "v.png").write_bytes(b"x")
    for name in (f"n1-f0-s0-{old_sha}", f"n2-f3-s1-{old_sha}"):
        (deep_dir / name / "models").mkdir(parents=True, exist_ok=True)
        (deep_dir / name / "models" / "step_1.pt").write_bytes(b"x")
    # one cell belonging to THIS protocol — a resumed run must keep it
    (deep_dir / f"n1-f0-s0-{new_sha}" / "models").mkdir(parents=True,
                                                        exist_ok=True)
    (deep_dir / f"n1-f0-s0-{new_sha}" / "models" / "step_1.pt").write_bytes(b"x")


def test_a_changed_protocol_retires_everything_not_just_two_files(tmp_path):
    from spot import deep
    deep_dir = tmp_path / "deep"
    _plant(deep_dir)
    deep._retire_previous_experiment(
        deep_dir, {"session": "OLD", "fingerprint": "old"}, "new",
        keep_sha="0badcafe")

    left = {p.name for p in deep_dir.iterdir() if p.name != "_retired_experiments"}
    assert left == {"n1-f0-s0-0badcafe"}, f"previous experiment survived: {left}"

    away = next((deep_dir / "_retired_experiments").iterdir())
    got = {p.name for p in away.iterdir()}
    for expected in ("rung_report.jsonl", "experiment.json",
                     "deep_selection.json", "common_depth_010000.jsonl",
                     "_baselines", "ensemble_view",
                     "n1-f0-s0-deadbeef", "n2-f3-s1-deadbeef", "WHY.txt"):
        assert expected in got, f"{expected} was not retired"
    # DEHYDRATED, NEVER DELETED — the checkpoint is still readable
    assert (away / "n1-f0-s0-deadbeef" / "models" / "step_1.pt").is_file()
    why = (away / "WHY.txt").read_text(encoding="utf-8")
    assert "n1-f0-s0-deadbeef/" in why and "_baselines/" in why


def test_resuming_the_same_protocol_retires_nothing(tmp_path):
    """The fingerprint matching is what decides it. A resumed run must keep
    every cell it has already paid for — retiring on every launch would be a
    different and much more expensive bug."""
    from spot import deep
    deep_dir = tmp_path / "deep"
    deep_dir.mkdir(parents=True)
    (deep_dir / "experiment.json").write_text(
        '{"session": "S", "started_epoch": 1.0, "fingerprint": "same"}',
        encoding="utf-8")
    (deep_dir / "n1-f0-s0-0badcafe").mkdir()
    session, _started = deep._experiment_identity(deep_dir, "same",
                                                  keep_sha="0badcafe")
    assert session == "S"
    assert not (deep_dir / "_retired_experiments").exists()
    assert (deep_dir / "n1-f0-s0-0badcafe").is_dir()


def test_stale_cells_are_retired_on_every_launch_not_only_on_a_change(tmp_path):
    """THE HOLE THAT MADE THE FIRST FIX USELESS.

    `_experiment_identity` retires only when `experiment.json` disagrees — and
    that first launch then REWRITES it with the new fingerprint. So any cell it
    left behind is orphaned past the reach of every launch after it: the
    fingerprint matches forever, nothing is retired, and the stale data sits
    there with no mechanism that will ever look at it again.

    Cell cleanup therefore keys on the CONFIG SHA in the directory name and
    runs unconditionally.
    """
    from spot import deep
    deep_dir = tmp_path / "deep"
    (deep_dir / "n1-f0-s0-old12345" / "models").mkdir(parents=True)
    (deep_dir / "n1-f0-s0-old12345" / "models" / "s.pt").write_bytes(b"x")
    (deep_dir / "n2-f1-s0-new67890").mkdir(parents=True)
    (deep_dir / "_baselines").mkdir()
    # experiment.json AGREES — a resumed run — and the stale cell must still go
    (deep_dir / "experiment.json").write_text(
        '{"session": "S", "started_epoch": 1.0, "fingerprint": "same"}',
        encoding="utf-8")
    deep._experiment_identity(deep_dir, "same", keep_sha="new67890")
    assert (deep_dir / "n1-f0-s0-old12345").is_dir(), "identity check moved it"

    moved = deep.retire_stale_cells(deep_dir, "new67890")
    assert moved == 1
    assert not (deep_dir / "n1-f0-s0-old12345").exists()
    assert (deep_dir / "n2-f1-s0-new67890").is_dir(), "this config's cell went"
    assert (deep_dir / "_baselines").is_dir(), "machinery dir was touched"
    away = next((deep_dir / "_retired_cells").iterdir())
    assert (away / "n1-f0-s0-old12345" / "models" / "s.pt").is_file()
    assert deep.retire_stale_cells(deep_dir, "new67890") == 0


def test_run_deep_calls_the_stale_sweep():
    """It has to be on the launch path, not merely available."""
    src = _code(__import__("inspect").getsource(
        __import__("spot.deep", fromlist=["x"]).run_deep))
    assert "retire_stale_cells(" in src


def test_a_new_configuration_gets_a_clean_directory_even_after_a_launch(tmp_path):
    """ANDREW'S ACTUAL SITUATION, AS A TEST.

    He ran the bat on the new configuration. That launch rewrote
    `experiment.json` with the new fingerprint — so from then on the
    fingerprint MATCHES and the fingerprint-driven retirement can never fire
    again, while the old system's baselines, ensemble view, deep selection and
    common-depth files sit there permanently. `ensemble_view` is what the
    CONCEPT and PICTURES tabs draw from, so the tabs would keep showing the
    previous system's pictures with nothing to say so.

    The marker check is independent of all of that, so this heals it on the
    next launch.
    """
    from spot import deep
    d = tmp_path / "deep"
    (d / "_baselines").mkdir(parents=True)
    (d / "_baselines" / "b.json").write_text("{}", encoding="utf-8")
    (d / "ensemble_view").mkdir()
    (d / "ensemble_view" / "old.png").write_bytes(b"x")
    (d / "deep_selection.json").write_text("{}", encoding="utf-8")
    (d / "common_depth_010000.jsonl").write_text("{}\n", encoding="utf-8")
    (d / "n1-f0-s0-oldsys11" / "models").mkdir(parents=True)
    (d / "n1-f0-s0-oldsys11" / "models" / "s.pt").write_bytes(b"x")
    # the fingerprint ALREADY matches — a launch has happened
    (d / "experiment.json").write_text(
        '{"session":"S","started_epoch":1.0,"fingerprint":"current"}',
        encoding="utf-8")

    moved = deep.retire_foreign_data(d, "b3c9aee4")
    assert moved >= 6, moved
    left = {p.name for p in d.iterdir()}
    assert left == {"_retired", deep.CONFIG_MARKER}, left
    away = next((d / "_retired").iterdir())
    assert (away / "ensemble_view" / "old.png").is_file()
    assert (away / "n1-f0-s0-oldsys11" / "models" / "s.pt").is_file()
    assert "NEW CONFIGURATION" in (away / "WHY.txt").read_text(encoding="utf-8")

    # and it is idempotent: the marker now matches, so a relaunch moves nothing
    assert deep.retire_foreign_data(d, "b3c9aee4") == 0


def test_resuming_the_same_configuration_keeps_its_cells(tmp_path,
                                                         monkeypatch):
    """Retiring on every launch would be a far more expensive bug than the one
    being fixed — it would throw away every checkpoint already paid for.

    SPOT_RUN_DIR is pointed at this directory so the MIRROR is this directory
    too. Otherwise the mirror is whatever the ambient environment says, the
    sweep reaches into it, and the test measures the machine it ran on.
    """
    from spot import deep
    monkeypatch.setenv("SPOT_RUN_DIR", str(tmp_path))
    d = tmp_path / "deep"
    (d / "n1-f0-s0-b3c9aee4" / "models").mkdir(parents=True)
    (d / "n1-f0-s0-b3c9aee4" / "models" / "s.pt").write_bytes(b"x")
    assert deep.retire_foreign_data(d, "b3c9aee4") == 0   # first: writes marker
    assert deep.retire_foreign_data(d, "b3c9aee4") == 0   # second: no-op
    assert (d / "n1-f0-s0-b3c9aee4" / "models" / "s.pt").is_file()
    assert not (d / "_retired").exists()


def test_run_deep_gives_a_new_configuration_a_clean_directory():
    """On the launch path, and BEFORE the session identity is decided."""
    src = _code(__import__("inspect").getsource(
        __import__("spot.deep", fromlist=["x"]).run_deep))
    assert "retire_foreign_data(" in src
    assert src.index("retire_foreign_data(") < src.index("_experiment_identity(")


# --------------------------------------------------------------------------
#  THE TABS
#
#  Andrew, three separate times: "The tabs still have old data in them."
#
#  The reset was cleaning `deep/`. The CONCEPT and PICTURES tabs do not read
#  `deep/` — `ensemble.refresh_view` writes `<run>/ensemble_viz.json`,
#  `<run>/ensemble_photos.json`, `<run>/ensemble_view/` and
#  `<run>/ensemble_photos/` at the run-dir ROOT, one level above everything the
#  reset touched. So the reset ran, printed that it had run, and the previous
#  system was still on screen.
# --------------------------------------------------------------------------

def test_the_reset_owns_the_whole_run_directory_not_just_deep(tmp_path):
    from spot import deep
    run = tmp_path / "runs"
    (run / "deep" / "n1-f0-s0-oldsys11" / "models").mkdir(parents=True)
    (run / "deep" / "n1-f0-s0-oldsys11" / "models" / "s.pt").write_bytes(b"x")
    (run / "deep" / "n1-f0-s0-b3c9aee4").mkdir()
    (run / "deep" / "_baselines").mkdir()
    # WHAT THE TABS ACTUALLY READ — at the run-dir root
    (run / "ensemble_viz.json").write_text('{"old": 1}', encoding="utf-8")
    (run / "ensemble_photos.json").write_text('{"old": 1}', encoding="utf-8")
    (run / "ensemble_view").mkdir()
    (run / "ensemble_view" / "p.png").write_bytes(b"x")
    (run / "ensemble_photos").mkdir()
    (run / "expressible_v4_abc.json").write_text("{}", encoding="utf-8")
    (run / "error.txt").write_text("old", encoding="utf-8")

    moved = deep.retire_foreign_data(run, "b3c9aee4")
    assert moved >= 7, moved
    for gone in ("ensemble_viz.json", "ensemble_photos.json", "ensemble_view",
                 "ensemble_photos", "expressible_v4_abc.json", "error.txt"):
        assert not (run / gone).exists(), f"{gone} survived the reset"
    assert not (run / "deep" / "n1-f0-s0-oldsys11").exists()
    assert not (run / "deep" / "_baselines").exists()
    # THIS CONFIG'S CELL IS KEPT — a resume must stay free
    assert (run / "deep" / "n1-f0-s0-b3c9aee4").is_dir()
    away = next((run / "_retired").iterdir())
    assert (away / "ensemble_viz.json").is_file()
    assert (away / "deep" / "n1-f0-s0-oldsys11" / "models" / "s.pt").is_file()


def test_a_map_from_another_configuration_is_not_drawn():
    """THE SECOND LINE. A picture is the one kind of stale data that looks
    completely convincing, so a payload carrying the wrong sha is refused even
    if the file survives by a route this code does not know about."""
    from spot import gui
    from spot.config import SpotConfig
    assert gui._view_is_current({"config_sha": SpotConfig().sha256()})
    assert not gui._view_is_current({"config_sha": "somethingelse"})
    # a payload with NO sha predates the check — written by an older program,
    # which is exactly the case in question
    assert not gui._view_is_current({"sections": [1, 2, 3]})
    assert not gui._view_is_current({})
    assert not gui._view_is_current(None)


def test_the_view_records_the_config_that_built_it():
    """The guard above is only possible if the writer stamps it."""
    import inspect
    from spot import ensemble
    src = _code(inspect.getsource(ensemble.refresh_view))
    assert 'v["config_sha"]' in src
    assert 'pv["config_sha"]' in src
