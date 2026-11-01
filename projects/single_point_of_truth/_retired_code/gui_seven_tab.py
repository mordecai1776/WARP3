# WARP/projects/SINGLE_POINT_OF_TRUTH/_retired_code/gui_seven_tab.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/_retired_code/gui_seven_tab.py
#  Used by   : nothing. Retired 2026-07-26.
#  Description:
#    THE SEVEN-TAB GUI, kept whole.
#
#    Four of its tabs — Map, Champions, Learning, Runs — were built for the old
#    node x batch SWEEP, and read runs/sweep/{config,cell,label}_report.jsonl
#    and champions.json. Nothing writes those files any more. They drew
#    "concept signal", "learned fraction", "mastery" and "label definable",
#    none of which are measurements this experiment takes. They rendered empty
#    and looked like results that had not arrived yet.
#
#    Andrew: "we need to clean up the visuals and all of it. It all looks
#    messy. It needs to be a clean test and give all of the data is simple
#    clean terms." The replacement is three tabs — MASKS, GRID, NUMBERS.
#
#    The drawing PRIMITIVES were not retired. The temperature ramp, the colour
#    key, the fixed-zoom control and the photo blitter were carried across
#    intact; they were the parts that worked.
# ============================================================================
from __future__ import annotations

import json
import time
from pathlib import Path

BG, PANEL, GRID = "#101418", "#0b0e11", "#1d242a"
FG, DIM, GOLD, WHITE = "#e8e8e8", "#5c6a75", "#d4af37", "#ffffff"
GREEN, RED, BLUE = "#3ecf6a", "#d9534f", "#9ecbff"


def _rows(p):
    if not Path(p).is_file():
        return []
    out = []
    for ln in Path(p).read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(ln))
        except ValueError:
            pass
    return out


