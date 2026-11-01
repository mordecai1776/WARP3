# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/report.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/report.py
#  Used by   : deep.py (console), gui.py (the GRID tab), tests.
#  Uses      : (stdlib) json, pathlib; spot/{paths,solids}.
#  Description:
#    THE ONE PLACE THAT DECIDES WHAT A RESULT LOOKS LIKE.
#
#    THE EXPERIMENT IS A GRID, SO IT IS SHOWN AS A GRID. 96 cells scrolling
#    past as one line each is not a result anybody can read; the question is
#    "where in node x seed x complexity does anything happen", and that is a
#    picture, not a list. One 4x4 matrix PER TRAINING FIGURE — eight of them
#    since circle and sphere joined the roster — answers it at a glance.
#
#    THE COUNT IS NEVER WRITTEN DOWN. SOLID_ORDER and SHORT both follow
#    solids.TRAIN_FIGURES, because a copied roster has now gone stale in five
#    separate places in this codebase.
#
#    THE GRID IS NODES x SEEDS, one matrix per figure, with the seed spread
#    printed beside every row. Batch was the second axis through v8 and is
#    retired: across 1,152 measurements it moved no headline by more than the
#    noise of a single cell. The slot now holds the replicate the project's own
#    standing rule always required and the run never had.
#
#    THERE ARE FIVE RESULT NUMBERS AND THAT IS ALL THAT GOES ON THE GRID:
#
#      REFORM      inside the figure's own extent, do the strokes outscore the
#                  holes — does the PICTURE re-form, not just its location.
#
#      FINDS       trained AUC minus the matched untrained network.
#      FALSE ALARM response to an unseen figure, divided by the response range
#                  demonstrated on the model's own figure.
#      RULER       whether scores on wholly unseen figures fall with rendered
#                  visual distance from the truth, above untrained.
#      ANGLE RULER whether scores fall with rendered distance as orientation
#                  moves away while every other scene field stays fixed.
#
#    Everything else still lands in each cell's metrics.jsonl. It is kept, it
#    is just not on the screen. The last version of this reported twenty-five
#    fields per row and the result numbers were lost in them.
#  User intention (Andrew 2026-07-26):
#    "we need to clean up the visuals and all of it. It all looks messy. It
#    needs to be a clean test and give all of the data is simple clean terms."
#    And earlier: "It should only have 2."
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path

from spot import solids

# The result numbers, and the four levels that explain them. `reform` leads
# because it is the END-STATE TEST: the scalar ruler returned the null
# distribution across 1,152 v8 measurements, and a scalar cannot carry a shape.
HEADLINE = ("reform", "finds_excess", "false_alarm", "grade", "angle_grade")
LEVELS = ("label", "partner", "pattern", "void")

# THE DISPLAY ROSTER IS THE TRAINING ROSTER. This was once a hardcoded list of
# the five old Platonic-solid cells. When the run moved to the dimensional
# ladder, training advanced segment/triangle/cube/octahedron/hypercube4 while
# the GUI silently looked for tetrahedron/icosahedron/dodecahedron and omitted
# three fifths of the live experiment. One registry means that cannot recur.
SOLID_ORDER = tuple(solids.TRAIN_FIGURES)
# SHORT NAMES FOR THE GRID HEADERS, DERIVED FROM THE ROSTER RATHER THAN LISTED.
#
# A figure missing here falls back to its full name, which overflows the
# fixed-width columns and misaligns every row of the grid beneath it. That has
# now happened twice — circle and sphere when they joined, then fifteen figures
# including dodecahedron when the roster went to twenty-three — because a typed
# table cannot stay right about a roster that changes.
#
# So the name is COMPUTED. A trailing dimension digit is kept whole (hyper4 and
# hyper5 must not collapse to the same header), the stem is abbreviated where
# there is a conventional short form, and the result is capped at the width of
# the longest name the columns were built for.
SHORT_MAX = 8                       # "triangle", the widest the grid allows
_STEM = {"hypercube": "hyper", "octahedron": "octa", "icosahedron": "icosa",
         "dodecahedron": "dodeca", "tetrahedron": "tetra", "polygon": "poly",
         "simplex": "simp", "antiprism": "anti"}


