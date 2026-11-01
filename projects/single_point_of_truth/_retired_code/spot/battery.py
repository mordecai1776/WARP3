# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/battery.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/battery.py
#  Used by   : run_all.py, RUN_SPOT.bat, tests.
#  Uses      : spot/{config,train,analysis,labeling}; stdlib.
#  Description:
#    THE CLEAN SYSTEMATIC TEST. Node count and batch size are their OWN
#    systematic axes (not a surrogate champion search): node smallest-first,
#    batch by +1 (1,2,3,...). At EVERY (node, batch) cell, each factor config is
#    trained as SEVERAL REPLICAS (different seeds) and AVERAGED — a single model
#    is never a result; the true average over replicas is. Each config's replica
#    fraction that beats its random-network null is its learned_fraction. After
#    each cell the learned replica-models are the anchors for the label-
#    definition test (do outputs define labels, with how few). Top configs
#    ("champions") are reported as averages with spread, several of them.
#  User intention (Andrew 2026-07-24):
#    "Batch by one, not a ladder. Node/batch separate from any champion search.
#    Several of the same model for a true average — several champions, never one."
# ============================================================================
from __future__ import annotations

import argparse
import json
import statistics
from dataclasses import replace

import numpy as np
from pathlib import Path

from spot.config import SpotConfig
from spot import compose
from spot.labeling import read_outputs, labels_definable


