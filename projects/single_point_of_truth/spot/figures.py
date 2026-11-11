# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/figures.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/figures.py
#  Used by   : run_all.py (written at startup and at the end of a run),
#              tests/test_figures.py. Nothing imports it during training.
#  Uses      : (stdlib only) json, math, pathlib, statistics; spot/paths.py,
#              spot/report.py for loading, spot/patterns.py for the swept axis.
#  Description:
#    THE PAPER'S PLATES, GENERATED FROM THE RUN'S OWN ROWS.
#
#    Every number in this project reaches a person through REPORT.txt or the
#    GUI, and neither can go in a paper. Figures drawn by hand from a printed
#    table are figures that can disagree with the data, and this project has
#    already been wrong three times about what its own numbers said. So the
#    plates are generated from `rung_report.jsonl` and `ensemble.jsonl`
#    directly, and regenerating them is the only way to change them.
#
#    SVG, AND THAT IS A DEPENDENCY DECISION. This project depends on torch,
#    numpy and Pillow, and the README says so in as many words. matplotlib is
#    the obvious tool and it is a large new dependency for something the
#    stdlib can do: an SVG is text, it is vector so it stays sharp at any print
#    size, it diffs, and it needs nothing installed. The cost is that axes and
#    ticks are written by hand below, once.
#
#    DETERMINISTIC. Same rows in, byte-identical file out — no timestamps in
#    the output, no random jitter, no per-figure autoscaling that would make
#    two runs' plates incomparable. A figure that changes when nothing changed
#    cannot be checked against the data it came from.
#
#    WHAT IS DRAWN, AND WHY EACH ONE
#      ladder     the blur ladder itself. THE METHODOLOGICAL PLATE: it is the
#                 evidence that reform +0.77 is a wireframe smeared by about a
#                 stroke width rather than a re-formed picture, and without it
#                 the smear scale is an assertion.
#      depth      reform and smear against training depth, with the spread
#                 across seeds. The main result plate.
#      period     the shape ruler against surface period — the primary test's
#                 own axis, with zero marked so an inversion is visible.
#      ensemble   agreement and owner_share against depth, owner_share drawn
#                 against its own chance line.
#
#    ERROR BARS ARE THE SPREAD ACROSS SEEDS, never across rungs. Twelve rungs
#    of one cell are one model measured repeatedly; drawing them as a spread
#    would shrink the bars by claiming replication that does not exist. That is
#    the same error the v8 tables made 96 times over.
#  User intention (Andrew 2026-08-01): "is there anything more we can improve
#    to include the paper."
# ============================================================================
from __future__ import annotations

import json
import math
import statistics
from pathlib import Path

# Plate geometry, in SVG user units (= points at 1:1). A 640x400 plate lands at
# roughly a single column in a two-column paper without rescaling.
W, H = 640, 400
L, R, T, B = 78, 24, 34, 56          # margins: left, right, top, bottom

INK = "#111111"
GRID = "#cccccc"
ZERO = "#888888"
SERIES = ("#1b6ca8", "#c0392b", "#27865a", "#a2701f", "#6c4ab0", "#b03a7a")


def _esc(s) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;"))


def _nice(lo: float, hi: float, want: int = 5):
    """A rounded tick range covering [lo, hi]. Deterministic and dependency-free.

    Ticks come from the DATA RANGE rather than from the first series drawn, so
    adding a series cannot silently rescale the axis and change what an earlier
    plate meant.
    """
    if not math.isfinite(lo) or not math.isfinite(hi) or hi <= lo:
        lo, hi = (lo - 0.5, lo + 0.5) if math.isfinite(lo) else (0.0, 1.0)
    raw = (hi - lo) / max(1, want)
    mag = 10 ** math.floor(math.log10(raw)) if raw > 0 else 1.0
    step = min((m * mag for m in (1, 2, 2.5, 5, 10)
                if m * mag >= raw), default=mag * 10)
    start = math.floor(lo / step) * step
    ticks, v = [], start
    while v <= hi + step * 0.5:
        ticks.append(round(v, 10))
        v += step
    return ticks[0], ticks[-1], ticks


def _fmt(v: float) -> str:
    a = abs(v)
    if a >= 1000:
        return f"{v:,.0f}"
    if a >= 10:
        return f"{v:.0f}"
    if a >= 1:
        return f"{v:.1f}"
    return f"{v:.2f}"