def short_name(name: str) -> str:
    """A grid header for any figure, present or future, within SHORT_MAX."""
    stem = name.rstrip("0123456789")
    digits = name[len(stem):]
    abbr = _STEM.get(stem, stem)
    return abbr[:max(1, SHORT_MAX - len(digits))] + digits


SHORT = {f: short_name(f) for f in solids.ALL_FIGURES + solids.PROBES}


def load(path: Path, session: str | None = None) -> list:
    """Rows from the rung report, LATEST SESSION ONLY by default.

    The file is append-only and survives restarts, so reading it end to end
    mixes runs that used different scenes. That has already produced a wrong
    throughput number once. One session at a time, always.
    """
    if not Path(path).is_file():
        return []
    rows = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except ValueError:
            continue
    if not rows:
        return []
    if session is None:
        session = rows[-1].get("session")
    return [r for r in rows if r.get("session") == session]


def latest_per_cell(rows: list) -> dict:
    """The DEEPEST row for each cell. A cell appears once per rung; what it is
    doing now is its last row, not its first."""
    out: dict = {}
    for r in rows:
        # THE SECOND AXIS IS THE SEED, NOT THE BATCH. Batch is retired (deep.py
        # GRID_BATCH_SIZE) because it explained no variance across 1,152 v8
        # measurements; the slot is now the replicate. Rows written before v9
        # have no seed_index, so they fall back to batch_size and old reports
        # still render — but they render as what they were.
        second = r.get("seed_index")
        if second is None:
            second = r.get("batch_size")
        k = (r.get("n_nodes"), second, r.get("truth"))
        prev = out.get(k)
        if prev is None or (r.get("step") or 0) >= (prev.get("step") or 0):
            out[k] = r
    return out


def headline(r: dict) -> dict:
    """The small set. One place, so console and GUI cannot disagree."""
    # ROWS THAT PREDATE spot/smear.py GET A DERIVED READING, never a
    # substituted one: `for_row` returns {} the moment the row carries its own.
    # The scenes are deterministic, so the calibration rebuilds exactly and the
    # 185 rows recorded before the scale existed stop being blank.
    if "smear_px" not in r:
        try:
            from spot import smear as _smear
            r = {**r, **_smear.for_row(r)}
        except Exception:
            pass
    return {
        "n": r.get("n_nodes"),
        # THE SECOND AXIS IS THE SEED. Pre-v9 rows have no seed_index and fall
        # back to batch_size so old reports still render as what they were.
        "b": (r.get("seed_index") if r.get("seed_index") is not None
              else r.get("batch_size")),
        "seed": r.get("seed"),
        "solid": r.get("truth"),
        "partner": r.get("partner"),
        "edges": r.get("edges"),
        "step": r.get("step"),
        # distance from a fresh net of the same architecture, in spreads
        "finds_sd": r.get("mem_finds_image_sigma"),
        # EXCESS, NOT SIGMA, IS THE HEADLINE. Sigma divides by a spread
        # estimated from a handful of inits, and a noisy denominator produced a
        # phantom +9.4 spike at n2 in the live run while raw finds was rising
        # smoothly. Excess (trained minus untrained) has no denominator to go
        # wrong. Sigma is kept beside it as the "is this beyond noise" flag.
        "finds_excess": r.get("mem_finds_image_excess"),
        "finds": r.get("mem_finds_image"),
        # THE TEST HAS NO TRAINED FIGURE IN IT any more, so there is nothing
        # to "find" there. Its number is how far an UNSEEN wireframe outranks
        # the bare surface it stands on: high means the model is an edge
        # detector, zero means it has learned the specific figure.
        # RELATIVE to the model's own demonstrated range — the raw gap
        # correlated -0.513 with response size across the live grid, so a model
        # with a nearly flat map scored a near-zero alarm while knowing
        # nothing. ~1 = cannot tell an unseen figure from its own; ~0 = it can.
        "false_alarm": r.get("test_false_alarm_ratio"),
        "false_alarm_raw": r.get("test_partner_minus_pattern"),
        "false_alarm_coarse": r.get("test_false_alarm_ratio_coarse"),
        "false_alarm_medium": r.get("test_false_alarm_ratio_medium"),
        "false_alarm_fine": r.get("test_false_alarm_ratio_fine"),
        # THE RULER TEST — does the score fall off with how different a shape
        # LOOKS, over 31 shapes it has never met. +1 ruler, 0 bouncer,
        # -1 backwards. This is the only number that can confirm the premise.
        "grade": r.get("grade_excess") if r.get("grade_excess") is not None
                 else r.get("grade"),
        "grade_raw": r.get("grade"),
        # THE END-STATE TEST (spot/reform.py). Excess over an untrained net,
        # because an untrained net does not sit at zero on it either.
        "reform": (r.get("reform_excess")
                   if r.get("reform_excess") is not None else r.get("reform")),
        "reform_raw": r.get("reform"),
        # How much of the figure's extent box is ink. reform is not comparable
        # between figures without it — a segment's box is mostly stroke.
        "reform_coverage": r.get("reform_coverage"),
        "reform_fidelity": r.get("reform_fidelity_excess"),
        # HOW BLURRED, IN THE FIGURE'S OWN LINE WIDTHS. This is the readable
        # form of `reform` and the one to look at first: 1.0 means the smear is
        # no wider than the stroke, 4.0 means the box is a cloud. `reform`
        # +0.77 looked like a re-formation and was 1.3 of these. See
        # spot/smear.py for the day that cost.
        "smear": r.get("smear_stroke_widths"),
        "smear_px": r.get("smear_px"),
        # Near zero = the map really is a blur and the reading can be taken at
        # face value. Large negative = bright on some strokes and dead on
        # others, so it is incomplete rather than smeared and no single radius
        # describes it.
        "smear_disagreement": r.get("smear_disagreement_widths"),
        # REGISTERED: the same question allowing a small misregistration.
        "reform_reg": (r.get("reform_registered_excess")
                       if r.get("reform_registered_excess") is not None
                       else r.get("reform_registered")),
        "reform_shift_px": r.get("reform_shift_px"),
        "reform_scale": r.get("reform_scale"),
        "reform_floor": r.get("control_location_only_reform"),
        "reform_floor_registered": r.get(
            "control_location_only_reform_registered"),
        "reform_ceiling": r.get("control_reformed_reform"),
        "grade_p": r.get("grade_p"),
        "angle_grade": (
            r.get("angle_grade_excess")
            if r.get("angle_grade_excess") is not None
            else r.get("angle_grade")),
        "angle_grade_raw": r.get("angle_grade"),
        "angle_grade_p": r.get("angle_grade_p"),
        "unseen": r.get("test_partner_score"),
        "pattern": r.get("test_pattern_score"),
        "void": r.get("test_void_score"),
    }