def _json(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _heat(v):
    """0..1 -> dark→green heat."""
    v = max(0.0, min(1.0, v))
    r = int(20 + 20 * v); g = int(30 + 180 * v); b = int(30 + 30 * (1 - v))
    return f"#{r:02x}{g:02x}{b:02x}"


def launch(project_root):
    import tkinter as tk
    from tkinter import ttk
    root_dir = Path(project_root)
    sdir = root_dir / "runs" / "sweep"
    # THE GUI MUST WATCH WHERE THE RUN ACTUALLY WRITES (Andrew 2026-07-25:
    # "it says it is likely frozen"). RUN_SPOT.bat now launches the DEEP
    # round-robin, which writes to runs/deep — but this window was still
    # watching runs/sweep, saw no activity, and reported a healthy run as
    # frozen. Both directories are scanned now, so either mode is visible and
    # the health bar can never again call a live run dead because it was
    # looking in the wrong place.
    ddir = root_dir / "runs" / "deep"

    def _run_dirs():
        out = []
        for base in (ddir, sdir):
            if base.exists():
                out += [d for d in base.glob("*") if d.is_dir()]
        return sorted(out)
    win = tk.Tk(); win.title("A Single Point of Truth — node × batch map"); win.configure(bg=BG)
    st = ttk.Style(win)
    try:
        st.theme_use("clam")
    except Exception:
        pass
    st.configure("TNotebook", background=BG, borderwidth=0)
    st.configure("TNotebook.Tab", background=PANEL, foreground=FG, padding=(12, 4))
    st.map("TNotebook.Tab", background=[("selected", "#22303c")])
    health = tk.Label(win, text="● starting…", fg=BLUE, bg=BG, font=("Consolas", 12, "bold"), anchor="w")
    health.pack(fill="x", padx=8, pady=(6, 0))
    status = tk.Label(win, text="", fg=BLUE, bg=BG, font=("Consolas", 11), anchor="w")
    status.pack(fill="x", padx=8, pady=(0, 4))

    # ZOOM IS A CONTROL, NOT A CONSEQUENCE (Andrew 2026-07-25: "stop the scaling
    # of the images when the thing changes size, that is terrible, it should
    # have a zoom if I needed that").
    #
    # The panel scale used to be derived from the window width, so every resize
    # silently redrew every picture at a different size — you could not compare
    # two glances at the same mask, and nobody asked for the size to change.
    # The scale is now FIXED and only moves when this control is used. Panels
    # that overflow the window are reached with the scrollbars, which is what
    # they are for; nothing is ever clipped.
    zoom = {"scale": 3}
    _redraw = {"fn": None}          # filled once _render exists, below
    bar = tk.Frame(win, bg=BG)
    bar.pack(fill="x", padx=8, pady=(0, 4))
    tk.Label(bar, text="zoom", fg=DIM, bg=BG, font=("Consolas", 10)).pack(side="left")
    zlabel = tk.Label(bar, text="3x", fg=FG, bg=BG, font=("Consolas", 10, "bold"), width=4)

    def _zoom(delta):
        # 1x is the raw canvas; beyond 8x a 192px panel is already 1536px and
        # the window is doing nothing but scrolling.
        zoom["scale"] = max(1, min(8, zoom["scale"] + delta))
        zlabel.config(text=f"{zoom['scale']}x")
        if _redraw["fn"]:
            _redraw["fn"]()         # one frame now, no extra timer

    tk.Button(bar, text="−", command=lambda: _zoom(-1), width=3,
              bg=PANEL, fg=FG, relief="flat").pack(side="left", padx=(6, 2))
    zlabel.pack(side="left")
    tk.Button(bar, text="+", command=lambda: _zoom(+1), width=3,
              bg=PANEL, fg=FG, relief="flat").pack(side="left", padx=(2, 8))
    tk.Label(bar, text="(panel size is fixed — resizing the window never rescales it)",
             fg=DIM, bg=BG, font=("Consolas", 9)).pack(side="left")
    nb = ttk.Notebook(win); nb.pack(fill="both", expand=True, padx=6, pady=6)
    tabs = {}
    # THE PICTURES ARE FIRST. The window opens on whichever tab is added first,
    # and when the numbers tab was first Andrew opened it and saw "no images nor
    # any mask" — the panels were one tab over, on a tab he had no reason to
    # click. What he asks for every time is to SEE the mask, so that is what
    # opens.
    for name in ("Masks Big", "Both Scenes", "Numbers", "Map", "Champions",
                 "Learning", "Runs"):
        frame = tk.Frame(nb, bg=PANEL)
        cv = tk.Canvas(frame, bg=PANEL, highlightthickness=0)
        vs = tk.Scrollbar(frame, orient="vertical", command=cv.yview)
        hs = tk.Scrollbar(frame, orient="horizontal", command=cv.xview)
        cv.configure(yscrollcommand=vs.set, xscrollcommand=hs.set)
        vs.pack(side="right", fill="y")
        hs.pack(side="bottom", fill="x")
        cv.pack(side="left", fill="both", expand=True)
        # mousewheel scrolls the hovered canvas (Windows/Mac + Linux)
        cv.bind("<MouseWheel>", lambda e, c=cv: c.yview_scroll(int(-e.delta/120), "units"))
        cv.bind("<Shift-MouseWheel>", lambda e, c=cv: c.xview_scroll(int(-e.delta/120), "units"))
        cv.bind("<Button-4>", lambda e, c=cv: c.yview_scroll(-1, "units"))
        cv.bind("<Button-5>", lambda e, c=cv: c.yview_scroll(1, "units"))
        nb.add(frame, text=name); tabs[name] = cv
    GUI_START_WALL = time.time()   # viz older than this belongs to a dead run
    hb = {"sig": None, "t": time.monotonic()}
    STALL = 180.0

    def draw_map(cv, cells, labels):
        cv.create_text(20, 18, anchor="w", fill=FG, font=("Consolas", 12, "bold"),
                       text="MEMORIZER → CONCEPT — node (rows) × batch (cols); brighter = same-label images score alike (eta2 excess)")
        if not cells:
            cv.create_text(20, 50, anchor="w", fill=DIM, font=("Consolas", 10), text="no cells yet")
            return
        nodes = sorted({c["node"] for c in cells}); batches = sorted({c["batch_size"] for c in cells})
        by = {(c["node"], c["batch_size"]): c for c in cells}
        x0, y0 = 70, 50; cw = min(60, 820 // max(1, len(batches))); ch = min(40, 420 // max(1, len(nodes)))
        for j, b in enumerate(batches):
            cv.create_text(x0 + j * cw + cw / 2, y0 - 8, fill=DIM, font=("Consolas", 8), text=f"b{b}")
        for i, nd in enumerate(nodes):
            cv.create_text(x0 - 8, y0 + i * ch + ch / 2, anchor="e", fill=DIM, font=("Consolas", 8), text=f"n{nd}")
            for j, b in enumerate(batches):
                c = by.get((nd, b)); f = (c.get("mean_concept_signal") if c else 0.0) or 0.0
                cv.create_rectangle(x0 + j * cw, y0 + i * ch, x0 + (j + 1) * cw, y0 + (i + 1) * ch,
                                    fill=_heat(max(0.0, f * 2.5)), outline=PANEL)
                if c and f > 0.02:
                    cv.create_text(x0 + j * cw + cw / 2, y0 + i * ch + ch / 2, fill=WHITE,
                                   font=("Consolas", 7), text=f"{f:.2f}")
        # label-definable strip below
        yy = y0 + len(nodes) * ch + 30
        cv.create_text(20, yy - 12, anchor="w", fill=FG, font=("Consolas", 11, "bold"),
                       text="CONCEPT EMERGED? fraction of replicas where same-label scores grouped (green) · number = median onset step")
        cby = {(c["node"], c["batch_size"]): c for c in cells}
        for i, nd in enumerate(nodes[:6]):
            for j, b in enumerate(batches):
                c = cby.get((nd, b)); fr = (c.get("concept_emerged_fraction") if c else 0.0) or 0.0
                cv.create_rectangle(x0 + j * cw, yy + i * 16, x0 + (j + 1) * cw, yy + (i + 1) * 16,
                                    fill=_heat(fr), outline=PANEL)

    def draw_champs(cv, champs):
        cv.create_text(20, 18, anchor="w", fill=FG, font=("Consolas", 12, "bold"),
                       text="TOP CONFIGS (averaged over replicas — never one model)")
        cv.create_text(20, 44, anchor="w", fill=DIM, font=("Consolas", 9),
                       text="node batch truth | CONCEPT signal ± std | emerged% | onset | learned-void%")
        y = 68
        for c in champs[:16]:
            cs = c.get("mean_concept_signal") or 0.0
            col = GREEN if cs > 0.05 else DIM
            cv.create_text(20, y, anchor="w", fill=col, font=("Consolas", 10),
                           text=(f"n{c['node']:<3} b{c['batch_size']:<2} {c['truth']:<5} | "
                                 f"{cs:+.3f}±{c.get('concept_std')} | "
                                 f"{int(c.get('concept_emerged_fraction',0)*100):>3}% | "
                                 f"{c.get('median_concept_onset')} | "
                                 f"{int(c.get('learned_fraction',0)*100)}%"))
            y += 20

    def draw_learning(cv, run_dirs):
        best, br = None, []
        for d in run_dirs:
            rs = _rows(d / "metrics.jsonl")
            if rs and rs[-1].get("step", 0) >= (br[-1].get("step", 0) if br else -1):
                best, br = d, rs
        cv.create_text(20, 18, anchor="w", fill=FG, font=("Consolas", 11, "bold"),
                       text="deepest model — mem (green) vs void (blue) vs mastery (gold)")
        if not br:
            cv.create_text(20, 50, anchor="w", fill=DIM, font=("Consolas", 10), text="no metrics yet")
            return
        x0, y0, w, h = 60, 50, 860, 460; n = len(br)
        cv.create_rectangle(x0, y0, x0 + w, y0 + h, outline="#2a3238")
        cv.create_line(x0, y0 + h / 2, x0 + w, y0 + h / 2, fill=GRID)
        def line(k, col, unit=True):
            pts = []
            for i, r in enumerate(br):
                v = r.get(k)
                if v is None:
                    continue
                yv = (float(v) + 1) / 2 if unit else float(v)
                pts += [x0 + (i + 0.5) * w / max(1, n), y0 + (1 - yv) * h]
            if len(pts) >= 4:
                cv.create_line(*pts, fill=col, width=2)
        line("void_score", BLUE); line("mem_score", GREEN); line("mastery", GOLD, unit=False)
        cv.create_text(20, y0 + h + 16, anchor="w", fill=DIM, font=("Consolas", 8), text=best.name)

    def draw_runs(cv, cfgs):
        cv.create_text(20, 18, anchor="w", fill=FG, font=("Consolas", 10, "bold"),
                       text="per-config (averaged over replicas): node batch truth · learned% · mean sep±std · mastery")
        y = 44
        for c in cfgs[-26:]:
            col = GREEN if c.get("learned_fraction", 0) > 0 else DIM
            cv.create_text(20, y, anchor="w", fill=col, font=("Consolas", 9),
                           text=(f"n{c['node']:<3} b{c['batch_size']:<2} {c['truth']:<5} "
                                 f"{int(c.get('learned_fraction',0)*100):>3}%  "
                                 f"sep {c.get('mean_separation')}±{c.get('sep_std')}  mast {c.get('mean_mastery')}"))
            y += 17

    def _newest():
        newest, ndirs, nb_ = 0.0, 0, 0
        try:
            for f in [ddir / "rung_report.jsonl",          # the deep run's heartbeat
                      sdir / "config_report.jsonl", sdir / "cell_report.jsonl",
                      root_dir / "dataset" / "manifest.json"]:
                if f.exists():
                    newest = max(newest, f.stat().st_mtime); nb_ += f.stat().st_size
            # NO `if sdir.exists()` GUARD: a fresh deep run has no runs/sweep at
            # all, and gating the scan on it skipped every deep model — the
            # health bar would see nothing and cry frozen on a healthy run.
            if True:
                for d in _run_dirs():
                    if d.is_dir():
                        ndirs += 1
                        for fn in ("metrics.jsonl", "checkpoint.pt"):
                            fp = d / fn
                            if fp.exists():
                                newest = max(newest, fp.stat().st_mtime); nb_ += fp.stat().st_size
        except OSError:
            pass
        return newest, (ndirs, nb_)

    def _hex(r, g, b):
        return f"#{max(0,min(255,int(r))):02x}{max(0,min(255,int(g))):02x}{max(0,min(255,int(b))):02x}"

    def _jet(t):
        # standard jet colormap (blue->cyan->green->yellow->red), t in [0,1]
        t = max(0.0, min(1.0, t))
        r = max(0.0, min(1.0, 1.5 - abs(4*t - 3)))
        g = max(0.0, min(1.0, 1.5 - abs(4*t - 2)))
        bl = max(0.0, min(1.0, 1.5 - abs(4*t - 1)))
        return int(r*255), int(g*255), int(bl*255)

    def _hsv(h, sat, val):
        i = int(h*6) % 6; f = h*6 - int(h*6)
        pv = val*(1-sat); qv = val*(1-sat*f); tv = val*(1-sat*(1-f))
        r,g,b = [(val,tv,pv),(qv,val,pv),(pv,val,tv),(pv,qv,val),(tv,pv,val),(val,pv,qv)][i]
        return int(r*255), int(g*255), int(b*255)

    # THE TEMPERATURE RAMP (Andrew 2026-07-25: "have the mask go through all
    # colors by temp so we can see more separation").
    # The old map spent every colour on the POSITIVE half and painted the whole
    # negative half flat black, so half the score range — everything the model
    # rejects, and by how much — was invisible. This is a blackbody ramp across
    # the FULL [-1,+1]: black -> violet -> blue -> cyan -> green -> yellow ->
    # orange -> red -> white. Cold background still reads black, but now every
    # level in between is separable, and both extremes are unmistakable.
    _TEMP_STOPS = [
        (0.000, (0, 0, 0)),          # coldest — strongly rejected
        (0.125, (48, 0, 96)),        # deep violet
        (0.250, (0, 0, 255)),        # blue
        (0.375, (0, 224, 255)),      # cyan
        (0.500, (0, 255, 0)),        # green — the neutral midpoint (score 0)
        (0.625, (255, 255, 0)),      # yellow
        (0.750, (255, 144, 0)),      # orange
        (0.875, (255, 0, 0)),        # red
        (1.000, (255, 255, 255)),    # hottest — strongly accepted
    ]

    def _temp(v, anchor=-1.0, top=1.0):
        """Score -> colour, with BLACK anchored to the background level.

        THE SCALE FOLLOWS THE BACKGROUND (Andrew 2026-07-25: "adjust the heat
        scale to the amount that it gets the background correct ... in the end
        we just want to see the image in the mask"). A fixed -1..+1 ramp wastes
        most of its range on values the map never reaches: if a model rejects
        background at -0.6 and marks the picture at -0.2, the whole frame comes
        out blue and the picture is invisible. Anchoring black to the measured
        background makes "correctly rejected" read as nothing, and spends the
        entire spectrum on how far ABOVE the background each pixel sits — which
        is exactly the picture.
        """
        # SENSITIVITY (Andrew 2026-07-25: "the mask needs to be more sensitive
        # ... slight variation on everything but the background"). Anchoring
        # black to the background was right, but the ramp still ran all the way
        # to +1 — and a map whose picture spans, say, -0.55 to -0.30 then used
        # 12% of the spectrum, so every pixel of the picture came out the same
        # colour. Stretching to the map's OWN top spends the whole ramp on the
        # variation that is really there.
        a = float(anchor); hi = float(top)
        span = max(1e-6, hi - a)
        t = max(0.0, min(1.0, (float(v) - a) / span))
        for i in range(len(_TEMP_STOPS) - 1):
            t0, c0 = _TEMP_STOPS[i]
            t1, c1 = _TEMP_STOPS[i + 1]
            if t <= t1:
                f = 0.0 if t1 == t0 else (t - t0) / (t1 - t0)
                return (int(c0[0] + (c1[0] - c0[0]) * f),
                        int(c0[1] + (c1[1] - c0[1]) * f),
                        int(c0[2] + (c1[2] - c0[2]) * f))
        return _TEMP_STOPS[-1][1]

    def _seg(v, anchor=-1.0, top=1.0):
        return _temp(v, anchor, top)

    def _gray(rgb):
        y = int(0.299*rgb[0] + 0.587*rgb[1] + 0.114*rgb[2])
        return (y, y, y)

    def _photo(rows_hex):
        import tkinter as tk
        h = len(rows_hex); w = len(rows_hex[0])
        img = tk.PhotoImage(width=w, height=h)
        img.put(" ".join("{" + " ".join(r) + "}" for r in rows_hex))
        return img

    # _avail() and _fit_scale() lived here and derived the panel scale from the
    # window width. Retired 2026-07-25: deriving size from the window meant
    # every resize rescaled every picture, which is exactly what Andrew did not
    # want. Size is now the `zoom` control above, and nothing else touches it.

    def _f(v):
        """A number, or a dash. A metric that has not been computed must not
        render as 0.000 — that reads as a measurement."""
        return "  n/a " if v is None else f"{float(v):+.3f}"

    def _colour_key(cv, x0, y0, anchor, top, width=460, height=14):
        """The score ramp, with the NUMBERS it actually stands for.

        The ramp is rescaled per panel — black sits at that map's background
        level and the far end at its own 99.5th percentile — which is what
        makes faint structure visible, but it also means a colour has no fixed
        meaning until you are told the two ends. Without this key the mask is a
        picture with no units (Andrew 2026-07-25: "readable colour key and
        numbers").
        """
        a = float(anchor); t = float(top)
        for i in range(width):
            v = a + (t - a) * (i / max(1, width - 1))
            cv.create_line(x0 + i, y0, x0 + i, y0 + height,
                           fill=_hex(*_temp(v, a, t)))
        cv.create_rectangle(x0, y0, x0 + width, y0 + height, outline="#44515e")
        for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
            v = a + (t - a) * frac
            cv.create_line(x0 + int(frac * (width - 1)), y0 + height,
                           x0 + int(frac * (width - 1)), y0 + height + 4,
                           fill="#8fa0ae")
            cv.create_text(x0 + int(frac * (width - 1)), y0 + height + 12,
                           anchor="n", fill=DIM, font=("Consolas", 8),
                           text="%+.2f" % v)
        cv.create_text(x0, y0 - 6, anchor="sw", fill=DIM, font=("Consolas", 8),
                       text="score: BLACK = background level (%+.2f)  ->  peak (%+.2f)"
                            % (a, t))
        return height + 26

    def _draw_photo(cv, x0, y0, rows_hex, scale, label):
        ph = _photo(rows_hex).zoom(scale)
        cv._photos.append(ph)
        cv.create_image(x0, y0, image=ph, anchor="nw")
        cv.create_text(x0, y0 + len(rows_hex)*scale + 8, anchor="w", fill=DIM,
                       font=("Consolas", 8), text=label)
        return len(rows_hex[0]) * scale

    def _draw_img(cv, x0, y0, img, scale, label=""):
        """Draw a plain RGB array (no score map) — used for the SOURCE truth."""
        if not img:
            return 0
        px = [[_hex(*img[i][j]) for j in range(len(img[0]))] for i in range(len(img))]
        return _draw_photo(cv, x0, y0, px, scale, label)


    def _row(cv, x0, y0, img, mp, title, scale, bbox=None, peak=None,
             mask_shape=None):
        """A qualitative-results row (few-shot-seg / Grad-CAM style):
        image · ground-truth box · prediction heatmap (jet) · overlay+peak."""
        cv.create_text(x0, y0 - 12, anchor="w", fill=FG, font=("Consolas", 10, "bold"), text=title)
        if not img or not mp:
            cv.create_text(x0, y0 + 20, anchor="w", fill=DIM, font=("Consolas", 9), text="(pending)")
            return
        H = len(img); W = len(img[0]); gap = W*scale + 16
        # background level = median of the map; the picture is what rises above it
        _flat = sorted(v for r in mp for v in r)
        if _flat:
            anchor = _flat[int(0.50 * (len(_flat)-1))]      # background level
            top    = _flat[int(0.995 * (len(_flat)-1))]     # what it truly reaches
            if top - anchor < 0.02:                          # degenerate map
                top = anchor + 0.02
        else:
            anchor, top = -1.0, 1.0
        raw  = [[_hex(*img[i][j]) for j in range(W)] for i in range(H)]
        # ground-truth panel: the FULL-COLOR image (box drawn after)
        gt   = raw
        # prediction: THE score map — background BLACK, concept colored by score
        pred = [[_hex(*_temp(mp[i][j], anchor, top)) for j in range(W)] for i in range(H)]
        # overlay: full-color image; concept pixels tinted by their score color,
        # background pixels left as the image (score <= 0 contributes nothing)
        over = []
        for i in range(H):
            rr=[]
            for j in range(W):
                v = mp[i][j]; cc = img[i][j]
                # blend the temperature colour over the real image everywhere —
                # a flat alpha so COLD regions stay as readable as hot ones
                a = 0.55; sc = _temp(v)
                rr.append(_hex(cc[0]*(1-a)+sc[0]*a, cc[1]*(1-a)+sc[1]*a, cc[2]*(1-a)+sc[2]*a))
            over.append(rr)
        # TWO PER ROW, NOT FOUR (Andrew 2026-07-25: "I only see rotations of 45
        # ... and some are cut off"). Fitting four panels across forced the
        # scale down to 2, which drew the truth patch at ~30-60 screen pixels —
        # far too small to see a 10-vs-15 degree rotation, and small enough that
        # edges read as chopped. The augment was never coarse; the picture was
        # just tiny. Two columns over two rows doubles the scale.
        x = x0
        gx = x; x += _draw_photo(cv, x, y0, gt, scale, "image + true outline") + 16
        if mask_shape:
            # trace the ACTUAL footprint: mark cells on the boundary of the
            # mask. Matches at every angle, unlike a bounding rectangle.
            mh, mw = len(mask_shape), len(mask_shape[0])
            for i in range(mh):
                for j in range(mw):
                    if not mask_shape[i][j]:
                        continue
                    edge = (i == 0 or j == 0 or i == mh - 1 or j == mw - 1
                            or not mask_shape[i-1][j] or not mask_shape[i+1][j]
                            or not mask_shape[i][j-1] or not mask_shape[i][j+1])
                    if edge:
                        cv.create_rectangle(gx + j*scale, y0 + i*scale,
                                            gx + (j+1)*scale, y0 + (i+1)*scale,
                                            fill="#00ff88", outline="")
        elif bbox:
            cv.create_rectangle(gx+bbox[1]*scale, y0+bbox[0]*scale, gx+(bbox[3]+1)*scale, y0+(bbox[2]+1)*scale,
                                outline="#00ff88", width=2)
        ox = x; _draw_photo(cv, x, y0, over, scale, "overlay + peak")
        if peak:
            cx, cy = ox + peak[1]*scale + scale/2, y0 + peak[0]*scale + scale/2
            cv.create_oval(cx-5, cy-5, cx+5, cy+5, outline=WHITE, width=2)
        y2 = y0 + H * scale + 30                       # second row
        x = x0
        x += _draw_photo(cv, x, y2, raw, scale, "input (as fed)") + 16
        _draw_photo(cv, x, y2, pred, scale, "score map (by temperature)")
        # the ramp in NUMBERS. It is rescaled to THIS map's background and peak,
        # so without the two ends a colour means nothing.
        _colour_key(cv, x0, y2 + H * scale + 34, anchor, top,
                    width=min(520, max(220, 2 * W * scale)))

    def draw_test_mask(cv, viz):
        """THE TEST MASK, ALONE AND BIG. Andrew: "I need to see the test mask by
        itself." On the combined tab it is one of six panels and shares the
        zoom with everything else; the question it answers — has the picture
        re-formed in the mask — is about fine structure, and fine structure does
        not survive being one sixth of a screen. Here it gets the whole tab and
        twice the scale."""
        cv._photos = []
        panels = (viz or {}).get("panels") or []
        test = next((p for p in panels if p.get("tag") == "test"), None)
        if test is None or not test.get("map"):
            cv.create_text(20, 30, anchor="w", fill=DIM, font=("Consolas", 11),
                           text="no test mask yet (appears at the first evaluation)")
            return
        mp, img = test["map"], test.get("img")
        H, W = len(mp), len(mp[0])
        fl = sorted(v for r in mp for v in r)
        anc = fl[int(0.50 * (len(fl) - 1))]
        top = fl[int(0.995 * (len(fl) - 1))]
        if top - anc < 0.02:
            top = anc + 0.02
        cv.create_text(20, 16, anchor="w", fill=FG, font=("Consolas", 13, "bold"),
                       text=("TEST MASK — the truth figure AND its edge-count twin, "
                             "on the fixed pattern"))
        cv.create_text(20, 38, anchor="w", fill=GOLD, font=("Consolas", 10),
                       text=("finds %.3f   label %+.3f  PARTNER %+.3f  pattern %+.3f  "
                             "void %+.3f   (%s vs %s, step %s)"
                             % (test.get("finds_image") or 0.0,
                                test.get("label_score") or 0.0,
                                test.get("partner_score") or 0.0,
                                test.get("pattern_score") or 0.0,
                                test.get("void_score") or 0.0,
                                viz.get("truth"), viz.get("partner"),
                                viz.get("step"))))
        # THE GAP THAT DECIDES IT, on its own line. Both figures are strokes
        # with the same colour distribution, width and total line length, so
        # nothing except the arrangement of the lines can open this.
        _lp = ((test.get("label_score") or 0.0) - (test.get("partner_score") or 0.0))
        cv.create_text(20, 52, anchor="w",
                       fill=(GREEN if _lp > 0.05 else DIM),
                       font=("Consolas", 10, "bold"),
                       text=("label - partner %+.3f   <- the finding: truth strokes "
                             "against not-truth strokes" % _lp))
        sc = min(8, zoom["scale"] * 2)          # this tab exists to be BIG
        pred = [[_hex(*_temp(mp[i][j], anc, top)) for j in range(W)]
                for i in range(H)]
        x = 20
        x += _draw_photo(cv, x, 62, pred, sc, "the mask") + 18
        if img:
            raw = [[_hex(*img[i][j]) for j in range(W)] for i in range(H)]
            _draw_photo(cv, x, 62, raw, sc, "the scene it came from")
        _colour_key(cv, 20, 62 + H * sc + 30, anc, top, width=min(520, W * sc))

        # THE TRAINING MASK UNDERNEATH, same scale. Andrew asked for the test
        # mask by itself and then for both — one above the other at the same
        # size is the only way to see whether the test mask is worse than the
        # training one or merely different.
        tr = next((p for p in panels if p.get("tag") == "training"), None)
        if tr and tr.get("map"):
            y2 = 62 + H * sc + 76
            mp2, img2 = tr["map"], tr.get("img")
            H2, W2 = len(mp2), len(mp2[0])
            fl2 = sorted(v for r in mp2 for v in r)
            a2 = fl2[int(0.50 * (len(fl2) - 1))]
            t2 = fl2[int(0.995 * (len(fl2) - 1))]
            if t2 - a2 < 0.02:
                t2 = a2 + 0.02
            cv.create_text(20, y2 - 22, anchor="w", fill=FG,
                           font=("Consolas", 13, "bold"),
                           text=("TRAINING MASK — the truth figure on the bare "
                                 "void, no pattern, no partner"))
            cv.create_text(20, y2 - 4, anchor="w", fill=GOLD, font=("Consolas", 10),
                           text=("finds_image %.3f    label %+.3f   void %+.3f"
                                 % (tr.get("finds_image") or 0.0,
                                    tr.get("label_score") or 0.0,
                                    tr.get("void_score") or 0.0)))
            pr2 = [[_hex(*_temp(mp2[i][j], a2, t2)) for j in range(W2)]
                   for i in range(H2)]
            x2 = 20
            x2 += _draw_photo(cv, x2, y2 + 14, pr2, sc, "the mask") + 18
            if img2:
                raw2 = [[_hex(*img2[i][j]) for j in range(W2)] for i in range(H2)]
                _draw_photo(cv, x2, y2 + 14, raw2, sc, "the scene it came from")
            _colour_key(cv, 20, y2 + 14 + H2 * sc + 30, a2, t2,
                        width=min(520, W2 * sc))
        cv.configure(scrollregion=cv.bbox("all"))

    def draw_masks(cv, viz):
        """THE TWO PANELS THAT MATTER, side by side: the object it was TRAINED
        on, and one it has NEVER seen, each as scene / score map / zones.

        The zones panel is the point. A score map alone cannot tell you whether
        the model separated the truth figure from the OTHER FIGURE or merely
        from the surface and the noise — and those are different results. With
        the four regions drawn beside the map, "the partner is coloured like
        the label" is visible rather than inferred.
        """
        cv._photos = []
        cv.create_text(20, 14, anchor="w", fill=FG, font=("Consolas", 12, "bold"),
                       text=("TRAINING SCENE vs TEST SCENE — image · its mask · "
                             "zones (green=truth, RED=partner, blue=pattern)"))
        panels = (viz or {}).get("panels")
        if not panels:
            cv.create_text(20, 44, anchor="w", fill=DIM, font=("Consolas", 10),
                           text="no panels yet (appear at the first evaluation)")
            return
        cv.create_text(20, 34, anchor="w", fill=GOLD, font=("Consolas", 10),
                       text=("truth %s (V%s E%s) vs partner %s   node %s batch %s"
                             "   step %s"
                             % (viz.get("truth"), viz.get("vertices"),
                                viz.get("edges"), viz.get("partner"),
                                viz.get("n_nodes"), viz.get("batch_size"),
                                viz.get("step"))))
        sc = zoom["scale"]
        y = 66
        for pan in panels:
            img, mp, zn = pan.get("img"), pan.get("map"), pan.get("zones")
            if not img or not mp:
                continue
            H, W = len(img), len(img[0])
            raw = [[_hex(*img[i][j]) for j in range(W)] for i in range(H)]
            fl = sorted(v for r in mp for v in r)
            anc = fl[int(0.50 * (len(fl) - 1))]
            top = fl[int(0.995 * (len(fl) - 1))]
            if top - anc < 0.02:
                top = anc + 0.02
            pred = [[_hex(*_temp(mp[i][j], anc, top)) for j in range(W)]
                    for i in range(H)]
            # zones: void black, pattern blue, PARTNER red, label green.
            # Red for the partner deliberately — it is the one region whose
            # score being high is a failure, so it should not blend in.
            ZC = {0: (12, 14, 18), 1: (40, 90, 160), 2: (225, 60, 60),
                  3: (0, 220, 120)}
            zim = [[_hex(*ZC.get(zn[i][j], (0, 0, 0))) for j in range(W)]
                   for i in range(H)] if zn else raw

            cv.create_text(20, y - 10, anchor="w", fill=FG,
                           font=("Consolas", 10, "bold"),
                           text=str(pan.get("tag", "?")).upper())
            cv.create_text(120, y - 10, anchor="w", fill=DIM, font=("Consolas", 9),
                           text=("finds %.3f  label %+.3f  partner %+.3f  "
                                 "pattern %+.3f  void %+.3f"
                                 % (pan.get("finds_image") or 0.0,
                                    pan.get("label_score") or 0.0,
                                    pan.get("partner_score") or 0.0,
                                    pan.get("pattern_score") or 0.0,
                                    pan.get("void_score") or 0.0)))
            x = 20
            x += _draw_photo(cv, x, y, raw, sc, "scene") + 14
            x += _draw_photo(cv, x, y, pred, sc, "score map") + 14
            _draw_photo(cv, x, y, zim, sc,
                        "zones (green=truth, red=partner, blue=pattern)")
            _colour_key(cv, 20, y + H * sc + 30, anc, top,
                        width=min(460, max(200, 3 * W * sc)))
            y += H * sc + 74
        cv.configure(scrollregion=cv.bbox("all"))

    def draw_perpixel(cv, viz):
        """THE TWO NUMBERS AND THE THREE LEVELS. Nothing else is drawn here on
        purpose: this tab used to carry eleven measurements accumulated one
        worry at a time, and a screen of numbers nobody reads is the same as no
        screen at all."""
        _e = root_dir / "runs" / "error.txt"
        if _e.is_file():
            try:
                cv.create_text(20, 20, anchor="w", fill=RED,
                               font=("Consolas", 11, "bold"),
                               text="ERROR — " + _e.read_text()[:160])
            except OSError:
                pass
        if not viz:
            cv.create_text(20, 50, anchor="w", fill=DIM, font=("Consolas", 10),
                           text="no snapshot yet (appears once a model is training)")
            return
        cv.create_text(20, 26, anchor="w", fill=GOLD, font=("Consolas", 12, "bold"),
                       text=("SINGLE POINT OF TRUTH = %s (V%s E%s)  vs %s   "
                             "node %s · batch %s · step %s"
                             % (viz.get("truth"), viz.get("vertices"),
                                viz.get("edges"), viz.get("partner"),
                                viz.get("n_nodes"), viz.get("batch_size"),
                                viz.get("step"))))

        def block(y0, title, prefix, note, rows):
            cv.create_text(20, y0, anchor="w", fill=FG,
                           font=("Consolas", 11, "bold"), text=title)
            cv.create_text(20, y0 + 18, anchor="w", fill=DIM,
                           font=("Consolas", 9), text=note)
            for i, (k, why) in enumerate(rows):
                v = viz.get(prefix + k)
                col = FG if k != "finds_image" else (
                    GREEN if (v or 0) > 0.75 else GOLD if (v or 0) > 0.55 else DIM)
                cv.create_text(40, y0 + 42 + i * 20, anchor="w", fill=col,
                               font=("Consolas", 11),
                               text="%-20s %s" % (k, _f(v)))
                # THE UNTRAINED VALUE SITS BESIDE THE TRAINED ONE, ALWAYS.
                # A fresh net does not read 0.5 — it read 0.523 on one figure
                # and 0.452 on another — and a grid of fresh nets was once read
                # as a result because this column was not on the screen.
                u = viz.get(prefix + k + "_untrained")
                s = viz.get(prefix + k + "_sigma")
                if u is not None:
                    cv.create_text(215, y0 + 42 + i * 20, anchor="w",
                                   fill=(GREEN if (s or 0) >= 2.0 else DIM),
                                   font=("Consolas", 10),
                                   text="untrained %s  %s" % (
                                       _f(u),
                                       "     " if s is None else "%+.1f sd" % s))
                cv.create_text(390, y0 + 42 + i * 20, anchor="w", fill=DIM,
                               font=("Consolas", 9), text=why)
            return y0 + 42 + len(rows) * 20 + 16

        y = block(70, "1. MEMORIZATION — the figure it trained on", "mem_",
                  "the truth wireframe on the bare void: no pattern, no partner",
                  (("finds_image", "1.0 = every stroke pixel outscores every other"),
                   ("label_score", "the truth figure's strokes"),
                   ("void_score", "the random field")))
        y = block(y + 10, "2. THE TEST — the pattern, and the OTHER figure on it",
                  "test_",
                  "same truth figure, now with a surface and its edge-count twin",
                  (("finds_image", "1.0 = every stroke pixel outscores every other"),
                   ("label_minus_partner", "THE FINDING — truth strokes vs not-truth strokes"),
                   ("label_score", "the truth figure"),
                   ("partner_score", "the OTHER solid: same edges, same ink"),
                   ("pattern_score", "the surface"),
                   ("void_score", "the random field")))

        cv.create_text(20, y + 14, anchor="w", fill=FG,
                       font=("Consolas", 11, "bold"),
                       text="3. SOLID SEPARATION — different figures, different values")
        cv.create_text(20, y + 32, anchor="w", fill=DIM, font=("Consolas", 9),
                       text=("all five solids scored apart, against a shuffled-"
                             "identity null; colour never enters it"))
        for i, (k, why) in enumerate(
                (("solid_separation_excess", "ABOVE AN UNTRAINED NET — this is the number"),
                 ("solid_separation", "raw eta2 over the shuffled-identity null"),
                 ("solid_separation_untrained", "what the architecture alone gives"),
                 ("solid_separation_p", "<= 0.05 to be worth reading"))):
            v = viz.get(k)
            col = (GREEN if (v or 0) > 0.05 else FG) if i == 0 else DIM
            cv.create_text(40, y + 56 + i * 20, anchor="w", fill=col,
                           font=("Consolas", 11 if i == 0 else 10),
                           text="%-30s %s" % (k, _f(v)))
            cv.create_text(320, y + 56 + i * 20, anchor="w", fill=DIM,
                           font=("Consolas", 9), text=why)
        cv.create_text(20, y + 150, anchor="w", fill=DIM, font=("Consolas", 9),
                       text=("READ THE ORDER: label > partner > pattern > void is "
                             "the figure separated from a DIFFERENT figure, from a "
                             "surface, and from noise."))
        cv.create_text(20, y + 166, anchor="w", fill=DIM, font=("Consolas", 9),
                       text=("label and partner together means only 'a line is "
                             "here' was learned — the two are matched on edges, "
                             "ink, width and colour, so nothing else can part them."))
        cv.configure(scrollregion=cv.bbox("all"))

    def _render():
        try:
            cfgs = _rows(sdir / "config_report.jsonl")
            cells = _rows(sdir / "cell_report.jsonl")
            labels = _rows(sdir / "label_report.jsonl")
            champs = (_json(sdir / "champions.json") or {}).get("champions", [])
            if not champs and cfgs:
                champs = sorted(cfgs, key=lambda r: -(r.get("mean_separation") or 0))[:16]
            run_dirs = _run_dirs()
            # ONLY THE LIVE RUN'S SAMPLE (Andrew 2026-07-24). Previously the
            # newest viz.json on disk was drawn no matter how old, so when the
            # worker died at startup the GUI happily displayed a FROZEN picture
            # left by an earlier, dead run — indistinguishable from live
            # training. A viz written before this window opened is now refused
            # and the panel says so, so a stale image can never pose as live.
            viz = {}
            viz_dirs = sorted((d for d in run_dirs if (d / "viz.json").exists()),
                              key=lambda d: (d / "viz.json").stat().st_mtime)
            if viz_dirs:
                _vp = viz_dirs[-1] / "viz.json"
                if _vp.stat().st_mtime >= GUI_START_WALL:
                    viz = _json(_vp)
                else:
                    viz = {"_stale": True,
                           "_age_min": round((time.time() - _vp.stat().st_mtime) / 60, 1)}
            for cv in tabs.values():
                cv.delete("all")
            draw_perpixel(tabs["Numbers"], viz)
            draw_test_mask(tabs["Masks Big"], viz)
            draw_masks(tabs["Both Scenes"], viz)
            draw_map(tabs["Map"], cells, labels)
            draw_champs(tabs["Champions"], champs)
            draw_learning(tabs["Learning"], run_dirs)
            draw_runs(tabs["Runs"], cfgs)
            for cv in tabs.values():           # let scrollbars reach all content
                bb = cv.bbox("all")
                cv.configure(scrollregion=bb if bb else (0, 0, 960, 580))
            ready = (root_dir / "dataset" / "manifest.json").exists()
            done = (_json(sdir / "status.json") or {}).get("state") == "complete"
            learned = sum(1 for c in cfgs if c.get("learned_fraction", 0) > 0)
            anydef = any(l.get("definable") for l in labels)
            if not ready:
                status.config(text="fetching images…", fg=BLUE)
            else:
                status.config(text=(f"{len(cfgs)} configs (×{cfgs[0]['replicas'] if cfgs else '?'} replicas) · "
                                    f"{learned} configs beat the void · "
                                    + ("LABELS DEFINABLE somewhere" if anydef else "labels not definable anywhere")),
                              fg=GREEN if anydef else BLUE)
            newest, sig = _newest(); now = time.monotonic()
            if sig != hb["sig"]:
                hb["sig"] = sig; hb["t"] = now
            stalled = now - hb["t"]; secs = int(stalled)
            err = root_dir / "runs" / "error.txt"
            if err.exists():
                health.config(text="● ERROR — " + err.read_text()[:150], fg=RED)
            elif done:
                health.config(text=f"● FINISHED — {len(cfgs)} configs, {len(champs)} champions", fg=GREEN)
            elif stalled > STALL:
                health.config(text=f"● ⚠ NO PROGRESS {secs}s — LIKELY FROZEN. Check console; safe to close+re-run.", fg=RED)
            elif stalled > STALL / 2:
                health.config(text=f"● slow — no progress {secs}s (frozen flag at {int(STALL)}s)", fg=GOLD)
            else:
                health.config(text=f"● ALIVE — last progress {secs}s ago · {sig[0]} models", fg=GREEN)
        except Exception as exc:
            health.config(text=f"● GUI draw error (run may be fine): {repr(exc)[:120]}", fg=GOLD)

    def draw():
        """The periodic frame. RESCHEDULING LIVES HERE, NOT IN _render() — the
        zoom button needs to force a frame immediately, and if that call also
        rescheduled, every press would leave an extra 2-second timer running
        and the redraw rate would double with each click."""
        _render()
        win.after(2000, draw)

    _redraw["fn"] = _render
    draw(); win.mainloop()
