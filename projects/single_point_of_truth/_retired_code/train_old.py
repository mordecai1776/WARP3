# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/train.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/train.py
#  Used by   : run.py, battery.py, tests.
#  Uses      : torch (guarded); spot/{config,determinism,truth,augment,
#              negatives,model}; (stdlib) json, pathlib, time.
#  Description:
#    The BATCHED braid: one optimizer step = a mixed batch of `batch_size`
#    positives (+1) and `batch_size` negatives (-1) in a single update — the
#    paired signal that leaves the zero-attractor the 1:1 alternation sat in.
#    The optimizer honors the internal factors (lr, momentum). Samples are
#    ABSOLUTE-index addressed (resume-safe). Every checkpoint carries the
#    config sha (all internal factors inside) and the truth sha.
#    MEMORIZATION TRACKER: mem/void/nonvoid + t_memorize.
#  User intention (Andrew 2026-07-20):
#    "Fix by training in batches ... account for learning rate ... test across
#    all changeable factors."
# ============================================================================
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np

from spot.config import SpotConfig
from spot.determinism import harden
from spot.truth import load_truth
from spot.augment import random_augment, presence_probe_set
from spot import negatives
from spot import compose
from spot import reform as reform_mod
from spot import phase as phase_mod
from spot.balance import FluidBalance
# BatchSource owns BOTH paths and picks by measurement, so train.py has one
# call site and there is no second copy of the counter arithmetic.
from spot.gpu_compose import BatchSource

import os
_VERBOSE = os.environ.get("SPOT_QUIET") != "1"
from spot import model as spot_model


def _load_pool(pool_dir, cfg):
    if pool_dir is None:
        return []
    return [load_truth(p, cfg.image_size, cfg.channels)["array"]
            for p in sorted(Path(pool_dir).glob("*.png"))]


def _mem_probe(net, cfg, ta, pool, device):
    """Positives = the truth (augmented) FLOATING in a bigger random canvas;
    negatives = all-random canvases. Mastery = augments accepted AND void
    rejected, on the aggregate (top-q) score. The model must find the concept
    somewhere in the noise."""
    import torch
    k = cfg.mem_probe_k
    pos = [compose.positive(ta, cfg, 10_000 + i, "mem-pos")[0] for i in range(max(k, 20))]
    negs = [compose.negative(cfg, 20_000 + i, "mem-neg")[0] for i in range(k)]
    with torch.no_grad():
        ps = [float(net(torch.from_numpy(c[None]).to(device)).item()) for c in pos]
        ns = [float(net(torch.from_numpy(c[None]).to(device)).item()) for c in negs]
    aug_mastery = sum(1 for v in ps if v > 0) / len(ps)
    void_reject = sum(1 for v in ns if v < 0) / len(ns)
    # WEAKEST REGISTERED SCALE, measured — not copied from aug_mastery as it
    # was (a faked outcome dimension carrying real utility weight). The
    # smallest presence is the hard case: the truth at native size in a canvas
    # 16x its area. Averaged mastery hides total failure there.
    from spot.augment import context_scales, enumerate_grid, apply, embed_in_void
    from spot.determinism import counter_rng
    _lv = context_scales(cfg); _small = float(_lv[0])
    _grid = enumerate_grid(cfg)
    _weak = []
    for i in range(20):
        _r = counter_rng(cfg.seed, 30_000 + i, "weak-pick")
        _t = apply(ta, _grid[int(_r.integers(0, len(_grid)))])
        _weak.append(embed_in_void(_t, cfg, 30_000 + i, "weak", scale=_small))
    with torch.no_grad():
        _ws = [float(net(torch.from_numpy(c[None]).to(device)).item()) for c in _weak]
    weakest = sum(1 for v in _ws if v > 0) / len(_ws)
    mem_score = sum(ps) / len(ps)
    void_score = sum(ns) / len(ns)
    mastery = (aug_mastery + void_reject) / 2
    return {"mem_score": round(mem_score, 4), "void_score": round(void_score, 4),
            "nonvoid_score": None,
            "augment_mastery": round(aug_mastery, 4),
            "void_reject": round(void_reject, 4),
            "weakest_presence_scale_mastery": round(weakest, 4),
            "mastery": round(mastery, 4),
            "separation": round(mem_score - void_score, 4)}