def verdict(r: dict) -> str:
    """One sentence saying what the row means. Blunt on purpose.

    The thresholds are the ones the project has used throughout: two spreads
    from untrained before anything counts as movement, and the partner gap
    against the same bar.
    """
    sd = r.get("mem_finds_image_sigma")
    fa = r.get("test_false_alarm_ratio")
    if sd is None:
        return "no control yet"
    if sd < 2.0:
        return "NOT LEARNING — indistinguishable from an untrained net"
    if fa is None:
        return "FINDS ITS FIGURE — too flat to read a test ratio"
    # RE-FORMATION OUTRANKS EVERY OTHER VERDICT. If the wireframe reconstructs
    # inside its own extent, the model holds the shape and not a colour
    # response, and that is the end state this project is for.
    #
    # BUT IT IS DECIDED ON HOW BLURRED, NOT ON HOW HIGH. This branch used to
    # read `reform_excess > 0.25` and return "RE-FORMS THE PICTURE". Measured
    # through spot/smear.py, 0.25 is roughly a TWELVE PIXEL smear on a two-to-
    # four pixel stroke — the figure's box lit up as a cloud. The live run sat
    # at +0.77, cleared that bar on all 185 rows, and this line told Andrew the
    # picture had re-formed while he was looking at a glow. A threshold on a
    # number whose middle is unlabelled is a threshold on nothing.
    #
    # THE BAR IS IN STROKE WIDTHS AND COMES FROM THE SCENE. "Sharp" means the
    # smear is no wider than the line itself; there is no pixel count here to
    # go stale when the canvas or the stroke range changes.
    w = r.get("smear_stroke_widths")
    dw = r.get("smear_disagreement_widths")
    if w is not None:
        # NOT A BLUR AT ALL, CHECKED FIRST. If the AUC reading and the
        # continuous one disagree by more than half a stroke width, the map is
        # bright on some strokes and dead on others — incomplete rather than
        # smeared — and reporting either as a blur radius would be the same
        # class of error this whole block is fixing.
        if dw is not None and dw < -0.5:
            return ("PATCHY — some strokes carry the score and others are "
                    "dead; the map is incomplete, not blurred")
        if w <= 1.0:
            return ("RE-FORMS THE PICTURE — sharp to within its own line "
                    "width (%.1f)" % w)
        if w <= 2.5:
            return ("OUTLINE GLOW — edges localised to %.1f stroke widths, "
                    "not resolved" % w)
        return ("EXTENT ONLY — %.1f stroke widths of smear, closer to the "
                "box than the figure" % w)
    if r.get("smear_saturated") == "beyond":
        return ("NO STRUCTURE IN THE MASK — below the widest smear on the "
                "scale")
    if r.get("smear_saturated") == "unresolved":
        # The ladder is flat where this value landed, so the map is somewhere
        # past the point where the figure survives blurring at all. Named
        # rather than folded into the line above, because "off the bottom" and
        # "in a stretch the scale cannot read" are different facts.
        return "SMEAR NOT READABLE — the scale is flat where this map landed"
    g = r.get("grade_excess")
    gp = r.get("grade_p")
    ag = r.get("angle_grade_excess")
    agp = r.get("angle_grade_p")
    # A RULER BEATS EVERYTHING ELSE. If the score really falls off with
    # distance, the model is a measure of difference and that is the premise,
    # whether or not it still leaks a little on the yes/no test.
    shape_ruler = (
        g is not None and g > 0.25 and (gp is None or gp <= 0.05))
    angle_ruler = (
        ag is not None and ag > 0.25 and (agp is None or agp <= 0.05))
    if shape_ruler and angle_ruler:
        return "FULL RULER - grades both shape and angular difference"
    if shape_ruler:
        return "SHAPE RULER - angular difference is not ordered yet"
    if angle_ruler:
        return "ANGLE RULER - unseen-shape difference is not ordered yet"
    if fa > 0.25:
        return "EDGE DETECTOR — an unseen figure reads like its own"
    if fa > 0.10:
        return "PART WAY — still leaking onto unseen figures"
    return "BOUNCER — knows its own figure, but does not grade the rest"