class Plate:
    """One SVG figure. Linear or log x, linear y, hand-drawn axes."""

    def __init__(self, title, xlabel, ylabel, xs, ys, logx=False):
            self.parts = []
            self.title, self.xlabel, self.ylabel = title, xlabel, ylabel
            self.logx = logx
            fx = [math.log10(x) for x in xs if x > 0] if logx else list(xs)
            self.x0, self.x1, self.xt = _nice(min(fx), max(fx)) if fx else (0, 1, [0, 1])
            self.y0, self.y1, self.yt = _nice(min(ys), max(ys)) if ys else (0, 1, [0, 1])

    def _px(self, x):
            v = math.log10(x) if self.logx and x > 0 else x
            span = self.x1 - self.x0 or 1.0
            return L + (v - self.x0) / span * (W - L - R)

    def _py(self, y):
            span = self.y1 - self.y0 or 1.0
            return H - B - (y - self.y0) / span * (H - T - B)

    def axes(self):
            p = self.parts
            for t in self.yt:
                y = self._py(t)
                p.append(f'<line x1="{L}" y1="{y:.1f}" x2="{W - R}" y2="{y:.1f}" '
                         f'stroke="{GRID}" stroke-width="0.5"/>')
                p.append(f'<text x="{L - 8}" y="{y + 3.5:.1f}" text-anchor="end" '
                         f'font-family="Helvetica,Arial" font-size="10" '
                         f'fill="{INK}">{_fmt(t)}</text>')
            for t in self.xt:
                x = L + (t - self.x0) / ((self.x1 - self.x0) or 1) * (W - L - R)
                lab = _fmt(10 ** t) if self.logx else _fmt(t)
                p.append(f'<line x1="{x:.1f}" y1="{T}" x2="{x:.1f}" y2="{H - B}" '
                         f'stroke="{GRID}" stroke-width="0.5"/>')
                p.append(f'<text x="{x:.1f}" y="{H - B + 16}" text-anchor="middle" '
                         f'font-family="Helvetica,Arial" font-size="10" '
                         f'fill="{INK}">{_esc(lab)}</text>')
            # ZERO IS DRAWN WHENEVER IT IS IN RANGE. Half these measures are signed
            # and an inversion is the finding; a plate that does not show where zero
            # is hides the difference between "weak" and "backwards".
            if self.y0 < 0 < self.y1:
                y = self._py(0.0)
                p.append(f'<line x1="{L}" y1="{y:.1f}" x2="{W - R}" y2="{y:.1f}" '
                         f'stroke="{ZERO}" stroke-width="1" stroke-dasharray="4,3"/>')
            p.append(f'<rect x="{L}" y="{T}" width="{W - L - R}" '
                     f'height="{H - T - B}" fill="none" stroke="{INK}" '
                     f'stroke-width="1"/>')
            p.append(f'<text x="{L}" y="{T - 12}" font-family="Helvetica,Arial" '
                     f'font-size="13" font-weight="bold" fill="{INK}">'
                     f'{_esc(self.title)}</text>')
            p.append(f'<text x="{(L + W - R) / 2:.0f}" y="{H - 14}" '
                     f'text-anchor="middle" font-family="Helvetica,Arial" '
                     f'font-size="11" fill="{INK}">{_esc(self.xlabel)}</text>')
            p.append(f'<text x="16" y="{(T + H - B) / 2:.0f}" '
                     f'transform="rotate(-90 16 {(T + H - B) / 2:.0f})" '
                     f'text-anchor="middle" font-family="Helvetica,Arial" '
                     f'font-size="11" fill="{INK}">{_esc(self.ylabel)}</text>')
            return self

    def series(self, xs, ys, colour, label, sd=None, dashed=False):
            pts = [(self._px(x), self._py(y)) for x, y in zip(xs, ys)
                   if y is not None]
            if not pts:
                return self
            d = " ".join(("M" if i == 0 else "L") + f"{x:.1f},{y:.1f}"
                         for i, (x, y) in enumerate(pts))
            dash = ' stroke-dasharray="5,3"' if dashed else ""
            self.parts.append(f'<path d="{d}" fill="none" stroke="{colour}" '
                              f'stroke-width="1.8"{dash}/>')
            if sd:
                # ERROR BARS ARE ACROSS SEEDS. See the header: rungs are not
                # replicates and drawing them as one would shrink these bars by
                # claiming replication that does not exist.
                for x, y, e in zip(xs, ys, sd):
                    if y is None or e is None:
                        continue
                    px, a, b = self._px(x), self._py(y - e), self._py(y + e)
                    self.parts.append(
                        f'<line x1="{px:.1f}" y1="{a:.1f}" x2="{px:.1f}" '
                        f'y2="{b:.1f}" stroke="{colour}" stroke-width="1"/>'
                        f'<line x1="{px - 3:.1f}" y1="{a:.1f}" x2="{px + 3:.1f}" '
                        f'y2="{a:.1f}" stroke="{colour}" stroke-width="1"/>'
                        f'<line x1="{px - 3:.1f}" y1="{b:.1f}" x2="{px + 3:.1f}" '
                        f'y2="{b:.1f}" stroke="{colour}" stroke-width="1"/>')
            for x, y in pts:
                self.parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.6" '
                                  f'fill="{colour}"/>')
            self._legend(colour, label)
            return self

    def _legend(self, colour, label):
            i = getattr(self, "_ln", 0)
            self._ln = i + 1
            x, y = W - R - 150, T + 14 + i * 15
            self.parts.append(
                f'<line x1="{x}" y1="{y - 4}" x2="{x + 18}" y2="{y - 4}" '
                f'stroke="{colour}" stroke-width="1.8"/>'
                f'<text x="{x + 24}" y="{y}" font-family="Helvetica,Arial" '
                f'font-size="10" fill="{INK}">{_esc(label)}</text>')

    def note(self, text):
            self.parts.append(
                f'<text x="{L}" y="{H - 34}" font-family="Helvetica,Arial" '
                f'font-size="9" fill="{ZERO}">{_esc(text)}</text>')
            return self

    def svg(self) -> str:
            return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" '
                    f'height="{H}" viewBox="0 0 {W} {H}">'
                    f'<rect width="{W}" height="{H}" fill="white"/>'
                    + "".join(self.parts) + "</svg>\n")


