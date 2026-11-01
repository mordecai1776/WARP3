# WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_gui_draws.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_gui_draws.py
#  Used by   : pytest.
#  Uses      : spot/gui.py, tests/fixtures/viz_sample.json; a stub tkinter.
#  Description:
#    THE GUI SMOKE TEST — every drawing path executed, with no display.
#
#    WHY IT IS NEEDED. The GUI is the only window into a run that lasts a week,
#    and its `draw()` swallows exceptions into a status line reading "GUI draw
#    error (run may be fine)". That is the right behaviour — a drawing bug must
#    not kill training — but it also means a broken panel is SILENT: the run
#    continues, the numbers keep landing in the rung report, and the visuals
#    just quietly stop saying anything. Nothing else in the suite touches this
#    code, so a NameError in a panel could sit undetected for the whole run.
#
#    HOW. tkinter is stubbed into sys.modules with recording widgets, so
#    `launch()` runs its real drawing code against a real viz.json fixture and
#    every create_text / create_line / PhotoImage call is exercised. The stub
#    cannot prove the layout LOOKS right — only a person can say that — but it
#    proves the code runs, which is the failure mode that has actually bitten.
#
#    The fixture is a real viz.json from a short deep run, cropped to 24x24 so
#    the test is fast and the file small. Real schema, not a hand-written guess
#    that would drift from what train.py actually writes.
#  User intention (Andrew 2026-07-25):
#    Asked for visuals that fit the window and a readable colour key, then
#    "is the bat ready to run" — with tkinter absent from this machine, this is
#    how that question gets an answer about the GUI rather than a shrug.
# ============================================================================
from __future__ import annotations

import json
import sys
import time
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "viz_sample.json"


class _Widget:
    """Accepts anything and records nothing but the calls that matter."""

    def __init__(self, *a, **k):
        self.calls = []
        self.texts = []

    def __getattr__(self, name):
        def _any(*a, **k):
            self.calls.append(name)
            return None
        return _any

    # widgets are used as containers and dict-like config targets
    def config(self, *a, **k):
        self.calls.append("config")
        if "text" in k:
            self.texts.append(str(k["text"]))

    configure = config


class _Canvas(_Widget):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.width = k.pop("_width", 1600)

    def winfo_width(self):
        return self.width

    def bbox(self, *_a):
        return (0, 0, 1200, 900)

    def create_text(self, *a, **k):
        self.calls.append("create_text")
        if "text" in k:
            self.texts.append(str(k["text"]))
        return 1

    def create_line(self, *a, **k):
        self.calls.append("create_line"); return 1

    def create_rectangle(self, *a, **k):
        self.calls.append("create_rectangle"); return 1

    def create_image(self, *a, **k):
        self.calls.append("create_image"); return 1

    def create_oval(self, *a, **k):
        self.calls.append("create_oval"); return 1


class _PhotoImage:
    def __init__(self, *a, **k):
        self.w = k.get("width", 1)
        self.h = k.get("height", 1)

    def put(self, *_a, **_k):
        return None

    def zoom(self, s, *_a):
        out = _PhotoImage(width=self.w * s, height=self.h * s)
        return out


class _Root(_Widget):
    def after(self, *_a, **_k):
        # DO NOT reschedule. draw() ends with win.after(2000, draw); a stub that
        # honoured it would recurse until the stack ran out.
        return None

    def mainloop(self):
        return None


def _install_stub_tkinter(width):
    tk = types.ModuleType("tkinter")
    tk.Tk = lambda *a, **k: _Root()
    tk.Frame = lambda *a, **k: _Widget()
    tk.Label = lambda *a, **k: _Widget()
    # Every widget class gui.py touches must be here. When the zoom control was
    # added, the stub had no Button and the test failed with a plain
    # AttributeError — which is the right outcome: a stub that quietly invents
    # missing widgets would pass while the real window failed to open.
    tk.Button = lambda *a, **k: _Widget()
    tk.Scrollbar = lambda *a, **k: _Widget()
    tk.Canvas = lambda *a, **k: _Canvas(_width=width)
    tk.PhotoImage = _PhotoImage
    ttk = types.ModuleType("tkinter.ttk")
    ttk.Notebook = lambda *a, **k: _Widget()
    ttk.Style = lambda *a, **k: _Widget()
    tk.ttk = ttk
    return {"tkinter": tk, "tkinter.ttk": ttk}


