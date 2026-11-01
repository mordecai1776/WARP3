# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/photos.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/photos.py
#  Used by   : train.py (_write_viz, once per measured rung), gui.py (PHOTOS
#              tab), tests.
#  Uses      : numpy, torch (guarded), PIL (guarded); photos/ in the project.
#  Description:
#    THE MODELS LOOKING AT REAL PHOTOGRAPHS, WHILE THEY TRAIN.
#
#    Everything this experiment trains on and every scene it is measured on is
#    GENERATED — wireframes, declared-frequency surfaces, mixed-family void.
#    Nothing in the run has ever shown a model a photograph, so nobody has been
#    able to watch what the per-pixel map does with real texture as depth
#    increases. That is what this is for.
#
#    THIS PRODUCES NO SCORE, AND THAT IS DELIBERATE. A photograph has no target
#    mask. There is nothing to be right about, so there is no AUC, no excess,
#    no p-value, and nothing here ever reaches a row, a report or a test. It is
#    a LOOK, not a measurement. Every other number in this project earns its
#    place by having a proven endpoint beside it — a location-only map reads
#    0.00, a generic-edge map reads 1 — and a photograph can offer neither.
#
#    That distinction is load-bearing. This project has three times been misled
#    by a number that looked like evidence, and a striking picture is more
#    persuasive than any of them. So the picture is shown and nothing is
#    claimed from it. docs/ANALYSIS_PLAN.md lists it under EXPLORATORY.
#
#    WHAT MAKES IT READABLE ACROSS DEPTH
#      - THE SAME PHOTOGRAPHS EVERY RUNG. They are a fixed, held-out set, so a
#        change between rung 147 and rung 100,000 is the model changing, never
#        the picture. This is the "nothing frozen where it should vary, and
#        held-out sets never vary" rule pointing the other way for once.
#      - ONE FIXED COLOUR SCALE, never per-map normalisation. Scaling each map
#        by its own maximum makes a faint map and a saturated one look
#        identical — which is the destructive-average mistake wearing a
#        different hat.
#      - THE UNTRAINED CONTROL IS DRAWN BESIDE THEM. A fresh network is not
#        blank; without its map next to the trained one a striking picture
#        proves nothing.
#
#    NOTHING IS DOWNLOADED, here as everywhere else in this project. The images
#    are files in photos/ that a person put there.
#  User intention (Andrew 2026-07-30):
#    "I just want to see the models do a test on a regular image to see what
#    that looks like. It should be a complicated of a image as can be found."
#    And then: "I told you I want to see it in the training put it in there
#    with 5 other pictures."
# ============================================================================
from __future__ import annotations

from pathlib import Path

import numpy as np

PROJECT = Path(__file__).resolve().parent.parent
PHOTO_DIR = PROJECT / "photos"

# The long side the photograph is shown to the model at. 384 is the training
# canvas, so structures land at the pixel scale the filters were tuned on — a
# 2-4 px stroke is 2-4 px here too. A photograph has no correct scale of its
# own, so matching the training canvas is the only principled choice available.
WORK_PX = 384

# What lands in viz.json. Kept small: this payload is re-read by the GUI every
# refresh, and a 14 MB viz.json is what froze the window once already.
THUMB_PX = 128

SUFFIXES = (".png", ".jpg", ".jpeg", ".bmp", ".webp")


def readable() -> tuple:
    """Can these images actually be decoded? Returns (ok, reason).

    PILLOW IS THE ONLY DEPENDENCY THIS PROJECT HAS THAT IS NOT TORCH OR NUMPY,
    and it arrived with this file. Without this check its absence is SILENT:
    `look` catches the ImportError per image, skips them all, and the tab says
    "no images yet" while five photographs sit in the folder. A person would
    conclude the feature does not work rather than that one package is missing.
    "Nothing stale may pose as live" applies to absences too.
    """
    try:
        from PIL import Image  # noqa: F401
    except Exception as exc:
        return False, ("Pillow is not installed, so the images cannot be "
                       "decoded - run:  py -3.11 -m pip install pillow "
                       f"   ({exc!r})")
    return True, ""


