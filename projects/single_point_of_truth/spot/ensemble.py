# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/ensemble.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/ensemble.py
#  Used by   : deep.py (interleaved after a cell, like regrade), report.py,
#              tests/test_ensemble.py.
#  Uses      : numpy, torch (guarded); spot/{model,scene,reform,smear,
#              solids,device,config}.py.
#  Description:
#    ALL EIGHT MODELS LOOKING AT ONE SCENE AT THE SAME TIME.
#
#    EIGHT since 2026-08-02: the roster gained `circle` and `sphere`, the
#    project's first curved figures. The sphere is the one whose reading is
#    known in advance — its silhouette is identical under every rotation, so
#    the angle ruler must read exactly zero on it. Nothing else on the roster
#    can say what a broken angular measurement looks like.
#
#    Every measurement in this project so far asks ONE model about scenes. But
#    the design trains one model per figure, and Andrew's stated end state is an
#    ensemble of single-concept models forming a multi-concept map — same
#    concept one colour, background black. That map cannot be read from any
#    single cell, so nothing in the run has ever looked at it.
#
#    THE CHEAP DECISIVE QUESTION IT ASKS FIRST: DO THE MAPS DIFFER AT ALL?
#    If the cube model and the octahedron model produce near-identical maps on
#    the same scene, then what was learned is "a line is here" and nothing
#    figure-specific — and the ordering half of the premise is answered early
#    and negatively, without waiting for 100,000 examples. The v8 field study
#    already pointed this way: response tracked COLOUR (0.135) an order of
#    magnitude more than size, placement, orientation or width. `agreement` is
#    that suspicion made measurable.
#
#    WHAT IT MEASURES
#      agreement    mean pairwise correlation between the models' maps on one
#                   scene. 1.0 = they are one detector wearing eight names.
#      owner_share  on a scene containing figure X, the fraction of X's OWN
#                   stroke pixels where X's model outscores all five others.
#                   Chance is 1/M. This is the ordering question asked jointly:
#                   it needs no unseen shapes and no distance ruler, only the
#                   models disagreeing in the right direction.
#      margin       how far the winner wins by, on those pixels. A share won by
#                   a hair is not the same claim as one won outright.
#      combined     the joint map read through reform + smear, so it lands on
#                   the SAME scale as a single model. If one model is a four
#                   pixel glow and six together are a one pixel line, the
#                   concept is distributed and that is a finding.
#
#    TIES ARE COUNTED, NOT BROKEN. `argmax` returns the FIRST maximum, so six
#    identical models would hand every pixel to whichever figure the loop
#    happened to list first — a perfect owner_share of 1.00 for one figure and
#    0.00 for the rest, out of models that are indistinguishable. This project
#    has already shipped that exact bug once, in `zones.auc`, where a constant
#    map returned an arbitrary rank. So a pixel counts for the owner only on a
#    STRICT win, and the tied fraction is reported beside it.
#
#    THE UNTRAINED ENSEMBLE IS THE CONTROL, and it is not optional here. Fresh
#    nets of the same shape also produce a winner map, and it also looks
#    structured, because they all respond to local contrast. A picture of
#    coloured regions is more persuasive than any number in this project and
#    proves nothing on its own.
#  User intention (Andrew 2026-07-30): "We should also do test with combined
#    models." And 2026-07-24: an ensemble of single-concept models producing a
#    multi-colour concept map, background black.
# ============================================================================
from __future__ import annotations

import dataclasses
from pathlib import Path

import numpy as np

from spot import model as spot_model
from spot import reform as reform_mod
from spot import scene as scene_mod
from spot import smear as smear_mod
# THE ROSTER, AT MODULE LEVEL, because CONCEPT_RGB is sized from it. Every
# other use in this file imports it inside a function; this one cannot.
from spot import solids
from spot.config import SpotConfig


def _current_sha(st) -> bool:
    """Does this snapshot belong to the CONFIG THAT IS RUNNING NOW?

    NOTHING STALE MAY POSE AS LIVE, and this was the one place the rule was not
    applied. Cell directories are sha-tagged, but they ALL sit in one `deep/`
    folder and this scans `deep/*` — so after a config change the previous
    run's checkpoints are still on disk, still loadable, still the deepest
    thing in their directory, and were being read straight into the CONCEPT and
    PICTURES tabs.

    The symptom is exactly what a person sees and no test would: the roster
    changed to eight figures and the tabs kept drawing the old six, because the
    models being drawn WERE the old six. The data was reset; the checkpoints
    could not be, and nothing refused them.

    THE COMPARISON REBUILDS THE CELL'S OWN CONFIG. Every cell carries its own
    `n_nodes` and `batch_size`, so its sha is NOT the default config's — a naive
    `== SpotConfig().sha256()` would have refused every width except n1 and left
    the tabs empty for the rest of the grid. Caught by
    `test_node_widths_are_not_mixed`, which is exactly the case it breaks.
    """
    want = str(st.get("config_sha256") or "")
    if not want:
        return False
    cell = dataclasses.replace(SpotConfig(),
                               n_nodes=int(st.get("n_nodes", 1)),
                               batch_size=int(st.get("batch_size", 1)))
    return want == cell.sha256()


def _dev(device):
    """Resolve a device, PROVEN by a real kernel. `None` means "the right one".

    THE DEFAULT USED TO BE THE STRING "cpu" IN TEN SIGNATURES. Any caller that
    forgot to pass a device got the CPU silently — on a project whose standing
    rule is that the GPU is the compute target and the CPU is a last resort, and
    whose only symptom of a bad build has twice been slowness rather than an
    error. A default of None resolves through spot/device.py, so forgetting now
    gets the right answer instead of the quiet wrong one.
    """
    if device:
        return device
    from spot import device as device_mod
    return device_mod.resolve()


