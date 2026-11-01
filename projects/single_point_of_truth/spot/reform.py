# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/reform.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/reform.py
#  Used by   : train.py (the fifth measurement), report.py, gui.py, tests.
#  Uses      : numpy; spot/zones.py (auc, zone ids), spot/scene.py (LABEL).
#  Description:
#    DOES THE PICTURE RE-FORM IN THE MASK.
#
#    THE MEASUREMENT THIS PROJECT WAS MISSING. Everything else here reduces the
#    per-pixel score map to ONE NUMBER and then asks questions of that number:
#    does it rise on the figure, does it leak onto an unseen figure, does it
#    fall off with shape distance. Session 20260727T115113 answered the last of
#    those over 1,152 measurements and the answer was exactly nothing —
#    grade_p median 0.49, 3.8% under 0.05, which IS the null distribution.
#
#    A scalar cannot carry a shape. If the model has learned the figure, the
#    evidence is in the MAP, and nobody was reading the map.
#
#    WHAT IT ASKS. Inside the figure's own extent — and ONLY inside it — do the
#    stroke pixels outscore the empty pixels? Restricting to the extent is the
#    whole point, because it removes the easy half of the problem. Separating
#    "the figure is over here" from "this is background" is localisation, and
#    every model in the run already does it (label +0.81 against void -0.90 at
#    10,000 examples). Separating stroke from hole INSIDE the figure's own
#    bounding region is re-formation, and it cannot be done by knowing where
#    the figure is. It can only be done by knowing what the figure LOOKS LIKE.
#
#    THE ENDPOINTS ARE PROVEN, NOT PROMISED. Two deterministic maps pass
#    through this exact code:
#      location_only_map  +1 across the whole extent  -> reform 0.00
#      reformed_map       +1 on the strokes only      -> reform 1.00
#    `calibration()` returns both on every row, the same discipline
#    zones.false_alarm_calibration already uses. If the floor ever drifts off
#    0.00 the measurement is broken and the row says so.
#
#    WHAT THE NUMBER MEANS
#      +1  the wireframe is reconstructed inside its own extent
#       0  the map marks WHERE the figure is and nothing about WHAT it is
#      -1  inverted: the holes score above the strokes
#
#    Reported as reform_excess = trained minus an untrained net of the same
#    architecture, because an untrained net is not at zero either — it responds
#    to whatever local contrast the strokes happen to carry.
#  User intention (Andrew, standing, via CLAUDE.md §2):
#    "The ideal end state is THE PICTURE RE-FORMING IN THE MASK. That is why
#    this project went per-pixel, and it MUST be tested for ... a map that
#    merely marks the truth's LOCATION scores 0.00 and deserves no credit."
#    Restored 2026-07-30 after the file was lost in the v8 rewrite.
# ============================================================================
from __future__ import annotations

import numpy as np

from spot.scene import LABEL
from spot.zones import auc

# A scene contributes only if its extent holds at least this many pixels of
# each kind. Below it the AUC is a coin flip dressed as a measurement. This is
# a presence gate, not a threshold on the result: a scene either can be read or
# is absent from the average, and `reform_scenes` reports how many were read.
MIN_PIXELS = 32


def extent(zones: np.ndarray) -> np.ndarray:
    """THE FIGURE'S OWN REGION — the smallest box that holds every stroke.

    This is the definition of "where the figure is", so it is exactly the
    information a location-only map has. Everything the measurement credits is
    therefore structure INSIDE the region rather than knowledge OF the region.

    Axis-aligned rather than a hull or a dilated silhouette on purpose: the box
    is the largest honest extent, so it is the hardest null. A tighter region
    would hand back some of the localisation credit this is built to remove.
    """
    z = np.asarray(zones)
    ys, xs = np.where(z == LABEL)
    m = np.zeros(z.shape, dtype=bool)
    if not len(ys):
        return m
    m[ys.min():ys.max() + 1, xs.min():xs.max() + 1] = True
    return m


