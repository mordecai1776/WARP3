# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/cutouts.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/cutouts.py
#  Used by   : run_all.py / deep.py at startup; scene.py; tests.
#  Uses      : urllib, PIL, numpy; spot/data.py (_get retry helper).
#  Description:
#    THE TWO NEW INGREDIENTS, as clean separate parts.
#
#      cutouts/    an OBJECT and its true silhouette. cat_000.png is the
#                  object's pixels; cat_000_mask.png is 255 inside the object
#                  and 0 outside. No original background travels with it.
#      materials/  uniform material photographs — one flat texture per file,
#                  nothing to recognise, just a surface.
#
#    WHY THIS REPLACES THE OLD DATASET. The truth used to be a rectangular
#    crop, so the training target said "+1 on this rotated square" and a large
#    part of that square was scene background the model was being taught to
#    call truth. Every per-pixel claim was measured against a box. With a real
#    silhouette the target is the object's own shape, and the three regions of
#    a scene — void, material, object — become separately measurable.
#
#    SOURCES, and why these.
#      nateraw/pascal-voc-2012   real photographs with per-class pixel masks.
#                                20 classes including cat and dog, which is the
#                                pair Andrew named for the separation test.
#      tanganke/dtd              Describable Textures Dataset: 47 material
#                                classes, uniform surfaces.
#
#    THE MASKS ARRIVE DAMAGED, and that is handled here rather than discovered
#    later. The datasets-server re-encodes the palette PNG as JPEG, so class
#    indices come back as noisy RGB — measured, 86% of a frame reads as exact
#    black but boundary pixels smear across a dozen values. Snapping to the VOC
#    palette recovers 90-98% of pixels; the silhouette is then ERODED by a
#    couple of pixels so the smeared boundary never enters the footprint. An
#    eroded silhouette is slightly small; a smeared one is wrong.
#  User intention (Andrew 2026-07-25):
#    "We need things cut out of images and backgrounds ... clean separate parts
#    ... We just need less than 100 of them so we just need a dataset of cut
#    out labels and one of uniform backgrounds of materals."
# ============================================================================
from __future__ import annotations

import io
import json
import urllib.request
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
CUTOUT_DIR = ROOT / "cutouts"
MATERIAL_DIR = ROOT / "materials"

VOC = ("background", "aeroplane", "bicycle", "bird", "boat", "bottle", "bus",
       "car", "cat", "chair", "cow", "table", "dog", "horse", "motorbike",
       "person", "plant", "sheep", "sofa", "train", "tv")

_VOC_ROWS = ("https://datasets-server.huggingface.co/rows"
             "?dataset=nateraw%2Fpascal-voc-2012&config=default&split=train")
_DTD_ROWS = ("https://datasets-server.huggingface.co/rows"
             "?dataset=tanganke%2Fdtd&config=default&split=train")

# DTD IS MOSTLY PATTERNS, NOT MATERIALS. Of its 47 classes, most are abstract
# design motifs — chequered, polka-dotted, zigzagged, paisley, spiralled — which
# is not what a surface looks like. Andrew: "the materials should be real world
# materials and do not look like they are." These are the classes that are an
# actual substance photographed close up: stone, wood, fabric, rust, rock.
MATERIAL_CLASSES = {
    "cracked", "crystalline", "fibrous", "grooved", "knitted", "marbled",
    "matted", "porous", "potholed", "scaly", "stratified", "veined", "woven",
    "wrinkled", "bumpy", "pitted", "braided", "honeycombed", "interlaced",
    "meshed", "stained", "flecked", "blotchy",
}
DTD_NAMES = (
    "banded blotchy braided bubbly bumpy chequered cobwebbed cracked "
    "crosshatched crystalline dotted fibrous flecked freckled frilly gauzy "
    "grid grooved honeycombed interlaced knitted lacelike lined marbled "
    "matted meshed paisley perforated pitted pleated polka-dotted porous "
    "potholed scaly smeared spiralled sprinkled stained stratified striped "
    "studded swirly veined waffled woven wrinkled zigzagged").split()