def maps(nets, canvas: np.ndarray, device=None) -> np.ndarray:
    """Every model's per-pixel map for ONE canvas, as [M, H, W].

    One forward pass per model on one image. The whole study is six of those,
    which is why this can run interleaved after a cell without being felt.
    """
    import torch
    device = _dev(device)
    x = torch.from_numpy(np.asarray(canvas, dtype=np.float32)[None])
    out = []
    with torch.inference_mode():
        for net in nets:
            m = net.pixel_map(x.to(device))[0]
            out.append(m.detach().cpu().numpy().astype(np.float64))
    return np.stack(out, axis=0)


def agreement(ms: np.ndarray) -> dict:
    """How alike the models' maps are. 1.0 means they are one detector.

    Correlation and not overlap of thresholded regions, because a threshold
    would import a decision about what counts as a response, and the whole
    difficulty in this project has been numbers whose middle is unlabelled.
    """
    m = np.asarray(ms).reshape(len(ms), -1)
    m = m - m.mean(axis=1, keepdims=True)
    sd = m.std(axis=1)
    ok = sd > 1e-12
    if ok.sum() < 2:
        # A FLAT MAP HAS NO CORRELATION WITH ANYTHING, and this is the case the
        # IDEAL RESULT produces — which is easy to get backwards. A perfect
        # ensemble does not give six maps with low mutual correlation; it gives
        # ONE map and five silences, because a model that has really learned the
        # octahedron has nothing to say about a scene containing only a cube.
        # Returning 0.0 here would put that outcome and pure noise on the same
        # number. `agreement` and `flat_maps` are read together or not at all.
        return {"agreement": None, "agreement_pairs": 0,
                "flat_maps": int((~ok).sum())}
    m, sd = m[ok], sd[ok]
    c = (m @ m.T) / (m.shape[1] * np.outer(sd, sd))
    iu = np.triu_indices(len(m), k=1)
    return {"agreement": round(float(c[iu].mean()), 4),
            "agreement_min": round(float(c[iu].min()), 4),
            "agreement_max": round(float(c[iu].max()), 4),
            "agreement_pairs": int(len(iu[0])),
            "flat_maps": int((~ok).sum())}


def winner(ms: np.ndarray):
    """(index of the strictly winning model per pixel, margin, tied mask).

    Index is -1 where the top score is shared, and the margin there is 0. See
    the header: a tie handed to the lowest index is a result manufactured out
    of loop order.
    """
    a = np.asarray(ms)
    if len(a) == 1:
        # ONE MODEL HAS NOTHING TO WIN AGAINST. Its "margin" is its own score,
        # and nothing is ever tied. This is not a degenerate case to guard — it
        # is the single-model panel on the PICTURES tab, which is exactly the
        # comparison that makes the combined maps readable.
        return (np.zeros(a[0].shape, dtype=int), a[0].copy(),
                np.zeros(a[0].shape, dtype=bool))
    order = np.sort(a, axis=0)
    top, second = order[-1], order[-2]
    tied = np.isclose(top, second, rtol=0.0, atol=1e-9)
    idx = np.argmax(a, axis=0)
    idx = np.where(tied, -1, idx)
    return idx, np.where(tied, 0.0, top - second), tied


def attribution(ms: np.ndarray, zones: np.ndarray, owner: int) -> dict:
    """Does the figure's OWN model win the figure's own strokes?

    Read on the stroke footprint only. Reading it over the whole extent box
    would mix in the holes, where there is nothing for any model to be right
    about and every model is guessing — the same reasoning that put `reform`
    inside the extent instead of over the canvas.
    """
    idx, margin, tied = winner(ms)
    stroke = np.asarray(zones) == scene_mod.LABEL
    n = int(stroke.sum())
    if n == 0:
        return {"owner_share": None, "owner_margin": None, "tied_share": None,
                "chance": None, "stroke_px": 0}
    won = (idx[stroke] == int(owner))
    return {
        "owner_share": round(float(won.mean()), 4),
        # CHANCE IS CARRIED, NOT ASSUMED KNOWN. With six models a share of 0.17
        # is nothing and 0.9 is everything, and the reader should not have to
        # remember how many models were in the ensemble to tell which.
        "chance": round(1.0 / len(ms), 4),
        "owner_margin": round(float(margin[stroke][won].mean()), 4)
                        if won.any() else 0.0,
        "tied_share": round(float(tied[stroke].mean()), 4),
        "stroke_px": n,
    }


def combined_map(ms: np.ndarray, owner: int) -> np.ndarray:
    """The owner's evidence ABOVE the other models — the joint reading.

    Owner minus the best rival, not the mean or the max over all models. The
    mean answers "is there ink here", which every model already agrees on and
    which `finds` already measures. The difference answers "is this THIS
    figure's ink", which is the only thing an ensemble can say that one model
    cannot.
    """
    a = np.asarray(ms)
    rivals = np.delete(a, int(owner), axis=0)
    return a[int(owner)] - rivals.max(axis=0)