@pytest.mark.parametrize("width", [900, 1400, 1920])
def test_every_panel_draws_without_error(tmp_path, monkeypatch, width):
    """Run the real drawing code at several window widths.

    Widths matter: the panel scale is derived from the canvas width now, and
    the bug being guarded against is exactly a size-dependent one — the old
    hardcoded 1180px budget drew the last panel past the right edge on a
    narrower window, where it read as missing.
    """
    if not FIXTURE.is_file():
        pytest.skip("no viz fixture")
    # a project tree with just enough on disk for the GUI to find a live run
    # POINT THE RESOLVER AT THE TEMP TREE. The GUI reads spot/paths.py, not
    # the project root, since run state moved off OneDrive. Without this the
    # window finds nothing, every panel draws its empty placeholder and the
    # test passes while showing nothing — which is precisely the failure this
    # file exists to catch, and it did exactly that once.
    monkeypatch.setenv("SPOT_RUN_DIR", str(tmp_path / "runs"))
    deep = tmp_path / "runs" / "deep" / "n1-b1-test"
    deep.mkdir(parents=True)
    viz_path = deep / "viz.json"
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    # The saved fixture predates the field study. Extend it with the exact
    # current schema so this smoke test executes the new tab instead of
    # quietly accepting its "no field study yet" placeholder. The pixels come
    # from the real run fixture; this test checks drawing, not field semantics.
    thumb = fixture["panels"][0]["img"]
    fixture["dimension"] = 3
    fixture["fields"] = [
        {"name": name, "bits": 12.0 + i, "sensitivity": 0.1 * i,
         "free": True, "thumbs": [thumb, thumb, thumb],
         "zone_thumbs": [fixture["panels"][0]["zones"]] * 3}
        for i, name in enumerate(
            ("size", "placement", "orientation", "colour", "width"))
    ]
    fixture["angle_grade"] = 0.42
    fixture["angle_grade_p"] = 0.02
    fixture["angle_curve"] = [
        {"base": base, "fraction": fraction,
         "visual_distance": fraction,
         "score": 0.8 - 0.5 * fraction}
        for base in range(3)
        for fraction in (0.0, 0.25, 0.5, 0.75, 1.0)
    ]
    fixture["training_mixes"] = [
        {"name": name, "description": "fixture mask class",
         "img": thumb, "zones": fixture["panels"][0]["zones"],
         "positive_pixels": 10 if name == "positive figure" else 0}
        for name in (
            "positive figure", "negative figure",
            "negative material — coarse", "negative material — medium",
            "negative material — fine", "negative void")]
    # THE PHOTOS TAB DRAWS FOR REAL TOO. It is the newest panel and the only
    # one fed by files a person drops in, so it is exercised in three states:
    # with an untrained control, without one, and — by the empty-viz cases
    # elsewhere — with no images at all.
    rgb = [[[12, 40, 90] for _ in range(24)] for _ in range(18)]
    ramp = [[(x + y) / 40.0 - 0.5 for x in range(24)] for y in range(18)]
    fixture["photo_view"] = {"photos": [
        {"name": "with_control.png", "rgb": rgb, "map": ramp,
         "untrained_map": ramp,
         "stats": {"mean": 0.0, "sd": 0.3, "max": 0.6,
                   "positive_fraction": 0.4},
         "untrained_stats": {"mean": -0.1, "sd": 0.1,
                             "positive_fraction": 0.2}},
        {"name": "no_control.png", "rgb": rgb, "map": ramp,
         "stats": {"mean": 0.1, "sd": 0.2, "max": 0.5,
                   "positive_fraction": 0.3}},
    ]}
    # THE CONCEPT TAB DRAWS POPULATED, NOT JUST ITS EMPTY STATE. Without this
    # file the tab returns at its placeholder and the whole painting path —
    # winner indices, margins, the legend, the missing/mixed captions — is
    # never executed by any test. That is exactly the hole that let a panel
    # ship unexercised once already.
    #
    # It carries the AWKWARD cases on purpose: a partial set (so `missing` is
    # non-empty), mixed depths (so the caption renders), an unclaimed pixel
    # (-1, which must draw black rather than index a colour), and a model
    # index at the end of the colour list.
    # REAL PNG FILES ON DISK, because that is what the tab now reads. The index
    # only names them, so a fixture that carried pixel arrays would exercise
    # nothing — and an index in the OLD shape passed the emptiness check and
    # then drew zero panels, which is why the check moved onto `sections`.
    (tmp_path / "runs" / "ensemble_view").mkdir(parents=True, exist_ok=True)
    try:
        from PIL import Image
        import numpy as _np
    except ImportError:
        pytest.skip("Pillow not installed")
    if True:
        for n in ("a_scene.png", "a_concept.png", "a_control.png"):
            Image.fromarray(
                (_np.arange(8 * 6 * 3).reshape(6, 8, 3) % 255).astype("uint8")
            ).save(tmp_path / "runs" / "ensemble_view" / n)
    # THE PICTURES TAB DRAWS POPULATED TOO — singles, pairs and the all-six,
    # with and without a control, so the layout cannot assume every entry has
    # one. Same reasoning as the CONCEPT fixture: an index the loop cannot read
    # draws nothing and the test passes anyway.
    (tmp_path / "runs" / "ensemble_photos").mkdir(parents=True, exist_ok=True)
    for n in ("q_photo.png", "q_map.png", "q_ctl.png"):
        Image.fromarray(
            (_np.arange(8 * 6 * 3).reshape(6, 8, 3) % 255).astype("uint8")
        ).save(tmp_path / "runs" / "ensemble_photos" / n)
    (tmp_path / "runs" / "ensemble_photos.json").write_text(json.dumps({
        "figures": ["segment", "triangle", "cube"],
        "dir": "ensemble_photos", "view_px": 8, "combo_px": 8,
        "panels_total": 4, "step": 4000, "n_nodes": 2, "seed_index": 0,
        "photos": [{
            "name": "coast.png", "photo": "q_photo.png",
            "single": [{"label": "segment", "ids": [0], "map": "q_map.png",
                        "control": "q_ctl.png"},
                       {"label": "triangle", "ids": [1], "map": "q_map.png"}],
            "pair": [{"label": "segment + triangle", "ids": [0, 1],
                      "map": "q_map.png", "control": "q_ctl.png"}],
            "all": [{"label": "all three", "ids": [0, 1, 2],
                     "map": "q_map.png", "control": "q_ctl.png"}],
        }],
    }), encoding="utf-8")
    (tmp_path / "runs" / "ensemble_viz.json").write_text(json.dumps({
        "figures": ["segment", "triangle", "cube", "octahedron"],
        "view_px": 8, "n_nodes": 2, "seed_index": 0, "step": 4000,
        "dir": "ensemble_view", "panels_total": 2,
        "owner_share": 0.31, "chance": 0.25, "agreement": 0.4,
        "missing": ["hypercube4", "hypercube5"],
        "mixed_depth": True,
        "steps": {"segment": 4000, "triangle": 4000, "cube": 4000,
                  "octahedron": 1000},
        # Both awkward shapes: a panel WITH an untrained control and one
        # WITHOUT, since the control is skipped when there are no untrained
        # nets and the layout must not assume three images.
        "sections": [
            {"name": "TRAINED", "note": "one scene per figure",
             "panels": [{"label": "cube", "scene": "a_scene.png",
                         "concept": "a_concept.png",
                         "control": "a_control.png"}]},
            {"name": "PHOTOGRAPHS", "note": "a look, never a measurement",
             "panels": [{"label": "coast.png", "scene": "a_scene.png",
                         "concept": "a_concept.png"}]},
        ],
    }), encoding="utf-8")
    viz_path.write_text(json.dumps(fixture), encoding="utf-8")
    # THE GUI REFUSES A VIZ OLDER THAN ITSELF — deliberately: a snapshot left by
    # a dead run must never be shown as live. That guard also means a fixture
    # written BEFORE launch() is rejected and every panel draws its empty
    # placeholder, which is how the first version of this test passed while a
    # deliberate NameError sat in the drawing code. Dating the file just ahead
    # makes it look like what it is standing in for: a sample the running
    # worker has only now written.
    import os
    future = time.time() + 30
    os.utime(viz_path, (future, future))
    src = Path(__file__).resolve().parent / "fixtures" / "rung_report_sample.jsonl"
    if src.is_file():
        from spot import solids
        rows = []
        for line in src.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            # The fixture predates v9's rename, so read either name. That is
            # also what the GUI must do: archived rows say "replica" where new
            # ones say "figure_index", and neither may crash a panel.
            fi = row.get("figure_index", row.get("replica", 0))
            truth = solids.TRAIN_FIGURES[
                int(fi) % len(solids.TRAIN_FIGURES)]
            partner = solids.other_figure(truth, 0)
            row.update(
                truth=truth,
                partner=partner,
                edges=solids.counts(truth)["edges"],
                vertices=solids.counts(truth)["vertices"],
            )
            rows.append(json.dumps(row))
        (tmp_path / "runs" / "deep" / "rung_report.jsonl").write_text(
            "\n".join(rows) + "\n", encoding="utf-8")

    for name, mod in _install_stub_tkinter(width).items():
        monkeypatch.setitem(sys.modules, name, mod)

    from spot import gui
    gui.launch(tmp_path)          # draws once, then the stub mainloop returns

    # draw() catches its own exceptions into the health line, so a crash is
    # SILENT unless we look for it here. This is the whole point of the test.
    bad = []
    drawn = []
    for obj in (o for o in _seen_widgets() if getattr(o, "texts", None)):
        bad += [t for t in obj.texts if "GUI draw error" in t]
        drawn += obj.texts
    assert not bad, bad[0]
    assert any("tag_bind" in obj.calls for obj in _seen_widgets()), \
        "individual mask images are no longer clickable for per-image zoom"

    # AND IT MUST HAVE DRAWN SOMETHING REAL. Asserting only "no exception" let
    # a window full of "no rows yet" placeholders pass as healthy. These are
    # strings that can only appear if the fixture data actually reached a
    # panel.
    blob = "\n".join(drawn)
    # "hyper4" WAS HARDCODED HERE and broke the moment circle and sphere joined
    # TRAIN_FIGURES: the fixture's figure_index values are taken modulo the
    # roster, so which figures appear depends on the roster's LENGTH. The
    # assertion that matters is that a real figure name reached a panel, not
    # that one particular figure did.
    from spot import solids as _sol
    from spot import report as _rep
    assert any(_rep.SHORT.get(f, f) in blob for f in _sol.TRAIN_FIGURES), \
        "no figure name from the training roster reached a panel"
    for must in ("THE GRID", "FINDS", "segment", "TRAINING", "zones",
                 "MAP HISTORY", "THE FOUR RESULTS", "MATERIAL SCALE",
                 "EQUAL-DEPTH COMPARISON",
                 "TRAINING MIXES", "NEGATIVE MATERIAL — FINE",
                 "RULER OVER DEPTH", "MOVEMENT FIELDS", "PLACEMENT",
                 "ORDERED ANGLE RULER"):
        assert must in blob, f"panel never drew {must!r}"
    for never in ("no rows yet", "no mask yet", "no snapshot yet",
                  "no field study yet", "training-mask gallery is being prepared"):
        assert never not in blob, f"a panel fell back to {never!r}"


