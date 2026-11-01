# COMPLEXITY — the four domains, in one unit, with the reason for every choice

`WARP/projects/SINGLE_POINT_OF_TRUTH/docs/COMPLEXITY.md`

Generated from `spot/complexity.py`. Every number here is measured, not
asserted; re-run `python -m spot.complexity` to reproduce the table.

---

## Why this document exists

The experiment has four things whose complexity matters — the figure, the
surface, the void, and the augmentation — and until now each was described in
its own private units. Edges for figures. "Declared frequency" for surfaces. A
list of family names for the void. Nothing at all for the augmentation.

Numbers in different units cannot be compared, so the question *"which domain
is the model actually struggling with"* had no answer. It has one now.

**Everything is measured in bits.**

---

## The measure, and why this one

Description length, approximated by compression.

This is the standard practical stand-in for Kolmogorov complexity. The shortest
program that reproduces a thing is not computable; the shortest encoding a real
compressor finds is, and it is an upper bound that behaves correctly at both
ends. A blank field compresses to nothing. A field with no structure at all
cannot be compressed below its raw size and sits at the ceiling.

That ceiling is the point. Andrew asked the void to be *"as close to infinite as
we can make it"*. **Incompressible is the practical infinity**, and unlike
"infinite" it is a number that can be checked.

**Why not entropy of the generator.** For the void we know the generating
distribution and could compute its entropy exactly. We cannot do that for a
wireframe projection, and a measure that works on one domain only defeats the
purpose. Compression works on all of them and needs no per-domain theory.

**The ceiling is measured, not assumed.** zlib adds a header and cannot
compress random data, so uniform random bytes come out at **8.003 bits/px** —
slightly *above* raw. Quoting a theoretical 8.0 would make the void look like it
fell short when it had reached the top.

---

## Domain 1 — THE FIGURE

Description length of the drawn stroke mask at a fixed 128px, averaged over
random orientations **in the figure's own dimension**. Rotations are averaged
because a wireframe seen edge-on is a simpler picture than the same wireframe
seen corner-on, and a figure's complexity should not depend on which way it
happened to be facing.

`*` marks the six figures that define the trained complexity axis through 5D.

| figure | d | V | E | F | bits | % of raw |
|---|---|---|---|---|---|---|
| `*` segment | 1 | 2 | 1 | – | 549 | 3.4% |
| `*` triangle | 2 | 3 | 3 | – | 2,396 | 14.6% |
| polygon5 | 2 | 5 | 5 | – | 2,619 | 16.0% |
| polygon6 | 2 | 6 | 6 | – | 2,706 | 16.5% |
| polygon8 | 2 | 8 | 8 | – | 2,728 | 16.7% |
| polygon4 | 2 | 4 | 4 | – | 2,869 | 17.5% |
| tetrahedron | 3 | 4 | 6 | 4 | 3,303 | 20.2% |
| simplex4 | 4 | 5 | 10 | – | 3,324 | 20.3% |
| simplex5 | 5 | 6 | 15 | – | 3,512 | 21.4% |
| `*` cube | 3 | 8 | 12 | 6 | 3,637 | 22.2% |
| simplex6 | 6 | 7 | 21 | – | 4,389 | 26.8% |
| `*` octahedron | 3 | 6 | 12 | 8 | 4,547 | 27.8% |
| `*` hypercube4 | 4 | 16 | 32 | – | 4,604 | 28.1% |
| dodecahedron | 3 | 20 | 30 | 12 | 5,139 | 31.4% |
| cross4 | 4 | 8 | 24 | – | 5,192 | 31.7% |
| hypercube6 | 6 | 64 | 192 | – | 5,263 | 32.1% |
| cross6 | 6 | 12 | 60 | – | 5,300 | 32.4% |
| `*` hypercube5 | 5 | 32 | 80 | – | 5,326 | 32.5% |
| cross5 | 5 | 10 | 40 | – | 5,339 | 32.6% |
| icosahedron | 3 | 12 | 30 | 20 | 6,004 | 36.6% |
| cell24 | 4 | 24 | 96 | – | 6,029 | 36.8% |

