# WARP2/projects/behemoth_eye/eye/augment.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/augment.py
#  Used by   : eye/warp_pictures.py (made copies of a round's pictures).
#  Uses      : numpy, PIL.
#  Description:
#    A picture made again a little differently, the standard way: drawn
#    larger or smaller on a background, turned a little, and read at a lower
#    resolution then brought back up. Each made copy says what was done to it
#    (`how`), so it can be named, kept apart from its picture, and repeated.
#    How far each change goes is drawn smoothly from a spread (never one of a
#    few set steps): the size by a log-normal around one, the turn by a normal
#    around nought, the resolution by how many times it is halved, and the
#    background from the picture's own edge colours, a plain colour, or noise.
#  User intention (Andrew, 2026-10-04): "we need augmentation for the
#    training. The standard size change with background and rotation and
#    problaly a resolution varance as well".
# ============================================================================
"""Pictures made again: size on a background, a small turn, a lower resolution."""
from __future__ import annotations

import numpy as np
from PIL import Image

# Intention: how far each change goes, as the spread of a smooth draw (the
# usual ranges in picture training: scale about 0.7-1.4, a turn of about 15
# degrees, up to about a quarter of the resolution). Measured by the bench
# before use; see BUILD_LOG.
SIZE_SPREAD = 0.2     # log-normal sigma of the size factor
TURN_SPREAD = 12.0    # normal sigma of the turn, degrees
HALVINGS = 2.0        # the resolution is halved up to this many times (any fraction of it)


def background(high: int, wide: int, picture: np.ndarray, rng) -> np.ndarray:
    """A background the picture is put on: its own edge colours, one plain colour, or noise — each a third of the time.

    Intention: the picture's own edge keeps it natural; a plain colour and
    noise teach that the background is not the subject.
    """
    kind = rng.random()
    if kind < 1 / 3:
        edge = np.concatenate([picture[0], picture[-1], picture[:, 0], picture[:, -1]])
        return np.broadcast_to(edge.mean(axis=0), (high, wide, 3)).copy()
    if kind < 2 / 3:
        return np.broadcast_to(rng.random(3), (high, wide, 3)).copy()
    small = rng.random((max(1, high // 8), max(1, wide // 8), 3))
    return np.asarray(Image.fromarray((small * 255).astype(np.uint8)).resize((wide, high), Image.BICUBIC),
                      dtype=np.float64) / 255.0


def made(picture: np.ndarray, rng) -> tuple:
    """(the picture made again, how) — picture is (high, wide, 3) in 0..1.

    Intention: size first (larger crops into the picture, smaller leaves a
    background around it), then the turn (corners take the background), then
    the resolution (down by 2 to the power of a drawn number of halvings,
    then back up), so the made copy has the picture's own size.
    """
    high, wide = picture.shape[:2]
    size = float(np.exp(rng.normal(0.0, SIZE_SPREAD)))
    turn = float(rng.normal(0.0, TURN_SPREAD))
    halved = float(rng.random() * HALVINGS)
    ground = background(high, wide, picture, rng)
    image = Image.fromarray((np.clip(picture, 0, 1) * 255).astype(np.uint8))
    sh, sw = max(1, round(high * size)), max(1, round(wide * size))
    scaled = np.asarray(image.resize((sw, sh), Image.BICUBIC), dtype=np.float64) / 255.0
    mask = np.ones((sh, sw))
    out, cover = ground.copy(), np.zeros((high, wide))
    y0, x0 = (high - sh) // 2, (wide - sw) // 2
    ys, xs = slice(max(0, y0), min(high, y0 + sh)), slice(max(0, x0), min(wide, x0 + sw))
    sy, sx = slice(max(0, -y0), max(0, -y0) + (ys.stop - ys.start)), slice(max(0, -x0), max(0, -x0) + (xs.stop - xs.start))
    out[ys, xs] = scaled[sy, sx]
    cover[ys, xs] = mask[sy, sx]
    turned = Image.fromarray((out * 255).astype(np.uint8)).rotate(turn, resample=Image.BILINEAR)
    kept = np.asarray(Image.fromarray((cover * 255).astype(np.uint8)).rotate(turn, resample=Image.BILINEAR),
                      dtype=np.float64)[..., None] / 255.0
    out = np.asarray(turned, dtype=np.float64) / 255.0 * kept + ground * (1.0 - kept)
    factor = 2.0 ** halved
    lh, lw = max(1, round(high / factor)), max(1, round(wide / factor))
    low = Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8)).resize((lw, lh), Image.BILINEAR)
    out = np.asarray(low.resize((wide, high), Image.BILINEAR), dtype=np.float64) / 255.0
    how = {"size": round(size, 4), "turn": round(turn, 3), "halved": round(halved, 4)}
    return out, how


def name_of(key: str, how: dict) -> str:
    """Intention: a made copy's own name — its picture's name and what was done to it — so its code is its own."""
    return f"{key}|size {how['size']}|turn {how['turn']}|halved {how['halved']}"