_WIDGETS: list = []
_orig_widget_init = _Widget.__init__


def _tracked_init(self, *a, **k):
    _orig_widget_init(self, *a, **k)
    _WIDGETS.append(self)


_Widget.__init__ = _tracked_init


def _seen_widgets():
    return list(_WIDGETS)


def test_there_is_exactly_one_bat():
    """ONE ENTRY POINT, FOREVER (Andrew 2026-07-26, in capitals).

    A second bat is a second thing to forget, a second thing to run in the
    wrong order, and a second place for the two to drift apart. The ruler's
    catch-up over saved snapshots is called by run_all at startup, not by its
    own launcher, and this is the guard that keeps it that way.
    """
    bats = sorted(p.name for p in ROOT.glob("*.bat"))
    assert bats == ["RUN_SPOT.bat"], bats


def test_grid_display_uses_the_training_roster():
    """Changing the dimensional ladder must change the GUI/report roster too."""
    from spot import report, solids
    assert report.SOLID_ORDER == solids.TRAIN_FIGURES


def test_the_ruler_backfill_is_interleaved_not_a_gate():
    """The thing that used to be a separate bat is wired in — and wired in
    WITHOUT blocking. Running the whole backfill before training meant twenty
    silent minutes before the experiment began, which is the wrong shape no
    matter how well it reports progress."""
    deep = (ROOT / "spot" / "deep.py").read_text(encoding="utf-8")
    run_all = (ROOT / "spot" / "run_all.py").read_text(encoding="utf-8")
    assert "regrade.pending" in deep and "score_snapshot" in deep, \
        "deep.py no longer interleaves the ruler backfill"
    assert "catch_up()" not in run_all, \
        "run_all is blocking on the backfill again"


