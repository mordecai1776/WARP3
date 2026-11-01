# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/data.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/data.py
#  Used by   : run_all.py, RUN_SPOT.bat, tests.
#  Uses      : (stdlib) urllib, json, hashlib, io; PIL.
#  Description:
#    The data step, as small as the test. The core experiment trains ONE image
#    against VOID (random pixels) — so all we need are a few real images to
#    serve as the single points of truth; a labeled probe set measures the
#    premise, and a non-void pool supports only the void-ratio alteration. The
#    core negative is generated void. Fetches a small CIFAR animal sample from
#    the HF rows API. Every source image is sha-bound in the manifest.
#  User intention (Andrew 2026-07-20):
#    "It is a simple test ... train against a void negative, that is it."
# ============================================================================
from __future__ import annotations

import hashlib
import io
import json
import urllib.request
from pathlib import Path

# STL-10, NOT CIFAR-10 (Andrew 2026-07-25: "we need a set of better images the
# ones we have are of very low resolution"). CIFAR is 32x32 — at that size the
# truth had to be UPSCALED into the canvas, so most of what the model saw was
# interpolation rather than detail, and a per-pixel structure claim on a 32px
# source is close to meaningless. STL-10 is 96x96 from the same kind of source
# and carries six animal classes that overlap the old set almost exactly
# (frog is replaced by monkey — STL-10 has no frog).
API_ROOT = ("https://datasets-server.huggingface.co/rows"
            "?dataset=tanganke%2Fstl10&config=default")
TRAIN_API = API_ROOT + "&split=train"
TEST_API = API_ROOT + "&split=test"
# STL-10 label order: airplane bird car cat deer dog horse monkey ship truck
ANIMALS = {1: "bird", 3: "cat", 4: "deer", 5: "dog", 6: "horse", 7: "monkey"}


def _img_src(row):
    """The image column is named 'img' in CIFAR-10 and 'image' in STL-10.
    Read whichever is present rather than hardcoding one — switching datasets
    should not mean hunting KeyErrors through the fetch path."""
    cell = row.get("image") or row.get("img")
    if not isinstance(cell, dict) or "src" not in cell:
        raise KeyError("no image column in row: %s" % list(row))
    return cell["src"]


import time as _time


def _fetch(url, *, attempts: int = 6):
    """GET with retry + backoff. The HF datasets-server returns transient 502/
    503 and times out under load — a single hiccup must not kill the whole
    fetch. Retries on server errors and network errors, backing off; raises the
    last error only after `attempts`."""
    import urllib.error
    delay = 1.5
    last = None
    for i in range(attempts):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code in (429, 500, 502, 503, 504):   # transient server side
                _time.sleep(delay); delay = min(delay * 2, 30); continue
            raise
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last = exc
            _time.sleep(delay); delay = min(delay * 2, 30); continue
    raise RuntimeError(f"fetch failed after {attempts} attempts: {url[:80]} — {last}")


def _get_json(url, *, attempts: int = 6):
    return json.loads(_fetch(url, attempts=attempts).decode("utf-8"))


def _get_bytes(url):
    return _fetch(url)


def _ensure_confirmation_probes(root, man, probes_per_class):
    """Fetch a CIFAR-10 test-split set never used for stopping.

    `probes/` remains the repeated validation set. `test_probes/` is opened
    only once for a frozen model that passed the preregistered validation gate.
    Existing manifests are migrated without changing their original images.
    """
    from PIL import Image

    dest = Path(root) / "test_probes"
    dest.mkdir(exist_ok=True)
    records = man.setdefault("test_probes", {})
    # COUNT FROM DISK, not from the manifest — the manifest is written only on
    # full success, so counting records restarted this fetch from zero every
    # attempt and it could never complete on a slow link (same defect as the
    # train-split loop).
    need = {
        cls: max(0, probes_per_class - len(list(dest.glob(f"{cls}_*.png"))))
        for cls in ANIMALS.values()
    }
    if any(v < probes_per_class for v in need.values()):
        print(f"[spot] confirmation probes still needed: "
              f"{ {c: v for c, v in need.items() if v} }")
    offset = 0
    while any(need.values()) and offset < 10000:
        # FAIL FAST on the sealed set. Full backoff is ~60s per page over six
        # attempts, and this data is optional — a rate limit here must not make
        # a multi-day training run sit and wait for images it will never read.
        page = _get_json(
            f"{TEST_API}&offset={offset}&length=100",
            attempts=2).get("rows", [])
        for rec in page:
            lab = rec["row"].get("label")
            if lab not in ANIMALS:
                continue
            cls = ANIMALS[lab]
            if need[cls] <= 0:
                continue
            i = probes_per_class - need[cls]
            raw = _get_bytes(_img_src(rec["row"]))
            name = f"{cls}_{i}.png"
            Image.open(io.BytesIO(raw)).convert("RGB").save(dest / name)
            records[name] = {
                "row_idx": rec["row_idx"],
                "sha256": hashlib.sha256(raw).hexdigest(),
                "class": cls,
                "split": "test",
                "role": "untouched_confirmation",
            }
            need[cls] -= 1
        offset += 100
    short = {cls: count for cls, count in need.items() if count}
    if short:
        raise RuntimeError(
            f"confirmation probe fetch incomplete: {short} — rerun")
    man["schema_version"] = 3
    man["validation_probes"] = man.get(
        "validation_probes", man.get("probes", {}))
    man["roles"] = {
        "probes": "repeated_validation_and_stopping",
        "test_probes": "single_use_confirmation",
    }
    return man