def _concept_probe(net, class_tensors, device):
    """THE CONCEPT SIGNAL (Andrew 2026-07-24): the model will never NAME a label
    — but if it learned the image as a CONCEPT rather than memorized the pixels,
    every image of a given label scores the SAME way (all cats alike, all dogs
    alike), even labels that aren't its truth. That is variance-explained-by-
    label: eta2 = between-label variance / total variance of the model's scores
    over the labeled probes. A memorizer's scores are idiosyncratic per image
    (eta2 ~ the chance floor); a concept model's scores group by label (eta2
    high). We report the EXCESS over the chance floor (k-1)/(N-1)."""
    import torch
    if not class_tensors or len(class_tensors) < 2:
        return {}
    # Each probe image is scored at SEVERAL random placements and averaged, so
    # a label's score reflects the image, not the lottery of where it happened
    # to land in the canvas (Andrew 2026-07-24 — same class of bug as the frozen
    # viz sample). Forward passes are chunked to keep GPU memory flat.
    groups, all_s = {}, []
    per_image = {}
    with torch.no_grad():
        for cls, t in class_tensors.items():
            if t.dim() == 5:                      # [n_img, placements, C, H, W]
                n_img, reps = t.shape[0], t.shape[1]
                flat = t.reshape(n_img * reps, *t.shape[2:])
            else:                                 # [n_img, C, H, W]
                n_img, reps = t.shape[0], 1
                flat = t
            outs = []
            for i in range(0, flat.shape[0], 32):
                outs += [float(v) for v in
                         net(flat[i:i + 32].to(device)).reshape(-1).tolist()]
            sc = [sum(outs[i * reps:(i + 1) * reps]) / reps for i in range(n_img)]
            groups[cls] = sc; all_s += sc
            # keep the PER-IMAGE score, keyed the same way the sources are, so
            # difference_ordering can pair each score with that image's real
            # similarity to the truth
            for _i, _v in enumerate(sc):
                per_image[(cls, _i)] = _v
    n = len(all_s)
    if n < 3:
        return {}
    grand = sum(all_s) / n
    total = sum((x - grand) ** 2 for x in all_s)
    between = sum(len(g) * ((sum(g) / len(g)) - grand) ** 2 for g in groups.values())
    eta2 = (between / total) if total > 1e-12 else 0.0
    # PERMUTATION NULL, not the analytic floor (Andrew 2026-07-25). The floor
    # (k-1)/(n-1) assumes independent samples; ours are 12 images per class each
    # averaged over 4 placements, which are not. The measured mean excess came
    # out NEGATIVE with only 33% of checks above zero — below the 50% a fair
    # yardstick would give — i.e. the floor was too high and every concept
    # number was biased downward. Shuffling the labels on the SAME scores
    # measures the real floor for this estimator, whatever its dependencies.
    import random as _rnd
    labels, flat = [], []
    for cls, sc in groups.items():
        labels += [cls] * len(sc); flat += sc
    rng = _rnd.Random(12345)                 # fixed: determinism is law here too
    perms = []
    for _ in range(199):
        sh = labels[:]; rng.shuffle(sh)
        g2 = {}
        for lab, v in zip(sh, flat):
            g2.setdefault(lab, []).append(v)
        btw = sum(len(g) * ((sum(g) / len(g)) - grand) ** 2 for g in g2.values())
        perms.append((btw / total) if total > 1e-12 else 0.0)
    perms.sort()
    null = sum(perms) / len(perms)
    p95 = perms[int(0.95 * len(perms))]
    # Monte-Carlo p, Phipson-Smyth form so it can never read exactly zero
    b = sum(1 for x in perms if x >= eta2)
    pval = (1 + b) / (1 + len(perms))
    return {"_per_image": per_image,
            "concept_eta2": round(eta2, 4), "concept_null": round(null, 4),
            "concept_null_p95": round(p95, 4), "concept_p": round(pval, 4),
            "concept_signal": round(eta2 - null, 4),
            "concept_beats_null": bool(eta2 > p95)}


_UNTRAINED_CACHE = {}


def _untrained_baseline(cfg, class_tensors, device, per_class=2):
    """THE ARCHITECTURAL CONTROL (Andrew 2026-07-25).

    Deep Image Prior showed an UNTRAINED convnet already carries image
    structure — so a high structure_match cannot by itself mean the model
    learned a concept; a random net scores above zero for free. Worse, that is
    exactly the confound that would let us re-derive Asano et al.'s POSITIVE
    result (early conv layers come cheap from one image) and mislabel it as the
    deep result we are actually after.

    So every phase number is reported against a matched random-init network:
    same config, same probes, no training. The EXCESS is the claim.
    """
    import torch
    key = (cfg.sha256(), id(class_tensors))
    if key in _UNTRAINED_CACHE:
        return _UNTRAINED_CACHE[key]
    ctrl = spot_model.build(cfg).to(device)
    reports = []
    with torch.no_grad():
        for cls in sorted(class_tensors):
            t = class_tensors[cls]
            for i in range(min(per_class, t.shape[0])):
                img = t[i][0] if t.dim() == 5 else t[i]
                pm = ctrl.pixel_map(img[None].to(device))[0].cpu().numpy()
                reports.append(phase_mod.probe_report(pm, img.numpy()))
    out = phase_mod.classify(reports)
    del ctrl
    if device == "cuda":
        torch.cuda.empty_cache()
    _UNTRAINED_CACHE[key] = out
    return out