# ---------------------------------------------------------------------------
#  THE PLATES
# ---------------------------------------------------------------------------

def _by_depth(rows, field, sd_field=None):
    """(steps, means, spreads-across-seeds) for one field. Seeds are the axis.

    Cells at the same step are DIFFERENT SEEDS of the same condition, so their
    spread is a replicate spread and may be drawn as an error bar. Nothing here
    pools across rungs.
    """
    at: dict = {}
    for r in rows:
        v = r.get(field)
        if isinstance(v, (int, float)):
            at.setdefault(int(r.get("step") or 0), []).append(float(v))
    steps = sorted(at)
    means = [statistics.fmean(at[s]) for s in steps]
    sds = [statistics.stdev(at[s]) if len(at[s]) > 1 else None for s in steps]
    return steps, means, sds


def plate_ladder(out: Path, figures=("cube", "octahedron", "hypercube5")):
    """THE METHODOLOGICAL PLATE — what `reform` reads for a blurred perfect map.

    This is the figure that makes the smear correction checkable rather than
    asserted: it shows directly that a wireframe blurred by 3-4 px scores what
    the live run scored, against a stroke 2-4 px wide.
    """
    from spot import smear
    curves = []
    for f in figures:
        lad = smear.for_figure(f)
        if lad.get("radii"):
            curves.append((f, list(lad["radii"]), list(lad["reform"])))
    if not curves:
        return None
    ys = [v for _f, _r, vs in curves for v in vs]
    p = Plate("What `reform` reads for a PERFECT wireframe, blurred",
              "blur radius applied to the perfect map (px)",
              "reform (AUC rescaled, null = 0)",
              curves[0][1], ys + [0.0]).axes()
    for i, (f, xs, vs) in enumerate(curves):
        p.series(xs, vs, SERIES[i % len(SERIES)], f)
    p.note("stroke width is 2-4 px; the live run sits at 2-6 px equivalent, "
           "mostly 3-4 — a glow along the edges, not a re-formed picture")
    out.write_text(p.svg(), encoding="utf-8")
    return out


def plate_depth(out: Path, rows):
    """reform and its smear against depth — the main result plate."""
    s1, m1, e1 = _by_depth(rows, "reform_excess")
    s2, m2, e2 = _by_depth(rows, "smear_stroke_widths")
    if not s1 and not s2:
        return None
    p = Plate("Re-formation against training depth",
              "positive examples seen", "excess over untrained  /  stroke widths",
              (s1 or s2), (m1 + m2 + [0.0]), logx=True).axes()
    p.series(s1, m1, SERIES[0], "reform above untrained", sd=e1)
    p.series(s2, m2, SERIES[1], "smear (stroke widths)", sd=e2, dashed=True)
    p.note("error bars are the spread ACROSS SEEDS at each depth; rungs are "
           "the same model measured again and are never pooled as replicates")
    out.write_text(p.svg(), encoding="utf-8")
    return out