def _try_confirmation_probes(root, man, probes_per_class):
    """Fetch the sealed set if we can — but NEVER let it stop a run.

    A live run died here on HTTP 429 while fetching test_probes. That set is
    the SEALED confirmation data: training never reads it, and it is opened
    once, at the very end, for a frozen model. Letting an optional asset abort
    a multi-day training run — after every image training actually needs was
    already on disk — is the wrong failure. The fetch resumes from disk, so a
    later attempt continues rather than restarting.
    """
    try:
        return _ensure_confirmation_probes(root, man, probes_per_class)
    except Exception as exc:
        have = len(list((Path(root) / "test_probes").glob("*.png")))
        print(f"[spot] confirmation set incomplete ({have}/"
              f"{probes_per_class * len(ANIMALS)}): {type(exc).__name__}. "
              f"TRAINING PROCEEDS — the sealed set is not used for training "
              f"and will resume on a later launch.")
        return man



def _backfill_from_disk(root, man):
    """Record images that were already on disk when the fetch resumed.

    The resume fix counts existing files so a retry continues — but the
    manifest only ever recorded what THAT attempt downloaded. When every image
    was already present, the run wrote a manifest with `truths: 0, probes: 0`:
    provenance for the actual training data silently missing, and
    real_class_ANALYSIS_ONLY empty so nothing downstream could tell which class
    each truth was. The pixels were fine; the record of them was not.

    sha256 is recomputed from the file, so integrity is real. row_idx cannot be
    recovered for a pre-existing file and is marked null rather than guessed.
    Truth classes follow the same cycling rule the fetcher uses (sorted class
    names, one per truth in order) and are marked inferred, not measured.
    """
    root = Path(root)
    turn = sorted(ANIMALS.values())
    for name, sub, rec_key in (("truths", "truth", "truths"),
                               ("probes", "probes", "probes"),
                               ("negatives_pool", "negatives_pool", "negatives_pool")):
        recs = man.setdefault(rec_key, {})
        d = root / sub
        if not d.exists():
            continue
        for f in sorted(d.glob("*.png")):
            if f.name in recs:
                continue
            entry = {"row_idx": None,
                     "sha256": hashlib.sha256(f.read_bytes()).hexdigest(),
                     "provenance": "backfilled from disk on resume"}
            if rec_key == "truths":
                i = int(f.stem[1:]) if f.stem[1:].isdigit() else 0
                entry["real_class_ANALYSIS_ONLY"] = turn[i % len(turn)]
                entry["class_source"] = "INFERRED from fetch order, not recorded"
            else:
                entry["class"] = f.stem.split("_")[0]
            recs[f.name] = entry