def study(nets, cfg: SpotConfig, figures: list, counters=(7, 19, 31),
          stream: str = "ensemble", device=None) -> dict:
    """The whole reading, over one scene per figure. `nets` matches `figures`.

    Each figure supplies a scene, all models read it, and the figure's own
    model is the owner for that scene. So every model is the owner exactly
    once and the result cannot be an artifact of which figure was chosen.
    """
    per, comb_pairs, own_pairs = [], [], []
    for owner, figure in enumerate(figures):
        for c in counters:
            canvas, zones = scene_mod.build(cfg, figure, c, stream)[:2]
            ms = maps(nets, canvas, device)
            row = {"figure": figure}
            row.update(agreement(ms))
            row.update(attribution(ms, zones, owner))
            per.append(row)
            comb_pairs.append((combined_map(ms, owner), zones))
            own_pairs.append((ms[owner], zones))

    def _mean(key):
        v = [r[key] for r in per if r.get(key) is not None]
        return round(float(np.mean(v)), 4) if v else None

    stroke_px = 0.5 * (float(getattr(cfg, "stroke_width_min", 2.0))
                       + float(getattr(cfg, "stroke_width_max", 4.0)))
    out = {"ensemble_models": len(nets), "ensemble_scenes": len(per),
           "ensemble_agreement": _mean("agreement"),
           "ensemble_agreement_max": _mean("agreement_max"),
           "ensemble_owner_share": _mean("owner_share"),
           "ensemble_owner_margin": _mean("owner_margin"),
           "ensemble_tied_share": _mean("tied_share"),
           "ensemble_chance": round(1.0 / max(1, len(nets)), 4),
           "per_figure": per}

    # THE JOINT MAP ON THE SAME SCALE AS A SINGLE MODEL. Both go through the
    # identical reform + smear path, so "six models together are sharper than
    # one" is a comparison of like with like rather than of two numbers that
    # merely have similar names.
    for tag, pairs in (("alone", own_pairs), ("combined", comb_pairs)):
        d = reform_mod.average(pairs)
        s = smear_mod.measure(d.get("reform"), d.get("reform_fidelity"),
                              [z for _p, z in pairs], stroke_px=stroke_px)
        out["ensemble_reform_" + tag] = d.get("reform")
        out["ensemble_smear_" + tag] = s.get("smear_stroke_widths")
    return out


# What the concept map is drawn at.
#
# 192, not 128. Andrew: "background scale more". The first version inlined every
# panel into a JSON payload, so size fought legibility and size won — 3.19 MB
# for six panels at 128 px, and the tab needed four times that many panels.
# WRITING PNGs INSTEAD REMOVES THE TRADE ENTIRELY: the same six panels are a few
# tens of kilobytes on disk, the index that names them is a couple of KB, and
# the GUI hands the files straight to Tk instead of parsing millions of numbers.
# So the panels got bigger and there are now four sections of them.
VIEW_PX = 192

# ONE COLOUR PER MODEL, DEFINED HERE AND NOWHERE ELSE. gui.py draws the legend
# from this list. Two copies of a palette is two things to change, and the
# legend disagreeing with the picture is worse than no legend.
#
# Chosen to stay apart at LOW BRIGHTNESS, because the margin dims them: hues
# that are distinct at full value become the same dark smudge at 0.2, and the
# whole point is telling which model claimed which pixel.
# GENERATED TO THE ROSTER'S LENGTH, NOT TYPED OUT. This has now gone stale
# twice for the same reason: it was six hand-picked colours when the roster grew
# to eight, so hypercube4 was drawn in segment's red and hypercube5 in
# triangle's blue; it was then eight when the roster grew to twenty-three, so
# fifteen figures — dodecahedron among them — were drawn in another figure's
# colour on the two tabs whose entire content is "which model claims this
# pixel". A hardcoded list cannot be right about a roster that changes, and the
# legend being a lie is exactly the failure a legend exists to prevent.
#
# So the palette is a FUNCTION OF THE ROSTER. Adding a figure cannot outgrow it.
# That is the project's adaptive rule applied literally: rather than raise the
# limit again, build the thing so the limit does not exist.
#
# HOW THE COLOURS ARE CHOSEN. Hue advances by the GOLDEN ANGLE, 137.508 degrees.
# Successive hues are then maximally far apart for every prefix length at once —
# any n of them are about as evenly spread around the circle as n colours can
# be, which is the property a fixed step of 360/n only has for that one n.
#
# Saturation and value cycle underneath it on periods of 3 and 2. Hue alone is
# not enough at twenty-three: the margin DIMS these colours, and hues that are
# distinct at full brightness collapse into the same dark smudge at 0.2. Two
# figures with near hues therefore differ in lightness as well, so they stay
# apart where it matters. Value never drops below 0.78 for the same reason.
_GOLDEN_ANGLE = 137.50776405003785


def _palette(n: int) -> tuple:
    """`n` colours that stay distinguishable when dimmed. See the note above."""
    import colorsys
    out = []
    for i in range(max(1, int(n))):
        h = ((i * _GOLDEN_ANGLE) % 360.0) / 360.0
        s = (0.85, 0.62, 1.00)[i % 3]
        v = (1.00, 0.82)[i % 2]
        r, g, b = colorsys.hsv_to_rgb(h, s, v)
        out.append((int(round(r * 255)), int(round(g * 255)),
                    int(round(b * 255))))
    return tuple(out)


CONCEPT_RGB = _palette(len(solids.TRAIN_FIGURES))

VIEW_DIRNAME = "ensemble_view"