Every count is checked against a **closed form** that knows nothing about how
this code rasterises anything — n-gon (n, n); d-simplex (d+1, d(d+1)/2);
d-hypercube (2^d, d·2^(d-1)); d-cross-polytope (2d, 2d(d−1)); 24-cell (24, 96).
Edges are *derived* from the vertex set by minimum separation, never listed by
hand, and that derivation is the thing most able to fail silently: it would not
crash, it would just draw a figure with the wrong number of lines and the
complexity ladder would be a ladder to nowhere.

**Faces are 3D only.** Euler's V − E + F = 2 is a statement about surfaces; in
4D the analogue is V − E + F − C = 0 and a single face count stops meaning
anything. It is left blank rather than filled with a number that looks right.

### Every figure rotates in its own dimension and nowhere else

This is the rule the whole table depends on, and it fails in both directions.

**Too high.** A 2D equilateral polygon padded into 3D and tumbled through SO(3)
projects to a *squashed* polygon — the equal edges stop being equal in the
picture. This was actually happening: the triangle measured 2,119 bits while it
was being foreshortened, and 2,396 once it was confined to its own plane. The
earlier number was the description length of a figure that is not on the ladder.

**Too low.** A 4D figure handed a 3D rotation would only ever be seen from one
slice of its orientations, and its measured complexity would be the complexity
of that slice.

Enforcement is structural rather than advisory: each figure's vertex table has
exactly as many columns as it has dimensions, so a mismatched rotation cannot
be handed over at all — `project()` raises. `tests/test_rotation_dimension.py`
builds a real scene for all 21 figures and all 12 probes, so the refusal is
reachable from every call site rather than only in principle.

**The segment remains intrinsically 1D and turns on the 2D canvas.** SO(1) is
the identity, so the Nx1 vertex table is embedded as Nx2 solely for projection
and rotated through SO(2). This adds one canvas angle without inventing a
second geometric dimension. The previous fixed horizontal segment silently
removed orientation from the bottom rung.

### The two sharp splits

**Split 1 — one dimension against two.** The segment (549 bits) sits far below
everything else; the nearest figure, the triangle, is over four times it.
This is the largest gap anywhere on the ladder, and it is a gap in *kind*: open
against closed, and no orientation freedom against some.

**Split 2 — inside the closed figures.** 2,396 → 6,029, a smooth 2.5× climb
with no second cliff. Dimension and edge count both push it up, and neither
alone predicts it: the 6D hypercube (192 edges, 5,263 bits) sits *below* the 3D
icosahedron (30 edges, 6,004). What costs bits is how much distinct structure
survives the projection to two dimensions, not how much structure exists.

### The trained roster spans the ladder deliberately

Six cells, chosen to reach 5D while keeping the two
rows the measurement is read against:

| cell | figure | d | E | bits | why it is there |
|---|---|---|---|---|---|
| 0 | segment | 1 | 1 | 549 | lowest-complexity rotating primitive |
| 1 | triangle | 2 | 3 | 2,396 | simplest closed figure |
| 2 | cube | 3 | 12 | 3,637 | twin pair — same edges, different arrangement |
| 3 | octahedron | 3 | 12 | 4,547 | the other half of the twin pair |
| 4 | hypercube4 | 4 | 32 | 4,604 | orientations that cannot all be seen at once |
| 5 | hypercube5 | 5 | 80 | 5,326 | registered 5D upper point |

1D to 5D and E1 to E80 in six cells, with the primitive floor at the bottom and the
matched twins in the middle.

### Known controls calibrate the measurement; the segment is measured

A single straight stroke is the simplest learned case, but its training batch
also contains negative figures and patterned surfaces. Those negatives reward
specificity, so its learned false-alarm result cannot honestly be promised in
advance.