def test_every_reported_number_is_actually_logged():
    """A metric computed and never written is a metric that reads n/a forever.

    test_false_alarm_ratio was calculated on every evaluation and left out of
    deep.py's logged keys, so the whole grid showed "alarm n/a" while the value
    existed. report.headline names what it reads; deep.py must write all of it.
    """
    rep = (ROOT / "spot" / "report.py").read_text(encoding="utf-8")
    deep = (ROOT / "spot" / "deep.py").read_text(encoding="utf-8")
    import re
    wanted = set(re.findall(r'r\.get\("([a-z_]+)"\)', rep))
    # keys deep.py copies straight from the trainer row
    logged = set(re.findall(r'"([a-z_]+)"', deep))
    # these come from the record itself, not from the trainer
    exempt = {"n_nodes", "batch_size", "truth", "partner", "edges", "step",
              "session", "rung", "model", "figure_index", "seed_index",
              "elapsed_s", "allotted",
              "weight", "vertices"}
    # THE ENSEMBLE ROWS COME FROM A DIFFERENT FILE AND A DIFFERENT WRITER.
    # This test's premise is that deep.py copies named keys out of the trainer
    # row; `runs/ensemble.jsonl` is written whole with `json.dumps(ens)` from
    # spot/ensemble.read_latest, so there is no key list to keep in step and
    # nothing here can go stale. Exempting the prefix rather than each name, so
    # a new ensemble measure does not have to be added in two places — which is
    # exactly the duplication this test exists to prevent elsewhere.
    exempt |= {w for w in wanted if w.startswith("ensemble_")}
    missing = sorted(w for w in wanted if w not in logged and w not in exempt)
    assert not missing, f"report reads these but deep.py never logs them: {missing}"