def node_clusters(limit: int) -> list:
    """Node counts smallest-first, growing clusters, to a limit."""
    out, n, w = [], 1, 1
    while n <= limit:
        c = []
        for _ in range(w):
            if n > limit:
                break
            c.append(n); n = n + max(1, n // 2)
        if c:
            out.append(c)
        w += 1
    return [n for c in out for n in c]


def batch_by_one(max_batch: int) -> list:
    """Batch size by +1 (Andrew): 1,2,3,...,max — NOT a doubling ladder."""
    return list(range(1, max(1, max_batch) + 1))


def factor_combos(k: int) -> list:
    """K space-filling settings of THE OTHER adjustable factors.

    THE CHAMPION IS A BUDGET DEVICE (Andrew 2026-07-25): "we are trying to test
    across all adjustable things in the networks and to keep it from taking
    years we just find the best for each node count and batch size." So the
    champion is NOT one global winner — it is the best factor setting WITHIN
    each node x batch cell, which is what makes the map affordable. Fixing
    lr=0.01/gelu (as this did) deleted the very axis the champion exists to
    collapse.

    Space-filling rather than full-factorial: the full cross is 2*2*3*2*3 = 72
    per cell, which is years again. These K are spread over every level of
    every factor so no level goes unseen in a cell.
    """
    lrs = [0.01, 0.03]
    momenta = [0.0, 0.9]
    acts = ["gelu", "relu", "tanh"]
    norms = ["group", "none"]
    gains = [0.5, 1.0, 2.0]
    out = []
    for i in range(max(1, int(k))):
        out.append({"lr": lrs[i % len(lrs)],
                    "momentum": momenta[(i // 2) % len(momenta)],
                    "activation": acts[i % len(acts)],
                    "norm": norms[(i // 3) % len(norms)],
                    "init_gain": gains[i % len(gains)]})
    return out


def _combo_tag(c: dict) -> str:
    return (f"lr{c['lr']}-m{c['momentum']}-{c['activation']}"
            f"-{c['norm']}-g{c['init_gain']}")


def _cfg(base, label, n, bs, combo, replica) -> SpotConfig:
    return replace(base, label=label, n_nodes=n, batch_size=bs,
                   lr=combo["lr"], momentum=combo["momentum"],
                   activation=combo["activation"], norm=combo["norm"],
                   init_gain=combo["init_gain"], void_fraction=1.0,
                   seed=base.seed + 1000003 * replica)


def _train_one(cfg, tp, rd, *, floor, chunk, max_steps, patience, max_seconds,
               concept_classes=None, own_class=None):
    """Train one replica with patience. Returns the learn-vs-void signals AND
    the CONCEPT signal (does it score same-label images like its truth?) +
    concept onset."""
    from spot.train import train
    step, best, onset, stall, last = 0, None, None, 0, {}
    while step < max_steps:
        step += chunk
        row = train(cfg, tp, rd, steps=step, max_seconds=max_seconds,
                    concept_classes=concept_classes, own_class=own_class)
        last = row
        if row.get("stopped"):
            break
        sep = row.get("separation", 0.0)
        if row.get("t_memorize") and onset is None:
            onset = row["t_memorize"]
        if best is None or sep > best + 0.02:
            best = sep; stall = 0
        else:
            stall += 1
        if row.get("mastery", 0) >= 0.999:
            break
        if (sep <= floor) and stall >= patience:
            break
    sep = last.get("separation", 0.0)
    # BALANCE SUMMARY (Andrew 2026-07-25: "is the weighting tracked?"). The
    # per-step values live in metrics.jsonl; these are the three numbers that
    # answer, per model, whether the fluid system ever did anything: did the map
    # EVER develop structure, how much of training was spent stuck, and where
    # the tension finished. A model that ends stuck at tension 1.0 with
    # best_map_spread 0 never escaped — that is the dead-network signature and
    # it must be visible in the sweep reports, not only in a per-model file.
    _hist = []
    try:
        _hist = [json.loads(ln) for ln in (rd / "metrics.jsonl").read_text(
            encoding="utf-8").splitlines()]
    except (OSError, ValueError):
        _hist = []
    _tens = [h.get("balance_tension") for h in _hist if h.get("balance_tension") is not None]
    _spr = [h.get("map_spread") for h in _hist if h.get("map_spread") is not None]
    _sm  = [h.get("probe_structure_match") for h in _hist if h.get("probe_structure_match") is not None]
    _sme = [h.get("structure_match_excess") for h in _hist if h.get("structure_match_excess") is not None]
    _rf  = [h.get("reform_excess") for h in _hist if h.get("reform_excess") is not None]
    _ph  = [h.get("phase") for h in _hist if h.get("phase")]
    # THE SIMILARITY RECORD (Andrew 2026-07-25: "that similarity should be
    # being logged"). Mask-to-picture similarity is the project's dependent
    # variable, so it must survive into the sweep reports — not just sit in a
    # per-model file. Best AND final are both kept: a value that rises then
    # decays is a different result from one that holds, and only carrying the
    # last row would erase the difference.
    similarity = {
        "structure_match_best": round(max(_sm), 4) if _sm else None,
        "structure_match_final": round(_sm[-1], 4) if _sm else None,
        "structure_match_excess_best": round(max(_sme), 4) if _sme else None,
        "structure_match_excess_final": round(_sme[-1], 4) if _sme else None,
        "reform_best": round(max(_rf), 4) if _rf else None,
        "reform_final": round(_rf[-1], 4) if _rf else None,
        "phase_final": _ph[-1] if _ph else None,
        "reached_concept": bool("CONCEPT" in _ph),
        "was_memorizing": bool("MEMORIZING" in _ph),
    }
    balance = {
        "final_tension": round(_tens[-1], 4) if _tens else None,
        "best_map_spread": round(max(_spr), 5) if _spr else None,
        "final_map_spread": round(_spr[-1], 5) if _spr else None,
        "stuck_fraction": (round(sum(1 for t in _tens if t > 0.9) / len(_tens), 3)
                           if _tens else None),
        "final_w_pos": last.get("w_pos"), "final_w_neg": last.get("w_neg"),
        "escaped_collapse": bool(_spr and max(_spr) > 1e-5),
    }
    return {"learned": bool(sep > floor), "separation": sep,
            **balance, **similarity,
            "mastery": last.get("mastery", 0.0), "onset": onset, "steps": step,
            "concept_signal": last.get("concept_signal", 0.0),
            "concept_onset": last.get("concept_onset"),
            "same_label_score": last.get("same_label_score"),
            "other_label_score": last.get("other_label_score"),
            "dir": str(rd), "cfg": cfg}


def _concept_classes_for(base, probe_dir):
    """Labeled probes grouped by class, several placements each — shared by the
    sweep and the deep tier so both measure on identical inputs."""
    from spot.truth import load_truth
    # SOURCES are returned too (Andrew 2026-07-25). The premise's own measure —
    # "does the model order unseen images by how similar they are to the truth"
    # — needs each probe's UNTOUCHED pixels to compute that similarity against.
    # Deriving it from the embedded canvas instead would measure the placement
    # lottery as much as the picture.
    out, masks, sources = {}, {}, {}
    for i, pf in enumerate(sorted(Path(probe_dir).glob("*.png"))):
        arr = load_truth(pf, base.image_size, base.channels)["array"]
        # keep the FOOTPRINT MASK alongside the canvas: image-vs-background on
        # the test side needs to know which pixels are the picture and which
        # are the random field around it (Andrew 2026-07-25)
        pairs = [compose.embed(arr, base, 50_000 + i * 16 + r, "concept")
                 for r in range(CONCEPT_PLACEMENTS)]
        places = np.stack([c for c, _ in pairs])
        cls = pf.stem.split("_")[0]
        out.setdefault(cls, []).append(places)
        masks.setdefault(cls, []).append(pairs[0][1])
        sources.setdefault(cls, []).append(arr)      # same order as `out[cls]`
    return out, masks, sources


CONCEPT_PLACEMENTS = 4   # placements averaged per labeled probe image


def run_sweep(truth_paths, base, out_root, *, node_limit=16, max_batch=8,
              replicas=3, factor_settings=4,
              learning_rates=None, activations=None, probe_dir=None,
              chunk=2000, max_steps=1_000_000, patience=4, max_seconds_per_model=90.0,
              champions_k=10) -> dict:
    from spot.analysis import random_baseline
    from spot.truth import load_truth
    import json as _json

    # map each truth image to its real class, and group labeled probes by class
    root = Path(truth_paths[0]).resolve().parent.parent if truth_paths else out_root
    manifest = {}
    mpath = root / "dataset" / "manifest.json"
    if mpath.exists():
        manifest = _json.loads(mpath.read_text())
    truth_class = {name: (info.get("real_class_ANALYSIS_ONLY"))
                   for name, info in (manifest.get("truths") or {}).items()}
    concept_classes = None
    if probe_dir and Path(probe_dir).exists():
        concept_classes, concept_masks = {}, {}
        for i, pf in enumerate(sorted(Path(probe_dir).glob("*.png"))):
            cls = pf.stem.split("_")[0]
            arr = load_truth(pf, base.image_size, base.channels)["array"]
            # float each probe in a random canvas (same scene rules as training)
            # several placements per probe image — averaged at scoring time so
            # the concept signal is not a lottery of one arbitrary placement
            places = np.stack([compose.embed(arr, base, 50_000 + i * 16 + r,
                                             "concept")[0]
                               for r in range(CONCEPT_PLACEMENTS)])
            concept_classes.setdefault(cls, []).append(places)

    learning_rates = learning_rates or [0.01]
    activations = activations or ["gelu"]
    import dataclasses as _dc
    out_root = Path(out_root); out_root.mkdir(parents=True, exist_ok=True)
    saved = out_root / "saved_models"; saved.mkdir(exist_ok=True)
    cfg_path = out_root / "config_report.jsonl"      # per config, AVERAGED over replicas
    cell_path = out_root / "cell_report.jsonl"       # per (node,batch) aggregate
    label_path = out_root / "label_report.jsonl"     # per (node,batch) label-definition
    manifest_path = out_root / "research_manifest.jsonl"   # EVERY model, cataloged for research
    # a README so the saved run is self-describing for later research
    (out_root / "RESEARCH_README.txt").write_text(
        "SINGLE_POINT_OF_TRUTH run — everything here is kept for later research.\n"
        " research_manifest.jsonl : one line per model (config sha, factors, results, file paths)\n"
        " <model dir>/            : checkpoint.pt (weights+optimizer), metrics.jsonl (full training\n"
        "                           history), config.json (exact SpotConfig), viz.json (latest\n"
        "                           per-pixel map + picture)\n"
        " saved_models/           : copies of every LEARNED model's checkpoint + manifest.jsonl\n"
        " config_report.jsonl     : per-config results averaged over replicas\n"
        " cell_report.jsonl       : per node×batch aggregate (the map)\n"
        " label_report.jsonl      : per node×batch label/concept measures\n"
        " champions.json          : top configs by concept signal\n"
        " ../../dataset/manifest.json : the exact images used (row indices + sha256)\n",
        encoding="utf-8")
    configs = []                                     # every averaged config (for champions)
    result = {}
    for n in node_clusters(node_limit):              # node axis, smallest first
        for bs in batch_by_one(max_batch):           # batch axis, by +1
            cell_anchors, cell_learn = [], []
            for combo in factor_combos(factor_settings):
                if True:
                    for tp in truth_paths:
                        label = Path(tp).stem
                        reps = []
                        for r in range(replicas):    # SEVERAL of the same model
                            cfg = _cfg(base, label, n, bs, combo, r)
                            rd = out_root / (f"n{n}-b{bs}-{_combo_tag(combo)}"
                                             f"-{label}-r{r}-{cfg.sha256()[:8]}")
                            try:
                                null = random_baseline(cfg, tp)
                                res = _train_one(cfg, tp, rd, floor=null["p95"],
                                                 chunk=chunk, max_steps=max_steps,
                                                 patience=patience,
                                                 max_seconds=max_seconds_per_model,
                                                 concept_classes=concept_classes,
                                                 own_class=truth_class.get(label))
                            except Exception as exc:
                                with (out_root / "failures.jsonl").open("a", encoding="utf-8") as fh:
                                    fh.write(json.dumps({"dir": str(rd), "error": repr(exc)[:200]}) + "\n")
                                continue
                            reps.append(res)
                            # PERSIST FOR RESEARCH: exact config + a catalog entry
                            # for every model (learned or not), so any model can be
                            # reloaded and every result traced later.
                            try:
                                (rd / "config.json").write_text(
                                    json.dumps(_dc.asdict(cfg), default=str, indent=1))
                                with manifest_path.open("a", encoding="utf-8") as fh:
                                    fh.write(json.dumps({
                                        "dir": rd.name, "config_sha256": cfg.sha256(),
                                        "node": n, "batch_size": bs, **combo,
                                        "truth": label, "replica": r,
                                        "learned": res["learned"], "separation": res["separation"],
                                        "mastery": res["mastery"],
                                        "escaped_collapse": res.get("escaped_collapse"),
                                        "final_tension": res.get("final_tension"),
                                        "best_map_spread": res.get("best_map_spread"),
                                        "stuck_fraction": res.get("stuck_fraction"),
                                        "final_w_pos": res.get("final_w_pos"),
                                        "structure_match_best": res.get("structure_match_best"),
                                        "structure_match_excess_best": res.get("structure_match_excess_best"),
                                        "reform_best": res.get("reform_best"),
                                        "phase_final": res.get("phase_final"),
                                        "reached_concept": res.get("reached_concept"),
                                        "concept_signal": res.get("concept_signal"),
                                        "concept_onset": res.get("concept_onset"),
                                        "steps": res.get("steps"),
                                        "checkpoint": f"{rd.name}/checkpoint.pt",
                                        "metrics": f"{rd.name}/metrics.jsonl",
                                        "viz": f"{rd.name}/viz.json"}) + "\n")
                            except Exception:
                                pass
                            if res["learned"] and (rd / "checkpoint.pt").exists():
                                import shutil
                                shutil.copy(rd / "checkpoint.pt", saved / f"{rd.name}.pt")
                                cell_anchors.append({"label": label, "cfg": res["cfg"],
                                                     "dir": res["dir"], "n_nodes": n, "replica": r})
                        if not reps:
                            continue
                        # AVERAGE over replicas — the true result for this config
                        seps = [x["separation"] for x in reps]
                        onsets = [x["onset"] for x in reps if x["onset"]]
                        csig = [x.get("concept_signal") or 0.0 for x in reps]
                        consets = [x["concept_onset"] for x in reps if x.get("concept_onset")]
                        _esc = [x.get("escaped_collapse") for x in reps]
                        _bsp = [x.get("best_map_spread") or 0.0 for x in reps]
                        _stk = [x.get("stuck_fraction") for x in reps
                                if x.get("stuck_fraction") is not None]
                        row = {"node": n, "batch_size": bs, **combo,
                               "factors": _combo_tag(combo),
                               # fluid-balance health, averaged over replicas:
                               # if escaped_fraction is 0 the whole cell never
                               # left the constant map and no other number in
                               # this row means anything.
                               "escaped_fraction": round(
                                   sum(1 for e in _esc if e) / max(1, len(_esc)), 3),
                               "mean_best_map_spread": round(
                                   sum(_bsp) / max(1, len(_bsp)), 5),
                               "mean_structure_match_excess": round(
                                   sum((x.get("structure_match_excess_best") or 0.0)
                                       for x in reps) / max(1, len(reps)), 4),
                               "mean_reform_best": round(
                                   sum((x.get("reform_best") or 0.0)
                                       for x in reps) / max(1, len(reps)), 4),
                               "concept_fraction": round(
                                   sum(1 for x in reps if x.get("reached_concept"))
                                   / max(1, len(reps)), 3),
                               "mean_stuck_fraction": (
                                   round(sum(_stk) / len(_stk), 3) if _stk else None),
                               "truth": label, "own_class": truth_class.get(label),
                               "replicas": len(reps),
                               "learned_fraction": round(sum(x["learned"] for x in reps) / len(reps), 3),
                               "mean_separation": round(sum(seps) / len(seps), 4),
                               "mean_mastery": round(sum(x["mastery"] for x in reps) / len(reps), 4),
                               "median_onset": int(statistics.median(onsets)) if onsets else None,
                               # THE CONCEPT (memorizer -> concept): same-label vs other-label
                               "mean_concept_signal": round(sum(csig) / len(csig), 4),
                               "concept_std": round(statistics.pstdev(csig), 4) if len(csig) > 1 else 0.0,
                               "concept_emerged_fraction": round(sum(1 for x in reps if x.get("concept_onset")) / len(reps), 3),
                               "median_concept_onset": int(statistics.median(consets)) if consets else None}
                        with cfg_path.open("a", encoding="utf-8") as fh:
                            fh.write(json.dumps(row) + "\n")
                        configs.append(row)
                        cell_learn.append(row["learned_fraction"])
                        result = row
            # per-cell aggregate (the node x batch map)
            cell_concept = [c["mean_concept_signal"] for c in configs
                            if c["node"] == n and c["batch_size"] == bs]
            cell_cemerged = [c["concept_emerged_fraction"] for c in configs
                             if c["node"] == n and c["batch_size"] == bs]
            cell = {"node": n, "batch_size": bs,
                    "learned_fraction": round(sum(cell_learn) / len(cell_learn), 3) if cell_learn else 0.0,
                    "mean_concept_signal": round(sum(cell_concept) / len(cell_concept), 4) if cell_concept else 0.0,
                    "concept_emerged_fraction": round(sum(cell_cemerged) / len(cell_cemerged), 3) if cell_cemerged else 0.0,
                    "configs": len(cell_learn), "anchors": len(cell_anchors)}
            with cell_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(cell) + "\n")
            # label-definition over SEVERAL learned models (never one)
            if probe_dir and len(cell_anchors) >= 2:
                try:
                    sigs = read_outputs(cell_anchors, probe_dir)
                    verdict = labels_definable(sigs)
                    (out_root / "signatures_latest.json").write_text(json.dumps(sigs))
                    with label_path.open("a", encoding="utf-8") as fh:
                        fh.write(json.dumps({"node": n, "batch_size": bs,
                                             "anchors": len(cell_anchors), **verdict}, default=str) + "\n")
                except Exception as exc:
                    (out_root / "label_error.txt").write_text(repr(exc)[:200])
    # SEVERAL champions: top configs by mean_separation, each an average w/ spread
    champs = sorted(configs, key=lambda r: -r["mean_concept_signal"])[:champions_k]
    (out_root / "champions.json").write_text(json.dumps({
        "note": "top configs by mean CONCEPT signal (same-label vs other-label) over replicas",
        "champions": champs}, indent=1))
    (out_root / "status.json").write_text(json.dumps({"state": "complete",
        "configs_tested": len(configs), "champions": len(champs)}, indent=1))
    return result


def main() -> int:
    ap = argparse.ArgumentParser(prog="spot.battery")
    ap.add_argument("--truths", nargs="+", required=True)
    ap.add_argument("--probe-dir", default=None)
    ap.add_argument("--node-limit", type=int, default=16)
    ap.add_argument("--max-batch", type=int, default=8)
    ap.add_argument("--replicas", type=int, default=5)
    ap.add_argument("--learning-rates", nargs="+", type=float, default=[0.01])
    ap.add_argument("--activations", nargs="+", default=["gelu"])
    args = ap.parse_args()
    out = Path(__file__).resolve().parent.parent / "runs" / "sweep"
    res = run_sweep(args.truths, SpotConfig(), out, node_limit=args.node_limit,
                    max_batch=args.max_batch, replicas=args.replicas,
                    learning_rates=args.learning_rates, activations=args.activations,
                    probe_dir=args.probe_dir)
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