def _probe_interval(step, base, per_decade):
    """LOG-SPACED PROBING — dense early, sparse at depth.

    Measured on the live run: a 1-node model spent ~5.7s per 1,000 steps, which
    is far more than 1,000 tiny convolutions can possibly cost. The measurement
    was costing more than the training: every 1,000 steps ran a 199-shuffle
    permutation null, a six-image mask grid, phase probes and reformation on
    both positive and void. At 10^7 steps that is 10,000 full evaluations per
    model, and the 10^7 target projected to ~6 days.

    Resolution should follow where things CHANGE, not the step counter. Early
    on, 1,000 steps is a large fraction of training and everything moves;
    at step 5,000,000 another 1,000 steps changes nothing measurable. So the
    interval grows with the step count to hold a fixed number of probes per
    DECADE — the same density at 10^3 as at 10^7, which is exactly how the
    rungs are already spaced.

    Returns the interval to use at `step`, never below `base`.
    """
    if step <= base * 10:
        return base                      # earliest decade: full resolution
    import math
    decade = 10 ** int(math.log10(max(1, step)))
    return max(base, int(decade / max(1, per_decade)))


def _phase_probe(net, class_tensors, device, per_class=2):
    """ANDREW'S TWO VALIDATION POINTS on images the model never trained on.

    Memorization should show as a PURE WHITE map over unseen pictures (it sees
    everything as itself); the concept end-state should show the unseen
    picture's own structure re-formed in a RANGE of levels. Neither was being
    measured — every probe number until now came from the scalar aggregate,
    which cannot see saturation or structure at all.
    """
    import torch
    if not class_tensors:
        return {}
    reports = []
    with torch.no_grad():
        for cls in sorted(class_tensors):
            t = class_tensors[cls]
            for i in range(min(per_class, t.shape[0])):
                img = t[i][0] if t.dim() == 5 else t[i]   # one placement
                pm = net.pixel_map(img[None].to(device))[0].cpu().numpy()
                reports.append(phase_mod.probe_report(pm, img.numpy()))
    return phase_mod.classify(reports)


def _truth_similarity(concept_sources, truth_arr):
    """How similar each unseen probe REALLY is to the truth, before any model
    sees it. The yardstick difference_ordering is scored against.

    Pearson on luminance, at the truth's own size. Correlation rather than
    distance because the claim is about SHAPE agreement, and because the
    photometric normalisation applied during training deliberately destroys
    absolute level and colour — a similarity built on those would be measuring
    something the model was specifically trained to ignore.

    Keyed (class, index) in the SAME order the probe tensors were built, which
    is sorted filename order within each class. If those two orders ever drift
    apart this silently pairs the wrong score with the wrong image, so the key
    is derived from one shared convention rather than two parallel lists.
    """
    if not concept_sources:
        return {}
    from spot.reform import luminance, _pearson
    tl = luminance(np.asarray(truth_arr))
    out = {}
    for cls, arrs in concept_sources.items():
        for i, a in enumerate(arrs):
            out[(cls, i)] = _pearson(luminance(np.asarray(a)), tl)
    return out


def _grok_clock(step, t_memorize):
    """Training progress in units of MEMORIZATION time, not absolute steps.

    Power et al. (arXiv:2201.02177): training fits by <10^3 steps while
    validation shows nothing until ~10^5 and reaches parity near 10^6 —
    generalization arrives ~1000x AFTER memorization. Absolute step counts are
    therefore the wrong clock; what matters is how many memorization-times have
    elapsed. Our budgets (10k-80k steps) may simply be stopping before the
    window opens, and this number says so plainly.
    """
    if not t_memorize or t_memorize <= 0:
        return {"grok_multiple": None, "steps_since_memorize": None}
    return {"grok_multiple": round(step / float(t_memorize), 2),
            "steps_since_memorize": int(step - t_memorize)}