def ensure_dataset(root, *, truths_count: int = 6, pool_count: int = 30,
                   probes_per_class: int = 12) -> dict:
    """Fetch `truths_count` real images as the single points of truth, plus a
    small NON-VOID pool used only when the void ratio is < 1.0 (to characterize
    what lowering the void does). Idempotent (manifest-cached)."""
    root = Path(root)
    ds = root / "dataset"; ds.mkdir(parents=True, exist_ok=True)
    truths = root / "truth"; truths.mkdir(exist_ok=True)
    pool = root / "negatives_pool"; pool.mkdir(exist_ok=True)
    probes = root / "probes"; probes.mkdir(exist_ok=True)
    manifest_path = ds / "manifest.json"
    if manifest_path.exists():
        man = json.loads(manifest_path.read_text(encoding="utf-8"))
        man = _try_confirmation_probes(root, man, probes_per_class)
        manifest_path.write_text(
            json.dumps(man, indent=1), encoding="utf-8")
        return man
    from PIL import Image
    turn = sorted(ANIMALS.values())
    man = {"schema_version": 3,
           "source": "huggingface datasets-server rows API",
           "dataset": "tanganke/stl10 (96x96)",
           "note": "truth real classes ANALYSIS ONLY; negatives_pool = non-void imagery "
                   "for void_fraction<1 arms",
           "truths": {}, "negatives_pool": {}, "probes": {}}
    # RESUME FROM DISK (Andrew 2026-07-25). The manifest is only written on
    # full success, so every retry used to restart from offset 0 and re-download
    # everything already fetched — with 96px STL-10 images a slow link could
    # never finish, and the run would die on "fetch incomplete" having actually
    # made progress each time. Counting what is already saved makes each attempt
    # pick up where the last one stopped.
    ti = len(list(truths.glob("t*.png")))
    pi = len(list(pool.glob("neg*.png")))
    need_t = max(0, truths_count - ti)
    need_p = max(0, pool_count - pi)
    need_pr = {c: max(0, probes_per_class - len(list(probes.glob(f"{c}_*.png"))))
               for c in ANIMALS.values()}
    if ti or pi or any(probes_per_class - v for v in need_pr.values()):
        print(f"[spot] resuming fetch: truths {ti}/{truths_count}, "
              f"pool {pi}/{pool_count}, probes still needed {need_pr}")
    offset = 0
    while (need_t > 0 or need_p > 0 or any(v > 0 for v in need_pr.values())) and offset < 12000:
        for rec in _get_json(
                f"{TRAIN_API}&offset={offset}&length=100").get("rows", []):
            lab = rec["row"].get("label")
            if lab not in ANIMALS:
                continue
            if need_t > 0 and ANIMALS[lab] == turn[ti % len(turn)]:
                raw = _get_bytes(_img_src(rec["row"]))
                Image.open(io.BytesIO(raw)).convert("RGB").save(truths / f"t{ti:03d}.png")
                man["truths"][f"t{ti:03d}.png"] = {"row_idx": rec["row_idx"],
                    "sha256": hashlib.sha256(raw).hexdigest(),
                    "real_class_ANALYSIS_ONLY": ANIMALS[lab]}
                ti += 1; need_t -= 1
            elif need_p > 0:
                raw = _get_bytes(_img_src(rec["row"]))
                Image.open(io.BytesIO(raw)).convert("RGB").save(pool / f"neg{pi:03d}.png")
                man["negatives_pool"][f"neg{pi:03d}.png"] = {"row_idx": rec["row_idx"],
                    "sha256": hashlib.sha256(raw).hexdigest(), "class": ANIMALS[lab]}
                pi += 1; need_p -= 1
            elif need_pr.get(ANIMALS[lab], 0) > 0:
                cls = ANIMALS[lab]; i = probes_per_class - need_pr[cls]
                raw = _get_bytes(_img_src(rec["row"]))
                Image.open(io.BytesIO(raw)).convert("RGB").save(probes / f"{cls}_{i}.png")
                man["probes"][f"{cls}_{i}.png"] = {"row_idx": rec["row_idx"],
                    "sha256": hashlib.sha256(raw).hexdigest(), "class": cls}
                need_pr[cls] -= 1
            if need_t == 0 and need_p == 0 and not any(v > 0 for v in need_pr.values()):
                break
        offset += 100
    short_pr = {c: v for c, v in need_pr.items() if v > 0}
    if need_t > 0 or need_p > 0 or short_pr:
        raise RuntimeError(f"fetch incomplete: truths {need_t}, pool {need_p}, probes {short_pr} — rerun")
    _backfill_from_disk(root, man)
    man = _try_confirmation_probes(root, man, probes_per_class)
    manifest_path.write_text(json.dumps(man, indent=1), encoding="utf-8")
    return man


if __name__ == "__main__":
    m = ensure_dataset(Path(__file__).resolve().parent.parent)
    print(json.dumps({"truths": len(m["truths"]), "pool": len(m["negatives_pool"])}, indent=1))
