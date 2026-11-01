# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/solids.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/solids.py
#  Used by   : scene.py (both zones), patterns.py, train.py, deep.py, gui.py,
#              tests.
#  Uses      : numpy; spot/determinism.py (counter_rng).
#  Description:
#    THE TRAINING TARGET IS NOW GENERATED, NOT FETCHED.
#
#    Five platonic solids, projected to 2D and drawn as an OUTLINE. The pixels
#    of that outline are the positive; nothing else is. No download, no
#    dataset, no crop, no silhouette to repair, and no resolution to lose —
#    every figure is rasterised at the canvas's own resolution, so "do not
#    shrink them in the slightest" is satisfied by construction rather than by
#    a setting somebody has to remember.
#
#    WHY THIS IS THE RIGHT INSTRUMENT. Complexity stops being a thing I judge
#    and becomes a thing that is counted:
#
#        solid          vertices   edges   faces
#        tetrahedron        4        6       4
#        octahedron         6       12       8
#        cube               8       12       6
#        icosahedron       12       30      20
#        dodecahedron      20       30      12
#
#    Two exact ladders (6 -> 12 -> 30 edges, 4 -> 20 vertices) and two pairs
#    that share an edge count while differing in vertex count, which separates
#    "how much line is there" from "how is the line arranged". Nothing about a
#    result can be blamed on which pictures happened to be selected, because
#    nothing was selected.
#
#    FULL WIREFRAME, EVERY EDGE, NO HIDDEN-LINE REMOVAL. Occluding the back
#    edges would make the visible edge count depend on orientation, and the
#    whole point of this instrument is that the complexity of a figure is a
#    constant known before the run starts. A wireframe cube is 12 edges at
#    every angle. A hidden-line cube is 9, or 6, depending.
#
#    ORTHOGRAPHIC, NOT PERSPECTIVE, for the same reason: perspective makes the
#    projected size depend on depth, so the figure's extent would wander with
#    orientation and "how big is it" would leak into the measurement.
#
#    THE MASK IS EXACTLY THE PIXELS THAT WERE DRAWN. `draw` returns the stroke
#    mask it used, and the caller paints precisely those pixels. There is no
#    anti-aliased skirt where a pixel is 40% line and the target has to guess,
#    because a soft edge is a gradient and a gradient is a cue.
#  User intention (Andrew 2026-07-26):
#    "For the training target we are going to use a outline of a platonic solid
#    against the background to where the pixels of the solid outline are the
#    positive ... This will give us known points of complexity ... This way
#    there will be no way that the outside factors of selection of data can
#    change the result."
# ============================================================================
from __future__ import annotations

import numpy as np

# The order is the EDGE-COUNT LADDER, so replica index maps straight onto
# complexity and a report sorted by name is also sorted by how hard the figure
# is. Ties (12 and 12, 30 and 30) are deliberate — see the header.
SOLIDS = ("tetrahedron", "octahedron", "cube", "icosahedron", "dodecahedron")

# THE FLOOR OF THE LADDER. Two figures BELOW the tetrahedron, so complexity has
# a measured bottom rather than starting wherever the platonic solids happen to
# begin (Andrew 2026-07-26: "we can have a shape to start with that we can
# measure its complexity as well. This will give us two sharp splits.").
#
# THE SPLITS THIS CREATES:
#   split 1   primitive (1 or 3 edges) against solid (6 to 30 edges)
#   split 2   within the solids, 6 -> 12 -> 30 edges
#
# THE SEGMENT IS THE FLOOR, NOT A PROMISED MODEL BEHAVIOUR. It is a single
# straight stroke, the simplest drawable primitive. Training still includes
# negative figures and patterns, so claiming in advance that the learned model
# must be a generic edge detector was false: those negatives explicitly reward
# specificity. The false-alarm equation is instead bracketed by deterministic
# known maps at 0 (identity-specific) and 1 (generic edge); see zones.py.
# HOW MANY SEGMENTS MAKE A CIRCLE. 64 is above the point where the raster
# stops showing corners at any size this scene draws: the largest figure is the
# 384 px canvas, where a 64-gon's chord is ~19 px of arc rendered through a
# 1-4 px stroke. A DECLARED number, like the surface periods — nothing about a
# circle should be an accident of how finely it happened to be tessellated.
CIRCLE_SEGMENTS = 64

PRIMITIVES = ("segment", "triangle")

# CURVED FIGURES. Every other figure on the ladder is a polytope, so the whole
# study has only ever asked about straight edges meeting at vertices.
#
#   circle   the 2D curved figure: no vertices to speak of, constant curvature,
#            and NO ORIENTATION. It is the same picture at every rotation.
#   sphere   the 3D one. A sphere projects orthographically to its silhouette
#            circle from EVERY direction, so it too is rotation-invariant.
#
# WHY THEY EARN THEIR PLACE: the angle ruler has never had a null. Every figure
# it has been read on does change under rotation, so a reading of zero could
# mean "no ordering" or "the measurement is broken" and nothing distinguishes
# them. On these two the correct answer is EXACTLY zero, by geometry.
CURVED = ("circle", "sphere")