Instead the exact false-alarm equation is run on two deterministic maps through
the real scene zones: an identity-specific map must read 0 and a generic-edge
map must read 1. Those are true known endpoints. The segment result is then an
experimental observation between or beyond them, not a circular validity test.

### Bits separate the edge-count twins — and edges do not

Cube and octahedron both have 12 edges, and the scene equalises their total ink.
But their description lengths differ by 25% (3,637 against 4,547). Same for
icosahedron and dodecahedron (6,004 against 5,139).

**This is stated rather than fixed, and here is why.** The twin exists to remove
"how much line is here" as an answer — that is *ink*, and ink is equalised.
Description length is a different quantity: it measures how hard the
*arrangement* is to encode, which is precisely what the experiment is asking the
model to learn. Equalising it would be equalising the thing under test.

The consequence is real and belongs in any write-up: within a twin pair, the two
figures are matched on ink and **not** matched on description length.

### Partners are derived, and probes are never drafted

Every figure's hard negative is the figure with the *same edge count*, taken
from the ladder. Where no exact twin exists the closest reachable count is used
and total ink is still equalised, so an unmatched row differs in how many lines
carry the ink, not in how much there is.

The table is derived rather than written down, and that already earned itself:
extending the ladder gave the tetrahedron a real twin in the hexagon (both 6
edges), which a hand-written exemption list would have gone on excusing.

Probes get partners so they can be drawn, but are **never** anyone else's
partner. `antiprism8` has exactly 32 edges and would otherwise have been taken
as `hypercube4`'s twin — which would have put a grading-pool shape into a
training batch, and the grading pool's entire value is that it has not been seen
in any role.

---

## Domain 2 — THE SURFACE

**0.342 bits per pixel overall** — 4.3% of the ceiling.

| material scale | cycles across tile | measured bits/px |
|---|---:|---:|
| coarse | 4–8 | 0.364 |
| medium | 8–16 | 0.293 |
| fine | 16–32 | 0.369 |

The most compressible thing in the experiment by a wide margin, and that is
correct. A set pattern is periodic by construction: state the family, the
frequency, the phase and two colours and the whole tile follows. It is meant to
be a surface with nothing in it to recognise.

The three named scales are sampled with equal probability. Evaluation forces
every unseen shape across every scale and records the exact frequency and
physical period in pixels, so an effect that appears only when the material
becomes fine is not averaged away.

Material scale is separate from **figure scale**. Figure scale is independently
drawn for every training and test scene from 25%–75% of the canvas. It is an
ACTION complexity coordinate (stored internally as `size`): it has its own
analytic bit cost, isolated variants, and measured model sensitivity.
Placement, intrinsic rotation, colour, and width are held fixed when
figure-scale sensitivity is measured.

---

## Domain 3 — THE VOID

**4.541 bits per pixel — 56.7% of the ceiling.** Asked to be as close to
infinite as possible; it is a little over half way. Both reasons are measured.

### Reason 1 — the colour draw, which costs more than the noise does

| | bits/px | % of ceiling |
|---|---|---|
| void as built | 4.043 | 51% |
| same void, colour mapping disabled | 5.292 | 66% |

Every individual noise family is already **87–100%** of the ceiling (white
8.003, brown 6.959, the rest between). The mixture is far below all of them,
and the colour draw is most of the gap.

The mechanism: the even-colour draw maps each channel into a uniformly random
*interval*, and the mean interval spans **0.48 of the full 2.0 range**. A
channel spanning 0.48 uses about 61 of 256 levels — roughly **5.9 bits before
any structure is considered at all.**

So complexity is being spent on colour variety. That is a real trade and it was
Andrew's call: *"the colors of the noise should not be set colors but colors
chosen at random."* A void that spanned the full range on every canvas would
score higher here and would have a fixed, learnable colour statistic.

### Reason 2 — the smoothness guard, which cannot be traded away

Raising the flat-spectrum weight is the obvious way to buy complexity. It does
not work:

