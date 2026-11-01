# The v19 run Andrew killed, 2026-08-02 evening

scene_version 19, config sha f46bb1937aee. Killed while asking how small the
trained figures get.

## Why it was killed

The smallest trained sizes were set by a HARD-MASK rasteriser. Looking at the
figures rendered at their floors, the segment was 4 px — four pixels of ink,
below `reform.MIN_PIXELS` — which produced the readability gate and raised the
distinctness line from 0.50 to 0.65 (that part shipped as v19). The question
that killed it was whether the floor could come down further.

## What changed for scene_version 20

- figures drawn as anti-aliased COVERAGE, blended into the canvas, so the
  sub-pixel edge position reaches the model. The zone/label stays crisp.
- figure size is CONTINUOUS (it was rounded to whole pixels).
- the SURFACE is anti-aliased too — every pattern family ended in a hard step —
  and gains waves/spokes/hexdots/zigzag/plaid (5 -> 10 families).
- the VOID gains spectral/bandpass/cells/ridged (7 -> 11 families).
- the rasteriser is ~30% faster (cached pixel grid), which matters because it
  gates batch building.

## THE PREDICTION THAT FAILED

An isolated test said coverage would let figures be distinguishable at about a
THIRD of the size (0.65 crossed at 61 px binary vs 21 px grey). In the real
measurement the floors moved by -6% to +2%, i.e. not at all.

The isolated test compared raw grey overlap with no centroid registration and
no fine weighting. The real statistic already registers each figure on its ink
centroid, which recovers most of what sub-pixel coverage would have added. The
headroom was already being captured by other means.

The anti-aliasing is still worth having — the model genuinely sees more, and
the surface is no longer aliased while the figures are — but it did NOT lower
the minimum trainable size, which is what it was done for.

Nothing here is comparable to anything after it.