def ensemble_line(e: dict) -> str:
    """One line for the combined-model reading. See spot/ensemble.py.

    OWNER SHARE IS PRINTED AGAINST ITS OWN CHANCE LEVEL, always. With six
    models 0.17 is nothing, and a reader should not have to remember how many
    models were in the ensemble to know which end of the scale they are at.
    """
    share, chance = e.get("ensemble_owner_share"), e.get("ensemble_chance")
    agree, flat = e.get("ensemble_agreement"), e.get("flat_maps")
    bits = [f"  ensemble n{e.get('n_nodes')} seed{e.get('seed_index')} "
            f"@{e.get('step', 0):,}"]
    if share is not None and chance:
        # The excess over chance in units of chance, so "twice chance" reads as
        # 2.0 whatever the ensemble size.
        bits.append(f"owns its own strokes {share:.3f} (chance {chance:.3f}, "
                    f"x{share / chance:.2f})")
    if agree is not None:
        bits.append(f"maps agree {agree:+.3f}")
    elif flat:
        # THE IDEAL RESULT LANDS HERE, so it must not read as a failure: a
        # working ensemble is one map and five silences, and a silent map has
        # no correlation with anything.
        bits.append(f"{flat} silent maps — agreement undefined")
    a, c = e.get("ensemble_smear_alone"), e.get("ensemble_smear_combined")
    if a is not None or c is not None:
        bits.append(f"smear alone {a if a is not None else '--'} -> "
                    f"combined {c if c is not None else '--'} stroke widths")
    return "  |  ".join(bits)


def grid(rows: list, solid: str, field: str = "finds_sd"):
    """(nodes, seeds, {(n, seed): value}) for one solid."""
    cells = {k: v for k, v in latest_per_cell(rows).items() if k[2] == solid}
    nodes = sorted({k[0] for k in cells if k[0] is not None})
    seeds = sorted({k[1] for k in cells if k[1] is not None})
    vals = {(k[0], k[1]): headline(v).get(field) for k, v in cells.items()}
    return nodes, seeds, vals