# Classes worth keeping: things with a coherent shape. A "table" or "sofa"
# silhouette is mostly a rectangle, which would put the box back.
KEEP = ("cat", "dog", "bird", "horse", "sheep", "cow", "aeroplane", "car",
        "bus", "motorbike", "bicycle", "boat", "person")


def _voc_palette() -> np.ndarray:
    """The standard VOC colour map. Class k has a fixed RGB, so a damaged mask
    can be snapped back to the nearest class."""
    p = np.zeros((256, 3), np.int64)
    for i in range(256):
        r = g = b = 0
        c = i
        for j in range(8):
            r |= ((c >> 0) & 1) << (7 - j)
            g |= ((c >> 1) & 1) << (7 - j)
            b |= ((c >> 2) & 1) << (7 - j)
            c >>= 3
        p[i] = (r, g, b)
    return p[:21]


def _fetch(url: str, timeout: float = 30.0) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "spot/1.0"})
    return urllib.request.urlopen(req, timeout=timeout).read()


def _rows(base: str, offset: int, length: int) -> list:
    u = f"{base}&offset={offset}&length={length}"
    return json.loads(_fetch(u))["rows"]


def _erode(mask: np.ndarray, k: int = 2) -> np.ndarray:
    """Shrink the silhouette by k pixels. The re-encoded mask smears at object
    boundaries; eroding drops that band. Small and correct beats full and
    contaminated — a contaminated edge would teach the model to call background
    pixels truth, which is the exact defect the cutouts exist to remove."""
    m = mask.astype(bool)
    for _ in range(max(0, k)):
        e = m.copy()
        e[1:, :] &= m[:-1, :]
        e[:-1, :] &= m[1:, :]
        e[:, 1:] &= m[:, :-1]
        e[:, :-1] &= m[:, 1:]
        m = e
    return m


def _largest_component(mask: np.ndarray) -> np.ndarray:
    """Keep only the biggest connected blob. VOC frames often hold several
    instances of a class; one object per cutout keeps 'which object is this
    pixel' unambiguous, which the separation metric depends on."""
    lab = np.zeros(mask.shape, np.int32)
    cur = 0
    best, best_n = None, 0
    for sy in range(mask.shape[0]):
        for sx in range(mask.shape[1]):
            if not mask[sy, sx] or lab[sy, sx]:
                continue
            cur += 1
            stack = [(sy, sx)]
            lab[sy, sx] = cur
            n = 0
            while stack:
                y, x = stack.pop()
                n += 1
                for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    yy, xx = y + dy, x + dx
                    if (0 <= yy < mask.shape[0] and 0 <= xx < mask.shape[1]
                            and mask[yy, xx] and not lab[yy, xx]):
                        lab[yy, xx] = cur
                        stack.append((yy, xx))
            if n > best_n:
                best, best_n = cur, n
    return (lab == best) if best else mask