def _thumb(a: np.ndarray, px: int = VIEW_PX):
    # CEIL, not floor. int(384/128) is 2, which leaves a 192-wide thumbnail —
    # half again the size asked for. Same arithmetic bug as photos.py had.
    s = max(1, -(-max(a.shape[-2:]) // int(px)))
    return a[..., ::s, ::s]


def concept_image(ms: np.ndarray, ids=None, px: int = None) -> np.ndarray:
    """The multi-concept map as RGB, ready to be written as a PNG.

    Colouring lives here rather than in the GUI now that the panels are files:
    whatever writes the pixels has to decide them. `CONCEPT_RGB` is still the
    single definition, and gui.py reads it for the legend.

    `ids` MAPS ROWS OF `ms` BACK TO THEIR MODEL'S GLOBAL INDEX, and it is what
    makes the subset panels readable. Without it a pair (cube, hypercube5) would
    be drawn in colours 0 and 1 — the segment and triangle colours — so the same
    model would change colour between panels and the legend would be a lie in
    every panel but the full one.
    """
    idx, margin = concept_layers(ms)
    idx = _thumb(idx, px or VIEW_PX)
    margin = _thumb(margin, px or VIEW_PX)
    out = np.zeros(idx.shape + (3,), dtype=np.float64)
    claimed = idx >= 0
    if claimed.any():
        cols = np.asarray(CONCEPT_RGB, dtype=np.float64)
        # ROWS OF `ms` -> THE MODEL'S OWN COLOUR. See the docstring: without
        # this a subset is drawn in the first N colours and the same model
        # changes colour between panels.
        gid = np.asarray(list(ids) if ids is not None else range(len(ms)))
        idx = np.where(claimed, gid[np.clip(idx, 0, len(gid) - 1)], -1)
        # A FLOOR ON BRIGHTNESS. A claimed pixel with a hair-thin margin is
        # still a claim, and at zero brightness it is indistinguishable from
        # the black background — which would quietly redraw "won narrowly" as
        # "nobody won".
        t = np.clip(margin[claimed], 0.0, 1.0)
        out[claimed] = cols[idx[claimed] % len(cols)] * np.maximum(0.18, t)[:, None]
    return out.astype(np.uint8)


def concept_layers(ms: np.ndarray, standardise: bool = True) -> tuple:
    """(winner index, margin) for drawing. Index -1 means DRAW NOTHING.

    THE BACKGROUND IS BLACK BY CONSTRUCTION, not by a display threshold. A
    pixel is only claimed when some model STRICTLY wins it AND that winner is
    actually responding — its own RAW score above zero. A model whose map says
    "not here" has not won anything by saying it less faintly than the others,
    and colouring that would fill the canvas with whichever model happens to be
    least negative on empty void. Same reasoning that keeps `reform` inside the
    figure's extent.

    AND THE RANKING IS ON EACH MODEL'S OWN SCALE, WHICH IS NOT COSMETIC.
    Measured on six untrained nets: their per-map standard deviations on one
    scene span 0.043 to 0.386, a factor of 8.9. Under a raw argmax ONE model
    claimed 51.3% of every claimed pixel — half the canvas coloured by output
    gain rather than by concept. Standardising each map against its own spread
    first drops that to 25.9%.

    THE SCORE IS DELIBERATELY NOT CHANGED. Over the same six scenes
    `owner_share` reads 0.1519 raw against 0.1477 standardised, both at the
    chance of 0.167: every model is owner exactly once, so the gain bias
    cancels in the average and the number was never affected. It is the PICTURE
    that was misleading, so it is the picture that is fixed — `winner()` stays
    raw and keeps its untrained control.
    """
    a = np.asarray(ms)
    rank = a
    if standardise:
        flat = a.reshape(len(a), -1)
        sd = np.maximum(1e-9, flat.std(axis=1, keepdims=True))
        rank = ((flat - flat.mean(axis=1, keepdims=True)) / sd).reshape(a.shape)
    idx, margin, _tied = winner(rank)
    # THE GATE IS ON THE RAW MAP, NEVER THE STANDARDISED ONE. Standardising a
    # model that is uniformly silent amplifies its noise until it competes;
    # requiring a genuine positive response first is what stops a dead model
    # from being handed pixels by its own rescaling.
    idx = np.where((idx >= 0) & (np.max(a, axis=0) > 0.0), idx, -1)
    return idx.astype(np.int16), np.where(idx >= 0, margin, 0.0)


def _view_scenes(cfg: SpotConfig, figures: list) -> list:
    """Every scene the CONCEPT tab shows, as (section, note, label, canvas).

    FOUR SECTIONS, because one was not enough to tell what the map means.
    Andrew asked for the trained figures, a TEST image, the real photographs,
    and the background varied — by surface period AND by void.

      TRAINED      one scene per figure, on bare void. Every model is the
                   owner exactly once, so the picture cannot be an artifact of
                   which figure was chosen.
      TEST         figures NO model has ever met, on a surface — one per
                   dimension plus the densest remaining, so the section spans
                   the ladder instead of showing three near-identical polygons.
                   This is the
                   false-alarm question asked visually: six single-concept
                   models splitting something none of them owns. If one claims
                   it confidently, it has learned "a line" and not its figure.
      BACKGROUND   the SAME unseen figure as the surface period sweeps 6 -> 48
                   px, then the same figure against different voids. v8 found
                   the shape ruler works on a coarse surface and INVERTS as the
                   period approaches stroke width, so this axis is where the
                   models are already known to change behaviour — and it
                   separates "responding to the figure" from "responding to
                   whatever is behind it".
      PHOTOGRAPHS  real images. No target mask, no score, never a result.
    """
    from spot import patterns, solids
    out = []
    for i, f in enumerate(figures):
        c, _z = scene_mod.build(cfg, f, 7 + i, "ensemble-view",
                                no_pattern=True)[:2]
        out.append(("TRAINED", "one scene per figure, on bare void", f, c))

    # SPREAD ACROSS THE LADDER, NOT THE FIRST THREE.
    #
    # `[:3]` took the head of ALL_FIGURES, which is polygon4, polygon5,
    # polygon6 — three low-complexity 2D polygons. The tetrahedron,
    # icosahedron, dodecahedron, cell24 and every higher-dimensional polytope
    # NEVER appeared on the tab, so "figures no model has met" was represented
    # by the three that look most alike. One per dimension present among the
    # unseen, which is the same spanning logic TRAIN_FIGURES uses.
    # UNSEEN NOW MEANS "NOT TRAINED", FULL STOP. The exclusion used to also
    # drop each figure's partner, because a partner was shown as a training
    # negative and calling it "no model has met this" would have been false.
    # There are no partners and no figure negatives — every negative is void —
    # so a figure the grid does not train is genuinely unmet.
    #
    # AND THE UNSEEN SET IS NOW THE PROBES. Every regular figure is trained —
    # TRAIN_FIGURES is ALL_FIGURES — so there is no ladder figure left that no
    # model has met, and this section came out EMPTY. The probes (uniform
    # prisms and antiprisms) were always the held-out set: never a positive,
    # never a negative, never in any batch. They are what "no model has been
    # trained on this" can honestly mean now.
    _met = set(figures)
    _unseen = [f for f in tuple(solids.ALL_FIGURES) + tuple(solids.PROBES)
               if f not in _met]
    unseen, _seen_d = [], set()
    for f in _unseen:
        d = solids.dimension(f)
        if d not in _seen_d:
            _seen_d.add(d)
            unseen.append(f)
    # then fill out with the most complex remaining, since edge count is the
    # other axis the ladder is built on and the top of it is where the
    # interesting failures have been
    rest = sorted((f for f in _unseen if f not in unseen),
                  key=lambda f: -solids.counts(f)["edges"])
    unseen = (unseen + rest)[:6]
    for i, f in enumerate(unseen):
        c, _z = scene_mod.test_scene(cfg, f, 900 + i, "ensemble-test")[:2]
        out.append(("TEST", "figures NO model has been trained on",
                    f + " (unseen)", c))

    # THE SWEEP USES ONE FIGURE so the only thing changing is the background.
    probe = unseen[0] if unseen else figures[0]
    for i, p in enumerate(patterns.SURFACE_PERIODS_PX):
        c, _z = scene_mod.test_scene(cfg, probe, 950 + i, "ensemble-period",
                                     period_px=float(p))[:2]
        out.append(("BACKGROUND — surface period",
                    f"the same unseen {probe} as the surface goes fine -> coarse",
                    f"period {float(p):.1f} px", c))
    # AND THE VOID, which is drawn per canvas from its own counter: different
    # counters mean different generator families, colour gains and mixes.
    for i in range(3):
        c, _z = scene_mod.build(cfg, probe, 980 + i, "ensemble-void",
                                no_pattern=True)[:2]
        out.append(("BACKGROUND — void",
                    "the same figure against different random voids",
                    f"void {i + 1}", c))
    return out


def _photo_scenes(cfg: SpotConfig) -> list:
    """The real photographs, if they can be read. Never a score."""
    from spot import photos
    ok, _why = photos.readable()
    if not ok:
        return []
    out = []
    for path in photos.available():
        try:
            x, _im = photos.load(path)
        except Exception:
            continue
        out.append(("PHOTOGRAPHS",
                    "real images - a look, never a measurement",
                    path.name, x[0]))
    return out


def write_view(nets, cfg: SpotConfig, figures: list, untrained, out_dir,
               device=None) -> dict:
    """Render every panel to PNG under `out_dir`; return the index.

    PNG AND NOT JSON. The panels are pictures; carrying them as millions of
    JSON numbers cost 3.19 MB for six of them and capped how big they could be
    drawn. As files they are a few tens of KB each, the GUI hands them straight
    to Tk, and the index that names them is small enough to re-read freely.

    THE UNTRAINED ENSEMBLE IS RENDERED FOR EVERY PANEL. Six fresh nets also
    carve a canvas into coloured regions — one of them has to win each pixel —
    and that picture looks exactly like a segmentation. It is the most
    persuasive thing in the window and the easiest place here to fool yourself.
    """
    from PIL import Image
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    # CLEARED FIRST. Panels are named by index, so a shorter run would leave
    # the tail of a longer one behind and the tab would show a mix of two
    # readings as if it were one. "Nothing stale may pose as live."
    for old in out_dir.glob("*.png"):
        try:
            old.unlink()
        except OSError:
            pass

    scenes = _view_scenes(cfg, figures) + _photo_scenes(cfg)
    sections: dict = {}
    for i, (section, note, label, canvas) in enumerate(scenes):
        ms = maps(nets, canvas, device)
        names = {}
        rgb = np.clip((_thumb(np.asarray(canvas)).transpose(1, 2, 0) + 1)
                      * 127.5, 0, 255).astype(np.uint8)
        for tag, arr in (("scene", rgb), ("concept", concept_image(ms))):
            n = f"{i:02d}_{tag}.png"
            Image.fromarray(arr).save(out_dir / n)
            names[tag] = n
        if untrained is not None:
            n = f"{i:02d}_control.png"
            Image.fromarray(concept_image(maps(untrained, canvas, device))
                            ).save(out_dir / n)
            names["control"] = n
        sections.setdefault(section, {"name": section, "note": note,
                                      "panels": []})["panels"].append(
            dict(label=label, **names))
    return {"sections": list(sections.values()), "figures": list(figures),
            "view_px": VIEW_PX, "dir": VIEW_DIRNAME,
            "panels_total": len(scenes)}


PHOTO_DIRNAME = "ensemble_photos"

# Subset panels are small because there are 22 of them per photograph; the
# all-six panel is the claim, so it gets the full size.
COMBO_PX = 128


# HOW MANY PAIRS ARE DRAWN PER PHOTOGRAPH.
#
# EVERY PAIR WAS FINE AT SIX MODELS AND IS NOT AT TWENTY-THREE. Pairs are
# O(M^2): at six that is 15 panels per photo, at twenty-three it is 253, so a
# refresh went from 110 PNGs to about 1,400 and the tab became a wall nobody
# reads. It is also what made the view too expensive to refresh often, which is
# the thing Andrew actually asked for.
#
# THE PAIRS THAT SURVIVE ARE THE CONTESTED ONES, chosen by measurement rather
# than by taking the first N. A pair panel exists to show a DECISION — two
# models over one region, coloured by which wins — and a pair that never
# contends the same pixels has no decision in it to look at. See
# `contested_pairs`.
MAX_PAIRS = 12


def contested_pairs(ms: np.ndarray, limit: int) -> list:
    """The `limit` model pairs that most CONTEND on this scene.

    Scored by how often the two are the top two responders on the same pixel
    and how close they are when they are: a pair that is never both near the
    top has no disagreement to show, and a pair that is near the top together
    but far apart in value is not really deciding anything either.

    MEASURED PER PHOTOGRAPH, not once globally, because which models contend is
    a property of what is in the picture — the pair that argues over a brick
    wall is not the pair that argues over a locomotive.
    """
    M = len(ms)
    if M <= 2:
        return [tuple(range(M))] if M == 2 else []
    flat = ms.reshape(M, -1)
    order = np.argsort(-flat, axis=0)          # who responds most, per pixel
    top, second = order[0], order[1]
    gap = np.abs(np.take_along_axis(flat, top[None], 0)[0]
                 - np.take_along_axis(flat, second[None], 0)[0])
    # closeness in [0,1]: 1 when the two are indistinguishable on that pixel
    close = 1.0 / (1.0 + gap)
    score = {}
    for a, b, w in zip(top, second, close):
        k = (int(a), int(b)) if a < b else (int(b), int(a))
        score[k] = score.get(k, 0.0) + float(w)
    best = sorted(score, key=lambda k: -score[k])[:max(0, int(limit))]
    return [tuple(k) for k in best]


def write_photo_combos(nets, figures: list, untrained, out_dir,
                       device=None) -> dict:
    """THE MODELS ALONE, THE MOST CONTESTED PAIRS, AND ALL OF THEM TOGETHER.

    Per photo: each model ALONE, up to MAX_PAIRS contested pairs, and ALL — so
    the panel count grows with the roster instead of with its square. Each map
    is drawn beside its untrained control.

    WHY PAIRS ARE THE INTERESTING ONES. The all-models map shows the outcome; a
    pair shows the *decision*. Two models over one region, coloured by which
    wins, is the only view where "these two concepts disagree HERE" is legible.
    In the full map the same disagreement is buried under every competitor.

    EVERY PANEL COMES FROM ONE FORWARD PASS PER MODEL. The models are run once
    per photograph and every panel is a different reduction of those same
    arrays, so the panel count costs drawing time, not compute — which is why
    bounding it (MAX_PAIRS) is what made the view cheap enough to refresh
    while the run is going.

    NOTHING HERE IS SCORED, and nothing can be: a photograph has no target mask.
    `spot/photos.py` argues this at length and it applies with more force to a
    tab carrying 110 pictures.
    """
    from itertools import combinations
    from PIL import Image
    from spot import photos

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.png"):
        try:
            old.unlink()
        except OSError:
            pass

    ok, why = photos.readable()
    if not ok:
        return {"photos": [], "note": why}
    shots = photos.available()
    if not shots:
        return {"photos": [], "note": "no images in photos/"}

    out = []
    for pi, path in enumerate(shots):
        try:
            x, _im = photos.load(path)
        except Exception:
            continue
        ms = maps(nets, x[0], device)
        us = maps(untrained, x[0], device) if untrained is not None else None
        subsets = ([(i,) for i in range(len(nets))]
                   + contested_pairs(ms, MAX_PAIRS)
                   + [tuple(range(len(nets)))])
        thumb = f"p{pi}_photo.png"
        Image.fromarray(
            np.clip((_thumb(np.asarray(x[0]), VIEW_PX).transpose(1, 2, 0) + 1)
                    * 127.5, 0, 255).astype(np.uint8)).save(out_dir / thumb)
        groups = {"single": [], "pair": [], "all": []}
        for sub in subsets:
            kind = ("single" if len(sub) == 1
                    else "all" if len(sub) == len(nets) else "pair")
            px = VIEW_PX if kind == "all" else COMBO_PX
            tag = "-".join(str(i) for i in sub)
            names = {"label": " + ".join(figures[i] for i in sub),
                     "ids": list(sub)}
            n = f"p{pi}_{kind}_{tag}.png"
            Image.fromarray(concept_image(ms[list(sub)], ids=sub, px=px)
                            ).save(out_dir / n)
            names["map"] = n
            if us is not None:
                c = f"p{pi}_{kind}_{tag}_ctl.png"
                Image.fromarray(concept_image(us[list(sub)], ids=sub, px=px)
                                ).save(out_dir / c)
                names["control"] = c
            groups[kind].append(names)
        out.append({"name": path.name, "photo": thumb, **groups})
    return {"photos": out, "figures": list(figures), "dir": PHOTO_DIRNAME,
            "view_px": VIEW_PX, "combo_px": COMBO_PX,
            "panels_total": len(out) * len(subsets)}


# Fewer models than this and there is no ensemble to look at — one model
# against itself is the single-cell view, which every other tab already shows.
MIN_MODELS = 2


def latest_set(deep_dir=None, device=None):
    """The deepest snapshot of each figure that shares an architecture.

    Returns (nets, figures, cfg, meta) or None when fewer than `MIN_MODELS`
    exist. `meta` names the step each model came from, which figures are
    missing, and whether the depths are mixed.

    IT SHOWS WHAT EXISTS RATHER THAN WAITING FOR A PERFECT SET. The first
    version of this demanded all six figures at one exact rung. That is the
    right set to MEASURE and the wrong rule for a PICTURE: a cell that stops
    short on time never writes that rung, and one missing figure meant the
    panel stayed blank with nothing to look at and no way to tell whether the
    feature was broken or merely early. Andrew asked twice to see the combined
    models. A view that can only appear under ideal conditions is a view that
    does not exist.

    MIXED DEPTHS ARE SHOWN AND FLAGGED, NOT SILENTLY AVERAGED. An ensemble
    built from a cube at 100,000 examples and an octahedron at 147 measures the
    difference in DEPTH and would read as a difference in CONCEPT. That is a
    real hazard, so `mixed_depth` travels with the payload and the panel says
    so — but it is a caption on a picture, not a reason to withhold it.

    IT IS A READ, AND IT NEVER BLOCKS THE RUN. Same contract as regrade.
    """
    import torch
    from spot import paths
    from spot.solids import TRAIN_FIGURES
    device = _dev(device)

    deep = deep_dir if deep_dir is not None else paths.deep_dir(create=False)
    if not deep or not deep.exists():
        return None
    groups: dict = {}
    for cell in sorted(deep.glob("*")):
        snaps = sorted((cell / "models").glob("step_*.pt")) \
            if (cell / "models").is_dir() else []
        if not snaps:
            continue
        # ONE LOAD PER CELL, THE DEEPEST. Loading every rung of every cell to
        # find the newest would read hundreds of files to use six.
        try:
            st = torch.load(snaps[-1], map_location=device, weights_only=False)
        except Exception:
            continue
        truth = st.get("truth")
        if truth not in TRAIN_FIGURES:
            continue
        if not _current_sha(st):
            continue
        # THE SEED IS PART OF THE KEY. Two replicates of the same figure are
        # different models of the same concept; merging them would put one
        # figure in twice and read `owner_share` against the wrong chance.
        key = (int(st.get("n_nodes", 1)), int(st.get("seed_index", 0)))
        prev = groups.setdefault(key, {}).get(truth)
        if prev is None or int(st.get("step", 0)) > int(prev.get("step", 0)):
            groups[key][truth] = st
    if not groups:
        return None

    return _build_group(groups, TRAIN_FIGURES, cfg_seed_key=None,
                        device=device)


def all_sets(deep_dir=None, device=None) -> list:
    """EVERY complete replicate group, not just one. See `latest_set`.

    THE REASON THIS EXISTS. `GRID_SEEDS` is 4, so four complete ensembles sit
    on disk at each node width, and reading one of them makes `owner_share` a
    number with no spread — a single model reported as a result. That is the
    precise shape that invalidated all 1,167 v8 rows: an axis that looked like
    a replicate and was not (CLAUDE.md §3, "One model is never a result").
    Reading one group was faster and wrong.
    """
    import torch
    from spot import paths
    from spot.solids import TRAIN_FIGURES
    device = _dev(device)

    deep = deep_dir if deep_dir is not None else paths.deep_dir(create=False)
    if not deep or not deep.exists():
        return []
    groups: dict = {}
    for cell in sorted(deep.glob("*")):
        snaps = sorted((cell / "models").glob("step_*.pt")) \
            if (cell / "models").is_dir() else []
        if not snaps:
            continue
        try:
            st = torch.load(snaps[-1], map_location=device, weights_only=False)
        except Exception:
            continue
        if st.get("truth") not in TRAIN_FIGURES:
            continue
        if not _current_sha(st):
            continue
        key = (int(st.get("n_nodes", 1)), int(st.get("seed_index", 0)))
        prev = groups.setdefault(key, {}).get(st["truth"])
        if prev is None or int(st.get("step", 0)) > int(prev.get("step", 0)):
            groups[key][st["truth"]] = st
    if not groups:
        return []
    # ONE NODE WIDTH AT A TIME. Replicates of one architecture are the same die
    # rolled again; two architectures are two different claims, and pooling
    # their spread would report an architecture difference as replicate noise.
    best_width = max(
        {k[0] for k in groups},
        key=lambda n: (max(len(v) for k, v in groups.items() if k[0] == n),
                       n))
    out = []
    for key in sorted(k for k in groups if k[0] == best_width):
        got = _build_group({key: groups[key]}, TRAIN_FIGURES, None, device)
        if got is not None:
            out.append(got)
    return out


def _build_group(groups: dict, TRAIN_FIGURES, cfg_seed_key, device: str):
    """Turn the fullest group in `groups` into (nets, figures, cfg, meta)."""
    if not groups:
        return None
    # THE FULLEST GROUP WINS, AND THE DEEPEST BREAKS THE TIE. Most figures
    # first because a six-model map is the thing being asked for; depth second
    # so that once several groups are complete the picture keeps advancing.
    key, found = max(groups.items(),
                     key=lambda kv: (len(kv[1]),
                                     min(int(s.get("step", 0))
                                         for s in kv[1].values())))
    figures = [f for f in TRAIN_FIGURES if f in found]
    if len(figures) < MIN_MODELS:
        return None
    cfg = dataclasses.replace(SpotConfig(), n_nodes=key[0])
    nets, steps = [], {}
    for f in figures:
        net = spot_model.build(cfg).to(device)
        net.load_state_dict(found[f]["state"])
        net.eval()
        nets.append(net)
        steps[f] = int(found[f].get("step", 0))
    return nets, figures, cfg, {
        "n_nodes": key[0], "seed_index": key[1],
        "step": min(steps.values()),
        "steps": steps,
        "missing": [f for f in TRAIN_FIGURES if f not in found],
        "mixed_depth": len(set(steps.values())) > 1,
    }


# Scenes per figure behind `owner_share`. Four, not two: with six figures that
# is 24 scenes rather than 12, and the untrained control is now computed ONCE
# per node width instead of once per replicate, which pays for the widening.
STUDY_COUNTERS = (7, 19, 31, 43)


def read_latest(deep_dir=None, device=None) -> dict | None:
    """The combined-model reading, ACROSS EVERY REPLICATE, with its spread.

    ONE ENSEMBLE IS NOT A RESULT. Four complete ensembles sit on disk at each
    node width and reading one made `owner_share` a number with no error bar —
    the same shape that invalidated 1,167 v8 rows. Every group is read and the
    headline carries a spread across seeds.

    THE UNTRAINED CONTROL IS BUILT ONCE PER NODE WIDTH AND SHARED. It depends
    only on the architecture, so recomputing it per replicate would quadruple
    the cost to get four copies of one number — and would then look like four
    independent controls, which it is not.
    """
    import statistics
    sets = all_sets(deep_dir=deep_dir, device=device)
    if not sets:
        return None
    _n0, _f0, cfg0, _m0 = sets[0]
    base_nets = untrained_like(cfg0, len(sets[0][0]), device)
    base = study(base_nets, cfg0, sets[0][1], counters=STUDY_COUNTERS,
                 device=device)

    per, metas = [], []
    for nets, figures, cfg, meta in sets:
        s = study(nets, cfg, figures, counters=STUDY_COUNTERS, device=device)
        s.pop("per_figure", None)
        per.append(s)
        metas.append(meta)

    out = dict(metas[0])
    out["ensemble_seeds"] = len(per)
    # EVERY REPLICATE'S OWN VALUE TRAVELS WITH THE MEAN. The rule this is
    # fixing is not "compute a spread", it is "never average away the
    # individual model" — a mean plus an sd still hides which seed did what.
    out["per_seed"] = [{"seed_index": m.get("seed_index"),
                        "step": m.get("step"),
                        "owner_share": s.get("ensemble_owner_share"),
                        "agreement": s.get("ensemble_agreement")}
                       for s, m in zip(per, metas)]
    for k in ("ensemble_agreement", "ensemble_owner_share",
              "ensemble_owner_margin", "ensemble_tied_share",
              "ensemble_reform_alone", "ensemble_reform_combined",
              "ensemble_smear_alone", "ensemble_smear_combined"):
        vals = [s[k] for s in per if s.get(k) is not None]
        if not vals:
            out[k] = None
            continue
        out[k] = round(float(statistics.fmean(vals)), 4)
        # A SINGLE DRAW HAS NO SPREAD, so it reports None rather than 0.00 —
        # printing 0.00 would claim a precision never measured, which is the
        # claim the v8 tables made 96 times over.
        out[k + "_sd"] = (round(float(statistics.stdev(vals)), 4)
                          if len(vals) > 1 else None)
        b = base.get(k)
        out[k + "_untrained"] = b
        if b is not None:
            out[k + "_excess"] = round(float(out[k]) - float(b), 4)
    out["ensemble_chance"] = per[0].get("ensemble_chance")
    return out


def refresh_view(device=None, deep_dir=None) -> bool:
    """Rebuild the CONCEPT panels and their index from what is on disk, now.

    CALLED AT STARTUP so the picture is there when the window opens, instead of
    only after a pass boundary. Andrew asked to see the combined models twice;
    a view that exists but cannot be reached until the run reaches a particular
    point has not been delivered.

    THE PANELS ARE WRITTEN BEFORE THE INDEX, and the index is replaced
    atomically. The GUI keys entirely off the index, so a half-written set of
    PNGs is never pointed at — the tab shows the previous complete reading
    until this one is whole.
    """
    import json
    import os
    from spot import paths
    got = latest_set(deep_dir=deep_dir, device=device)
    if got is None:
        return False
    nets, figures, cfg, meta = got
    run = paths.resolve_run_dir()
    v = write_view(nets, cfg, figures,
                   untrained_like(cfg, len(nets), device),
                   run / VIEW_DIRNAME, device=device)
    v.update({k: meta[k] for k in
              ("steps", "missing", "mixed_depth", "n_nodes", "seed_index",
               "step") if k in meta})
    # THE NUMBERS THAT BELONG ON THE PICTURE come from the cheap study over the
    # trained figures only — owner_share against its own chance. Run here rather
    # than reused from a row so the caption can never describe a different set
    # of models from the one drawn beneath it.
    try:
        s = study(nets, cfg, figures, counters=(7,), device=device)
        v["owner_share"] = s.get("ensemble_owner_share")
        v["chance"] = s.get("ensemble_chance")
        v["agreement"] = s.get("ensemble_agreement")
    except Exception:
        pass
    # THE CONFIG SHA TRAVELS WITH THE PICTURE. Andrew, three times: the tabs
    # kept showing the previous system. Retiring the files is the fix; this is
    # the second line, so that a payload which survives by any route — a copy,
    # a restore, a path this code does not know about — cannot be DRAWN as if
    # it belonged to this run. gui._view_is_current refuses it.
    v["config_sha"] = cfg.sha256()
    p = run / "ensemble_viz.json"
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(v), encoding="utf-8")
    os.replace(tmp, p)

    # AND THE PICTURES TAB — every combination of the models on every
    # photograph. Its own index, written after its own panels and replaced
    # atomically for the same reason: the GUI keys off the index, so a
    # half-written set is never pointed at.
    try:
        pv = write_photo_combos(nets, figures,
                                untrained_like(cfg, len(nets), device),
                                run / PHOTO_DIRNAME, device=device)
        pv.update({k: meta[k] for k in ("step", "n_nodes", "seed_index")
                   if k in meta})
        pv["config_sha"] = cfg.sha256()
        q = run / "ensemble_photos.json"
        t2 = q.with_suffix(".tmp")
        t2.write_text(json.dumps(pv), encoding="utf-8")
        os.replace(t2, q)
    except Exception:
        # A view must never be a reason for a run to stop.
        pass
    return True


def untrained_like(cfg: SpotConfig, n: int, device=None) -> list:
    """`n` fresh nets of the same shape — the control the study is read against.

    Different seeds, or this measures one net against itself and `agreement`
    comes back at exactly 1.0 for a reason that has nothing to do with training.
    """
    device = _dev(device)
    return [spot_model.build(
        dataclasses.replace(cfg, seed=int(cfg.seed) + 977 * (i + 1))).to(device)
        for i in range(int(n))]