# ---------------------------------------------------------------------------
#  THE DIMENSIONAL LADDER
#
#  Andrew 2026-07-26: "We also have the ability to have platonic shapes form
#  higher dimensions and lets keep the shapes in 2d equlateral."
#
#  This is the cleanest complexity axis available anywhere in the experiment,
#  because the mathematics hands it to us exact and finite:
#
#      dimension    how many regular convex polytopes exist
#          2        infinitely many (every regular polygon)
#          3        exactly 5   (the platonic solids)
#          4        exactly 6
#          5+       exactly 3, forever
#
#  From five dimensions up the only survivors are the SIMPLEX, the HYPERCUBE
#  and the CROSS-POLYTOPE, and all three are defined by formula in any
#  dimension. So the ladder extends as far as we like without a single
#  hand-typed vertex table — which matters, because a mistyped table would
#  silently redefine the complexity every result is measured against.
#
#      family        vertices      edges
#      polygon(n)       n            n
#      simplex(d)      d+1        d(d+1)/2
#      hypercube(d)    2^d        d * 2^(d-1)
#      cross(d)        2d          2d(d-1)
#
#  At d=3 those three ARE the tetrahedron, cube and octahedron, so the platonic
#  names are kept for that rung and the family names start at d=4.
#
#  2D SHAPES ARE REGULAR — equilateral and equiangular. A regular polygon is
#  the 2D member of this same family, so keeping them regular is not a
#  stylistic choice, it is what makes them belong on the ladder at all.
#
#  NOT INCLUDED: the 120-cell and 600-cell, the two remaining 4D polytopes.
#  They carry 1200 and 720 edges, which at the sizes this scene draws is a
#  solid disc of ink rather than a figure — the drawn thing would stop being a
#  wireframe and the measurement would be about fill, not arrangement. Named
#  here so their absence is a decision rather than an oversight.
# ---------------------------------------------------------------------------
POLYGONS = ("polygon4", "polygon5", "polygon6", "polygon8")
HIGHER = ("simplex4", "cross4", "hypercube4", "cell24",
          "simplex5", "cross5", "hypercube5",
          "simplex6", "cross6", "hypercube6")

# Every figure the scene can draw, in ladder order.
ALL_FIGURES = PRIMITIVES + CURVED + POLYGONS + SOLIDS + HIGHER

# WHAT THE GRID ACTUALLY TRAINS ON.
#
# The ladder has 21 figures. Training all of them would be 21 x 16 = 336 cells
# and roughly four times the run, so the training axis is a SPANNING SUBSET and
# everything else becomes a probe for the ruler. Each of these six earns its
# place for a different reason:
#
#   segment       the complexity floor. A single stroke is the primitive a
#                 first conv layer detects; what a trained net does with it is
#                 measured rather than assumed.
#   triangle      the 2D rung, and the simplest closed figure.
#   cube          |  the EDGE-COUNT TWIN PAIR, 12 edges each with matched ink.
#   octahedron    |  Keeping both means the false-alarm measure still has the
#                 |  case where only ARRANGEMENT can separate the two figures.
#   hypercube4    the 4D rung: 16 vertices, 32 edges, rotated in SO(4).
#   hypercube5    the 5D rung: 32 vertices, 80 edges, rotated in SO(5).
#
# That spans dimension 1 -> 5 and edges 1 -> 80 while keeping both halves of
# the 3D edge-count twin. Six figures x 16 node/batch settings = 96 cells.
# CURVED FIGURES ARE TRAINED, NOT PROBED (Andrew 2026-08-02: "It should not be
# probes it should be its own new training part"). Eight figures now, so the
# ladder grid is 8 x 4 widths x 4 seeds = 128 cells.
#
#   circle   the 2D curved rung. Every other trained figure is straight-edged,
#            so this is the first time the study asks whether what was learned
#            generalises across curvature at all.
#   sphere   the 3D curved rung, and the ANGLE RULER'S NULL: its silhouette is
#            identical under every SO(3) rotation, verified, so the correct
#            angular reading is exactly zero. No other trained figure can say
#            what a broken angle measurement looks like.
#
# They are pinned to non-curved partners in _MATCHED — see the note there; the
# derived rule would pair them with each other and they are the same picture.
# EVERY REGULAR FIGURE IS TRAINED. THERE IS NO SPANNING SUBSET ANY MORE.
#
# Andrew 2026-08-02: "We need all five and all the ones we can get in higher
# dimensions ... Single points of truth. The most reducible of different sizes.
# In several dimensions. The rest is just window dressing to that."
#
# It was eight of twenty-three, chosen as a "spanning subset" — which left the
# complexity axis with holes: the tetrahedron, icosahedron and dodecahedron were
# never trained, three of the five Platonic solids, and every 4D/5D/6D family
# except the hypercube. A ladder read across gaps is not a ladder.
#
# Now: every regular figure the code can draw, in ladder order. 1D through 6D,
# the complete Platonic set, the complete regular-polytope set at every higher
# dimension, and the two curved figures.
TRAIN_FIGURES = tuple(ALL_FIGURES)

