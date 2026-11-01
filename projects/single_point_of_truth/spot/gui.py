# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/gui.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/gui.py
#  Used by   : run_all.py.
#  Uses      : (stdlib) tkinter+ttk, json, time, pathlib; spot/{paths,report}.
#  Description:
#    SEVEN TABS. Nothing else.
#
#      MASKS    the two scenes, big: training and test, each as scene / score
#               map / zones. This is what gets asked for every single time.
#      TRAINING every mask class batches draw, including all material scales.
#      HISTORY  prior maps from retained measurement rungs for the active cell.
#      COMPARE  the latest equal-depth cross-complexity dataset.
#      FIELDS   one row per movement coordinate: isolated variants, bit cost,
#               and the model's sensitivity when only that coordinate moves.
#      GRID     the experiment as an experiment — six 4x4 node-by-batch
#               matrices, one per figure, for each result.
#      NUMBERS  the two numbers and the four levels for the live cell.
#
#    WHY IT SHRANK FROM SEVEN. Four tabs — Map, Champions, Learning, Runs —
#    belonged to the old sweep and read report files nothing writes any more.
#    They drew "concept signal", "learned fraction" and "mastery": quantities
#    this experiment does not measure. They rendered empty and read as results
#    that had not arrived. The old file is whole in _retired_code/.
#
#    ONE DEFINITION OF A RESULT. Every number shown here comes from
#    spot/report.py, the same module the console prints from, so the window and
#    the terminal cannot tell different stories.
#
#    THE HEALTH BAR reads the run directory that is actually being written to
#    (spot/paths.py). It once watched runs/sweep while the work went to
#    runs/deep and reported a healthy run as frozen.
#  User intention (Andrew 2026-07-26):
#    "we need to clean up the visuals and all of it. It all looks messy. It
#    needs to be a clean test and give all of the data is simple clean terms."
# ============================================================================
from __future__ import annotations


def _stale_panel(cv, view, which: str) -> None:
    """Say what was refused and why, rather than drawing nothing.

    A blank tab and a refused tab look identical, and the difference is the
    whole point: one means the run has not produced a map yet, the other means
    a map exists and belongs to a different experiment.
    """
    from spot.config import SpotConfig
    got = str(view.get("config_sha", "") or "(none recorded)")[:12]
    cv.create_text(20, 46, anchor="w", fill=GOLD, font=("Consolas", 10),
                   text=f"{which}: refusing a map from another configuration")
    cv.create_text(20, 66, anchor="w", fill=GOLD, font=("Consolas", 9),
                   text=f"   it was built by {got}"
                        f"   this run is {SpotConfig().sha256()[:12]}")
    cv.create_text(20, 84, anchor="w", fill=GOLD, font=("Consolas", 9),
                   text="   it will be redrawn once this run saves models")


def _view_is_current(view) -> bool:
    """Does this display payload belong to THIS configuration?

    THE TABS SHOWED THE PREVIOUS SYSTEM THREE TIMES RUNNING. The reset now
    retires these files, which is the real fix — but a picture is the one kind
    of stale data that looks completely convincing, so nothing that carries the
    wrong config sha gets drawn even if the file survives by some route this
    code does not know about.

    A payload with NO sha is pre-dated by this check and is refused: it was
    written by an older program, which is exactly the case in question.
    """
    if not isinstance(view, dict) or not view:
        return False
    try:
        from spot.config import SpotConfig
        return str(view.get("config_sha", "")) == SpotConfig().sha256()
    except Exception:
        return False



import json
import time
from pathlib import Path

from spot import paths, report

BG, PANEL = "#101418", "#0b0e11"
FG, DIM, GOLD, WHITE = "#e8e8e8", "#5c6a75", "#d4af37", "#ffffff"
GREEN, RED, BLUE = "#3ecf6a", "#d9534f", "#9ecbff"

STALL = 240.0          # seconds with no new file before the bar says frozen