def read(pmap: np.ndarray, zones: np.ndarray,
         limit: np.ndarray | None = None) -> dict | None:
    """Re-formation for a single scene, or None if the scene cannot be read.

    `limit` confines the reading to a region decided by the CALLER. It exists
    for registration: when the mask has been moved, the question must still be
    asked inside the extent of the scene that was actually rendered, not inside
    the extent of the hypothetical moved one. See `read_registered` for the
    control failure that forced it.
    """
    p = np.asarray(pmap, dtype=np.float64)
    z = np.asarray(zones)
    if p.shape != z.shape:                      # a map per channel, or a batch
        p = p.reshape(z.shape)
    box = extent(z)
    if limit is not None:
        box = box & np.asarray(limit, dtype=bool)
    if not box.any():
        return None
    stroke = box & (z == LABEL)
    hole = box & (z != LABEL)
    if stroke.sum() < MIN_PIXELS or hole.sum() < MIN_PIXELS:
        return None
    on, off = p[stroke], p[hole]
    # AUC RESCALED SO THE NULL IS ZERO, not 0.5. A number whose "nothing
    # happened" value is 0.5 has been misread on this project before; every
    # other headline here is already centred on its own control.
    ordered = 2.0 * (auc(on, off) - 0.5)
    # FIDELITY is the same question asked continuously instead of by rank: how
    # much of the score's variation inside the extent lines up with the actual
    # ink. AUC says the strokes win; r says by how much and how consistently.
    # Both are kept because they fail differently — a map with one bright
    # stroke and eleven dead ones scores well on r and poorly on AUC.
    a = p[box]
    b = (z[box] == LABEL).astype(np.float64)
    sa, sb = a.std(), b.std()
    fidelity = 0.0 if sa < 1e-12 or sb < 1e-12 else float(
        np.mean((a - a.mean()) * (b - b.mean())) / (sa * sb))
    return {
        "reform": float(ordered),
        "reform_fidelity": fidelity,
        "reform_coverage": float(stroke.sum()) / float(box.sum()),
    }


# ---------------------------------------------------------------------------
#  REGISTRATION — because a picture that re-formed IN THE WRONG PLACE is still
#  a picture that re-formed
#
#  THE FALSE NEGATIVE THIS CLOSES. `read` above compares the score map to the
#  stroke mask pixel for pixel. A wireframe reconstructed two pixels to the
#  left, or at 95% of the true size, puts its strokes on the mask's holes and
#  its holes on the mask's strokes — and scores near zero, or negative. That
#  reads as "the picture did not re-form" when the picture re-formed and was
#  merely misregistered, and it would be the single most expensive mistake
#  this measurement could make: reform is the end state the whole project is
#  aimed at, and a null on it would be believed.
#
#  Strokes are 2-4 px wide on a 384 px canvas. A displacement of one stroke
#  width is a rounding error in what the map is claiming; a displacement of ten
#  is a different claim. The search covers the first and not the second.
#
#  WHY REGISTRATION AND NOT A TOLERANCE BAND. The obvious alternative — count a
#  hit if the map lights up anywhere within tau of a true stroke — breaks the
#  endpoint that gives this measurement its meaning. Widening the target means
#  a PERFECT re-formation no longer fills it, so the exact map stops scoring
#  1.00 (it lands near 0.35 for tau equal to one stroke width). Registration
#  keeps both endpoints exactly where they are: a location-only map is constant
#  inside its extent, so it reads 0.00 at EVERY registration and its maximum is
#  still 0.00, and a perfect map still reads 1.00 at the identity.
#
#  THE MAXIMUM IS TAKEN OVER A SEARCH, SO IT IS BIASED UPWARD ON NOISE. That is
#  handled the way everything else here is handled: the untrained control runs
#  through this identical function, so the same upward bias is in the
#  subtrahend and `reform_registered_excess` is honest. The raw registered
#  number on its own is not, and must not be read alone.
#
#  THE CORRECTION IT NEEDED IS ITSELF A RESULT. `reform_shift_px` and
#  `reform_scale` are reported. A model whose picture only re-forms after a
#  systematic 8-pixel shift has learned something real and something wrong, and
#  that is worth knowing rather than quietly absorbing.
# ---------------------------------------------------------------------------