def ensure_cutouts(want: int = 60, size: int = 256, per_class: int = 6,
                   verbose: bool = True) -> int:
    """Object cutouts with true silhouettes. Idempotent — resumes if partial."""
    from PIL import Image
    CUTOUT_DIR.mkdir(exist_ok=True)
    have = sorted(p for p in CUTOUT_DIR.glob("*.png") if "_mask" not in p.name)
    if len(have) >= want:
        return len(have)

    pal = _voc_palette()
    counts: dict = {}
    for p in have:
        counts[p.stem.rsplit("_", 1)[0]] = counts.get(p.stem.rsplit("_", 1)[0], 0) + 1
    saved = len(have)
    # RESUME WHERE THE LAST CALL STOPPED. Each candidate row costs two HTTP
    # fetches before it can even be judged, so restarting at offset 0 would
    # re-download everything already rejected. The cursor makes the fetch
    # interruptible, which matters because it is slow enough to be interrupted.
    cur = CUTOUT_DIR / "_cursor.json"
    try:
        offset = int(json.loads(cur.read_text())["offset"])
    except Exception:
        offset = 0
    if verbose:
        print(f"  cutouts: have {saved}, want {want}, resuming at row {offset}")

    while saved < want and offset < 1600:
        try:
            rows = _rows(_VOC_ROWS, offset, 20)
        except Exception as exc:
            if verbose:
                print(f"    fetch failed at offset {offset}: {exc!r}")
            break
        offset += 20
        try:
            cur.write_text(json.dumps({"offset": offset}))
        except OSError:
            pass
        for rr in rows:
            if saved >= want:
                break
            row = rr["row"]
            try:
                img = np.array(Image.open(io.BytesIO(
                    _fetch(row["image"]["src"]))).convert("RGB"))
                msk = np.array(Image.open(io.BytesIO(
                    _fetch(row["mask"]["src"]))).convert("RGB")).astype(np.int64)
            except Exception:
                continue
            d = ((msk[:, :, None, :] - pal[None, None, :, :]) ** 2).sum(-1)
            idx = d.argmin(-1)
            idx[np.sqrt(d.min(-1)) > 40] = 0          # too far from any class
            for k in np.unique(idx):
                if saved >= want or k == 0 or VOC[k] not in KEEP:
                    continue
                name = VOC[k]
                if counts.get(name, 0) >= per_class:
                    continue
                sel = _erode(_largest_component(idx == k), 2)
                if sel.mean() < 0.06:                  # too small to be a shape
                    continue
                ys, xs = np.where(sel)
                y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
                side = max(y1 - y0, x1 - x0)
                cy, cx = (y0 + y1) // 2, (x0 + x1) // 2
                y0 = max(0, cy - side // 2); x0 = max(0, cx - side // 2)
                crop = img[y0:y0 + side, x0:x0 + side]
                cmask = sel[y0:y0 + side, x0:x0 + side]
                # QUALITY FLOOR. A 40px source upscaled to 256 is a blur with a
                # silhouette around it, and the per-pixel claim on it is empty.
                # Andrew: "none of the images are of a good enough quality."
                if crop.shape[0] < 110 or crop.shape[1] < 110:
                    continue
                ci = Image.fromarray(crop).resize((size, size), Image.BILINEAR)
                cm = Image.fromarray((cmask * 255).astype(np.uint8)).resize(
                    (size, size), Image.NEAREST)
                if np.array(cm).mean() / 255.0 < 0.10:
                    continue
                n = counts.get(name, 0)
                ci.save(CUTOUT_DIR / f"{name}_{n:03d}.png")
                cm.save(CUTOUT_DIR / f"{name}_{n:03d}_mask.png")
                counts[name] = n + 1
                saved += 1
    if verbose:
        print(f"  cutouts: {saved} saved -> "
              + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    return saved


def ensure_materials(want: int = 40, size: int = 256, verbose: bool = True) -> int:
    """REAL MATERIAL surfaces — stone, fabric, rust, wood — not design motifs.
    Filtered to MATERIAL_CLASSES; everything else in DTD is skipped."""
    from PIL import Image
    MATERIAL_DIR.mkdir(exist_ok=True)
    have = sorted(MATERIAL_DIR.glob("*.png"))
    if len(have) >= want:
        return len(have)
    saved = len(have)
    counts: dict = {}
    for q in have:
        c = q.stem.rsplit("_", 1)[0]
        counts[c] = counts.get(c, 0) + 1
    if verbose:
        print(f"  materials: have {saved}, want {want}")

    # STRIDE ACROSS THE DATASET, DO NOT WALK IT. DTD rows are ordered by class,
    # so reading sequentially returned forty "blotchy" and nothing else. Sampling
    # spread-out offsets hits every class; the per-class cap then keeps any one
    # surface from dominating, which matters because a material that appears
    # forty times is closer to a fixed backdrop than to a material.
    per_class = max(2, want // 8)
    # A CURSOR here too — the rate limit means one call rarely finishes the set,
    # and restarting at offset 0 re-requests everything already rejected, which
    # is what kept this stuck at 15 materials across three attempts.
    curm = MATERIAL_DIR / "_cursor.json"
    try:
        start = int(json.loads(curm.read_text())["i"])
    except Exception:
        start = 0
    probes = list(range(0, 1880, 23))[start:]
    import time as _time
    for pi, offset in enumerate(probes, start + 1):
        try:
            curm.write_text(json.dumps({"i": pi}))
        except OSError:
            pass
        _time.sleep(0.35)          # stay under the datasets-server rate limit
        if saved >= want:
            break
        try:
            rows = _rows(_DTD_ROWS, offset, 4)
        except Exception as exc:
            # 429 is the datasets-server rate limit, not a failure. Backing off
            # and carrying on is the difference between 15 materials and 40;
            # the first version treated it as fatal and stopped a third of the
            # way in with three classes.
            if "429" in repr(exc):
                import time as _t
                _t.sleep(2.0)
                try:
                    rows = _rows(_DTD_ROWS, offset, 4)
                except Exception:
                    continue
            else:
                if verbose:
                    print(f"    fetch failed at offset {offset}: {exc!r}")
                continue
        for rr in rows:
            if saved >= want:
                break
            lab = rr["row"].get("label")
            name = (DTD_NAMES[int(lab)] if isinstance(lab, int)
                    and 0 <= int(lab) < len(DTD_NAMES) else str(lab))
            if name not in MATERIAL_CLASSES or counts.get(name, 0) >= per_class:
                continue
            try:
                im = Image.open(io.BytesIO(
                    _fetch(rr["row"]["image"]["src"]))).convert("RGB")
            except Exception:
                continue
            s_ = min(im.size)
            l = (im.size[0] - s_) // 2
            t = (im.size[1] - s_) // 2
            im = im.crop((l, t, l + s_, t + s_)).resize((size, size), Image.BILINEAR)
            im.save(MATERIAL_DIR / f"{name}_{saved:03d}.png")
            counts[name] = counts.get(name, 0) + 1
            saved += 1
    if verbose:
        print(f"  materials: {saved} saved -> "
              + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    return saved


def load_cutouts(size: int, channels: int = 3):
    """[(image [C,H,W] in [-1,1], silhouette [H,W] 0/1, class name), ...]"""
    from PIL import Image
    out = []
    for p in sorted(CUTOUT_DIR.glob("*.png")):
        if "_mask" in p.name:
            continue
        mp = p.with_name(p.stem + "_mask.png")
        if not mp.exists():
            continue
        im = np.asarray(Image.open(p).convert("RGB").resize((size, size),
                                                            Image.BILINEAR),
                        dtype=np.float32) / 127.5 - 1.0
        mk = np.asarray(Image.open(mp).convert("L").resize((size, size),
                                                           Image.NEAREST),
                        dtype=np.float32) / 255.0
        arr = im.transpose(2, 0, 1)[:channels]
        # the FULL stem, not just the class: replicas must be distinguishable
        # in the record, and "aeroplane" three times hides which file was used
        out.append((np.ascontiguousarray(arr), (mk > 0.5).astype(np.float32),
                    p.stem))
    return out


def load_materials(size: int, channels: int = 3):
    from PIL import Image
    out = []
    for p in sorted(MATERIAL_DIR.glob("*.png")):
        im = np.asarray(Image.open(p).convert("RGB").resize((size, size),
                                                            Image.BILINEAR),
                        dtype=np.float32) / 127.5 - 1.0
        out.append(np.ascontiguousarray(im.transpose(2, 0, 1)[:channels]))
    return out


def main() -> int:
    print("=" * 74)
    print("FETCHING CUTOUTS AND MATERIALS")
    print("=" * 74)
    ensure_cutouts()
    ensure_materials()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