def spread(rows: list, solid: str, field: str, n_nodes=None):
    """Mean and spread ACROSS SEEDS — the number v8 could not produce.

    Returns (mean, sd, n). With one seed the sd is None rather than 0.0,
    because a single draw has no spread and printing 0.00 would claim a
    precision that was never measured. That claim is exactly what the v8
    tables made 96 times over.
    """
    import statistics
    _nodes, _seeds, vals = grid(rows, solid, field)
    picked = [v for (n, _s), v in vals.items()
              if v is not None and (n_nodes is None or n == n_nodes)]
    if not picked:
        return None, None, 0
    if len(picked) == 1:
        return float(picked[0]), None, 1
    return (float(statistics.fmean(picked)),
            float(statistics.stdev(picked)), len(picked))


# How many decimals each field is worth reading to. L-P lives in thousandths;
# printing it at one decimal showed a grid of "-0.0" and said nothing.
DECIMALS = {"finds_sd": 1, "finds_excess": 3, "false_alarm": 2,
            "grade": 2, "angle_grade": 2, "finds": 3, "step": 0,
            "reform": 3, "reform_fidelity": 3, "reform_reg": 3,
            # Stroke widths, to two places. The interesting range is 0 to about
            # 4 and the difference between 1.2 and 1.6 is the difference
            # between a line and a band, so one decimal is not enough.
            "smear": 2, "smear_px": 1, "smear_disagreement": 2}


def render_grids(rows: list, field: str = "finds_sd") -> str:
    """The five matrices as plain text, for the console.

    Laid out SIDE BY SIDE. Stacked, five 4x4 grids run off a terminal screen
    and the comparison across complexity — which is the whole point of having
    five — needs scrolling to see.
    """
    if not rows:
        return "  (no rows yet)"
    nd = DECIMALS.get(field, 2)
    w = 8 if field == "step" else 5 + nd
    seen = [s for s in SOLID_ORDER if any(r.get("truth") == s for r in rows)]
    blocks = []
    for s in seen:
        nodes, seeds, vals = grid(rows, s, field)
        if not nodes:
            continue
        e = next((r.get("edges") for r in rows if r.get("truth") == s), "?")
        head = f"{SHORT.get(s, s)} E{e}"
        # Columns are SEEDS. Reading across a row is now reading the same cell
        # four times, so the eye sees the noise before it sees the effect —
        # which is the correction the v8 tables needed.
        lines = [head.ljust(4 + w * (len(seeds) + 1)),
                 "    " + "".join(f"s{b}".rjust(w) for b in seeds)
                 + "sd".rjust(w)]
        for n in nodes:
            line = f" n{n} "
            row_vals = []
            for b in seeds:
                v = vals.get((n, b))
                if v is None:
                    line += ".".rjust(w)
                elif field == "step":          # a count, so no sign and grouped
                    line += f"{int(v):,}".rjust(w)
                else:
                    row_vals.append(float(v))
                    line += f"{v:+.{nd}f}".rjust(w)
            # THE SPREAD SITS BESIDE THE VALUES. An effect smaller than the
            # column to its right is not an effect.
            if field == "step" or len(row_vals) < 2:
                line += ".".rjust(w)
            else:
                import statistics
                line += f"{statistics.stdev(row_vals):.{nd}f}".rjust(w)
            lines.append(line)
        blocks.append(lines)
    if not blocks:
        return "  (no rows yet)"
    height = max(len(b) for b in blocks)
    for b in blocks:
        pad = len(b[0])
        while len(b) < height:
            b.append(" " * pad)
    return "\n".join("  " + "   ".join(b[i] for b in blocks)
                     for i in range(height))