# How far the search looks, in stroke widths, and how finely. Two stroke widths
# is the boundary between "misregistered" and "a different claim"; a half-width
# step is finer than the thing being registered.
SEARCH_RADIUS_STROKES = 2.0
SEARCH_STEP_STROKES = 0.5

# Figure sizes the registration search may try, as multiples of the true size.
# A MODULE CONSTANT, NOT A CONFIG FIELD, and deliberately: cfg.sha256() names
# the run directory and identifies what a CELL IS — its scene, its model, its
# schedule. This changes only how the cell is MEASURED, so putting it in the
# config would orphan every checkpoint on disk the first time the measurement
# is refined. Same reasoning as motion.ANGLE_BASES.
#
# +-10% in 5% steps. Below that the mask barely moves against a 2-4 px stroke;
# above it the thing being registered is no longer the same picture at a
# slightly wrong size, it is a different claim about the figure.
SCALE_VARIANTS = (0.90, 0.95, 1.05, 1.10)


def shift_reach(stroke_px: float) -> int:
    """How far the search looks, in pixels, derived from the stroke width.

    Derived rather than fixed: the whole scale of "how far is too far" is set
    by how wide a stroke is, so a hardcoded pixel radius would mean something
    different at every stroke width the scene draws.
    """
    return max(1, int(round(float(stroke_px) * SEARCH_RADIUS_STROKES)))


def _windows(zones: np.ndarray):
    """The figure's box, and the stroke pattern inside it, computed once.

    THE SEARCH SLIDES THE WINDOW, IT DOES NOT MOVE THE MASK. Shifting a
    384x384 zone array a few hundred times allocates a few hundred 384x384
    arrays and recomputes the extent from scratch each time. Reading the score
    map through an offset window is the same comparison and costs a slice.
    """
    ys, xs = np.where(np.asarray(zones) == LABEL)
    if not len(ys):
        return None
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    stroke = (np.asarray(zones)[y0:y1, x0:x1] == LABEL)
    return y0, y1, x0, x1, stroke


def _align_at(p: np.ndarray, win, dy: int, dx: int, b_c: np.ndarray,
              b_norm: float, home=None) -> float:
    """Correlation of the score map with the stroke pattern at one offset.

    Correlation and not AUC, and that is a speed decision with a reason. The
    search tries a few hundred offsets per scene; AUC needs a sort each time,
    correlation needs one pass. The winner is then scored properly with `read`,
    so the reported number is still the AUC-based one — correlation only
    decides WHERE to look, and the two agree on ordering closely enough.
    """
    y0, y1, x0, x1, stroke = win
    h, w = p.shape
    if y0 + dy < 0 or x0 + dx < 0 or y1 + dy > h or x1 + dx > w:
        return -np.inf                     # the window left the canvas
    # CLIPPED TO THE SCENE'S OWN EXTENT. Reading outside it is what let the
    # location-only control climb to +0.20 — see `read_registered`. Clipping
    # rather than rejecting, because at scale 1.0 the window IS the extent and
    # rejecting any overlap would refuse every shift the search exists to try.
    if home is not None:
        hy0, hy1, hx0, hx1 = home
        ly0 = max(0, hy0 - (y0 + dy))
        lx0 = max(0, hx0 - (x0 + dx))
        ly1 = min(y1 - y0, hy1 - (y0 + dy))
        lx1 = min(x1 - x0, hx1 - (x0 + dx))
        if ly1 - ly0 < 2 or lx1 - lx0 < 2:
            return -np.inf                 # nothing of the extent is left
        a = p[y0 + dy + ly0:y0 + dy + ly1,
              x0 + dx + lx0:x0 + dx + lx1].ravel()
        b = stroke[ly0:ly1, lx0:lx1].astype(np.float64).ravel()
        b_c, b_norm = b - b.mean(), b.std()
    else:
        a = p[y0 + dy:y1 + dy, x0 + dx:x1 + dx].ravel()
    sa = a.std()
    if sa < 1e-12 or b_norm < 1e-12:
        return 0.0
    return float(np.dot(a - a.mean(), b_c) / (a.size * sa * b_norm))