# ---------------------------------------------------------------------------
#  THE ANGLE ARM — FAMILY CROSSED WITH DIMENSION
#
#  THE FINDING IT EXISTS TO RESOLVE. Session 20260727T115113 produced exactly
#  one live signal. The ordered angle ruler, pooled over 192 measurements per
#  figure and reported above its own untrained control, read:
#
#      segment    -0.012  (t  -0.9)     SO(2)
#      triangle   +0.001  (t  +0.1)     SO(2)
#      cube       +0.032  (t  +2.3)     SO(3)
#      octahedron -0.150  (t  -8.9)     SO(3)      <- the anomaly
#      hypercube4 +0.126  (t  +9.1)     SO(4)
#      hypercube5 +0.226  (t +14.4)     SO(5)
#
#  Read down the column it looks like a clean law: response orders by rendered
#  angular distance more strongly as the rotation group grows. But cube and
#  octahedron are DUALS — same SO(3), 12 edges each, matched total ink — and
#  they sit 0.18 apart, wider than most of the 2D-to-5D span. A law in the
#  dimension cannot produce that. Either the dimension story is wrong, or
#  something about the figure itself is doing most of the work, and the v8 run
#  could not tell the difference because it had no replicates: the octahedron
#  number was one draw of one seed.
#
#  SO THE ARM CROSSES THE TWO EXPLANATIONS INSTEAD OF ASSUMING EITHER.
#
#      family \ d          3            4            5
#      measure polytope    cube         hypercube4   hypercube5
#      cross polytope      octahedron   cross4       cross5
#      simplex             tetrahedron  simplex4     simplex5
#
#  Every column holds one rotation-group dimension. Every row holds one family
#  and therefore one construction rule. The measure and cross rows are DUALS at
#  every dimension, so the cube/octahedron gap is no longer a single odd cell —
#  it is the d=3 entry of a contrast that is now also measured at d=4 and d=5.
#  The simplex row is self-dual and carries the fewest edges of the three at
#  every d, which separates "how many lines" from "how they are arranged".
#
#  WHAT EACH OUTCOME MEANS, written down before the run rather than after:
#    - grade rises along a row and the rows agree     -> it is the DIMENSION
#    - measure and cross stay apart at every d        -> it is the FIGURE, and
#                                                        d=3 was not an anomaly
#    - the d=3 gap does not reappear at d=4 or d=5    -> v8's octahedron was a
#                                                        seed, which is exactly
#                                                        what n=1 cannot rule out
#
#  THE CONFOUND, STATED RATHER THAN HIDDEN. Edge count rises with d inside
#  every row, so along one row "more dimensions" and "more ink" move together:
#
#      measure   E12 -> E32 -> E80     (x6.7 across the row)
#      cross     E12 -> E24 -> E40     (x3.3)
#      simplex    E6 -> E10 -> E15     (x2.5)
#
#  No single row can separate them. The three rows CAN, because they climb at
#  very different rates: if the angle grade tracks dimension it should rise
#  about equally along all three rows, and if it tracks ink it should rise
#  nearly three times as steeply along the measure row as along the simplex
#  row. That comparison is the reason there are three families and not two.
#
#  At d=3 the measure and cross entries are matched at E12 with equal total
#  ink, so the dual contrast is clean exactly where v8 saw the anomaly.
# ---------------------------------------------------------------------------
ANGLE_ARM = {
    "measure": ("cube", "hypercube4", "hypercube5"),
    "cross": ("octahedron", "cross4", "cross5"),
    "simplex": ("tetrahedron", "simplex4", "simplex5"),
}
ANGLE_ARM_DIMENSIONS = (3, 4, 5)
ANGLE_ARM_FIGURES = tuple(f for row in ANGLE_ARM.values() for f in row)