def render_summary(rows: list) -> str:
    """What the whole run is doing, in four lines."""
    if not rows:
        return "no rows yet"
    # NOTE: these counts are DESCRIPTIVE — how many cells sit above a
    # threshold, not how many effects are real. The inferential answer is in
    # spot/analysis.py, printed below this block.
    cells = latest_per_cell(rows)
    hs = [headline(r) for r in cells.values()]
    moved = [h for h in hs if (h["finds_sd"] or 0) >= 2.0]
    apart = [h for h in hs
             if (h["finds_sd"] or 0) >= 2.0 and (h["false_alarm"] is not None)
             and h["false_alarm"] <= 0.10]
    rulers = [h for h in hs if (h["grade"] or 0) > 0.25
              and (h["grade_p"] is None or h["grade_p"] <= 0.05)]
    angle_rulers = [
        h for h in hs if (h["angle_grade"] or 0) > 0.25
        and (h["angle_grade_p"] is None or h["angle_grade_p"] <= 0.05)]
    depths = [h["step"] or 0 for h in hs]
    deepest = max(depths)
    shallowest = min(depths)
    lines = [
        f"cells reporting      {len(hs)}   depth {shallowest:,} to "
        f"{deepest:,} examples",
        f"moved off untrained  {len(moved)} of {len(hs)}"
        + (f"   (best +{max((h['finds_excess'] or 0) for h in hs):.3f} above "
           f"untrained)" if hs else ""),
        f"know their figure   {len(apart)} of {len(hs)}"
        + (f"   (lowest alarm ratio "
           f"{min((h['false_alarm'] for h in hs if h['false_alarm'] is not None), default=float('nan')):+.2f})"
           if hs else ""),
    ]
    lines.append(
        f"grading by difference {len(rulers)} of {len(hs)}"
        + (f"   (best {max((h['grade'] or 0) for h in hs):+.2f} above untrained)"
           if hs else ""))
    lines.append(
        f"grading by angle      {len(angle_rulers)} of {len(hs)}"
        + (f"   (best "
           f"{max((h['angle_grade'] or 0) for h in hs):+.2f} above untrained)"
           if hs else ""))
    if moved:
        by_solid: dict = {}
        for h in moved:
            by_solid[h["solid"]] = by_solid.get(h["solid"], 0) + 1
        lines.append("moving, by figure    "
                     + "  ".join(f"{SHORT.get(k, k)} {v}"
                                 for k, v in sorted(by_solid.items())))
    return "\n".join(lines)


def load_ensemble(run_dir, session: str | None = None, limit: int = 12) -> list:
    """Ensemble rows for this session, oldest first, tail only.

    Same one-session rule as `load`: the file survives restarts and mixing runs
    that used different scenes has produced a wrong number here before.
    """
    p = Path(run_dir) / "ensemble.jsonl" if run_dir else None
    if not p or not p.is_file():
        return []
    rows = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue
    if not rows:
        return []
    if session is None:
        session = rows[-1].get("session")
    rows = [r for r in rows if r.get("session") == session]
    return rows[-int(limit):]


def render_ensemble(rows: list) -> str:
    """ALL SIX MODELS AT ONCE, AGAINST DEPTH.

    THE CHEAPEST DECISIVE READ IN THE PROJECT, and until now it existed only as
    a console line that scrolled away. If `agreement` sits near 1.0 the six
    models are one detector wearing six names, and the ordering half of the
    premise is answered early and negatively — no unseen shapes, no distance
    ruler, and no waiting for 100,000 examples.

    `owner_share` is printed against its own chance, always. With six models
    0.17 is nothing; nobody should have to remember the ensemble size to know
    which end of the scale they are looking at.
    """
    if not rows:
        return ("  (no combined reading yet - it needs at least two figures "
                "to have saved a model at the same node width)")
    out = ["  examples   seeds   agreement        owns own strokes"
           "      smear alone -> combined",
           "  " + "-" * 84]
    for r in rows:
        share = r.get("ensemble_owner_share")
        chance = r.get("ensemble_chance")
        sd = r.get("ensemble_owner_share_sd")
        ag = r.get("ensemble_agreement")
        ag_sd = r.get("ensemble_agreement_sd")
        a, c = r.get("ensemble_smear_alone"), r.get("ensemble_smear_combined")
        share_s = "  n/a" if share is None else (
            f"{share:.3f}" + (f" ±{sd:.3f}" if sd is not None else "      ")
            + (f"  x{share / chance:.2f}" if chance else ""))
        ag_s = ("undefined" if ag is None
                else f"{ag:+.3f}" + (f" ±{ag_sd:.3f}" if ag_sd is not None
                                     else ""))
        out.append("  %9s %5s   %-16s %-26s %s -> %s" % (
            f"{int(r.get('step', 0)):,}", r.get("ensemble_seeds", "?"),
            ag_s, share_s,
            "--" if a is None else f"{a:.2f}",
            "--" if c is None else f"{c:.2f}"))
    last = rows[-1]
    ch = last.get("ensemble_chance")
    sh = last.get("ensemble_owner_share")
    if sh is not None and ch:
        # THE VERDICT NAMES THE NULL IT IS BEING READ AGAINST, because "0.17"
        # and "chance" are the same thing here and the difference between them
        # is the entire question.
        out.append("")
        if sh < ch * 1.15:
            out.append("  AT CHANCE — a figure's own model is no more likely "
                       "to claim its own strokes than any other's.")
        else:
            out.append(f"  ABOVE CHANCE — own model claims its own strokes "
                       f"{sh / ch:.2f}x more often than chance.")
    if last.get("mixed_depth"):
        out.append("  MIXED DEPTHS in this set — differences may be depth, "
                   "not concept: " + str(last.get("steps")))
    return "\n".join(out)