def _best_offset(p: np.ndarray, zones: np.ndarray, reach: int, home=None):
    """Coarse-to-fine offset search. Returns (score, dy, dx) or None.

    COARSE THEN FINE, because a single-pixel grid over the full reach is most
    of the cost of this measurement and almost all of it is spent far from the
    answer. Step two over the whole reach, then step one in the immediate
    neighbourhood of the winner: 49 + 9 offsets instead of 169, and it still
    resolves a one-pixel displacement, which the coarse grid alone did not.
    """
    win = _windows(zones)
    if win is None:
        return None
    stroke = win[4]
    b = stroke.astype(np.float64).ravel()
    b_c = b - b.mean()
    b_norm = b.std()
    # THE IDENTITY IS SCORED FIRST AND TIES KEEP IT. Without this a flat or
    # constant map — every offset scoring identically — reports whichever
    # corner the loop happened to visit first, and `reform_shift_px` becomes a
    # number that looks like a measured displacement and is loop order.
    best = (_align_at(p, win, 0, 0, b_c, b_norm, home), 0, 0)
    for dy in range(-reach, reach + 1, 2):
        for dx in range(-reach, reach + 1, 2):
            s = _align_at(p, win, dy, dx, b_c, b_norm, home)
            if s > best[0]:
                best = (s, dy, dx)
    _s, cy, cx = best
    for dy in range(cy - 1, cy + 2):
        for dx in range(cx - 1, cx + 2):
            s = _align_at(p, win, dy, dx, b_c, b_norm, home)
            if s > best[0]:
                best = (s, dy, dx)
    return best


def read_registered(pmap: np.ndarray, zones: np.ndarray,
                    stroke_px: float = 3.0,
                    alternatives: list | None = None) -> dict | None:
    """The best re-formation over small shifts and supplied scale variants.

    `alternatives` is [(scale, zones), ...] — target masks RE-RENDERED at other
    figure sizes, never resampled. Resampling a wireframe mask would thin and
    alias the very strokes being measured; re-rendering asks the rasteriser for
    the figure at that size, which is what it does for every other scene in the
    experiment. Callers that cannot re-render pass nothing and get a
    shift-only search, which still covers the jitter case.
    """
    p = np.asarray(pmap, dtype=np.float64)
    z = np.asarray(zones)
    if p.shape != z.shape:
        p = p.reshape(z.shape)
    reach = shift_reach(stroke_px)
    # THE SCENE'S OWN EXTENT — the region every candidate is scored inside, and
    # the reason the registered floor is exact.
    #
    # THE CONTROL FAILURE THAT FORCED THIS. Without it the winner's region came
    # from the MOVED mask, which for a shifted or rescaled candidate is a
    # DIFFERENT set of pixels from the one the score map was constant over. A
    # location-only map is constant inside its own extent and -1 outside, so a
    # region straddling that boundary contains both values and an ordering
    # appears out of nothing. With 169 shifts x 5 scales = 845 candidates and a
    # maximum taken over all of them, one such region is always available:
    # measured on real scenes, `control_location_only_reform_registered` read
    # +0.2017 where it must read exactly 0.00.
    #
    # No unit test caught it. The synthetic fixture placed a small figure in the
    # middle of a clean canvas, where the moved boxes stayed inside the original
    # one; real scenes place the figure anywhere and re-render the scale
    # variants at their own geometry. It took an actual trained cell.
    home_mask = extent(z)
    hys, hxs = np.where(home_mask)
    if not len(hys):
        return None
    home = (int(hys.min()), int(hys.max()) + 1,
            int(hxs.min()), int(hxs.max()) + 1)
    best = None
    for scale, base in [(1.0, z)] + list(alternatives or []):
        base = np.asarray(base)
        if base.shape != z.shape or not (base == LABEL).any():
            continue
        got = _best_offset(p, base, reach, home)
        if got is None:
            continue
        if best is None or got[0] > best[0]:
            best = (got[0], float(scale), got[1], got[2], base)
    if best is None:
        return None
    _score, scale, dy, dx, base = best
    # SCORE THE WINNER PROPERLY: move the MASK once, now that we know where.
    #
    # The sign has to match `_align_at`, which slides the READING WINDOW over
    # the score map by +(dy, dx) — that is the mask landing at +(dy, dx). So
    # moved[v] = base[v - dy]. Writing it the other way round is silent: the
    # search still finds the true offset, and the reported number is then the
    # score at DOUBLE that offset, which is worse than not registering at all.
    # It read 0.450 for a 1-pixel displacement whose exact score was 0.724.
    moved = np.zeros_like(base)
    h, w = base.shape
    ys0, ys1 = max(0, dy), min(h, h + dy)
    xs0, xs1 = max(0, dx), min(w, w + dx)
    moved[ys0:ys1, xs0:xs1] = base[ys0 - dy:ys1 - dy, xs0 - dx:xs1 - dx]
    # Read inside the SCENE'S extent, not the moved mask's — same reason.
    got = read(p, moved, limit=home_mask)
    if got is None:
        return None
    return {
        "reform_registered": got["reform"],
        "reform_registered_fidelity": got["reform_fidelity"],
        "reform_shift_px": float(np.hypot(dy, dx)),
        "reform_scale": float(scale),
    }