def train(cfg: SpotConfig, truth_path, out_dir, *, steps=None,
          probe_dir=None, nonvoid_pool_dir=None, max_seconds=None,
          concept_classes=None, concept_masks=None, concept_sources=None,
          own_class=None,
          concept_margin=0.10) -> dict:
    import torch

    det = harden(cfg.seed)
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    truth = load_truth(truth_path, cfg.image_size, cfg.channels)
    ta = truth["array"]
    pool = _load_pool(nonvoid_pool_dir, cfg)
    net = spot_model.build(cfg)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    net.to(device)
    opt = torch.optim.SGD(net.parameters(), lr=cfg.lr, momentum=cfg.momentum)
    B = max(1, int(cfg.batch_size))
    step0 = 0
    ck = out / "checkpoint.pt"
    if ck.exists():
        saved = torch.load(ck, map_location=device, weights_only=False)
        if saved["config_sha256"] != cfg.sha256() or saved["truth_sha256"] != truth["sha256"]:
            raise ValueError("checkpoint belongs to a different experiment — refusing to mix")
        net.load_state_dict(saved["state"])
        if saved.get("optimizer"):
            opt.load_state_dict(saved["optimizer"])
        step0 = int(saved["step"])
    # `steps` is the TARGET cumulative step (Andrew's rungs are cumulative):
    # train only what remains to reach it, so a braid already there does
    # nothing (restart-safe) and rung=10000 after rung=1000 trains 9000 more,
    # not 10000 more.
    target = steps if steps is not None else step0 + cfg.steps
    total = max(0, target - step0)
    metrics_path = out / "metrics.jsonl"
    t_memorize = None
    if (out / "t_memorize.json").exists():
        try:
            t_memorize = json.loads((out / "t_memorize.json").read_text())["step"]
        except Exception:
            t_memorize = None
    # preload labeled probes once, grouped by class, as tensors (concept signal)
    # footprint masks for the probe canvases, so image-vs-background can be
    # measured on the TEST side exactly as it is on the training side
    _cls_masks = {}
    class_tensors = None
    if concept_classes:      # eta2 is across ALL labels — the truth's class not needed
        class_tensors = {cls: torch.from_numpy(np.stack(arrs))
                         for cls, arrs in concept_classes.items() if arrs}
        # ONE MASK PER IMAGE (Andrew 2026-07-25: "make sure the image is in the
        # bigger image it is trained in"). Verified the probes ARE embedded in
        # the 192px canvas like training — but only the FIRST mask per class was
        # kept and applied to all twelve, so image-vs-background was scoring
        # "inside the picture" over a region where that picture is not. Matched
        # 1 of 12. Every mask is kept and indexed with its own image now.
        for _c, _a in (concept_masks or {}).items():
            if _a:
                _cls_masks[_c] = [np.asarray(m) for m in _a]
    # the yardstick is fixed for the whole run — built once, never re-derived
    _truth_sim = _truth_similarity(concept_sources, ta)
    concept_onset = None
    if (out / "concept_onset.json").exists():
        try:
            concept_onset = json.loads((out / "concept_onset.json").read_text())["step"]
        except Exception:
            concept_onset = None
    last_row = {}
    if metrics_path.exists():
        try:
            lines = metrics_path.read_text(encoding="utf-8").splitlines()
            if lines:
                last_row = json.loads(lines[-1])
        except (OSError, ValueError, json.JSONDecodeError):
            last_row = {}
    bal = FluidBalance(cfg)
    t0 = time.time()
    if total == 0:                       # already at/beyond target — nothing to do
        del net, opt
        if device == "cuda":
            torch.cuda.empty_cache()
        return {**last_row, "step": step0, "note": "already at target",
                "config_sha256": cfg.sha256()}
    stopped = None
    # THE FEEDER runs canvas generation ahead of the loop on worker threads.
    # Created HERE, after the early return above, so a model that is already at
    # its target never spins threads up at all. Closed in the `finally` below,
    # so a time-budget break, a kill, or an exception all release it — a leaked
    # pool would accumulate across the round-robin's model switches for the
    # whole week. Deterministic: batches are pure functions of the step index.
    from spot.pool import load_pool as _load_neg_pool
    # BatchSource TIMES BOTH PATHS and takes the faster on this machine —
    # numpy-on-CPU or the torch build straight onto the device. Not "use the
    # GPU if CUDA exists": three changes in this project were made on reasoning
    # that sounded right and cost a run, so the choice is measured and printed.
    feeder = BatchSource(cfg, ta, _load_neg_pool(cfg), device, B, step0,
                         verbose=_VERBOSE)
    try:
        for step in range(step0, step0 + total):
            # PER-MODEL STOP (Andrew 2026-07-20): a single model may not take up the
            # across-the-board training. If this one exceeds its wall-clock slice,
            # checkpoint where it is and hand the board back — it resumes later.
            if max_seconds is not None and (step - step0) % 200 == 0 and step > step0 \
                    and (time.time() - t0) > max_seconds:
                stopped = {"reason": "time_budget", "at_step": step, "budget_s": max_seconds}
                break
            # POSITIVE = the truth (augmented) FLOATING in a bigger random canvas;
            # NEGATIVE = an all-random canvas. Per-pixel target: +1 on the truth's
            # footprint, -1 on the random background (Andrew 2026-07-24).
            #
            # Built by the BATCH SOURCE, which timed both paths on this machine
            # and took the faster: numpy on CPU prefetched across threads, or
            # the whole batch built straight onto the device in torch. Canvas
            # generation cost ~11 ms each and did not fall with batch size,
            # leaving the GPU idle — the measured reason for the port. Either
            # way the tensors arrive on `device`; see spot/gpu_compose.py.
            x, tmap = feeder.next_batch()                          # [2B,C,H,W], [2B,H,W]
            opt.zero_grad()
            pmap = net.pixel_map(x)                               # [2B, H, W]
            # FLUID BALANCE: the footprint is the positive side; the random
            # background AND the whole void canvas are the negative side. Weights
            # come from this batch's actual positive fraction and carry the tension
            # that rises on collapse and loosens as the map develops structure.
            pos_frac = float((tmap > 0).float().mean().item())
            w_pos, w_neg = bal.weights(pos_frac)
            w = torch.where(tmap > 0,
                            torch.full_like(tmap, w_pos),
                            torch.full_like(tmap, w_neg))
            loss = (w * (pmap - tmap).pow(2)).mean()              # weighted per-pixel MSE
            # ANTI-COLLAPSE: a constant map is the trivial basin. Balanced weights
            # already put the best constant at 0.0 (worst possible loss); this term
            # adds an active push OUT of flatness while tension is high, and goes to
            # zero on its own once the map has structure. Differentiable through
            # std, so it actually moves the weights rather than only scoring them.
            spread = pmap.std()
            push = bal.anti_collapse_coefficient()
            if push > 0.0:
                loss = loss + push * torch.clamp(bal.scale - spread, min=0.0)
            loss.backward(); opt.step()
            # spread of the score map = how far it is from the constant collapse
            bal.observe(float(spread.detach().item()))
            _iv = _probe_interval(step + 1, cfg.probe_every,
                                  getattr(cfg, "probes_per_decade", 20))
            if (step + 1) % _iv == 0 or step == step0 + total - 1:
                mem = _mem_probe(net, cfg, ta, pool, device)
                # Memorization begins only at perfect presence discrimination:
                # every registered truth scale is accepted and every held void is
                # rejected. A large average score gap can hide total failure at
                # the smallest presence scale, so it is not enough.
                if (t_memorize is None
                        and mem["mastery"] >= 0.999
                        and mem["weakest_presence_scale_mastery"] >= 0.999):
                    t_memorize = step + 1
                    (out / "t_memorize.json").write_text(json.dumps({"step": t_memorize, **mem}))
                concept = _concept_probe(net, class_tensors, device)
                # THE PREMISE, MEASURED (Andrew 2026-07-25). Not "can it name a
                # label" but "does its output order unseen images by distance
                # from the one image it was trained on". Spearman, because the
                # score is an empirical ordering and was never claimed to be a
                # calibrated metric.
                _per_img = concept.pop("_per_image", None) if concept else None
                if _per_img and _truth_sim:
                    concept["difference_ordering"] = round(
                        phase_mod.difference_ordering(_per_img, _truth_sim), 4)
                phase = _phase_probe(net, class_tensors, device)
                if phase and class_tensors:
                    base = _untrained_baseline(cfg, class_tensors, device)
                    if base:
                        phase = dict(phase)
                        phase["untrained_structure_match"] = base.get("probe_structure_match")
                        phase["untrained_level_range"] = base.get("probe_level_range")
                        # THE claim: structure beyond what the architecture gives free
                        phase["structure_match_excess"] = round(
                            (phase.get("probe_structure_match") or 0.0)
                            - (base.get("probe_structure_match") or 0.0), 4)
                phase.update(_grok_clock(step + 1, t_memorize))
                # roll the per-class image-vs-background gaps into one test-side
                # number, beside the training-side localize_score
                if _cls_masks:
                    _gaps = []
                    with torch.no_grad():
                        for _c, _mlist in _cls_masks.items():
                            _t = class_tensors.get(_c)
                            if _t is None:
                                continue
                            # every probe with the mask that belongs to IT
                            for _i in range(min(len(_mlist), _t.shape[0])):
                                _msk = _mlist[_i]
                                if not _msk.any():
                                    continue
                                _im = _t[_i][0] if _t.dim() == 5 else _t[_i]
                                _m2 = net.pixel_map(_im[None].to(device))[0].cpu().numpy()
                                _gaps.append(float(_m2[_msk > 0.5].mean())
                                             - float(_m2[_msk <= 0.5].mean()))
                    if _gaps:
                        phase["test_img_minus_bg"] = round(sum(_gaps) / len(_gaps), 4)
                # CONCEPT ONSET: the step it first scores its own-label images
                # meaningfully above other-label images (memorizer -> concept).
                if (concept_onset is None and concept
                        and concept.get("concept_signal", 0) >= concept_margin):
                    concept_onset = step + 1
                    (out / "concept_onset.json").write_text(json.dumps({"step": concept_onset, **concept}))
                _rfm_row = {}
                # VIZ: the picture floating in the canvas + its per-pixel similarity
                # mask, so the GUI can paint the color mask over the image.
                try:
                    def _img8(a):
                        return (((a.transpose(1, 2, 0) + 1) * 127.5).clip(0, 255)
                                ).astype("uint8").tolist()
                    # THE SAMPLE ON SCREEN IS THE SAMPLE JUST TRAINED ON
                    # (Andrew 2026-07-24: "I kept seeing the exact same image").
                    # This was pinned to a fixed counter (40_000), so the GUI
                    # replayed ONE frozen augment forever while training was in
                    # fact seeing a fresh rotate/flip/scale/shift/position every
                    # sample. Taking the live batch member shows the real variety.
                    # The feeder hands back STACKED arrays: [0:B] are the
                    # positives, [B:2B] the negatives. The footprint mask is
                    # recovered from the target map, which is exactly
                    # `mask * 2 - 1`, so `tmap > 0` is the same boolean the
                    # loop used to carry alongside it — no second source of
                    # truth for what the footprint is.
                    # The batch lives on the device now, so the viz pulls just
                    # the two frames it draws back to the CPU rather than the
                    # whole batch — at batch 64 that would be 56 MB per probe.
                    _j = step % B
                    vc = x[_j].detach().cpu().numpy()
                    _m = (tmap[_j] > 0).detach().cpu().numpy()
                    # the SOURCE image (unaltered) travels with the frame, plus the
                    # exact transform applied, so the GUI can show one image being
                    # rotated/flipped/moved rather than looking like many images
                    _prm = compose.grid_params(cfg, step * 100003 + _j, "pos")
                    with torch.no_grad():
                        vmap = net.pixel_map(torch.from_numpy(vc[None]).to(device))[0].cpu().numpy()
                    # REFORMATION: has the picture re-formed inside the mask?
                    _nvc = x[B + (step % B)].detach().cpu().numpy()
                    with torch.no_grad():
                        _nmap = net.pixel_map(torch.from_numpy(_nvc[None]).to(device))[0].cpu().numpy()
                    rfm = reform_mod.reform_report(vmap, vc, _m, _nmap, _nvc)
                    ys, xs = np.where(_m > 0.5)
                    bbox = [int(ys.min()), int(xs.min()), int(ys.max()), int(xs.max())] if len(ys) else None
                    on = float(vmap[_m > 0.5].mean()) if (_m > 0.5).any() else 0.0
                    off = float(vmap[_m <= 0.5].mean()) if (_m <= 0.5).any() else 0.0
                    # peak: where the model responds strongest (localization peak)
                    pk = np.unravel_index(int(np.argmax(vmap)), vmap.shape)
                    # RESOLUTION (Andrew 2026-07-25: "I cant see the images
                    # properly"). The canvas is 192; stride-2 threw half of it away
                    # before the GUI ever saw it, and the truth patch — 64 to 144
                    # canvas px — arrived as 32 to 72. Blocky, and fine detail in
                    # the mask simply did not exist to draw. Keep full resolution.
                    s2 = 1
                    vc_d = vc[:, ::s2, ::s2]; vmap_d = vmap[::s2, ::s2]
                    bbox_d = [b // s2 for b in bbox] if bbox else None
                    # THE OUTLINE, NOT A BOX (Andrew 2026-07-25: "the green box
                    # does not always match"). Footprints are now ROTATED squares,
                    # so an axis-aligned bounding box is necessarily larger than
                    # the picture and includes noise corners — it cannot match at
                    # any angle other than a quarter turn. Ship the footprint
                    # itself, downsampled, so the GUI can trace the true shape.
                    truth_mask_d = [[int(v) for v in r] for r in (_m[::s2, ::s2] > 0.5)]
                    viz = {"step": step + 1, "canvas_size": vmap_d.shape[0], **rfm,
                           **bal.state(), **phase, "w_pos": round(w_pos, 3),
                           "source_img": _img8(ta),
                           "aug": {"angle": round(float(_prm[0]), 1),
                                   "scale": round(float(_prm[1]), 2),
                                   "dx": round(float(_prm[2]), 1),
                                   "dy": round(float(_prm[3]), 1),
                                   "flip": bool(_prm[4]),
                                   "bright": round(float(_prm[5]), 2),
                                   "sat": round(float(_prm[7]), 2) if len(_prm) > 7 else 1.0},
                           "pos_img": _img8(vc_d), "truth_bbox": bbox_d, "truth_mask": truth_mask_d,
                           "peak": [int(pk[0] // s2), int(pk[1] // s2)],
                           "localize_on": round(on, 3), "localize_off": round(off, 3),
                           "localize_score": round(on - off, 3),
                           "loss": round(float(loss.item()), 4),
                           "mem": mem.get("mem_score"), "void": mem.get("void_score"),
                           "mastery": mem.get("mastery"), "concept": concept.get("concept_signal"),
                           "node": cfg.n_nodes, "batch": B, "truth": truth.get("path", "").split("/")[-1],
                           "pos_map": [[round(float(v), 3) for v in r] for r in vmap_d]}
                    # THE MASK GRID (Andrew 2026-07-25: "I need to see those mask
                    # as well"). A single probe panel cannot show the result we are
                    # after — "the picture re-forming in different colours" is a
                    # claim about UNSEEN images AS A GROUP, so all six classes are
                    # rendered side by side. Stride-4, so six masks cost less than
                    # the one old panel did.
                    if class_tensors:
                        # masks at stride 2 rather than 4: the picture was landing
                        # at 16-36 px, far too coarse to judge "does the mask look
                        # like the image"
                        s4, grid = 2, []
                        for _cls_name in sorted(class_tensors):
                            _t = class_tensors[_cls_name]
                            _im = _t[0][0] if _t.dim() == 5 else _t[0]
                            with torch.no_grad():
                                _mp = net.pixel_map(_im[None].to(device))[0].cpu().numpy()
                            _rep = phase_mod.probe_report(_mp, _im.numpy())
                            # IMAGE vs BACKGROUND on the TEST side (Andrew
                            # 2026-07-25). Probes are embedded the same way the
                            # truth is, so the same split applies: what does the
                            # model score ON the picture versus on the random field
                            # around it? Only measured on the truth until now, so
                            # there was no way to tell a model that responds to
                            # unseen PICTURES from one that responds to whatever
                            # sits in the middle of a frame.
                            _mk = _cls_masks.get(_cls_name)
                            _pm_msk = _mk[0] if _mk else None
                            if _pm_msk is not None and _pm_msk.any():
                                _on = float(_mp[_pm_msk > 0.5].mean())
                                _off = float(_mp[_pm_msk <= 0.5].mean())
                                _rep.update({"img_score": round(_on, 4),
                                             "bg_score": round(_off, 4),
                                             "img_minus_bg": round(_on - _off, 4)})
                            grid.append({"label": _cls_name,
                                         "img": _img8(_im.numpy()[:, ::s4, ::s4]),
                                         "map": [[round(float(v), 3) for v in r]
                                                 for r in _mp[::s4, ::s4]],
                                         "structure_match": _rep["structure_match"],
                                         "whiteness": _rep["whiteness"],
                                         "level_range": _rep["level_range"],
                                         "saturated": _rep["saturated"]})
                        viz["masks"] = grid
                    if class_tensors:
                        # cycle the displayed probe so the panel shows the range of
                        # labeled images, not one frozen example
                        _cls = sorted(class_tensors)
                        c0 = _cls[(step // max(1, cfg.probe_every)) % len(_cls)]
                        _stack = class_tensors[c0]
                        probe = _stack[(step // max(1, cfg.probe_every)) % len(_stack)]
                        if probe.dim() == 4:          # [placements,C,H,W] -> one placement
                            probe = probe[step % probe.shape[0]]
                        with torch.no_grad():
                            qmap = net.pixel_map(probe[None].to(device))[0].cpu().numpy()
                        pimg = probe.numpy()[:, ::s2, ::s2]; qmap_d = qmap[::s2, ::s2]
                        viz.update({"probe_label": c0, "probe_img": _img8(pimg),
                                    "probe_map": [[round(float(v), 3) for v in r] for r in qmap_d]})
                    # THE per-pixel signal must live in the PERMANENT log, not only
                    # in viz.json which is overwritten every probe (Andrew 2026-07-25:
                    # localization was reading +1.52 while metrics.jsonl had no idea).
                    _rfm_row = dict(rfm)
                    _rfm_row.update({"localize_on": round(on, 4),
                                     "localize_off": round(off, 4),
                                     "localize_score": round(on - off, 4),
                                     # WHAT THE MAP DOES ON PURE VOID. The image
                                     # score went INVERTED (void outscoring truth)
                                     # while the map localized at +1.5. Simulating
                                     # a well-behaved map did NOT reproduce that, so
                                     # the cause is in the void response itself and
                                     # must be measured, not assumed.
                                     "void_map_mean": round(float(_nmap.mean()), 4),
                                     "void_map_max": round(float(_nmap.max()), 4),
                                     "void_map_std": round(float(_nmap.std()), 4),
                                     "pos_map_mean": round(float(vmap.mean()), 4),
                                     "pos_map_max": round(float(vmap.max()), 4)})
                    (out / "viz.json").write_text(json.dumps(viz))
                except Exception:
                    pass
                row = {"step": step + 1, "samples": (step + 1) * 2 * B, **_rfm_row,
                       **bal.state(), **phase, "w_pos": round(w_pos, 3), "w_neg": round(w_neg, 3),
                       "loss": round(float(loss.item()), 6), **mem, **concept,
                       "concept_onset": concept_onset,
                       "t_memorize": t_memorize, "batch_size": B, "lr": cfg.lr,
                       "momentum": cfg.momentum, "activation": cfg.activation,
                       "norm": cfg.norm, "n_nodes": cfg.n_nodes,
                       "void_fraction": cfg.void_fraction,
                       "elapsed_s": round(time.time() - t0, 1),
                       "canvas_path": getattr(feeder, "which", None),
                "config_sha256": cfg.sha256(), "truth_sha256": truth["sha256"]}
                with metrics_path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(row) + "\n")
                last_row = row
                # LIVE LINE (Andrew 2026-07-25: "we need a lot more feedback").
                # A rung from 10^5 to 10^6 is ~45 minutes of silence otherwise —
                # long enough to look frozen, which has already happened once.
                if _VERBOSE:
                    print("      %-9s loss %.4f | %-11s struct %+.3f (exc %+.3f) | "
                          "reform %+.3f | loc %+.3f | sep %+.3f | tension %.2f"
                          % (format(step + 1, ","), row.get("loss") or 0.0,
                             str(row.get("phase")),
                             row.get("probe_structure_match") or 0.0,
                             row.get("structure_match_excess") or 0.0,
                             row.get("reform_excess") or 0.0,
                             row.get("localize_score") or 0.0,
                             row.get("separation") or 0.0,
                             row.get("balance_tension") or 0.0), flush=True)
            if (step + 1) % cfg.checkpoint_every == 0 or step == step0 + total - 1:
                torch.save({"state": net.state_dict(), "optimizer": opt.state_dict(),
                            "step": step + 1,
                            "config_sha256": cfg.sha256(),
                            "truth_sha256": truth["sha256"], "determinism": det}, ck)
    finally:
        # ALWAYS release the builder threads. Every exit runs through here:
        # the normal end of the ladder, the per-model time budget breaking
        # out, a kill, or an exception on the way up. The round-robin builds
        # ~1680 models across a week, so a pool leaked on any one of those
        # paths would accumulate threads until the run died of it.
        feeder.close()

    if stopped is not None:
        # save exactly where we stopped so the resume is honest
        torch.save({"state": net.state_dict(), "optimizer": opt.state_dict(),
                    "step": stopped["at_step"],
                    "config_sha256": cfg.sha256(), "truth_sha256": truth["sha256"],
                    "determinism": det}, ck)
        last_row = dict(last_row); last_row["stopped"] = stopped
    # free GPU memory between models — a week of 1680 sequential builds must
    # not accumulate CUDA cache (Andrew 2026-07-24: needs to last a week).
    del net, opt
    if device == "cuda":
        torch.cuda.empty_cache()
    return last_row