# Counted, not measured at runtime: these are what the geometry MUST produce,
# and tests/test_solids.py asserts the built tables match. A silent change in
# the edge-finding tolerance would otherwise redefine the complexity axis
# without anything failing.
# THE INDEPENDENT CHECK ON THE DRAWN FIGURE.
#
# Edges are DERIVED from the vertex set by minimum separation, never listed by
# hand. That derivation is the thing most able to go quietly wrong — it would
# not crash, it would just draw a figure with the wrong number of lines, and the
# complexity ladder would be a ladder to nowhere. So the counts are checked
# against CLOSED FORMS, which come from the polytope's definition and know
# nothing about how this file rasterises anything.
#
#   regular n-gon   V n            E n
#   d-simplex       V d+1          E d(d+1)/2      (every pair joined)
#   d-hypercube     V 2^d          E d*2^(d-1)     (one edge per axis per face)
#   d-cross-polytope V 2d          E 2d(d-1)       (all pairs but opposites)
#   24-cell         V 24           E 96            (the D4 root system)
#
# FACES ARE 3D ONLY. Euler's V - E + F = 2 is a statement about surfaces; in 4D
# the analogue is V - E + F - C = 0 and a single "faces" number stops meaning
# anything, so it is None everywhere but three dimensions rather than being a
# number that looks right and is not.
def _expected() -> dict:
    e = {
        "segment":      (2,  1,  None),
        "triangle":     (3,  3,  None),
        "tetrahedron":  (4,  6,  4),
        "octahedron":   (6, 12,  8),
        "cube":         (8, 12,  6),
        "icosahedron":  (12, 30, 20),
        "dodecahedron": (20, 30, 12),
        "cell24":       (24, 96, None),
    }
    for n in (4, 5, 6, 8):
        e[f"polygon{n}"] = (n, n, None)
    for d in (4, 5, 6):
        e[f"simplex{d}"]   = (d + 1, d * (d + 1) // 2, None)
        e[f"hypercube{d}"] = (2 ** d, d * 2 ** (d - 1), None)
        e[f"cross{d}"]     = (2 * d, 2 * d * (d - 1), None)
    return e


EXPECTED = _expected()

# ---------------------------------------------------------------------------
#  RETIRED — THE EDGE-COUNT PAIRING. Kept as a note, not as a table.
#
#  It read: cube <-> octahedron, icosahedron <-> dodecahedron, circle <->
#  triangle, sphere <-> icosahedron, and nearest-edge-count for everything
#  else. See `others` / `other_figure` at the bottom of this file for what
#  replaced it and why nothing replaced the RELATION.
# ---------------------------------------------------------------------------
# THE HARD NEGATIVE WAS THE SOLID WITH THE SAME EDGE COUNT.
#
# The figure drawn on the pattern is not truth, and the model has to say so.
# If that figure had a different amount of line in it, "how dense is the line
# here" would answer the objective without anything being recognised — the same
# class of shortcut as the blur that separated object from material three
# rebuilds ago, and measured here at 5.2% ink for a tetrahedron against 14.3%
# for an icosahedron.
#
# Pairing each solid with its edge-count twin removes that. Cube and octahedron
# are both 12 edges; icosahedron and dodecahedron are both 30. Within a pair the
# ONLY difference is how the line is arranged — vertex degree and angle — which
# is the thing the premise is actually asking about.
#
# THE TETRAHEDRON HAS NO TWIN. Nothing else has 6 edges, so its negative is the
# octahedron and density remains available in that one row. It is left in and
# named rather than hidden: it is the control that shows what the measurement
# looks like WHEN a cheap cue is present, which the four matched rows can then
# be read against.
# The pairs that are genuinely edge-count matched, stated by hand because they
# are a fact about the platonic solids and not a rule.
# THE PARTNER IS NO LONGER A TRAINING NEGATIVE (Andrew 2026-08-02: "They should
# not need partners they need to be able to stand on their own. Get rid of that.
# I did not ask for it and it is not what needs to be tested against.")
#
# Each figure is its own single point of truth, trained against RANDOM alone —
# which is the project's founding claim: void is inexhaustible and is the
# COMPLETE negative, so one image against random is sufficient. The partner was
# an extra thing to be right about that nobody asked for.
#
# The table survives only because test scenes still need a second figure to
# name, and `_ink_target` still matches line length between two figures drawn
# on one canvas. Nothing in the training cycle reads it.


def dimension(name: str) -> int:
    """How many dimensions the figure lives in before projection."""
    if name == "segment":
        return 1
    if name == "circle":
        return 2
    if name == "sphere":
        # DECLARED 3D though its outline is drawn in 2D: the figure being
        # represented is a sphere, and `orientation_dimension` must hand it
        # SO(3) so it is rotated exactly like the polyhedra it is compared to.
        # That the picture does not change is the finding, not a shortcut.
        return 3
    if name == "triangle" or name.startswith("polygon"):
        return 2
    if name in SOLIDS:
        return 3
    if name == "cell24":
        return 4
    for fam in ("simplex", "cross", "hypercube"):
        if name.startswith(fam):
            return int(name[len(fam):])
    if name.startswith("prism") or name.startswith("antiprism"):
        return 3
    raise ValueError(f"unknown figure {name!r}")


def orientation_dimension(name: str) -> int:
    """Dimension of the rotation used to place the figure on the 2D canvas.

    This differs from `dimension()` only for the segment. Its geometry remains
    one-dimensional — two coordinates on one axis — but that axis must be
    EMBEDDED at every angle in the 2D image. SO(1) cannot do that: it contains
    only the identity and left the control permanently horizontal, so the
    network learned one direction rather than the intended line primitive.

    Higher-dimensional figures already project through at least two axes, so
    their intrinsic SO(d) rotation is also their complete canvas orientation.
    """
    d = dimension(name)
    return 2 if d == 1 else d


def _polygon(n: int):
    """A REGULAR polygon — equilateral and equiangular, the 2D member of the
    regular-polytope family.

    TWO COLUMNS, NOT THREE. A 2D figure padded into 3D and then tumbled through
    SO(3) projects to a SQUASHED polygon — the equal edges stop being equal in
    the picture, and "keep the shapes in 2d equilateral" is exactly what that
    breaks. Every figure carries precisely its own dimension, so the rotation it
    is handed can only ever be its own.
    """
    ang = np.arange(n) * 2.0 * np.pi / n
    return np.stack([np.cos(ang), np.sin(ang)], axis=1)


def _simplex(d: int):
    """d+1 points mutually equidistant in d dimensions.

    Built by taking the d+1 standard basis vectors in (d+1)-space — which are
    trivially equidistant — and centring them. They then lie in a d-dimensional
    hyperplane, and the last coordinate is dropped.
    """
    v = np.eye(d + 1, dtype=np.float64)
    v = v - v.mean(axis=0, keepdims=True)
    # centred basis vectors span a d-dimensional subspace; an orthonormal basis
    # for it comes straight out of the SVD
    _u, _s, vt = np.linalg.svd(v, full_matrices=False)
    return v @ vt[:d].T


def _hypercube(d: int):
    """All 2^d sign combinations. Edges join vertices differing in ONE
    coordinate, which the minimum-separation rule finds on its own."""
    grid = np.array(np.meshgrid(*[[-1.0, 1.0]] * d, indexing="ij"))
    return grid.reshape(d, -1).T.astype(np.float64)


def _cross(d: int):
    """The dual of the hypercube: 2d points, one per axis direction."""
    v = np.zeros((2 * d, d), dtype=np.float64)
    for i in range(d):
        v[2 * i, i] = 1.0
        v[2 * i + 1, i] = -1.0
    return v


def _cell24():
    """The 24-cell — the one regular 4D polytope with no analogue in any other
    dimension. Its vertices are every permutation of (+-1, +-1, 0, 0), which is
    the D4 root system. V=24, E=96."""
    out = []
    for i in range(4):
        for j in range(i + 1, 4):
            for si in (-1.0, 1.0):
                for sj in (-1.0, 1.0):
                    v = [0.0] * 4
                    v[i] = si
                    v[j] = sj
                    out.append(v)
    return np.asarray(out, dtype=np.float64)

# PROBE-ONLY SHAPES. Never trained on, in either role — they exist so the test
# has more than four points to correlate over.
#
# WHY THEY ARE ALL UNIFORM. `_edges` derives the edge set by MINIMUM VERTEX
# SEPARATION, which only works when every edge is the same length. That is true
# of the platonic solids by definition, and it is also true of UNIFORM prisms
# (square sides) and UNIFORM antiprisms (equilateral sides). So these come for
# free from the machinery already here, with no hand-typed edge tables to get
# wrong — which matters, because a mistyped edge list would silently redefine
# the distance every result is measured against.
#
# WHAT THEY BUY. With only four unseen platonic solids there are 4! = 24 label
# permutations, so the smallest honest p-value is 1/25 = 0.04 — even a perfect
# grader could not do better. These take the probe set well past that.
PROBES = tuple([f"prism{n}" for n in range(3, 9)]
               + [f"antiprism{n}" for n in range(3, 9)])


def _prism(n: int):
    """Uniform n-gonal prism: V=2n, E=3n. Height set equal to the base edge so
    every edge is the same length and the minimum-separation rule holds."""
    import numpy as _np
    ang = _np.arange(n) * 2.0 * _np.pi / n
    r = 1.0
    s = 2.0 * r * _np.sin(_np.pi / n)          # base edge length
    h = s / 2.0
    top = _np.stack([r * _np.cos(ang), r * _np.sin(ang), _np.full(n, h)], 1)
    bot = _np.stack([r * _np.cos(ang), r * _np.sin(ang), _np.full(n, -h)], 1)
    return _np.concatenate([top, bot], 0)


def _antiprism(n: int):
    """Uniform n-gonal antiprism: V=2n, E=4n. The second ring is rotated by
    half a step and the height is solved so the side triangles are equilateral,
    which again makes every edge one length."""
    import numpy as _np
    ang = _np.arange(n) * 2.0 * _np.pi / n
    r = 1.0
    s = 2.0 * r * _np.sin(_np.pi / n)
    # lateral edge = s  =>  h^2 = s^2 - 2r^2(1 - cos(pi/n)), doubled for +-h/2
    lat = s * s - 2.0 * r * r * (1.0 - _np.cos(_np.pi / n))
    h = _np.sqrt(max(lat, 1e-6)) / 2.0
    top = _np.stack([r * _np.cos(ang), r * _np.sin(ang), _np.full(n, h)], 1)
    off = ang + _np.pi / n
    bot = _np.stack([r * _np.cos(off), r * _np.sin(off), _np.full(n, -h)], 1)
    return _np.concatenate([top, bot], 0)


def _cyclic(triples):
    """Every cyclic permutation of each (x,y,z) — how the icosahedron and
    dodecahedron vertex sets are conventionally written."""
    out = []
    for x, y, z in triples:
        out += [(x, y, z), (y, z, x), (z, x, y)]
    return out


def _vertices(name: str) -> np.ndarray:
    if name == "segment":
        # A SINGLE STRAIGHT STROKE, in ONE dimension. Two points on a line.
        v = [(-1.0,), (1.0,)]
    elif name == "triangle":
        # The simplest closed figure, in TWO dimensions — the regular 3-gon.
        v = _polygon(3)
    elif name == "tetrahedron":
        v = [(1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1)]
    elif name == "cube":
        v = [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    elif name == "octahedron":
        v = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]
    elif name == "icosahedron":
        v = _cyclic([(0, s1 * 1.0, s2 * _PHI)
                     for s1 in (-1, 1) for s2 in (-1, 1)])
    elif name == "dodecahedron":
        v = [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
        v += _cyclic([(0, s1 / _PHI, s2 * _PHI)
                      for s1 in (-1, 1) for s2 in (-1, 1)])
    elif name == "circle":
        # A closed loop of CIRCLE_SEGMENTS chords, in the plane.
        v = _polygon(CIRCLE_SEGMENTS)
    elif name == "sphere":
        # THREE GREAT CIRCLES, ONE IN EACH COORDINATE PLANE (Andrew 2026-08-02:
        # "does it add lines for the spheres in all 3 demensions").
        #
        # It was the silhouette alone, which made it a rotation-invariance null
        # — and also made it the SAME PICTURE as the 2D circle. Three great
        # circles make it an actual wireframe sphere: it lives in 3D, it turns
        # visibly under SO(3), and it is now a different figure from the circle
        # at every orientation.
        #
        # WHAT THIS COSTS, STATED PLAINLY: the angle ruler loses the only null
        # it had. A silhouette reads exactly zero angular change by geometry,
        # which is what told a broken angular measurement from a real one.
        # Nothing else on the roster can do that. See the BUILD_LOG entry.
        ring = _polygon(CIRCLE_SEGMENTS)
        v = ([(x, y, 0.0) for x, y in ring]          # XY — the equator
             + [(x, 0.0, y) for x, y in ring]        # XZ
             + [(0.0, x, y) for x, y in ring])       # YZ
    elif name.startswith("polygon"):
        v = _polygon(int(name[7:]))
    elif name == "cell24":
        v = _cell24()
    elif name.startswith("simplex"):
        v = _simplex(int(name[7:]))
    elif name.startswith("hypercube"):
        v = _hypercube(int(name[9:]))
    elif name.startswith("cross"):
        v = _cross(int(name[5:]))
    elif name.startswith("prism"):
        v = _prism(int(name[5:]))
    elif name.startswith("antiprism"):
        v = _antiprism(int(name[9:]))
    else:
        raise ValueError(f"unknown solid {name!r}")
    a = np.asarray(v, dtype=np.float64)
    # ONE column is legal — the segment lives in one dimension. The guard is
    # that the table is 2-D and non-empty, not that it has at least two axes.
    if a.ndim != 2 or a.shape[0] < 2 or a.shape[1] < 1:
        raise ValueError(f"bad vertex table for {name!r}: {a.shape}")
    # NORMALISE TO THE UNIT SPHERE. Without this a tetrahedron and an
    # icosahedron built from the same coordinates have different circumradii,
    # so the figures would arrive at different sizes and "how big is it" would
    # become a second, uncontrolled variable riding along with complexity.
    return a / np.linalg.norm(a, axis=1, keepdims=True)


def _edges(verts: np.ndarray) -> np.ndarray:
    """Every pair at the MINIMUM vertex separation. On a platonic solid all
    edges are the same length by definition, so the shortest distance that
    occurs IS the edge length and the edge set falls out of the vertex set.
    Nothing is hand-listed, so nothing can be mistyped."""
    d = np.linalg.norm(verts[:, None, :] - verts[None, :, :], axis=-1)
    iu = np.triu_indices(len(verts), 1)
    dd = d[iu]
    lo = dd.min()
    # 1e-6 relative: platonic vertex separations are well separated (the next
    # distance up is at least 15% longer on every one of the five), so this
    # tolerance is nowhere near a boundary.
    keep = dd <= lo * (1.0 + 1e-6)
    return np.stack([iu[0][keep], iu[1][keep]], axis=1)


_CACHE: dict = {}


def _ring_edges(name: str, n: int):
    """Explicit edges for the CURVED figures, or None for everything else.

    `_edges` derives edges by nearest-neighbour distance, which is right for a
    polytope whose edges are all one length and wrong for anything built from
    rings. The sphere is three great circles of CIRCLE_SEGMENTS points each;
    across the three interleaved rings the nearest-neighbour test found exactly
    ONE edge, and a sphere with one edge draws as a single line. Nothing raised
    — `counts("sphere")` simply reported edges=1.

    So the rings say what their edges are: consecutive within each ring, closed,
    and never joining one ring to another.
    """
    if name == "circle":
        return np.array([(i, (i + 1) % n) for i in range(n)], dtype=int)
    if name == "sphere":
        per = CIRCLE_SEGMENTS
        e = []
        for r in range(n // per):
            base = r * per
            e += [(base + i, base + (i + 1) % per) for i in range(per)]
        return np.array(e, dtype=int)
    return None


def geometry(name: str):
    """(vertices [V,3] on the unit sphere, edges [E,2]). Cached — the tables
    are constants, and rebuilding them per canvas would put an O(V^2) distance
    matrix inside the training loop."""
    if name not in _CACHE:
        v = _vertices(name)
        ring = _ring_edges(name, len(v))
        # `or` on a numpy array raises — "truth value of an array is
        # ambiguous". An explicit None check, because the empty-array case and
        # the no-ring case must not be conflated.
        _CACHE[name] = (v, _edges(v) if ring is None else ring)
    return _CACHE[name]


def counts(name: str) -> dict:
    """Vertices and edges, always. Faces ONLY in three dimensions.

    Euler's V - E + F = 2 holds for convex polyhedra in 3D. In 4D the analogue
    is V - E + F - C = 0, and applying the 3D formula to a tesseract returns a
    number that is not its face count and is not anything else either. So the
    face count is reported as None outside 3D rather than computed wrongly —
    a missing number is honest, a confident wrong one is not.
    """
    v, e = geometry(name)
    d = dimension(name)
    # THE SPHERE HAS NO FACE COUNT. Euler's V - E + F = 2 is a statement about
    # convex POLYHEDRA; applied to a silhouette loop it returns 2, which is a
    # confident wrong number of exactly the kind this function refuses to
    # produce outside 3D.
    faces = (2 - len(v) + len(e)) if (d == 3 and name != "sphere") else None
    return {"vertices": len(v), "edges": len(e), "dimension": d,
            "faces": faces}


def random_rotation(rng, dim: int = 3) -> np.ndarray:
    """A rotation drawn UNIFORMLY over SO(dim).

    FOR ANY DIMENSION, because the ladder now runs to 6D and a 4D polytope
    rotated by a 3D rotation would only ever be seen from one slice of its
    orientations — a whole axis of the figure would be invisible and its
    complexity would read lower than it is.

    dim != 3 uses the QR method: a Gaussian matrix's Q factor is Haar-uniform
    on O(dim) once the sign convention is fixed, and flipping one column when
    the determinant is negative lands it in SO(dim). dim == 3 keeps Shoemake's
    quaternion construction, which is exact and already verified flat to
    max/min 1.11 over 4000 draws.
    """
    if dim <= 1:
        # SO(1) is correctly the identity. Canvas-facing segment draws call
        # this function with orientation_dimension("segment") == 2 so its
        # intrinsic 1D axis can turn in the 2D image.
        return np.eye(1)
    if dim != 3:
        a = rng.normal(size=(dim, dim))
        q, r = np.linalg.qr(a)
        # R's diagonal signs are arbitrary; fixing them is what makes Q uniform
        q = q * np.sign(np.diag(r))
        if np.linalg.det(q) < 0:
            q[:, 0] = -q[:, 0]          # reflection -> rotation
        return q
    u1, u2, u3 = rng.random(3)
    q = np.array([
        np.sqrt(1 - u1) * np.sin(2 * np.pi * u2),
        np.sqrt(1 - u1) * np.cos(2 * np.pi * u2),
        np.sqrt(u1) * np.sin(2 * np.pi * u3),
        np.sqrt(u1) * np.cos(2 * np.pi * u3),
    ])
    x, y, z, w = q
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ])


def edge_length(pts: np.ndarray, edges: np.ndarray) -> float:
    """Total projected line length in pixels. This, not the edge count, is how
    much ink a figure puts on the canvas."""
    d = pts[edges[:, 0]] - pts[edges[:, 1]]
    return float(np.linalg.norm(d, axis=1).sum())


def project(name: str, rot: np.ndarray, size: int, fill: float = 0.80,
            ink_px: float | None = None):
    """Rotate, drop z (orthographic), and fit the figure into `size` pixels.

    THE SPHERE DISCARDS ITS ROTATION, and that is the geometry rather than a
    shortcut: a sphere's orthographic silhouette is the same circle from every
    direction. It is still HANDED an SO(3) rotation by the motion field, so it
    costs the same orientation entropy as a polyhedron and is measured by the
    same angle ruler — the ruler simply has, for once, a figure whose correct
    reading is exactly zero.

    `fill` is the fraction of the frame the figure's LONGEST axis spans. The
    fit is measured on the projection actually produced rather than assumed
    from the unit sphere: a wireframe seen edge-on is narrower than one seen
    corner-on, and letting that vary would make the drawn size a function of
    orientation — the exact leak orthographic projection was chosen to avoid.

    `ink_px` OVERRIDES the fit to equalise TOTAL LINE LENGTH instead of extent.

    Why that option exists: equal edge counts do NOT mean equal ink. An
    icosahedron and a dodecahedron both have 30 edges, but the icosahedron's
    are longer, and fitted to the same extent they measured 14.20% of the frame
    against 10.12% — a 4.1 point density gap between a figure and the figure it
    has to be told apart from, inside the same canvas. "How much line is near
    this pixel" would answer the objective with nothing recognised.

    Scaling to a common total length closes that, at the cost of the two
    figures differing in extent instead. Which of those two is the smaller leak
    is not a matter of opinion — both settings go through the shortcut audit in
    tests/test_no_shortcut.py and the measurement picks. The scale is clamped so
    the figure still fits the frame; if the clamp binds, extent wins and the
    audit will say so.
    """
    verts, edges = geometry(name)
    intrinsic_d = verts.shape[1]
    orient_d = orientation_dimension(name)
    if rot.shape != (orient_d, orient_d):
        raise ValueError(
            f"{name} lives in {intrinsic_d}D and requires a {orient_d}D "
            f"projection orientation, but was handed {rot.shape}. A polygon "
            f"rotated above its own dimension is distorted; a higher-"
            f"dimensional figure rotated below it loses orientations.")
    if intrinsic_d == 1:
        # The segment is still 1D geometry. Append one zero coordinate solely
        # to embed its axis in the canvas, then rotate that axis through SO(2).
        p = np.concatenate([verts, np.zeros((len(verts), 1))], axis=1) @ rot.T
    else:
        p = verts @ rot.T
    p = p[:, :2]
    span = float(np.abs(p).max()) * 2.0
    if span < 1e-9:
        span = 1.0
    if ink_px is None:
        s = fill * size / span
    else:
        L = edge_length(p, edges)
        s = (ink_px / L) if L > 1e-9 else (fill * size / span)
        s = min(s, fill * size / span)      # never overflow the frame
    p = p * s + size / 2.0
    return p, edges


def pair_ink_px(a: str, b: str, size: int, fill: float = 0.80,
                samples: int = 24) -> float:
    """A common total-line-length target for a solid and its partner.

    The MINIMUM of what the two reach at `fill`, so neither has to be enlarged
    past the frame to hit it — enlarging is what the clamp in `project` would
    silently undo, leaving the pair unequal while looking equalised.
    """
    best = None
    for name in (a, b):
        vals = []
        for i in range(samples):
            rot = random_rotation(np.random.default_rng(10_000 + i),
                                  orientation_dimension(name))
            p, e = project(name, rot, size, fill)
            vals.append(edge_length(p, e))
        m = float(np.mean(vals))
        best = m if best is None else min(best, m)
    return float(best)


def stroke_mask(pts: np.ndarray, edges: np.ndarray, size: int,
                width_px: float) -> np.ndarray:
    """Boolean mask of the wireframe: True within width_px/2 of any edge.

    Distance to a SEGMENT, not to the infinite line — a line would paint the
    whole frame wherever an edge is short.

    EACH EDGE IS EVALUATED ONLY INSIDE ITS OWN BOUNDING BOX. The obvious
    version broadcasts to [E,H,W] and takes a min: at 30 edges and 384px that
    is 4.4M floats per temporary and it measured 35.8 ms per canvas, which the
    training loop cannot afford — canvas building is already what gates the
    GPU, and a batch is 2B canvases. An edge only reaches pixels within
    width/2 of itself, so the rest of that array is arithmetic whose answer is
    known in advance to be "no".
    """
    return stroke_coverage(pts, edges, size, width_px) >= 0.5


_GRID: dict = {}


def _grid(size: int):
    """Cached pixel-CENTRE coordinates for a size x size raster, float32.

    Centres, not corners: the +0.5 that used to be added per edge is baked in
    here once. Cached because a run draws thousands of canvases at a handful of
    distinct sizes, and the arrays are read-only.
    """
    g = _GRID.get(size)
    if g is None:
        ys, xs = np.mgrid[0:size, 0:size]
        g = (ys.astype(np.float32) + 0.5, xs.astype(np.float32) + 0.5)
        g[0].flags.writeable = False
        g[1].flags.writeable = False
        _GRID[size] = g
    return g


def stroke_coverage(pts: np.ndarray, edges: np.ndarray, size: int,
                    width_px: float) -> np.ndarray:
    """How much of each pixel the wireframe covers, in [0, 1]. ANTI-ALIASED.

    THE BINARY MASK THREW AWAY THE SUB-PIXEL EDGE POSITION, AND THAT WAS
    SETTING THE SMALLEST SIZE ANYTHING COULD BE TRAINED AT.
    Measured on eight figures against each other, distinctness reached the 0.65
    line at 61 px with a hard mask and at 21 px with coverage — the figures
    become themselves at roughly a THIRD of the size. A pixel at 0.4 coverage
    says where inside itself the edge fell; a threshold deletes exactly that,
    and it is the information the whole scale floor was starved of.

    Torralba's low-resolution work brackets it from the other side: people name
    a scene and several of its objects from 32x32, about 30 px per object. Our
    hard-mask floors were 51-279 px, well above that; the coverage floor lands
    below it. The rasterisation was the limit, not the task.

    ANALYTIC, NOT SUPERSAMPLED, and that is what makes it free. Rendering at 4x
    and box-averaging is 16x the work on the function that already gates batch
    building. The distance to each segment is ALREADY computed here — the old
    mask thresholded it at the stroke radius — so coverage is that same distance
    put through a one-pixel ramp instead of a step. Same cost, one clamp
    different.

    THE RAMP IS ONE PIXEL WIDE, centred on the true edge: a pixel whose centre
    sits exactly on the boundary reads 0.5, one a half-pixel inside reads 1.0,
    one a half-pixel outside reads 0.0. That is the linear approximation to the
    area a straight edge cuts from a unit square, exact where the edge is axis
    aligned and within a few percent at 45 degrees.

    COVERAGE COMBINES BY MAXIMUM where strokes overlap, not by sum. Two edges
    crossing a pixel do not make it twice as inked — they make it fully inked,
    and adding would put a bright knot at every vertex that the geometry does
    not have.
    """
    r = float(width_px) / 2.0
    size = int(size)
    out = np.zeros((size, size), dtype=np.float32)
    a = pts[edges[:, 0]].astype(np.float32)
    b = pts[edges[:, 1]].astype(np.float32)
    pad = r + 1.5
    # ONE COORDINATE GRID, SLICED PER EDGE. `np.mgrid[y0:y1, x0:x1]` allocates
    # and fills two arrays every time round this loop, and profiling put it at
    # 30% of the whole function — which matters twice over, because this is on
    # the batch-building path as well as the scale table's.
    gy, gx = _grid(size)
    for i in range(len(edges)):
        ax, ay = float(a[i, 0]), float(a[i, 1])
        bx, by = float(b[i, 0]), float(b[i, 1])
        x0 = max(0, int(np.floor(min(ax, bx) - pad)))
        x1 = min(size, int(np.ceil(max(ax, bx) + pad)))
        y0 = max(0, int(np.floor(min(ay, by) - pad)))
        y1 = min(size, int(np.ceil(max(ay, by) + pad)))
        if x1 <= x0 or y1 <= y0:
            continue
        apx = gx[y0:y1, x0:x1] - ax
        apy = gy[y0:y1, x0:x1] - ay
        abx, aby = bx - ax, by - ay
        den = abx * abx + aby * aby
        if den < 1e-9:
            den = 1e-9
        t = np.clip((apx * abx + apy * aby) / den, 0.0, 1.0)
        dx = apx - t * abx
        dy = apy - t * aby
        d = np.sqrt(dx * dx + dy * dy)
        cov = np.clip(0.5 + (r - d), 0.0, 1.0)
        np.maximum(out[y0:y1, x0:x1], cov, out=out[y0:y1, x0:x1])
    return out


# THERE IS NO draw() HERE ON PURPOSE. An earlier version had one that painted
# onto a canvas and returned the mask it painted. scene.py does that itself,
# because it also has to decide WHICH ZONE the painted pixels become and where
# the sub-frame sits, and a helper that owns half of that decision is a second
# place for the picture and the zone map to disagree. This module projects and
# rasterises; the scene owns the canvas.


_PHI = (1.0 + 5.0 ** 0.5) / 2.0


# ===========================================================================
#  THERE IS NO PARTNER. NO FIGURE IS THE OPPOSITE OF ANY OTHER FIGURE.
#
#  Andrew 2026-08-02: "one solid is never the opposite of another they all have
#  parts of each other and it creates a unwanted seperation point that fucks
#  the rest of the data."
#
#  WHAT WAS HERE. A `PARTNER` table pairing every figure with one specific
#  other — cube with octahedron, icosahedron with dodecahedron, and for
#  everything else the nearest edge count. That pairing then drove the training
#  negative, the total-line-length match, which figures counted as "unseen" in
#  the test section, and a column in every report.
#
#  WHY IT WAS WRONG, AND IT IS NOT A MATTER OF DEGREE. A cube and an octahedron
#  are duals: they share vertex structure, edge count, and at small sizes they
#  share PIXELS. Andrew's own statement of the premise is that this overlap is
#  the wanted similarity — "That overlap is the wanted similarity. The north
#  star the same everywhere." Naming one figure as another's counterpart
#  declares a separation between two things that are largely made of each
#  other, and every measurement downstream inherited that declaration: an
#  ordering read across the ladder was read across pairs that had been asserted
#  to be opposites rather than measured as neighbours.
#
#  WHAT REPLACES IT. Nothing, as a relation. Where a second figure is genuinely
#  needed — the test scene puts one on a surface — it is drawn from the whole
#  roster by the scene's own counter, with no pairing and no claim. Shared
#  structure is still measured, in spot/expressible.py, and reported as a
#  NEAREST FIGURE with a number attached: a relation that was found, not one
#  that was declared.
# ===========================================================================

def others(figure: str) -> tuple:
    """Every figure that is not this one, in ladder order. No ranking, no
    nearest, no opposite — just the rest of the roster."""
    return tuple(f for f in ALL_FIGURES if f != figure)


def other_figure(figure: str, counter: int) -> str:
    """A DIFFERENT figure, chosen by the scene's counter alone.

    Deterministic, so a scene stays a pure function of its counter, and
    UNPAIRED, so nothing about which figure appears carries a claim that the
    two are related. Over many counters every other figure on the roster
    appears equally often, which is the point: the second figure in a test
    scene is "some figure that is not the truth", not "the truth's opposite".
    """
    pool = others(figure)
    return pool[int(counter) % len(pool)]