def average_registered(scored: list, stroke_px: float = 3.0,
                       alternatives: list | None = None) -> dict:
    """Mean of the registered read over scenes.

    `alternatives`, when given, is one list of (scale, zones) PER SCENE, in the
    same order as `scored`.
    """
    alts = alternatives or [None] * len(scored)
    reads = []
    for (p, z), alt in zip(scored, alts):
        got = read_registered(p, z, stroke_px=stroke_px, alternatives=alt)
        if got is not None:
            reads.append(got)
    if not reads:
        return {"reform_registered": None, "reform_registered_fidelity": None,
                "reform_shift_px": None, "reform_scale": None}
    return {k: round(float(np.mean([r[k] for r in reads])), 4)
            for k in reads[0]}


def average(scored: list) -> dict:
    """Mean over scenes. `scored` is [(pmap, zones), ...] as train.py holds it.

    Scenes that cannot be read are DROPPED rather than scored 0.0 — a zero from
    an unreadable scene is a claim that the picture did not re-form, which is
    not what "there were not enough pixels to tell" means.
    """
    reads = [r for r in (read(p, z) for p, z in scored) if r is not None]
    if not reads:
        return {"reform": None, "reform_fidelity": None, "reform_scenes": 0}
    out = {k: round(float(np.mean([r[k] for r in reads])), 4)
           for k in reads[0]}
    out["reform_scenes"] = len(reads)
    return out


# ---------------------------------------------------------------------------
#  THE PROVEN ENDPOINTS
#
#  These are not tests that live in tests/. They run on every measured row, on
#  the same scenes the model was measured on, through the same functions. A
#  control that only runs in the suite proves the code was right on fixture
#  data; a control carried in the row proves it was right on THIS scene.
# ---------------------------------------------------------------------------

def location_only_map(zones: np.ndarray) -> np.ndarray:
    """The map that knows exactly WHERE and nothing about WHAT. Must read 0.00."""
    return np.where(extent(zones), 1.0, -1.0)


def reformed_map(zones: np.ndarray) -> np.ndarray:
    """The map that has re-formed the picture perfectly. Must read 1.00."""
    return np.where(np.asarray(zones) == LABEL, 1.0, -1.0)


def calibration(zones_list: list, stroke_px: float = 3.0) -> dict:
    """Both endpoints, measured on the real scenes, carried in the row.

    The registered floor is carried too, and it is the one that matters most.
    Registration takes a MAXIMUM over a search, which is exactly the shape of
    an operation that manufactures a positive result out of noise. If a
    location-only map — constant inside its own extent, and therefore carrying
    no information about the figure whatsoever — ever comes back above 0.00
    after that maximum, the search is inventing structure and every registered
    number in the row is void.
    """
    def through(maker, registered=False):
        pairs = [(maker(z), z) for z in zones_list]
        if registered:
            return average_registered(pairs, stroke_px=stroke_px).get(
                "reform_registered")
        return average(pairs).get("reform")

    return {
        "control_location_only_reform": through(location_only_map),
        "control_reformed_reform": through(reformed_map),
        "control_location_only_reform_registered": through(
            location_only_map, registered=True),
        "control_reformed_reform_registered": through(
            reformed_map, registered=True),
    }