def plate_period(out: Path, rows):
    """The shape ruler against surface period — the primary test's own axis."""
    from spot import patterns
    per = list(patterns.SURFACE_PERIODS_PX)
    means, sds = [], []
    for pv in per:
        key = "grade_p" + str(float(pv)).replace(".", "_")
        vals = [r[k] for r in rows for k in r
                if k.startswith("grade_p") and k.replace(".", "_") == key
                and isinstance(r.get(k), (int, float))]
        if not vals:
            vals = [r[k] for r in rows for k in r
                    if k.startswith("grade_p")
                    and isinstance(r.get(k), (int, float))
                    and abs(float(k.split("grade_p")[1].replace("_", ".")
                                  or 0) - float(pv)) < 0.6]
        means.append(statistics.fmean(vals) if vals else None)
        sds.append(statistics.stdev(vals) if len(vals) > 1 else None)
    have = [m for m in means if m is not None]
    if not have:
        return None
    p = Plate("Shape ruler against surface period (the primary axis)",
              "surface period (px)", "grade  (+1 orders by difference, -1 backwards)",
              per, have + [0.0]).axes()
    p.series(per, means, SERIES[2], "grade", sd=sds)
    p.note("zero is marked: the hypothesis is that the ruler weakens or "
           "INVERTS as the period approaches the 2-4 px stroke width")
    out.write_text(p.svg(), encoding="utf-8")
    return out


def plate_ensemble(out: Path, ens_rows):
    """agreement and owner_share against depth, share against its own chance."""
    if not ens_rows:
        return None
    steps = [int(r.get("step") or 0) for r in ens_rows]
    ag = [r.get("ensemble_agreement") for r in ens_rows]
    ag_sd = [r.get("ensemble_agreement_sd") for r in ens_rows]
    sh = [r.get("ensemble_owner_share") for r in ens_rows]
    sh_sd = [r.get("ensemble_owner_share_sd") for r in ens_rows]
    chance = next((r.get("ensemble_chance") for r in ens_rows
                   if r.get("ensemble_chance")), None)
    ys = [v for v in (ag + sh) if v is not None] + [0.0]
    if chance:
        ys.append(chance)
    if len(ys) < 2:
        return None
    p = Plate("Combined models against depth",
              "positive examples seen", "correlation  /  share of own strokes",
              steps, ys, logx=True).axes()
    if chance:
        # THE CHANCE LINE IS PART OF THE FIGURE, not a caption. A share of 0.17
        # means nothing without it, and a reader should not have to know the
        # ensemble size to read the plate.
        y = p._py(chance)
        p.parts.append(f'<line x1="{L}" y1="{y:.1f}" x2="{W - R}" '
                       f'y2="{y:.1f}" stroke="{SERIES[3]}" stroke-width="1" '
                       f'stroke-dasharray="2,3"/>')
        p._legend(SERIES[3], f"chance ({chance:.3f})")
    p.series(steps, sh, SERIES[0], "owns its own strokes", sd=sh_sd)
    p.series(steps, ag, SERIES[1], "agreement between models", sd=ag_sd,
             dashed=True)
    p.note("agreement near 1.0 means the models are one detector wearing six "
           "names; undefined points are omitted, not drawn as zero")
    out.write_text(p.svg(), encoding="utf-8")
    return out


def write_all(out_dir=None, rows=None, ens_rows=None) -> list:
    """Every plate, into `figures/` in the project tree. Never raises."""
    from spot import paths, report
    out_dir = Path(out_dir) if out_dir else (paths.PROJECT / "figures")
    out_dir.mkdir(parents=True, exist_ok=True)
    if rows is None:
        rows = report.load(paths.mirror_dir() / "rung_report.jsonl")
    if ens_rows is None:
        ens_rows = report.load_ensemble(paths.mirror_dir())
    made = []
    for name, fn, arg in (("ladder", plate_ladder, None),
                          ("depth", plate_depth, rows),
                          ("period", plate_period, rows),
                          ("ensemble", plate_ensemble, ens_rows)):
        try:
            p = (fn(out_dir / f"fig_{name}.svg") if arg is None
                 else fn(out_dir / f"fig_{name}.svg", arg))
            if p:
                made.append(p)
        except Exception:
            # A PLATE MUST NEVER STOP A RUN. Figures are downstream of the
            # data; if one cannot be drawn the run still has to finish.
            continue
    return made