def render_report(rows: list, session: str = "", rung: int = 0,
                  elapsed_s: float = 0.0, ensemble_rows: list | None = None) -> str:
    """THE WHOLE PICTURE, as one block of text.

    Printed to the console and mirrored to disk verbatim, so what is on the
    screen and what is in the file are the same thing by construction rather
    than by two functions being kept in step.
    """
    out = []
    if session:
        out.append(f"  session {session} · rung {rung:,} examples · "
                   f"{elapsed_s / 60:.1f} min elapsed")
    out.append("")
    out.append("  REFORM — DOES THE PICTURE RE-FORM IN THE MASK "
               "(rows = nodes, cols = seeds, sd = spread across seeds)")
    out.append("  (inside the figure's own extent, do the strokes outscore "
               "the holes? 1 = the wireframe is")
    out.append("   reconstructed, 0 = the map knows only WHERE the figure is, "
               "-1 = inverted; above untrained)")
    out.append(render_grids(rows, "reform"))
    out.append("")
    out.append("  REFORM, REGISTERED — the same question allowing a shift of "
               "up to two stroke widths")
    out.append("  (and a figure size within 10%; a picture re-formed in "
               "slightly the wrong place still re-formed)")
    out.append(render_grids(rows, "reform_reg"))
    out.append("")
    # THE GRID THAT WOULD HAVE CAUGHT IT. `reform` above is a number between
    # two proven endpoints with nothing labelling the middle, and for 185 rows
    # the middle read as the top. This is the same quantity in units a person
    # can picture: how wide the smear is compared to the line being drawn.
    out.append("  SMEAR — how blurred that re-formation is, in the figure's "
               "OWN stroke widths")
    out.append("  (0 = exact, 1 = smeared by one line width, 4 = the extent "
               "box as a cloud; blank = off the scale)")
    out.append(render_grids(rows, "smear"))
    out.append("")
    out.append("  COMBINED MODELS — all six on one scene at once "
               "(spot/ensemble.py)")
    out.append("  (agreement 1.0 = they are one detector wearing six names; "
               "own-strokes share is against its own chance)")
    out.append(render_ensemble(ensemble_rows or []))
    out.append("")
    out.append("  FINDS — how far above an UNTRAINED net of the same shape")
    out.append(render_grids(rows, "finds_excess"))
    out.append("")
    out.append("  FALSE ALARM — reaction to an UNSEEN figure, as a fraction of "
               "its reaction to its own")
    out.append("  (the trained shape is not in the test; 1 = cannot tell them "
               "apart, 0 = it can)")
    out.append(render_grids(rows, "false_alarm"))
    out.append("")
    out.append("  RULER — does the score fall off with how different a shape "
               "LOOKS, over 15 unseen shapes")
    out.append("  (+1 grades by difference, 0 treats all non-truth alike, -1 "
               "backwards; shown above an untrained net)")
    out.append(render_grids(rows, "grade"))
    out.append("")
    out.append("  ANGLE RULER — does the score fall with rendered difference "
               "as orientation moves away")
    out.append("  (+1 orders angular appearance, 0 is invariant/no ordering, "
               "-1 moves backwards; shown above untrained)")
    out.append(render_grids(rows, "angle_grade"))
    out.append("")
    # DEPTH IS ITS OWN GRID NOW. The budget is split by evidence, so cells sit
    # at different step counts and every number above has to be read knowing
    # how far its cell actually got. Without this the two grids look like a
    # like-for-like comparison and are not one.
    out.append("  DEPTH, positive examples seen")
    out.append(render_grids(rows, "step"))
    out.append("")
    for ln in render_summary(rows).splitlines():
        out.append("  " + ln)
    # THE INFERENTIAL BLOCK GOES LAST, AND IT IS THE ONLY PART THAT CLAIMS
    # ANYTHING. Everything above is descriptive: 132 cells x 5 measures is 660
    # per-cell p-values per rung, ~33 of which fall under 0.05 under a complete
    # null, so the grids show WHERE things are and spot/analysis.py says what
    # may be said about them. v8 produced 44 "significant" cells out of 1,152
    # and the honest reading of that grid was 3.8% against a 5% null rate.
    out.append("")
    from spot import analysis
    out.append(analysis.render(rows))
    return "\n".join(out)