| rough weight | void bits/px | smoothness AUC |
|---|---|---|
| 0.30 *(current)* | 4.043 | **0.441** |
| 0.60 | 4.204 | 0.683 |
| 1.00 | 4.306 | 0.777 |
| 3.00 | 4.833 | 0.881 |

The AUC is a neighbour-correlation statistic trying to separate the figure from
its background; **0.50 means it cannot**. Buying 0.8 bits costs the guard
entirely — at weight 3.0 a single smoothness number finds the figure 88% of the
time, with nothing recognised.

**So the void is at 57% of the ceiling on purpose.** The remaining 43% is paid
for even colour and for shortcut-resistance, and both were measured rather than
assumed.

---

## Domain 4 — THE ACTION

**52 to 112 bits per draw, depending on the figure.**

| term | segment (1D) | triangle (2D) | cube / octahedron (3D) | hypercube4 (4D) |
|---|---|---|---|---|
| orientation | 9.9 | 9.9 | 29.7 | 59.5 |
| colour (3 ch × 8 bits, less the contrast floor) | 24.0 | 24.0 | 24.0 | 24.0 |
| placement (2 axes, whole pixels) | 16.3 | 16.3 | 16.3 | 16.3 |
| size (sub-frame extent, whole pixels) | 7.6 | 7.6 | 7.6 | 7.6 |
| stroke width (tenths of a pixel) | 4.3 | 4.3 | 4.3 | 4.3 |
| **total** | **62.1** | **62.1** | **82.0** | **111.7** |

### Three decisions here

**Orientation is per figure, because rotation is per figure.** The segment has
one 2D canvas angle; all other figures use SO(d), with d(d−1)/2 free angles.
Writing 3 for everything — which is what this did while all the figures were
padded into 3D — credited simple figures with choices they do not have and
charged the 4D figure half of what it costs.

**Angle is now an ordered measurement, not only a random augmentation.** For
each cell, three reference scenes are replayed at seven exact displacements
from 0 through a half-turn in valid SO(d) coordinate planes. Size, placement,
colour, width, and background are carried across by value. The record keeps
both the requested geodesic displacement and the Dice distance between the
rendered stroke masks. The rendered distance is the primary ruler because a
solid's symmetry or its 2D projection can make two distant rotations look
similar. A +1 angle grade means response falls with rendered angular
difference; 0 means invariant or unordered; -1 means backwards.

**It is analytic, not compressed.** This domain is a *choice*, not a picture: the
question is how many bits it takes to say which augmentation was used.
Compressing the resulting canvas would measure the picture a second time.

**Everything is quantised to what the canvas can express.** A rotation finer than
one pixel of arc at the figure's rim is a distinction the raster cannot hold.
Counting it would inflate the number with choices that make no difference to
anything.

### These bits are not the same bits

Image bits describe a rendered artifact. Action bits describe a selection from a
space. They are comparable in magnitude and **not interchangeable**. Said here so
nobody later adds 82 to 4.541 and gets a number that means nothing.

---

## What this is for

Every output can now be read against a known point. When a cell is struggling,
the question "with what" has candidate answers in one unit:

- **the figure it is learning** — 549 to 6,029 bits, an elevenfold range, with
  the six trained cells spanning 549 to 5,326
- **the surface it must reject** — 0.342 bits/px overall, split into tracked
  coarse, medium, and fine scales
- **the void it must reject** — 4.541 bits/px, deliberately near the top
- **the augmentation it must be invariant to** — 62 bits per draw for the
  segment, 112 for the 4D figure, and the difference is entirely orientation

Two of the four domains now vary *across cells* rather than being constant for
the run, and they vary together: a cell's figure bits and its action bits both
climb with dimension. That is a confound if it is ignored and a second axis if
it is not — the twin pair is the row that separates them, since cube and
octahedron have identical action bits (82.0 each) and description lengths 25%
apart.

The deterministic 0/1 maps provide the known measurement endpoints. The
segment sits at the bottom as the simplest learned case whose answer is not
assumed before the run.