def _json(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _f(v, nd=3):
    return "  n/a" if v is None else f"{v:+.{nd}f}"


def _history_records(run_dir, fallback=None, limit=8, max_side=96):
    """Read retained maps for one cell as non-interpolated GUI thumbnails."""
    import numpy as np

    run_dir = Path(run_dir) if run_dir else None
    metrics = {}
    if run_dir:
        try:
            for line in (run_dir / "metrics.jsonl").read_text(
                    encoding="utf-8").splitlines():
                row = json.loads(line)
                metrics[int(row.get("step") or 0)] = row
        except (OSError, ValueError):
            pass

    records = []
    files = sorted((run_dir / "masks").glob("step_*.npz")) if run_dir else []
    for path in files[-limit:]:
        try:
            with np.load(path) as saved:
                step = int(saved["step"][0])
                record = {"step": step, "metrics": metrics.get(step, {})}
                for tag in ("training", "test"):
                    for kind in ("score", "zones"):
                        arr = saved[f"{tag}_{kind}"]
                        stride = max(
                            1, int(np.ceil(max(arr.shape) / float(max_side))))
                        record[f"{tag}_{kind}"] = arr[::stride, ::stride].tolist()
                records.append(record)
        except (OSError, ValueError, KeyError):
            continue

    # The smoke fixture and the first live refresh may have a current viz
    # before a history archive is readable. Show that current map as one row.
    if not records and fallback and fallback.get("panels"):
        record = {"step": int(fallback.get("step") or 0),
                  "metrics": fallback}
        for panel in fallback["panels"]:
            tag = panel.get("tag")
            if tag in ("training", "test"):
                record[f"{tag}_score"] = panel.get("map")
                record[f"{tag}_zones"] = panel.get("zones")
        records.append(record)
    return records


# THE TEMPERATURE RAMP. Black is the measured BACKGROUND level of this map, not
# a fixed -1: a model that rejects background at -0.6 and marks the figure at
# -0.2 would otherwise come out uniformly blue with the figure invisible. The
# ramp then stretches to the map's own top, so the whole spectrum is spent on
# the variation that is actually present.
_TEMP_STOPS = [
    (0.000, (0, 0, 0)), (0.125, (48, 0, 96)), (0.250, (0, 0, 255)),
    (0.375, (0, 224, 255)), (0.500, (0, 255, 0)), (0.625, (255, 255, 0)),
    (0.750, (255, 144, 0)), (0.875, (255, 0, 0)), (1.000, (255, 255, 255)),
]


# THE LEGEND READS THE PALETTE THE PIXELS WERE PAINTED WITH. It used to be a
# second copy here, which is two things to change and a legend that can quietly
# start describing colours the panels no longer use.
from spot.ensemble import CONCEPT_RGB as _CONCEPT_RGB    # noqa: E402

_CONCEPT = tuple("#%02x%02x%02x" % c for c in _CONCEPT_RGB)


def _hex(r, g, b):
    return (f"#{max(0, min(255, int(r))):02x}"
            f"{max(0, min(255, int(g))):02x}{max(0, min(255, int(b))):02x}")


def _temp(v, anchor=-1.0, top=1.0):
    span = max(1e-6, float(top) - float(anchor))
    t = max(0.0, min(1.0, (float(v) - float(anchor)) / span))
    for i in range(len(_TEMP_STOPS) - 1):
        t0, c0 = _TEMP_STOPS[i]
        t1, c1 = _TEMP_STOPS[i + 1]
        if t <= t1:
            f = 0.0 if t1 == t0 else (t - t0) / (t1 - t0)
            return (int(c0[0] + (c1[0] - c0[0]) * f),
                    int(c0[1] + (c1[1] - c0[1]) * f),
                    int(c0[2] + (c1[2] - c0[2]) * f))
    return _TEMP_STOPS[-1][1]


def _cell_colour(v, lo, hi):
    """Grid cell colour: grey at or below `lo`, green climbing to `hi`."""
    if v is None:
        return "#161b20"
    t = max(0.0, min(1.0, (float(v) - lo) / max(1e-6, hi - lo)))
    return _hex(22 + 20 * t, 30 + 180 * t, 34 + 40 * (1 - t))


def launch(project_root):
    import tkinter as tk
    from tkinter import ttk

    root_dir = Path(project_root)
    ddir = paths.deep_dir(create=False)
    rung_log = paths.rung_report(create=False)

    def _run_dirs():
        return sorted(d for d in ddir.glob("*") if d.is_dir()) if ddir.exists() else []

    win = tk.Tk()
    win.title("A Single Point of Truth")
    win.geometry("1280x860")
    win.minsize(980, 680)
    win.configure(bg=BG)
    st = ttk.Style(win)
    try:
        st.theme_use("clam")
    except Exception:
        pass
    st.configure("TNotebook", background=BG, borderwidth=0)
    st.configure("TNotebook.Tab", background=PANEL, foreground=FG, padding=(18, 7))
    st.map("TNotebook.Tab", background=[("selected", "#22303c")])

    health = tk.Label(win, text="● starting…", fg=BLUE, bg=BG,
                      font=("Consolas", 12, "bold"), anchor="w")
    health.pack(fill="x", padx=8, pady=(6, 0))
    status = tk.Label(win, text="", fg=BLUE, bg=BG, font=("Consolas", 11),
                      anchor="w", justify="left")
    status.pack(fill="x", padx=8, pady=(0, 4))

    # ZOOM BELONGS TO AN INDIVIDUAL IMAGE. Clicking one scene, score map, or
    # target-zones image cycles only that image through 1x..4x. The window and
    # the other five images do not move scale with it.
    image_zoom = {}
    _redraw = {"fn": None}
    bar = tk.Frame(win, bg=BG)
    bar.pack(fill="x", padx=8, pady=(0, 4))
    tk.Label(
        bar, text="click an individual image to zoom it: 1x → 2x → 3x → 4x",
        fg=DIM, bg=BG, font=("Consolas", 10)).pack(side="left")

    def _cycle_image_zoom(key):
        image_zoom[key] = 1 + (image_zoom.get(key, 1) % 4)
        if _redraw["fn"]:
            _redraw["fn"]()

    def _reset_image_zoom():
        image_zoom.clear()
        if _redraw["fn"]:
            _redraw["fn"]()

    tk.Button(bar, text="reset image zoom", command=_reset_image_zoom,
              bg=PANEL, fg=FG, relief="flat").pack(side="left", padx=(12, 0))

    nb = ttk.Notebook(win)
    nb.pack(fill="both", expand=True, padx=6, pady=6)
    tabs = {}
    # THE PICTURES ARE FIRST. The window opens on whichever tab is added first,
    # and the thing asked for every time is to SEE the mask.
    for name in (
            "MASKS", "CONCEPT", "PICTURES", "PHOTOS", "TRAINING", "HISTORY",
            "NUMBERS", "COMPARE", "FIELDS", "GRID"):
        frame = tk.Frame(nb, bg=PANEL)
        cv = tk.Canvas(frame, bg=PANEL, highlightthickness=0)
        vs = tk.Scrollbar(frame, orient="vertical", command=cv.yview)
        hs = tk.Scrollbar(frame, orient="horizontal", command=cv.xview)
        cv.configure(yscrollcommand=vs.set, xscrollcommand=hs.set)
        vs.pack(side="right", fill="y")
        hs.pack(side="bottom", fill="x")
        cv.pack(side="left", fill="both", expand=True)
        cv.bind("<MouseWheel>",
                lambda e, c=cv: c.yview_scroll(int(-e.delta / 120), "units"))
        cv.bind("<Shift-MouseWheel>",
                lambda e, c=cv: c.xview_scroll(int(-e.delta / 120), "units"))
        cv.bind("<Button-4>", lambda e, c=cv: c.yview_scroll(-1, "units"))
        cv.bind("<Button-5>", lambda e, c=cv: c.yview_scroll(1, "units"))
        nb.add(frame, text=name)
        tabs[name] = cv

    gui_start = time.time()
    hb = {"sig": None, "t": time.monotonic()}
    cache = {
        "viz_path": None, "viz_mtime": None, "viz": {},
        "rung_mtime": None, "rows": [], "rendered": False, "dirty": set(),
    }

    # ---- drawing primitives ------------------------------------------------
    def _photo(rows_hex):
        h = len(rows_hex)
        w = len(rows_hex[0])
        ph = tk.PhotoImage(width=w, height=h)
        ph.put(" ".join("{" + " ".join(r) + "}" for r in rows_hex))
        return ph

    def _blit(cv, x0, y0, rows_hex, scale, label, on_click=None):
        ph = _photo(rows_hex).zoom(scale)
        cv._photos.append(ph)
        item = cv.create_image(x0, y0, image=ph, anchor="nw")
        if on_click is not None:
            cv.tag_bind(item, "<Button-1>", lambda _event: on_click())
        cv.create_text(x0, y0 + len(rows_hex) * scale + 9, anchor="w", fill=DIM,
                       font=("Consolas", 8),
                       text=f"{label}  {scale}x" if on_click else label)
        return len(rows_hex[0]) * scale

    def _key(cv, x, y, anchor, top, width=460):
        """The ramp, with its two ends as NUMBERS. Without them a colour on a
        map rescaled to its own background means nothing."""
        n = 120
        for i in range(n):
            c = _temp(anchor + (top - anchor) * i / (n - 1.0), anchor, top)
            cv.create_rectangle(x + i * width / n, y, x + (i + 1) * width / n,
                                y + 11, fill=_hex(*c), outline="")
        cv.create_text(x, y + 22, anchor="w", fill=DIM, font=("Consolas", 8),
                       text=f"{anchor:+.3f}  background")
        cv.create_text(x + width, y + 22, anchor="e", fill=DIM,
                       font=("Consolas", 8), text=f"peak {top:+.3f}")

    def _panel(cv, x, y, pan):
        """One scene: image, score map, zones. Returns the height used."""
        img, mp, zn = pan.get("img"), pan.get("map"), pan.get("zones")
        if not img or not mp:
            return 0
        H, W = len(img), len(img[0])
        flat = sorted(v for r in mp for v in r)
        anc = flat[int(0.50 * (len(flat) - 1))]
        top = flat[int(0.995 * (len(flat) - 1))]
        if top - anc < 0.02:
            top = anc + 0.02
        raw = [[_hex(*img[i][j]) for j in range(W)] for i in range(H)]
        pred = [[_hex(*_temp(mp[i][j], anc, top)) for j in range(W)]
                for i in range(H)]
        # green = truth, RED = unseen/negative strokes, blue = material, black
        # = void. Red deliberately marks the region whose high score is a
        # false alarm.
        ZC = {0: (12, 14, 18), 1: (40, 90, 160), 2: (225, 60, 60),
              3: (0, 220, 120)}
        zim = ([[_hex(*ZC.get(zn[i][j], (0, 0, 0))) for j in range(W)]
                for i in range(H)] if zn else raw)

        tag = str(pan.get("tag", "?")).upper()
        note = ("the trained figure on bare void"
                if tag == "TRAINING" else
                "an unseen figure on patterned material — no trained figure")
        cv.create_text(x, y - 26, anchor="w", fill=FG,
                       font=("Consolas", 12, "bold"), text=tag)
        cv.create_text(x + 110, y - 26, anchor="w", fill=DIM,
                       font=("Consolas", 9), text=note)
        parts = [f"finds {_f(pan.get('finds_image'))}",
                 f"label {_f(pan.get('label_score'))}"]
        if tag != "TRAINING":
            parts.append(f"twin {_f(pan.get('partner_score'))}")
            parts.append(f"pattern {_f(pan.get('pattern_score'))}")
        parts.append(f"void {_f(pan.get('void_score'))}")
        cv.create_text(x, y - 9, anchor="w", fill=GOLD, font=("Consolas", 10),
                       text="   ".join(parts))
        cx = x
        tag_key = tag.lower()
        kinds = (
            ("scene", raw, "scene"),
            ("score", pred, "score map"),
            ("zones", zim, "zones — green truth, red unseen, blue material"),
        )
        scales = []
        for kind, rows_hex, label in kinds:
            key = (tag_key, kind)
            scale = image_zoom.get(key, 1)
            scales.append(scale)
            cx += _blit(
                cv, cx, y, rows_hex, scale, label,
                on_click=lambda k=key: _cycle_image_zoom(k)) + 14
        max_scale = max(scales)
        _key(cv, x, y + H * max_scale + 32, anc, top,
             width=min(480, max(220, 2 * W * max_scale)))
        return H * max_scale + 78

    # ---- tabs --------------------------------------------------------------
    def draw_masks(cv, viz):
        cv._photos = []
        if not viz or not viz.get("panels"):
            cv.create_text(20, 30, anchor="w", fill=DIM, font=("Consolas", 11),
                           text="no mask yet — appears at the first evaluation")
            return
        cv.create_text(20, 18, anchor="w", fill=FG, font=("Consolas", 13, "bold"),
                       text=("%s (V%s E%s)  against  %s        node %s · batch %s"
                             " · step %s"
                             % (viz.get("truth"), viz.get("vertices"),
                                viz.get("edges"), viz.get("partner"),
                                viz.get("n_nodes"), viz.get("batch_size"),
                                viz.get("step"))))
        cv.create_text(760, 18, anchor="w", fill=BLUE,
                       font=("Consolas", 10, "bold"),
                       text=str(viz.get("phase") or "measured"))
        cv.create_text(
            20, 42, anchor="w", fill=BLUE, font=("Consolas", 9, "bold"),
            text=("DIMENSIONAL ROUND %s/%s · next %s · same node/batch before "
                  "either count advances"
                  % (viz.get("complexity_position"),
                     viz.get("complexity_count"), viz.get("next_truth"))))
        movement = viz.get("training_motion") or {}
        if movement:
            cv.create_text(
                20, 61, anchor="w", fill=GOLD, font=("Consolas", 9),
                text=(
                    "LIVE TRAINING SAMPLE %s · position top %s, left %s px "
                    "· box %s px · figure scale %s · width %s px · rotation SO(%s)"
                    % (movement.get("sample_step"), movement.get("top_px"),
                       movement.get("left_px"), movement.get("side_px"),
                       movement.get("scale_fraction",
                                    movement.get("size_fraction")),
                       movement.get("width_px"),
                       movement.get("orientation_dimension"))))
        test_movement = viz.get("test_motion") or {}
        if test_movement:
            cv.create_text(
                20, 80, anchor="w", fill=GOLD, font=("Consolas", 9),
                text=(
                    "LIVE TEST SAMPLE %s/%s · unseen %s · position top %s, "
                    "left %s px · box %s px · figure scale %s · width %s px "
                    "· rotation SO(%s) · material %s"
                    % (int(test_movement.get("sample_index", 0)) + 1,
                       test_movement.get("sample_count"),
                       test_movement.get("figure"),
                       test_movement.get("top_px"),
                       test_movement.get("left_px"),
                       test_movement.get("side_px"),
                       test_movement.get("scale_fraction"),
                       test_movement.get("width_px"),
                       test_movement.get("orientation_dimension"),
                       test_movement.get("material_scale"))))
        y = 126
        # test first: it is the one that answers the question
        order = sorted(viz["panels"],
                       key=lambda p: 0 if p.get("tag") == "test" else 1)
        for pan in order:
            y += _panel(cv, 20, y, pan)
        cv.configure(scrollregion=cv.bbox("all"))

    _pictures_cache: dict = {}

    def draw_pictures(cv):
        """EVERY COMBINATION OF THE MODELS ON EVERY PHOTOGRAPH.

        Per photo: each model alone, every pair, and all six — 22 maps, each
        above its untrained control.

        THE PAIRS ARE THE POINT. The six-way map shows the outcome; a pair shows
        the DECISION. Two models over one region, coloured by which one wins, is
        the only view where "these two concepts disagree here" is legible — in
        the six-way map that same disagreement is buried under four other
        competitors.

        NOTHING ON THIS TAB IS SCORED and nothing can be: a photograph has no
        target mask. That warning matters more here than anywhere else in the
        window, because 110 coloured pictures are the most persuasive thing this
        project can put on a screen and not one of them is evidence. That is
        what every control row is for.
        """
        cv._photos = []
        cv.create_text(20, 20, anchor="w", fill=FG,
                       font=("Consolas", 13, "bold"),
                       text="PICTURES - every combination of the models, on "
                            "every photograph")
        view = {}
        try:
            from spot import paths
            p = paths.resolve_run_dir(create=False) / "ensemble_photos.json"
            stamp = (p.stat().st_mtime_ns, p.stat().st_size) if p.is_file() \
                else None
            if stamp is None:
                view = {}
            elif _pictures_cache.get("stamp") == stamp:
                view = _pictures_cache["view"]
            else:
                view = json.loads(p.read_text(encoding="utf-8"))
                _pictures_cache.update({"stamp": stamp, "view": view})
        except Exception as exc:
            cv.create_text(20, 46, anchor="w", fill=GOLD,
                           font=("Consolas", 9), text=f"({exc!r})")
        # A PICTURE FROM ANOTHER CONFIGURATION IS NOT DRAWN. See
        # _view_is_current — the reset retires these files, and this refuses
        # one that survives anyway. A stale picture is the one kind of stale
        # data that looks completely convincing.
        if view and not _view_is_current(view):
            _stale_panel(cv, view, "PICTURES")
            return
        shots = view.get("photos") or []
        if not shots:
            cv.create_text(
                20, 70, anchor="w", fill=GOLD, font=("Consolas", 10),
                text=str(view.get("note")
                         or "no combined pictures yet - they are built when "
                            "the program starts and at every pass boundary"))
            return
        cv.create_text(20, 42, anchor="w", fill=DIM, font=("Consolas", 9),
                       text=f"step {view.get('step', 0):,}   "
                            f"n{view.get('n_nodes')}   "
                            f"{view.get('panels_total', 0)} maps   "
                            f"every one drawn above an UNTRAINED control - "
                            f"nothing here is a measurement")
        figs = view.get("figures") or []
        x = 20
        for i, f in enumerate(figs):
            cv.create_rectangle(x, 60, x + 12, 72,
                                fill=_CONCEPT[i % len(_CONCEPT)], outline="")
            cv.create_text(x + 17, 66, anchor="w", fill=DIM,
                           font=("Consolas", 8), text=str(f))
            x += 30 + 7 * len(str(f))

        root = paths.resolve_run_dir(create=False) / str(
            view.get("dir") or "ensemble_photos")

        def cell(px, py, entry, label_size=7):
            """One combination: its map, its control beneath, its name."""
            ph = tk.PhotoImage(file=str(root / entry["map"]))
            cv._photos.append(ph)
            cv.create_image(px, py, image=ph, anchor="nw")
            h = ph.height()
            if entry.get("control"):
                pc = tk.PhotoImage(file=str(root / entry["control"]))
                cv._photos.append(pc)
                cv.create_image(px, py + h + 2, image=pc, anchor="nw")
                cv.create_text(px + 2, py + h + 12, anchor="w", fill="#ffffff",
                               font=("Consolas", 7), text="untrained")
                h += pc.height() + 2
            cv.create_text(px, py + h + 10, anchor="w", fill=DIM,
                           font=("Consolas", label_size),
                           text=str(entry.get("label", ""))[:34])
            return ph.width(), h + 20

        y = 84
        for shot in shots:
            cv.create_text(20, y, anchor="w", fill=GOLD,
                           font=("Consolas", 11, "bold"),
                           text=str(shot.get("name", "")).upper())
            y += 18
            try:
                ph = tk.PhotoImage(file=str(root / shot["photo"]))
                cv._photos.append(ph)
                cv.create_image(24, y, image=ph, anchor="nw")
                rowh = ph.height()
                # THE ALL-SIX MAP SITS BESIDE THE PHOTOGRAPH, at full size,
                # because it is the claim; the subsets below it are how it was
                # arrived at.
                if shot.get("all"):
                    w, h = cell(24 + ph.width() + 18, y, shot["all"][0], 8)
                    rowh = max(rowh, h)
                y += rowh + 26
                for kind, title in (("single", "EACH MODEL ALONE"),
                                    ("pair", "EVERY PAIR - who wins where")):
                    cv.create_text(24, y, anchor="w", fill=FG,
                                   font=("Consolas", 9, "bold"), text=title)
                    y += 14
                    cx, tall = 24, 0
                    for e in shot.get(kind) or []:
                        w, h = cell(cx, y, e)
                        tall = max(tall, h)
                        cx += w + 10
                        if cx > 1180:
                            cx, y = 24, y + tall + 10
                            tall = 0
                    y += tall + 22
            except Exception as exc:
                cv.create_text(24, y, anchor="w", fill=DIM,
                               font=("Consolas", 9),
                               text=f"(panel unavailable: {exc!r})")
                y += 24
            y += 12

    _concept_cache: dict = {}

    def draw_concept(cv):
        """ALL SIX MODELS ON ONE SCENE — the multi-concept map.

        One colour per model, so pixels claimed by the same concept share a
        colour, and BLACK where no model strictly wins or where the winner is
        not actually responding. See spot/ensemble.py.

        THE UNTRAINED ENSEMBLE IS DRAWN BESIDE EVERY PANEL. Six fresh nets also
        carve the canvas into coloured regions — one of them has to win each
        pixel — and that picture looks exactly like a result. This is the most
        persuasive thing in the window and the easiest place in the project to
        fool yourself, which is why the control is not optional here.
        """
        cv._photos = []
        cv.create_text(20, 20, anchor="w", fill=FG,
                       font=("Consolas", 13, "bold"),
                       text="CONCEPT MAP - every model on one scene at once")
        base = None
        try:
            from spot import paths
            p = base = paths.resolve_run_dir(create=False) / "ensemble_viz.json"
            # PARSED ONLY WHEN IT CHANGES. The payload is ~3 MB and this tab
            # redraws on every refresh; re-parsing it each time is the same
            # mistake that froze the window on an 89 MB graph.json, at a
            # smaller scale. Keyed on mtime and size rather than a flag, so a
            # rewritten file is always picked up — a cache that can serve a
            # stale map is worse than no cache.
            stamp = (p.stat().st_mtime_ns, p.stat().st_size) if p.is_file() \
                else None
            if stamp is None:
                view = {}
            elif _concept_cache.get("stamp") == stamp:
                view = _concept_cache["view"]
            else:
                view = json.loads(p.read_text(encoding="utf-8"))
                _concept_cache.update({"stamp": stamp, "view": view})
        except Exception as exc:
            view = {}
            cv.create_text(20, 46, anchor="w", fill=GOLD,
                           font=("Consolas", 9), text=f"({exc!r})")
        # A MAP FROM ANOTHER CONFIGURATION IS NOT DRAWN. See _view_is_current:
        # the reset retires these files, and this refuses one that survives
        # anyway. A stale picture is the one kind of stale data that looks
        # completely convincing.
        if view and not _view_is_current(view):
            _stale_panel(cv, view, "CONCEPT")
            return
        # THE EMPTY CHECK IS ON `sections`, WHICH IS WHAT THE DRAWING LOOP
        # READS. It used to test a key the loop no longer uses, so an index in
        # the old shape would pass the check and then draw nothing at all —
        # a populated-looking tab with no panels, which is the exact failure
        # this tab has already had once.
        panels = view.get("sections") or []
        if not panels:
            # SAY WHY IT IS EMPTY. It needs at least two figures to have a
            # saved snapshot at the same node width; before that there is no
            # ensemble to look at. A panel that cannot say that sends someone
            # hunting a bug that is not there.
            cv.create_text(
                20, 70, anchor="w", fill=GOLD, font=("Consolas", 10),
                text=("no combined map yet - it needs at least two figures to "
                      "have saved a model at the same node width"))
            cv.create_text(
                20, 92, anchor="w", fill=DIM, font=("Consolas", 9),
                text=("it is rebuilt when the program starts and again at "
                      "every pass boundary, from whatever is on disk"))
            return
        share, chance = view.get("owner_share"), view.get("chance")
        head = (f"step {view.get('step', 0):,}   n{view.get('n_nodes')}   "
                f"seed {view.get('seed_index')}"
                + (f"   owns its own strokes {share:.3f} against chance "
                   f"{chance:.3f}" if share is not None and chance else ""))
        cv.create_text(20, 44, anchor="w", fill=DIM, font=("Consolas", 9),
                       text=head)
        # WHAT IS INCOMPLETE ABOUT THIS PICTURE, ON THE PICTURE. A partial set
        # is shown rather than withheld, so the caption has to carry what is
        # missing — otherwise five models read as six and the chance level the
        # share is judged against is wrong by a sixth.
        warn = []
        if view.get("missing"):
            warn.append("not yet trained at this width: "
                        + ", ".join(view["missing"]))
        if view.get("mixed_depth"):
            st = view.get("steps") or {}
            warn.append("MIXED DEPTHS (%s) - differences here may be depth, "
                        "not concept"
                        % ", ".join(f"{k} {v:,}" for k, v in sorted(st.items())))
        if warn:
            cv.create_text(20, 56, anchor="w", fill=GOLD,
                           font=("Consolas", 8), text="   |   ".join(warn))

        figs = view.get("figures") or []
        # ONE FIXED COLOUR PER MODEL, by index, never by rank. Colouring by
        # "strongest first" would make the same model change colour between
        # panels and the picture would be unreadable across scenes. The palette
        # is spot/ensemble.CONCEPT_RGB — one definition, so the legend cannot
        # disagree with the pixels.
        x = 20
        for i, f in enumerate(figs):
            cv.create_rectangle(x, 68, x + 12, 80,
                                fill=_CONCEPT[i % len(_CONCEPT)], outline="")
            cv.create_text(x + 17, 74, anchor="w", fill=DIM,
                           font=("Consolas", 8), text=str(f))
            x += 30 + 7 * len(str(f))
        cv.create_text(x + 10, 74, anchor="w", fill=DIM, font=("Consolas", 8),
                       text="black = no model claims it")

        root = base.parent / str(view.get("dir") or "ensemble_view")

        def _png(path, scale):
            """A panel straight from disk. Returns its drawn width.

            The panels are FILES now. Carrying them as JSON numbers cost 3.19 MB
            for six of them and capped how large they could be drawn; Tk reads a
            PNG itself, so the size limit that forced small panels is gone.
            """
            ph = tk.PhotoImage(file=str(path))
            if scale > 1:
                ph = ph.zoom(scale)
            cv._photos.append(ph)
            return ph

        y = 96
        for sec in view.get("sections") or []:
            cv.create_text(20, y, anchor="w", fill=FG,
                           font=("Consolas", 11, "bold"),
                           text=str(sec.get("name", "")))
            cv.create_text(20, y + 15, anchor="w", fill=DIM,
                           font=("Consolas", 8), text=str(sec.get("note", "")))
            y += 32
            for p in sec.get("panels") or []:
                cv.create_text(24, y, anchor="w", fill=GOLD,
                               font=("Consolas", 9, "bold"),
                               text=str(p.get("label", "")).upper())
                y += 14
                x, h = 24, 0
                try:
                    for tag, cap in (("scene", "the scene"),
                                     ("concept", "who claims each pixel"),
                                     ("control", "UNTRAINED control")):
                        name = p.get(tag)
                        if not name:
                            continue
                        ph = _png(root / name, 2)
                        cv.create_image(x, y, image=ph, anchor="nw")
                        cv.create_text(x, y + ph.height() + 9, anchor="w",
                                       fill=DIM, font=("Consolas", 8), text=cap)
                        h = max(h, ph.height())
                        x += ph.width() + 16
                except Exception as exc:
                    cv.create_text(24, y, anchor="w", fill=DIM,
                                   font=("Consolas", 9),
                                   text=f"(panel unavailable: {exc!r})")
                    h = max(h, 20)
                y += h + 34
            y += 10

    def draw_photos(cv, viz):
        """THE MODELS LOOKING AT REAL PHOTOGRAPHS, AS THEY TRAIN.

        The only thing in this window that is not generated. Nothing here is
        scored and nothing here can be: a photograph has no target mask, so
        there is no AUC, no excess, no p-value, and no number from this tab
        ever reaches a row or a test. It is a look — see spot/photos.py.

        The untrained control sits beside every trained map for the reason it
        sits beside every number in this project: a fresh network is not blank.
        Here it matters most, because the picture does the persuading instead
        of a number.
        """
        cv._photos = []
        view = (viz or {}).get("photo_view") or {}
        shots = view.get("photos") or []
        cv.create_text(20, 20, anchor="w", fill=FG,
                       font=("Consolas", 13, "bold"),
                       text="PHOTOGRAPHS - a look, not a measurement")
        cv.create_text(
            20, 42, anchor="w", fill=DIM, font=("Consolas", 9),
            text=("real images the run never trains on and never scores; a "
                  "photograph has no target mask, so nothing here is a result"))
        if not shots:
            # SAY WHY IT IS EMPTY. "No images" and "the images are there but
            # cannot be decoded" are different problems with different fixes,
            # and a panel that cannot tell them apart sends someone hunting the
            # wrong one.
            note = str(view.get("note") or
                       "no images yet - drop any .png/.jpg into the project's "
                       "photos/ folder and they appear here at the next rung")
            cv.create_text(20, 80, anchor="w", fill=GOLD,
                           font=("Consolas", 11), text=note)
            found = view.get("found") or []
            if found:
                cv.create_text(
                    20, 104, anchor="w", fill=DIM, font=("Consolas", 9),
                    text="images waiting in photos/: " + ", ".join(found))
            return

        # ONE FIXED SCALE for every map on this tab. Normalising each map by
        # its own maximum would make a faint map and a saturated one look
        # identical, which is the destructive-average mistake in a new hat.
        def _map_rows(m):
            return [[_hex(*_temp(v, -1.0, 1.0)) for v in row] for row in m]

        def _rgb_rows(a):
            return [[_hex(px[0], px[1], px[2]) for px in row] for row in a]

        # The ramp with its two ends as numbers. -1 to +1 is the tanh range the
        # map actually lives in, fixed for every panel on this tab.
        y = 78
        _key(cv, 20, y, -1.0, 1.0)
        y += 30
        for shot in shots:
            name = str(shot.get("name", ""))
            st = shot.get("stats") or {}
            ust = shot.get("untrained_stats") or {}
            cv.create_text(24, y, anchor="w", fill=GOLD,
                           font=("Consolas", 10, "bold"), text=name.upper())
            y += 16
            x = 24
            try:
                x += _blit(cv, x, y, _rgb_rows(shot["rgb"]), 2,
                           "the photograph") + 18
                x += _blit(cv, x, y, _map_rows(shot["map"]), 2,
                           "TRAINED map") + 18
                if shot.get("untrained_map"):
                    x += _blit(cv, x, y, _map_rows(shot["untrained_map"]), 2,
                               "UNTRAINED control") + 18
            except Exception:
                cv.create_text(24, y, anchor="w", fill=DIM,
                               font=("Consolas", 9), text="(panel unavailable)")
            h = 2 * len(shot.get("rgb") or [[0]])
            cv.create_text(
                24, y + h + 26, anchor="w", fill=DIM, font=("Consolas", 8),
                text=("trained  mean %+.3f  sd %.3f  max %+.3f  above zero "
                      "%.1f%%    |    untrained  mean %+.3f  sd %.3f  "
                      "above zero %.1f%%"
                      % (st.get("mean", 0), st.get("sd", 0), st.get("max", 0),
                         100 * st.get("positive_fraction", 0),
                         ust.get("mean", 0), ust.get("sd", 0),
                         100 * ust.get("positive_fraction", 0))))
            y += h + 48

    def draw_training(cv, viz):
        """Every positive/negative mask class that the batch can sample."""
        cv._photos = []
        mixes = (viz or {}).get("training_mixes") or []
        cv.create_text(
            20, 20, anchor="w", fill=FG, font=("Consolas", 13, "bold"),
            text="TRAINING MIXES - every mask class used by the batches")
        cv.create_text(
            20, 42, anchor="w", fill=DIM, font=("Consolas", 9),
            text=("positive figure; negative figure; coarse, medium, and fine "
                  "material; negative void · figure scale is independently random"))
        if not mixes:
            cv.create_text(20, 76, anchor="w", fill=DIM,
                           font=("Consolas", 11),
                           text="training-mask gallery is being prepared")
            return

        zone_colours = {
            0: (12, 14, 18), 1: (40, 90, 160),
            2: (225, 60, 60), 3: (0, 220, 120)}
        for i, mix in enumerate(mixes):
            col, row_i = i % 2, i // 2
            x, y = 24 + col * 570, 80 + row_i * 170
            cv.create_text(
                x, y, anchor="w", fill=GOLD,
                font=("Consolas", 10, "bold"),
                text=str(mix.get("name", "")).upper())
            cv.create_text(
                x, y + 18, anchor="w", fill=DIM, font=("Consolas", 8),
                text=str(mix.get("description", "")))
            img = mix.get("img") or []
            zones = mix.get("zones") or []
            if not img or not zones:
                continue
            scene_hex = [[_hex(*px) for px in line] for line in img]
            zone_hex = [
                [_hex(*zone_colours.get(int(v), (0, 0, 0))) for v in line]
                for line in zones]
            w = _blit(cv, x, y + 34, scene_hex, 1, "training scene")
            _blit(cv, x + w + 12, y + 34, zone_hex, 1,
                  "target zones / mask")
            cv.create_text(
                x + 2 * w + 28, y + 72, anchor="w", fill=FG,
                font=("Consolas", 9),
                text=f"+1 pixels  {int(mix.get('positive_pixels') or 0):,}")
        cv.configure(scrollregion=cv.bbox("all"))

    def draw_history(cv, run_dir, viz):
        """Chronological score and target maps for the active cell."""
        cv._photos = []
        records = _history_records(run_dir, viz)
        cv.create_text(
            20, 20, anchor="w", fill=FG, font=("Consolas", 13, "bold"),
            text="MAP HISTORY - saved score and target maps for this cell")
        cv.create_text(
            20, 42, anchor="w", fill=DIM, font=("Consolas", 9),
            text=("oldest to newest of the latest eight; full-resolution "
                  "arrays remain in the cell's masks directory"))
        if not records:
            cv.create_text(20, 76, anchor="w", fill=DIM,
                           font=("Consolas", 11), text="no saved maps yet")
            return

        zone_colours = {
            0: (12, 14, 18), 1: (40, 90, 160),
            2: (225, 60, 60), 3: (0, 220, 120)}
        y = 78
        for rec in records:
            met = rec.get("metrics") or {}
            cv.create_text(
                24, y, anchor="w", fill=GOLD,
                font=("Consolas", 11, "bold"),
                text=("STEP %s     finds %s     false alarm %s     ruler %s"
                      % (f"{rec['step']:,}",
                         _f(met.get("mem_finds_image")),
                         _f(met.get("test_false_alarm_ratio")),
                         _f(met.get("grade")))))
            x = 24
            row_h = 0
            for tag in ("training", "test"):
                score = rec.get(tag + "_score")
                target = rec.get(tag + "_zones")
                if not score or not target:
                    continue
                flat = sorted(v for row in score for v in row)
                anchor = flat[int(0.50 * (len(flat) - 1))]
                top = flat[int(0.995 * (len(flat) - 1))]
                if top - anchor < 0.02:
                    top = anchor + 0.02
                score_hex = [
                    [_hex(*_temp(v, anchor, top)) for v in row]
                    for row in score]
                zone_hex = [
                    [_hex(*zone_colours.get(int(v), (0, 0, 0))) for v in row]
                    for row in target]
                cv.create_text(x, y + 22, anchor="w", fill=FG,
                               font=("Consolas", 9, "bold"),
                               text=tag.upper())
                w = _blit(cv, x, y + 34, score_hex, 1, "score")
                x += w + 10
                w = _blit(cv, x, y + 34, zone_hex, 1, "target zones")
                x += w + 30
                row_h = max(row_h, len(score_hex))
            y += row_h + 82
        cv.configure(scrollregion=cv.bbox("all"))

    def _ruler_curve(cv, x0, y0, w=520, h=150):
        """THE RULER OVER DEPTH, drawn as a curve.

        Reads runs/regrade.jsonl, which covers every snapshot ever saved —
        including ones trained before this measurement existed. The grids above
        show where each cell IS; this shows whether the thing the premise is
        about has started to happen at all, and at what depth.
        """
        pts = []
        p = ddir.parent.parent / "runs" / "regrade.jsonl"
        if not p.is_file():
            p = paths.mirror_dir(create=False) / "regrade.jsonl"
        try:
            for ln in p.read_text(encoding="utf-8").splitlines():
                ln = ln.strip()
                if not ln:
                    continue
                r = json.loads(ln)
                if r.get("grade_excess") is not None and r.get("step"):
                    pts.append((int(r["step"]), float(r["grade_excess"])))
        except (OSError, ValueError):
            pass
        cv.create_text(x0, y0, anchor="w", fill=GOLD,
                       font=("Consolas", 12, "bold"),
                       text="RULER OVER DEPTH — has it started grading, and when")
        cv.create_text(x0, y0 + 17, anchor="w", fill=DIM, font=("Consolas", 9),
                       text=("every snapshot ever saved, above an untrained net; "
                             "the grokking window opens near 100,000 steps"))
        top = y0 + 30
        if len(pts) < 2:
            cv.create_text(x0, top + 16, anchor="w", fill=DIM,
                           font=("Consolas", 10),
                           text="not enough snapshots scored yet")
            return top + 34
        import math as _m
        xs = [_m.log10(max(1, s)) for s, _v in pts]
        vs = [v for _s, v in pts]
        x1, x2 = min(xs), max(xs)
        v1, v2 = min(vs + [0.0]), max(vs + [0.3])
        sx = (lambda t: x0 + (t - x1) / max(1e-9, x2 - x1) * w)
        sy = (lambda v: top + h - (v - v1) / max(1e-9, v2 - v1) * h)
        cv.create_rectangle(x0, top, x0 + w, top + h, outline="#1d242a")
        zero = sy(0.0)
        cv.create_line(x0, zero, x0 + w, zero, fill="#2a3540")
        cv.create_text(x0 + w + 6, zero, anchor="w", fill=DIM,
                       font=("Consolas", 8), text="0 = untrained")
        for s, v in sorted(pts):
            cx, cy = sx(_m.log10(max(1, s))), sy(v)
            cv.create_oval(cx - 2, cy - 2, cx + 2, cy + 2,
                           fill=(GREEN if v > 0.25 else BLUE), outline="")
        for dec in range(0, 7):
            if x1 <= dec <= x2:
                cv.create_text(sx(dec), top + h + 10, fill=DIM,
                               font=("Consolas", 8), text=f"10^{dec}")
        cv.create_text(x0, top - 4, anchor="sw", fill=DIM, font=("Consolas", 8),
                       text=f"{len(pts)} snapshots  ·  best "
                            f"{max(vs):+.2f} above untrained")
        return top + h + 22

    def draw_grid(cv, rows):
        cv._photos = []
        cv.create_text(20, 18, anchor="w", fill=FG, font=("Consolas", 13, "bold"),
                       text="THE GRID — rows are nodes, columns are batch size")
        if not rows:
            cv.create_text(20, 48, anchor="w", fill=DIM, font=("Consolas", 11),
                           text="no rows yet — the first rung has not finished")
            return
        deepest = max((report.headline(r).get("step") or 0)
                      for r in report.latest_per_cell(rows).values()) or 1
        y = 46
        for field, title, lo, hi, nd, why in (
                ("finds_excess", "1. FINDS — above an UNTRAINED net of the same shape",
                 0.0, 0.5, 3,
                 "excess, not sigma: a spread from a few inits is a noisy "
                 "denominator and invented a phantom spike once"),
                ("false_alarm",
                 "2. FALSE ALARM — unseen figure, as a fraction of its own",
                 1.0, 0.0, 2,
                 "the trained shape is NOT in the test; 1 = cannot tell them "
                 "apart, 0 = it can"),
                ("grade", "3. RULER — grades unseen shapes by difference",
                 0.0, 0.6, 2,
                 "+1 scores fall off with how different a shape looks, 0 treats "
                 "all non-truth alike; the only number that can confirm the premise"),
                ("angle_grade",
                 "4. ANGLE RULER - grades rendered angular difference",
                 0.0, 0.6, 2,
                 "+1 falls with orientation-driven visual distance; 0 is "
                 "invariant or unordered; shown above untrained"),
                # DEPTH IS A GRID TOO, because the budget is split by evidence
                # and cells no longer share a step count. Without it the two
                # grids above look like a like-for-like comparison and are not.
                ("step", "5. DEPTH - positive examples seen",
                 0.0, 1.0, 0,
                 "all 96 match through 10,000; six complexity tracks continue")):
            cv.create_text(20, y, anchor="w", fill=GOLD,
                           font=("Consolas", 12, "bold"), text=title)
            cv.create_text(20, y + 17, anchor="w", fill=DIM,
                           font=("Consolas", 9), text=why)
            y += 38
            x = 24
            for solid in report.SOLID_ORDER:
                nodes, batches, vals = report.grid(rows, solid, field)
                if not nodes:
                    continue
                e = next((r.get("edges") for r in rows
                          if r.get("truth") == solid), "?")
                cv.create_text(x, y - 6, anchor="w", fill=FG,
                               font=("Consolas", 10, "bold"),
                               text=f"{report.SHORT.get(solid, solid)}  E{e}")
                cw, ch = 52, 26
                for j, b in enumerate(batches):
                    cv.create_text(x + j * cw + cw / 2, y + 12, fill=DIM,
                                   font=("Consolas", 8), text=f"b{b}")
                for i, n in enumerate(nodes):
                    yy = y + 22 + i * ch
                    cv.create_text(x - 6, yy + ch / 2, anchor="e", fill=DIM,
                                   font=("Consolas", 8), text=f"n{n}")
                    for j, b in enumerate(batches):
                        v = vals.get((n, b))
                        if field == "step":
                            # shaded against the deepest cell in the run, so the
                            # picture is "who got the budget", not an absolute
                            shade = None if v is None else float(v) / max(1.0, deepest)
                            fillc = _cell_colour(shade, 0.0, 1.0)
                            label = None if v is None else f"{int(v):,}"
                        else:
                            fillc = _cell_colour(v, lo, hi)
                            label = None if v is None else f"{v:+.{nd}f}"
                        cv.create_rectangle(x + j * cw, yy, x + (j + 1) * cw,
                                            yy + ch, fill=fillc, outline=PANEL)
                        if label is not None:
                            cv.create_text(x + j * cw + cw / 2, yy + ch / 2,
                                           fill=WHITE, font=("Consolas", 8),
                                           text=label)
                x += len(batches) * cw + 46
            y += 22 + 4 * 26 + 46
        y = _ruler_curve(cv, 24, y) + 14
        for i, ln in enumerate(report.render_summary(rows).splitlines()):
            cv.create_text(24, y + i * 17, anchor="w", fill=FG,
                           font=("Consolas", 10), text=ln)
        cv.configure(scrollregion=cv.bbox("all"))

    def draw_compare(cv, rows):
        """Latest cross-complexity pass whose cells share one exact depth."""
        expected = 16 * len(report.SOLID_ORDER)
        equal = [r for r in rows if r.get("allocation_phase") == "equal"]
        if not equal:
            cv._photos = []
            cv.create_text(
                20, 18, anchor="w", fill=FG,
                font=("Consolas", 13, "bold"),
                text="EQUAL-DEPTH COMPARISON - target 10,000 examples")
            cv.create_text(
                20, 48, anchor="w", fill=DIM, font=("Consolas", 11),
                text="waiting for the first equal-depth measurement")
            return
        latest_rung = max(int(r.get("rung") or 0) for r in equal)
        same = [r for r in equal if int(r.get("rung") or 0) == latest_rung]
        draw_grid(cv, same)
        cv.create_text(
            600, 18, anchor="w", fill=GOLD,
            font=("Consolas", 11, "bold"),
            text=(f"EQUAL DEPTH {latest_rung:,} - {len(same)}/{expected} cells; "
                  "fixed comparison phase ends at 10,000"))

    def draw_fields(cv, viz):
        """EVERY VARIATION OF MOVEMENT, AS ITS OWN ROW.

        Three things per field, side by side, because none of them means much
        alone:

          THE PICTURES — the base scene and two scenes differing in THAT FIELD
          AND NOTHING ELSE. Same void, same figure, same everything but one
          coordinate. This is what makes the row legible: the colour row is
          plainly the same wireframe in the same place in another colour.

          THE COST — what the field is worth in bits. Not equal across fields
          or across figures: the 1D segment has one canvas angle while a 4D
          figure rotates in SO(4); colour is 24 bits for everything.

          THE SENSITIVITY — how far the model's answer moves when only that
          field moves, as a fraction of the model's own range. 0 is invariant;
          1 means the field moves the answer as much as the figure does.

        A FIELD WITH NO FREEDOM SAYS SO. Current figures all have orientation
        freedom: the segment is intrinsic 1D geometry embedded at arbitrary
        2D canvas angles.
        """
        cv._photos = []
        fields = (viz or {}).get("fields") or []
        if not fields:
            cv.create_text(20, 50, anchor="w", fill=DIM, font=("Consolas", 11),
                           text="no field study yet")
            return
        cv.create_text(20, 26, anchor="w", fill=GOLD,
                       font=("Consolas", 12, "bold"),
                       text="MOVEMENT FIELDS — %s (%sD), one coordinate varied per row"
                            % (viz.get("truth"), viz.get("dimension")))
        cv.create_text(20, 48, anchor="w", fill=DIM, font=("Consolas", 9),
                       text=("each row: the same scene with ONE field redrawn "
                             "and every other coordinate carried across by value"))

        sens = [f.get("sensitivity") for f in fields
                if f.get("sensitivity") is not None]
        top = max([abs(v) for v in sens] + [1.0])
        y = 74
        for f in fields:
            thumbs = f.get("thumbs") or []
            zone_thumbs = f.get("zone_thumbs") or []
            zone_colours = {
                0: (12, 14, 18), 1: (40, 90, 160),
                2: (225, 60, 60), 3: (0, 220, 120)}
            x = 30
            display_name = ("figure scale (size)"
                            if f.get("name") == "size" else f.get("name"))
            cv.create_text(x, y + 10, anchor="w", fill=FG,
                           font=("Consolas", 11, "bold"),
                           text=str(display_name).upper())
            x = 150
            for i, th in enumerate(thumbs[:3]):
                if not th:
                    continue
                rows_hex = [[_hex(*px) for px in row] for row in th]
                w = _blit(cv, x, y, rows_hex, 1,
                          "base scene" if i == 0 else "field-redrawn scene")
                x += w + 12
                if i < len(zone_thumbs) and zone_thumbs[i]:
                    zones_hex = [
                        [_hex(*zone_colours.get(int(v), (0, 0, 0)))
                         for v in row]
                        for row in zone_thumbs[i]]
                    w = _blit(
                        cv, x, y, zones_hex, 1,
                        "base mask" if i == 0 else "redrawn mask")
                    x += w + 12
            h = len(thumbs[0]) if thumbs and thumbs[0] else 72

            bx = x + 20
            bits = f.get("bits")
            cv.create_text(bx, y + 8, anchor="w", fill=DIM,
                           font=("Consolas", 10),
                           text="cost %s bits" % ("-" if bits is None else bits))
            v = f.get("sensitivity")
            if not f.get("free"):
                cv.create_text(bx, y + 30, anchor="w", fill=DIM,
                               font=("Consolas", 10, "italic"),
                               text="no freedom in this dimension")
            elif v is None:
                cv.create_text(bx, y + 30, anchor="w", fill=DIM,
                               font=("Consolas", 10), text="sensitivity n/a")
            else:
                barw = 260
                cv.create_rectangle(bx, y + 26, bx + barw, y + 40,
                                    outline="#22303c")
                frac = min(1.0, abs(v) / top)
                col = GREEN if abs(v) < 0.25 else (GOLD if abs(v) < 0.6 else RED)
                cv.create_rectangle(bx, y + 26, bx + barw * frac, y + 40,
                                    fill=col, outline="")
                cv.create_text(bx + barw + 10, y + 33, anchor="w", fill=FG,
                               font=("Consolas", 10), text="%.3f" % v)
            y += max(h + 26, 66)

        y += 10
        cv.create_text(20, y, anchor="w", fill=DIM, font=("Consolas", 9),
                       text=("READ IT AS: which movement is the model still "
                             "answering to. A high bar is not a bug — an "
                             "untrained network reads almost entirely off "
                             "colour — but a bar that stays high while finds "
                             "rises says the model found the field, not the "
                             "figure."))
        curve = (viz or {}).get("angle_curve") or []
        if curve:
            y += 38
            cv.create_text(
                20, y, anchor="w", fill=GOLD,
                font=("Consolas", 11, "bold"),
                text=("ORDERED ANGLE RULER - x: rendered stroke distance, "
                      "y: model score"))
            y += 18
            x0, w, h = 90, 520, 120
            vals_x = [float(p.get("visual_distance") or 0.0) for p in curve]
            vals_y = [float(p.get("score") or 0.0) for p in curve]
            xmax = max(vals_x + [1e-6])
            ymin, ymax = min(vals_y), max(vals_y)
            if abs(ymax - ymin) < 1e-9:
                ymin, ymax = ymin - 0.5, ymax + 0.5
            sx = lambda v: x0 + w * float(v) / xmax
            sy = lambda v: y + h - h * (float(v) - ymin) / (ymax - ymin)
            cv.create_line(x0, y, x0, y + h, fill=DIM)
            cv.create_line(x0, y + h, x0 + w, y + h, fill=DIM)
            colours = (BLUE, GREEN, GOLD)
            for base in sorted({int(p.get("base") or 0) for p in curve}):
                pts = [p for p in curve
                       if int(p.get("base") or 0) == base]
                pts.sort(key=lambda p: float(p.get("fraction") or 0.0))
                coords = []
                for p in pts:
                    cx = sx(p.get("visual_distance") or 0.0)
                    cy = sy(p.get("score") or 0.0)
                    coords += [cx, cy]
                    cv.create_oval(
                        cx - 2, cy - 2, cx + 2, cy + 2,
                        fill=colours[base % len(colours)], outline="")
                if len(coords) >= 4:
                    cv.create_line(
                        *coords, fill=colours[base % len(colours)], width=1)
            cv.create_text(
                x0 + w + 16, y + 12, anchor="w", fill=FG,
                font=("Consolas", 10),
                text="grade %s  p %s" % (
                    _f(viz.get("angle_grade")),
                    _f(viz.get("angle_grade_p"))))
            cv.create_text(
                x0 + w + 16, y + 32, anchor="w", fill=DIM,
                font=("Consolas", 9),
                text="0 = no ordered angle effect")
            y += h + 20
        cv.configure(scrollregion=cv.bbox("all"))

    def draw_numbers(cv, viz):
        cv._photos = []
        err = ddir.parent / "error.txt"
        if err.is_file():
            try:
                cv.create_text(20, 18, anchor="w", fill=RED,
                               font=("Consolas", 11, "bold"),
                               text="ERROR — " + err.read_text()[:170])
            except OSError:
                pass
        if not viz:
            cv.create_text(20, 50, anchor="w", fill=DIM, font=("Consolas", 11),
                           text="no snapshot yet")
            return
        cv.create_text(20, 40, anchor="w", fill=GOLD,
                       font=("Consolas", 12, "bold"),
                       text=("%s (V%s E%s)  against  %s     node %s · batch %s"
                             " · step %s"
                             % (viz.get("truth"), viz.get("vertices"),
                                viz.get("edges"), viz.get("partner"),
                                viz.get("n_nodes"), viz.get("batch_size"),
                                viz.get("step"))))

        def row(y, name, val, untr=None, sd=None, why=""):
            cv.create_text(40, y, anchor="w", fill=FG, font=("Consolas", 11),
                           text="%-22s %s" % (name, _f(val)))
            if untr is not None:
                cv.create_text(250, y, anchor="w",
                               fill=(GREEN if (sd or 0) >= 2.0 else DIM),
                               font=("Consolas", 10),
                               text="untrained %s  %s"
                                    % (_f(untr),
                                       "      " if sd is None else "%+.1f sd" % sd))
            cv.create_text(430, y, anchor="w", fill=DIM, font=("Consolas", 9),
                           text=why)

        y = 84
        cv.create_text(20, y, anchor="w", fill=FG, font=("Consolas", 11, "bold"),
                       text="THE FOUR RESULTS")
        y += 24
        row(y, "finds (memorized)", viz.get("mem_finds_image"),
            viz.get("mem_finds_image_untrained"), viz.get("mem_finds_image_sigma"),
            "can it point at the figure it trained on")
        y += 20
        row(y, "false alarm (test)", viz.get("test_false_alarm_ratio"),
            viz.get("test_false_alarm_ratio_untrained"),
            viz.get("test_false_alarm_ratio_sigma"),
            "unseen figure as a fraction of its own; 1 = cannot tell them apart")
        y += 20
        row(y, "ruler (grade)", viz.get("grade"),
            viz.get("grade_untrained"),
            why="does response fall with visual difference; +1 = a ruler")
        y += 20
        row(y, "angle ruler", viz.get("angle_grade"),
            viz.get("angle_grade_untrained"),
            viz.get("angle_grade_sigma"),
            "does response fall with rendered angular difference")
        y += 24
        row(y, "known specific endpoint",
            viz.get("control_specific_false_alarm_ratio"),
            why="must equal 0")
        y += 20
        row(y, "known edge endpoint", viz.get("control_edge_false_alarm_ratio"),
            why="must equal 1")
        y += 36
        cv.create_text(20, y, anchor="w", fill=FG, font=("Consolas", 11, "bold"),
                       text="THE TEST SCENE — no trained figure is in it")
        y += 24
        for k, why in (("test_partner_score", "an UNSEEN figure's strokes"),
                       ("test_pattern_score", "the surface it sits on"),
                       ("test_void_score", "the random field")):
            row(y, k.replace("test_", "").replace("_score", ""), viz.get(k),
                why=why)
            y += 20
        y += 12
        cv.create_text(20, y, anchor="w", fill=FG,
                       font=("Consolas", 11, "bold"),
                       text="MATERIAL SCALE â€” false alarm / measured period")
        y += 22
        for scale in ("coarse", "medium", "fine"):
            row(y, scale, viz.get("test_false_alarm_ratio_" + scale),
                why="alarm; %s px period; ruler %s" % (
                    _f(viz.get("test_surface_period_px_" + scale)),
                    _f(viz.get("grade_" + scale))))
            y += 20
        y += 16
        cv.create_text(20, y, anchor="w", fill=FG, font=("Consolas", 11, "bold"),
                       text="SOLID SEPARATION — different figures, different values")
        y += 22
        row(y, "above untrained", viz.get("solid_separation_excess"),
            why="all trained figures scored apart, against shuffled identity")
        y += 20
        row(y, "p", viz.get("solid_separation_p"), why="<= 0.05 to be worth reading")
        y += 34
        cv.create_text(20, y, anchor="w", fill=DIM, font=("Consolas", 9),
                       text=("READ THE ORDER: label > twin > pattern > void is the "
                             "figure separated from a different figure, from a "
                             "surface, and from noise."))
        cv.create_text(20, y + 16, anchor="w", fill=DIM, font=("Consolas", 9),
                       text=("label and twin together means only 'a line is here' "
                             "was learned."))
        cv.configure(scrollregion=cv.bbox("all"))

    # ---- the frame ---------------------------------------------------------
    def _newest_viz():
        best, bt = None, 0.0
        for d in _run_dirs():
            p = d / "viz.json"
            try:
                m = p.stat().st_mtime
            except OSError:
                continue
            if m > bt:
                best, bt = p, m
        # A SNAPSHOT OLDER THAN THIS WINDOW BELONGS TO A DEAD RUN. Showing one
        # as live is how a finished run once read as a running one.
        if best is None or bt < gui_start - 5:
            return {}, bt, None
        if best != cache["viz_path"] or bt != cache["viz_mtime"]:
            cache["viz_path"] = best
            cache["viz_mtime"] = bt
            cache["viz"] = _json(best)
        return cache["viz"], bt, best

    def _rows():
        try:
            mtime = rung_log.stat().st_mtime
        except OSError:
            mtime = None
        if mtime != cache["rung_mtime"]:
            cache["rung_mtime"] = mtime
            cache["rows"] = report.load(rung_log)
        return cache["rows"], mtime

    def _signature():
        n = 0
        newest = 0.0
        for d in _run_dirs():
            for f in ("viz.json", "progress.json", "metrics.jsonl"):
                try:
                    newest = max(newest, (d / f).stat().st_mtime)
                    n += 1
                except OSError:
                    pass
        return (n, round(newest, 1))

    def _active_tab():
        try:
            return str(nb.tab(nb.select(), "text") or "MASKS")
        except Exception:
            return "MASKS"

    def _draw_tab(name, viz, viz_path, rows):
        cv = tabs[name]
        cv.delete("all")
        if name == "MASKS":
            draw_masks(cv, viz)
        elif name == "CONCEPT":
            draw_concept(cv)
        elif name == "PICTURES":
            draw_pictures(cv)
        elif name == "PHOTOS":
            draw_photos(cv, viz)
        elif name == "TRAINING":
            draw_training(cv, viz)
        elif name == "HISTORY":
            draw_history(cv, viz_path.parent if viz_path else None, viz)
        elif name == "NUMBERS":
            draw_numbers(cv, viz)
        elif name == "COMPARE":
            draw_compare(cv, rows)
        elif name == "FIELDS":
            draw_fields(cv, viz)
        elif name == "GRID":
            draw_grid(cv, rows)
        bb = cv.bbox("all")
        cv.configure(scrollregion=bb if bb else (0, 0, 960, 580))

    def _render(force=False):
        try:
            viz, _vt, viz_path = _newest_viz()
            rows, rung_mtime = _rows()
            content_key = (viz_path, _vt, rung_mtime)
            content_changed = content_key != cache.get("content_key")
            cache["content_key"] = content_key
            active = _active_tab()

            # Prepare every tab once. Thereafter repaint only the visible tab
            # and only when its source changed. Previously every two-second
            # tick reparsed 14 MB and rebuilt seven canvases; that was the GUI
            # freeze the user saw while the worker itself was still running.
            if not cache["rendered"]:
                names = list(tabs)
                cache["rendered"] = True
                cache["dirty"].clear()
            elif content_changed:
                names = [active]
                cache["dirty"] = set(tabs) - {active}
            elif force or active in cache["dirty"]:
                names = [active]
                cache["dirty"].discard(active)
            else:
                names = []
            for name in names:
                _draw_tab(name, viz, viz_path, rows)

            progress = {}
            progress_path = viz_path.parent / "progress.json" if viz_path else None
            try:
                if progress_path and progress_path.stat().st_mtime >= _vt:
                    progress = _json(progress_path)
            except OSError:
                pass
            phase = progress.get("phase") or (viz.get("phase") if viz else None)
            if phase == "measured":
                phase = viz.get("phase") if viz else phase
            if phase and phase != "measured":
                status.config(
                    text=f"{phase} · masks are live; window remains interactive",
                    fg=BLUE)
            elif rows:
                cells = report.latest_per_cell(rows)
                hs = [report.headline(r) for r in cells.values()]
                moved = sum(1 for h in hs if (h["finds_sd"] or 0) >= 2.0)
                apart = sum(1 for h in hs
                            if (h["finds_sd"] or 0) >= 2.0
                            and (h["false_alarm"] is not None)
                            and h["false_alarm"] <= 0.10)
                deep = max((h["step"] or 0) for h in hs)
                status.config(
                    text=(f"{len(hs)} cells · deepest {deep:,} steps · "
                          f"{moved} moved off untrained · {apart} knowing "
                          f"their own figure"),
                    fg=GREEN if apart else (GOLD if moved else BLUE))
            else:
                status.config(text="waiting for the first cell to finish",
                              fg=BLUE)

            sig = _signature()
            now = time.monotonic()
            if sig != hb["sig"]:
                hb["sig"] = sig
                hb["t"] = now
            stalled = int(now - hb["t"])
            err = ddir.parent / "error.txt"
            if err.exists():
                health.config(text="● ERROR — " + err.read_text()[:150], fg=RED)
            elif stalled > STALL:
                health.config(
                    text=(f"● ⚠ NO NEW FILES FOR {stalled}s — likely frozen. "
                          f"Safe to close and re-run; every cell is checkpointed."),
                    fg=RED)
            elif stalled > STALL / 2:
                health.config(text=f"● slow — nothing written for {stalled}s",
                              fg=GOLD)
            else:
                health.config(
                    text=f"● ALIVE — last write {stalled}s ago · {sig[0]} files",
                    fg=GREEN)
        except Exception as exc:
            health.config(text=f"● GUI draw error (run may be fine): {repr(exc)[:120]}",
                          fg=GOLD)

    def draw():
        """The periodic frame. RESCHEDULING LIVES HERE, NOT IN _render() — the
        zoom button forces a frame immediately, and if that call rescheduled
        too, every press would leave an extra timer running."""
        _render()
        win.after(2000, draw)

    _redraw["fn"] = lambda: _render(force=True)
    nb.bind("<<NotebookTabChanged>>", lambda _event: _render(force=True))
    draw()
    win.mainloop()