def write_mirror(rung_log: Path, block: str) -> None:
    """Copy the rung report and the rendered block into the project tree.

    WRITTEN AFTER EVERY CELL, not once per pass. The first version only wrote
    at pass boundaries, and a pass across 96 cells is over an hour — so a run
    that had been going for forty minutes showed an empty folder and there was
    no way to tell a healthy run from a dead one from outside this machine.
    Two small files per cell is nothing next to the checkpoint each cell
    already writes.

    Never raises: a run must not die because a mirror write failed, and the
    mirror is a convenience, not the record.
    """
    try:
        from spot import paths
        m = paths.mirror_dir()
        (m / "REPORT.txt").write_text(block, encoding="utf-8")
        src = Path(rung_log)
        if src.is_file():
            (m / "rung_report.jsonl").write_text(
                src.read_text(encoding="utf-8"), encoding="utf-8")
        # AND THE ENSEMBLE'S RAW ROWS. The rendered block already carries the
        # combined-model table, but a rendered table is not data: the paper
        # needs the numbers behind it, and until now they existed only in the
        # local run directory where nothing outside this machine can read them.
        # Same argument that put rung_report.jsonl here.
        ens = Path(rung_log).parent / "ensemble.jsonl"
        if ens.is_file():
            (m / "ensemble.jsonl").write_text(
                ens.read_text(encoding="utf-8"), encoding="utf-8")
        # AND THE ERROR, IF THERE IS ONE. error.txt is written to the local run
        # directory, which is outside the project tree — so a crashed run also
        # looked like an empty folder from outside. Mirrored, or cleared when
        # there is nothing wrong, so its presence always means something.
        err = Path(rung_log).parent.parent / "error.txt"
        dst = m / "error.txt"
        if err.is_file():
            dst.write_text(err.read_text(encoding="utf-8"), encoding="utf-8")
        elif dst.exists():
            dst.unlink()
    except Exception:
        pass


def line(r: dict) -> str:
    """ONE cell, one line, six fields. This is what scrolls past during a run.

    It used to carry eleven numbers and the two that matter were lost among
    them. finds is shown with its distance from untrained attached, because
    the raw value on its own is not readable.
    """
    h = headline(r)
    # Formatted OUTSIDE the f-string. Nesting quotes three deep inside one is
    # how the last edit produced an unterminated-string error that took the
    # whole GUI down with it — every panel failed to import.
    sd = "  n/a" if h["finds_sd"] is None else f"{h['finds_sd']:+5.1f}"
    al = "  n/a" if h["false_alarm"] is None else f"{h['false_alarm']:+5.2f}"
    ru = "  n/a" if h["grade"] is None else f"{h['grade']:+5.2f}"
    an = ("  n/a" if h["angle_grade"] is None
          else f"{h['angle_grade']:+5.2f}")
    return (f"  n{h['n']}s{h['b']} {SHORT.get(h['solid'], '?'):<6s} "
            f"{(h['step'] or 0):>7,} | "
            f"finds {(h['finds'] or 0):+.3f} {sd} sd | "
            f"alarm {al} | shape {ru} | angle {an} | {verdict(r)}")