def available() -> list:
    """The photographs, in a FIXED deterministic order.

    Sorted by name so the panel order cannot drift between rungs or machines —
    the same picture is always in the same place, which is what makes watching
    it across depth possible.
    """
    if not PHOTO_DIR.is_dir():
        return []
    return sorted((p for p in PHOTO_DIR.iterdir()
                   if p.suffix.lower() in SUFFIXES), key=lambda p: p.name)


def load(path: Path, work_px: int = WORK_PX):
    """One photograph as [1,C,H,W] in [-1,1], and its RGB thumbnail."""
    from PIL import Image
    im = Image.open(path).convert("RGB")
    if max(im.size) != work_px:
        s = work_px / max(im.size)
        im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))),
                       Image.LANCZOS)
    a = np.asarray(im, dtype=np.float32) / 255.0
    x = (a.transpose(2, 0, 1) * 2.0 - 1.0)[None]
    return x, im


def _thumb_rgb(im, px: int = THUMB_PX):
    from PIL import Image
    t = im.copy()
    if max(t.size) != px:
        s = px / max(t.size)
        t = t.resize((max(1, int(t.width * s)), max(1, int(t.height * s))),
                     Image.LANCZOS)
    return np.asarray(t, dtype=np.uint8).tolist()


def _thumb_map(m: np.ndarray, px: int = THUMB_PX):
    """The score map, decimated by STRIDE not interpolation.

    Striding is what the rest of this project does for every thumbnail: an
    interpolated map invents intermediate values that the model never produced,
    and on a per-pixel map those are exactly the thing being looked at.
    """
    # CEIL, not floor. `int(384/128)` is 2, which leaves a 192-wide thumbnail
    # — half again the size asked for, on a payload the GUI re-reads on every
    # refresh. Measured: five photographs pushed viz.json to 6.5 MB, and 14 MB
    # is what froze the window once already (BUILD_LOG 2026-07-26).
    s = max(1, -(-max(m.shape) // int(px)))
    # 3 decimals, not 4. The map is a tanh output being drawn as ~120 colour
    # steps; the fourth decimal cannot be seen and costs a fifth of the file.
    return np.round(m[::s, ::s], 3).tolist()


def look(net, photos=None, device=None, work_px: int = WORK_PX) -> list:
    """Run one network over every photograph. Returns view payloads.

    No score is computed and none can be: there is no target mask to compare
    against. The `stats` are descriptive shape-of-the-map numbers, present so
    the panel can be read at all, and they are not results.
    """
    import torch
    out = []
    for path in (photos if photos is not None else available()):
        try:
            x, im = load(path, work_px)
            with torch.inference_mode():
                m = net.pixel_map(torch.from_numpy(x).to(device))[0]
            m = m.detach().cpu().numpy()
        except Exception:
            # A view must never be a reason for a run to stop.
            continue
        out.append({
            "name": path.name,
            "rgb": _thumb_rgb(im),
            "map": _thumb_map(m),
            "stats": {
                "mean": round(float(m.mean()), 4),
                "sd": round(float(m.std()), 4),
                "max": round(float(m.max()), 4),
                "positive_fraction": round(float((m > 0).mean()), 4),
            },
        })
    return out


def look_with_control(net, untrained_net, device=None) -> dict:
    """Trained and untrained over the same photographs, for one payload.

    The control is not optional. Every headline in this project is reported
    against a fresh network of the same architecture because a fresh network is
    not blank — it responds to whatever local contrast an image happens to
    carry. A photograph is the case where that is easiest to forget, because
    the picture is doing the persuading rather than a number.
    """
    photos = available()
    if not photos:
        return {"photos": [], "note": "no images in photos/ - drop any "
                                      ".png or .jpg in and they appear here"}
    ok, why = readable()
    if not ok:
        # NAME THE CAUSE. An empty panel that cannot say why it is empty is
        # the same failure mode as a stale file posing as a live one.
        return {"photos": [], "note": why, "found": [p.name for p in photos]}
    trained = look(net, photos, device)
    control = look(untrained_net, photos, device) if untrained_net is not None else []
    by_name = {c["name"]: c for c in control}
    for t in trained:
        c = by_name.get(t["name"])
        if c is not None:
            t["untrained_map"] = c["map"]
            t["untrained_stats"] = c["stats"]
    return {"photos": trained, "work_px": WORK_PX, "thumb_px": THUMB_PX}