def test_the_mirror_follows_a_redirected_run():
    """Two runs must never share one mirror. A sandbox run pointed elsewhere by
    SPOT_RUN_DIR once appended its toy sessions into the live report."""
    import os
    import tempfile
    from spot import paths
    old = os.environ.get("SPOT_RUN_DIR")
    try:
        # OUTSIDE the project on purpose — a probe path inside it would sit
        # under PROJECT no matter what the resolver did, and pass vacuously.
        os.environ["SPOT_RUN_DIR"] = tempfile.mkdtemp()
        m = paths.mirror_dir(create=False)
        assert paths.PROJECT not in m.parents and m != paths.PROJECT / "runs", \
            f"a redirected run is still mirroring into the project tree: {m}"
    finally:
        if old is None:
            os.environ.pop("SPOT_RUN_DIR", None)
        else:
            os.environ["SPOT_RUN_DIR"] = old


def test_there_are_no_flags_anywhere():
    """NO FLAGS (Andrew 2026-07-26, twice, the second time after finding some
    still there). A flag splits a setting between the code and whatever was
    typed, and the typed half is invisible the moment the terminal closes. The
    run shape is named constants in spot/deep.py."""
    bat = (ROOT / "RUN_SPOT.bat").read_text(encoding="utf-8")
    assert "%*" not in bat, "the bat still forwards arguments"
    for name in ("deep.py", "run_all.py"):
        src = (ROOT / "spot" / name).read_text(encoding="utf-8")
        assert "argparse" not in src, f"{name} still parses arguments"
        assert "add_argument" not in src, f"{name} still declares flags"
    run_all = (ROOT / "spot" / "run_all.py").read_text(encoding="utf-8")
    assert "sys.argv" not in run_all, "run_all still reads argv"


def test_the_run_shape_is_named_constants():
    """...and it is readable, so 'what was this run with' has an answer."""
    from spot import deep
    for k in ("GRID_MAX_NODES", "GRID_BATCH_SIZE", "GRID_SEEDS",
              "ANGLE_ARM_NODES", "ANGLE_ARM_SEEDS",
              "TARGET_STEPS", "RUNGS_PER_DECADE", "HOURS_PER_LAUNCH"):
        assert hasattr(deep, k), f"deep.py lost the {k} constant"
    import inspect
    assert inspect.signature(deep.run_deep).parameters == {}, \
        "run_deep takes arguments again"
