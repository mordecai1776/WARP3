"""Smoke test for all session changes.

Run with:
    .venv\Scripts\python.exe smoke_test.py
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

PASS = "\033[32mPASS\033[0m"
FAIL = "\033[31mFAIL\033[0m"

_failures: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    if cond:
        print(f"  {PASS}  {name}")
    else:
        msg = f"  {FAIL}  {name}" + (f" — {detail}" if detail else "")
        print(msg)
        _failures.append(name)


# ---------------------------------------------------------------------------
# 1. Constants
# ---------------------------------------------------------------------------
print("\n[1] Constants")
from adaptive_layers.analysis import (
    BASE_SEARCH_PARAMETERS,
    DEFAULT_COVERAGE_TARGET,
    DEFAULT_MAX_EPOCHS,
    AnalysisSettings,
    _coverage_complete,
    _coverage_ratio,
    _coverage_threshold,
    _kde_density_1d,
    _normalize_param_value,
    _param_coverage_fraction_1d,
    _param_value_at_normalized,
    _settings_from_payload,
    coverage_table_rows,
)

check("DEFAULT_COVERAGE_TARGET == 50", DEFAULT_COVERAGE_TARGET == 50)
check("DEFAULT_MAX_EPOCHS == 1000", DEFAULT_MAX_EPOCHS == 1000)

# ---------------------------------------------------------------------------
# 2. AnalysisSettings dataclass
# ---------------------------------------------------------------------------
print("\n[2] AnalysisSettings")
s = AnalysisSettings()
check("default max_epochs = 1000", s.max_epochs == 1000)
check("default coverage_target = 50", s.coverage_target == DEFAULT_COVERAGE_TARGET)

# ---------------------------------------------------------------------------
# 3. _settings_from_payload — max_trials only auto-set when absent
# ---------------------------------------------------------------------------
print("\n[3] _settings_from_payload")
# When max_trials IS present, it must not be overridden by recommend_max_trials
payload_with_max = {"max_trials": 9999, "auto_epoch_cap": 9}
s3 = _settings_from_payload(payload_with_max)
check(
    "max_trials preserved when supplied",
    s3.max_trials == 9999,
    f"got {s3.max_trials}",
)

# When max_trials is absent, auto-set logic runs (we just check it's > 0)
payload_no_max = {"auto_epoch_cap": 36}
s3b = _settings_from_payload(payload_no_max)
check(
    "max_trials auto-set when absent",
    s3b.max_trials > 0,
    f"got {s3b.max_trials}",
)

# Legacy 'target_bucket_hits' key maps to coverage_target
payload_legacy = {"target_bucket_hits": 77}
s3c = _settings_from_payload(payload_legacy)
check(
    "legacy target_bucket_hits → coverage_target",
    s3c.coverage_target == 77,
    f"got {s3c.coverage_target}",
)

# New 'coverage_target' key is honoured
payload_new = {"coverage_target": 42}
s3d = _settings_from_payload(payload_new)
check(
    "new coverage_target key honoured",
    s3d.coverage_target == 42,
    f"got {s3d.coverage_target}",
)

# max_epochs field
payload_epochs = {"max_epochs": 500}
s3e = _settings_from_payload(payload_epochs)
check("max_epochs round-trips through payload", s3e.max_epochs == 500, f"got {s3e.max_epochs}")

# ---------------------------------------------------------------------------
# 4. KDE helpers
# ---------------------------------------------------------------------------
print("\n[4] KDE helpers")

# _normalize_param_value — float param
float_param = next(p for p in BASE_SEARCH_PARAMETERS if p.name == "learning_rate")
v_min = float_param.minimum
v_max = float_param.maximum
norm_min = _normalize_param_value(float_param, v_min)
norm_max = _normalize_param_value(float_param, v_max)
check("normalize lr min → 0.0", abs(norm_min) < 1e-9, f"got {norm_min}")
check("normalize lr max → 1.0", abs(norm_max - 1.0) < 1e-9, f"got {norm_max}")

# _param_value_at_normalized round-trip
label_mid = _param_value_at_normalized(float_param, 0.5)
check("label at 0.5 is non-empty string", isinstance(label_mid, str) and len(label_mid) > 0)

# _kde_density_1d — empty list returns 0
check("KDE density on empty list == 0", _kde_density_1d([], 0.5) == 0.0)
# KDE density of a single point at itself is positive
d = _kde_density_1d([0.5], 0.5)
check("KDE density at own point > 0", d > 0.0, f"got {d}")

# _coverage_threshold
settings = AnalysisSettings(coverage_target=50)
thresh = _coverage_threshold(settings)
check("coverage_threshold > 0", thresh > 0.0, f"got {thresh}")

# _param_coverage_fraction_1d — empty → 0
check("coverage fraction empty → 0", _param_coverage_fraction_1d([], thresh) == 0.0)
# Dense uniform coverage → fraction should be > 0
# Need ~coverage_target * 4 = 200+ points for density to exceed threshold
dense_values = [i / 300 for i in range(301)]  # 301 points across [0,1]
frac_dense = _param_coverage_fraction_1d(dense_values, thresh)
check(
    "dense uniform values → coverage fraction > 0",
    frac_dense > 0.0,
    f"got {frac_dense:.3f}",
)

# ---------------------------------------------------------------------------
# 5. coverage_table_rows — structure and keys
# ---------------------------------------------------------------------------
print("\n[5] coverage_table_rows")
settings5 = AnalysisSettings(coverage_target=1)  # low target so some cells are covered


# Build a few fake completed trials for "full_block"
def _make_trial(epochs: int, lr: float) -> dict:
    return {
        "model_family": "full_block",
        "status": "completed",
        "val_accuracy": 0.5,
        "params": {
            "epochs": epochs,
            "learning_rate": lr,
            "weight_decay": 1e-4,
            "dropout": 0.1,
            "label_smoothing": 0.0,
            "optimizer": "adamw",
            "width_scale": 1.0,
            "stage_blocks_0": 2,
            "stage_blocks_1": 2,
            "stage_blocks_2": 2,
        },
    }


trials5 = [_make_trial(10, 1e-3), _make_trial(20, 5e-4), _make_trial(30, 2e-3)]
rows5 = coverage_table_rows(settings5, trials5, "full_block")

check("coverage_table_rows returns list", isinstance(rows5, list))
check("rows non-empty for full_block", len(rows5) > 0, f"got {len(rows5)}")

# Check every row has required keys
required_keys = {"parameter", "cell_index", "label", "density", "count", "covered"}
bad_rows = [r for r in rows5 if not required_keys.issubset(r.keys())]
check(
    "all rows have required keys",
    len(bad_rows) == 0,
    f"{len(bad_rows)} rows missing keys: {bad_rows[:1]}",
)

# 'label' key present (not 'bucket_label')
has_bucket_label = any("bucket_label" in r for r in rows5)
check("no row has legacy 'bucket_label' key", not has_bucket_label)

# density is a float, not an int
density_is_float = all(isinstance(r["density"], float) for r in rows5)
check("density values are floats", density_is_float)

# count is a compat alias equal to density
count_matches = all(r["count"] == r["density"] for r in rows5)
check("count compat alias == density", count_matches)

# ---------------------------------------------------------------------------
# 6. _coverage_ratio and _coverage_complete
# ---------------------------------------------------------------------------
print("\n[6] _coverage_ratio / _coverage_complete")
settings6 = AnalysisSettings(coverage_target=1)
ratio = _coverage_ratio(settings6, trials5, "full_block")
check("coverage_ratio is a float 0..1", 0.0 <= ratio <= 1.0, f"got {ratio:.4f}")
check("coverage_ratio > 0 with some trials", ratio > 0.0, f"got {ratio:.4f}")

is_done, overall = _coverage_complete(settings6, trials5)
check(
    "_coverage_complete returns (bool, float)",
    isinstance(is_done, bool) and isinstance(overall, float),
)
check("overall fraction is in [0, 1]", 0.0 <= overall <= 1.0, f"got {overall:.4f}")

# ---------------------------------------------------------------------------
# 7. read_jsonl PermissionError handling
# ---------------------------------------------------------------------------
print("\n[7] read_jsonl PermissionError handling")
from adaptive_layers.reports import read_jsonl

# Normal case — valid jsonl
with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8") as f:
    f.write('{"a": 1}\n{"b": 2}\n')
    tmp_path = f.name
rows7 = read_jsonl(tmp_path)
os.unlink(tmp_path)
check("read_jsonl parses valid jsonl", rows7 == [{"a": 1}, {"b": 2}], f"got {rows7}")

# Partial last line (truncated write)
with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8") as f:
    f.write('{"a": 1}\n{"b": in')
    tmp_partial = f.name
rows7b = read_jsonl(tmp_partial)
os.unlink(tmp_partial)
check("read_jsonl skips partial last line", rows7b == [{"a": 1}], f"got {rows7b}")

# Non-existent path → empty list
check("read_jsonl on missing file → []", read_jsonl("/no/such/file.jsonl") == [])

# PermissionError simulation — monkeypatch Path.read_text
import unittest.mock as mock

with mock.patch.object(Path, "read_text", side_effect=PermissionError("locked")):
    with mock.patch.object(Path, "exists", return_value=True):
        result = read_jsonl("/fake/path.jsonl")
check("read_jsonl PermissionError → []", result == [], f"got {result}")

# ---------------------------------------------------------------------------
# 8. _sample_epochs_weighted respects max_epochs
# ---------------------------------------------------------------------------
print("\n[8] Epoch sampler bounded by max_epochs")
import random as _random

from adaptive_layers.analysis import _sample_epochs_weighted

rng = _random.Random(42)
max_ep = 200
samples = [_sample_epochs_weighted([], "full_block", rng, max_epochs=max_ep) for _ in range(200)]
check(
    "all sampled epochs <= max_epochs",
    all(e <= max_ep for e in samples),
    f"max seen: {max(samples)}",
)
check("all sampled epochs >= 1", all(e >= 1 for e in samples), f"min seen: {min(samples)}")

# ---------------------------------------------------------------------------
# 9. batch_size — continuous int on log scale, no fixed choices
# ---------------------------------------------------------------------------
print("\n[9] batch_size continuous sampling")
from adaptive_layers.analysis import BASE_SEARCH_PARAMETERS, _round_pow2, _search_parameters

# batch_size now lives in _search_parameters (hardware-adaptive max), not BASE_SEARCH_PARAMETERS.
_s9_settings = AnalysisSettings(max_batch_size=512)
bs_param = next((p for p in _search_parameters(_s9_settings) if p.name == "batch_size"), None)
check("batch_size in _search_parameters", bs_param is not None)
check(
    "batch_size kind is 'int'",
    bs_param is not None and bs_param.kind == "int",
    f"got {bs_param.kind if bs_param else None}",
)
check(
    "batch_size log_scale=True",
    bs_param is not None and bs_param.log_scale,
    f"got {getattr(bs_param, 'log_scale', None)}",
)
check(
    "batch_size minimum=8",
    bs_param is not None and bs_param.minimum == 8,
    f"got {bs_param.minimum if bs_param else None}",
)
check(
    "batch_size maximum=settings.max_batch_size",
    bs_param is not None and bs_param.maximum == _s9_settings.max_batch_size,
    f"got {bs_param.maximum if bs_param else None}",
)
check(
    "batch_size applies to full_block", bs_param is not None and bs_param.applies_to("full_block")
)
check(
    "batch_size applies to pop_up_graph",
    bs_param is not None and bs_param.applies_to("pop_up_graph"),
)

# Verify no other numeric param is still a "choice" (only categorical ones should be)
categorical_ok = {
    "optimizer",
    "augment_vflip",
    "allow_shared_dead_nodes",
    "scheduler",
    "push_node_strategy",
    "connectivity_mode",
}
bad_choice = [
    p.name for p in BASE_SEARCH_PARAMETERS if p.kind == "choice" and p.name not in categorical_ok
]
check(
    "no numeric param remains as 'choice'",
    len(bad_choice) == 0,
    f"still choice: {bad_choice}",
)

# _round_pow2 sanity checks
check("_round_pow2(33) == 32", _round_pow2(33) == 32)
check("_round_pow2(70) == 64", _round_pow2(70) == 64)  # 70 is clearly closer to 64 than 128
check("_round_pow2(100, lo=16, hi=256) == 128", _round_pow2(100, lo=16, hi=256) == 128)
check("_round_pow2(1) == 1", _round_pow2(1) == 1)
check("_round_pow2(256) == 256", _round_pow2(256) == 256)

# Verify full_block candidates also get batch_size snapped to a power of two
import random as _random_mod

from adaptive_layers.analysis import AnalysisSettings, _sample_candidate

_rng9 = _random_mod.Random(7)
_s9 = AnalysisSettings()
_cand = _sample_candidate(_s9, "full_block", _rng9, set())
_bs = _cand.get("batch_size", 0)
check(
    "full_block candidate batch_size is a power of two",
    _bs > 0 and (_bs & (_bs - 1)) == 0,
    f"got batch_size={_bs}",
)

# width_scale should now be a continuous float
ws_param = next((p for p in BASE_SEARCH_PARAMETERS if p.name == "width_scale"), None)
check(
    "width_scale is now 'float'",
    ws_param is not None and ws_param.kind == "float",
    f"got {ws_param.kind if ws_param else None}",
)

# stage_blocks_0/1/2 should all be continuous int params (replacing block_layout choice)
check(
    "block_layout choice param is gone",
    not any(p.name == "block_layout" for p in BASE_SEARCH_PARAMETERS),
)
for _sb in ("stage_blocks_0", "stage_blocks_1", "stage_blocks_2"):
    _sp = next((p for p in BASE_SEARCH_PARAMETERS if p.name == _sb), None)
    check(f"{_sb} exists as int param", _sp is not None and _sp.kind == "int")
    check(f"{_sb} applies to full_block", _sp is not None and _sp.applies_to("full_block"))
    check(f"{_sb} applies to pop_up_graph", _sp is not None and _sp.applies_to("pop_up_graph"))

# sampled candidate should have stage_blocks_0/1/2 in it, not block_layout
check(
    "sampled full_block candidate has stage_blocks_0",
    "stage_blocks_0" in _cand and "block_layout" not in _cand,
    f"keys: {list(_cand.keys())}",
)

# ---------------------------------------------------------------------------
# 10. OPTIMIZATION_OBJECTIVES and objective_score
# ---------------------------------------------------------------------------
print("\n[10] Optimization objectives")
from adaptive_layers.analysis import DEFAULT_OBJECTIVE, OPTIMIZATION_OBJECTIVES, objective_score

check("DEFAULT_OBJECTIVE == 'balanced'", DEFAULT_OBJECTIVE == "balanced")
check("8 objectives defined", len(OPTIMIZATION_OBJECTIVES) == 8)
expected_keys = {
    "accuracy",
    "efficiency",
    "speed",
    "compact",
    "accuracy_speed",
    "accuracy_size",
    "accuracy_efficiency",
    "balanced",
}
check("all expected objective keys present", set(OPTIMIZATION_OBJECTIVES) == expected_keys)

completed_trial = {
    "model_family": "full_block",
    "status": "completed",
    "best_val_accuracy": 0.87,
    "run_seconds": 30.0,
    "active_parameter_count": 500_000,
    "parameter_count": 500_000,
}

for obj in OPTIMIZATION_OBJECTIVES:
    score = objective_score(completed_trial, obj)
    check(f"objective_score({obj!r}) > 0", score > 0.0, f"got {score}")

# Zero accuracy trial should always score 0
zero_trial = dict(completed_trial, best_val_accuracy=0.0)
check(
    "zero-accuracy trial scores 0 for all objectives",
    all(objective_score(zero_trial, obj) == 0.0 for obj in OPTIMIZATION_OBJECTIVES),
)

# _score_from_summary uses the objective argument correctly:
# a fast small trial should beat a slow large one under 'speed' and 'efficiency'.
from adaptive_layers.analysis import _score_from_summary

fast_small = {"best_val_accuracy": 0.80, "run_seconds": 60.0, "active_parameter_count": 200_000}
slow_large = {"best_val_accuracy": 0.82, "run_seconds": 7200.0, "active_parameter_count": 5_000_000}
check(
    "_score_from_summary('speed'): fast trial beats slow despite lower accuracy",
    _score_from_summary(fast_small, "speed") > _score_from_summary(slow_large, "speed"),
    f"fast={_score_from_summary(fast_small, 'speed'):.4f} slow={_score_from_summary(slow_large, 'speed'):.4f}",
)
check(
    "_score_from_summary('accuracy'): higher accuracy wins",
    _score_from_summary(slow_large, "accuracy") > _score_from_summary(fast_small, "accuracy"),
)

# ---------------------------------------------------------------------------
# 11. param_importance and epoch_coverage_depth
# ---------------------------------------------------------------------------
print("\n[11] param_importance and epoch_coverage_depth")
from adaptive_layers.analysis import AnalysisSettings, epoch_coverage_depth, param_importance

trials11 = [
    {
        "model_family": "full_block",
        "status": "completed",
        "best_val_accuracy": 0.87,
        "run_seconds": 30.0,
        "active_parameter_count": 500_000,
        "params": {
            "epochs": 8,
            "learning_rate": 1.5e-3,
            "weight_decay": 1e-4,
            "dropout": 0.1,
            "label_smoothing": 0.0,
            "optimizer": "adamw",
            "width_scale": 1.0,
            "stage_blocks_0": 2,
            "stage_blocks_1": 2,
            "stage_blocks_2": 2,
            "batch_size": 128,
        },
    },
    {
        "model_family": "full_block",
        "status": "completed",
        "best_val_accuracy": 0.64,
        "run_seconds": 1200.0,
        "active_parameter_count": 1_000_000,
        "params": {
            "epochs": 345,
            "learning_rate": 1e-4,
            "weight_decay": 1e-3,
            "dropout": 0.2,
            "label_smoothing": 0.05,
            "optimizer": "sgd",
            "width_scale": 1.5,
            "stage_blocks_0": 3,
            "stage_blocks_1": 3,
            "stage_blocks_2": 3,
            "batch_size": 64,
        },
    },
    {
        "model_family": "full_block",
        "status": "completed",
        "best_val_accuracy": 0.71,
        "run_seconds": 60.0,
        "active_parameter_count": 750_000,
        "params": {
            "epochs": 20,
            "learning_rate": 4.5e-3,
            "weight_decay": 5e-4,
            "dropout": 0.15,
            "label_smoothing": 0.0,
            "optimizer": "adamw",
            "width_scale": 1.25,
            "stage_blocks_0": 2,
            "stage_blocks_1": 2,
            "stage_blocks_2": 2,
            "batch_size": 32,
        },
    },
]

imp = param_importance(trials11, "full_block", "accuracy")
check("param_importance returns a list", isinstance(imp, list))
check("param_importance has entries", len(imp) > 0, f"got {imp}")
if imp:
    check(
        "each entry has parameter/rho/n keys",
        all({"parameter", "rho", "n"}.issubset(r.keys()) for r in imp),
    )
    check("rho values in [-1, 1]", all(-1.0 <= r["rho"] <= 1.0 for r in imp), f"sample: {imp[:2]}")
    check(
        "sorted by |rho| descending",
        all(abs(imp[i]["rho"]) >= abs(imp[i + 1]["rho"]) for i in range(len(imp) - 1)),
    )

# epoch_coverage_depth — with only 3 trials the density won't exceed threshold at target=50
# but with a very low coverage_target it should find depth > 0
s11 = AnalysisSettings(coverage_target=1)
depth = epoch_coverage_depth(s11, trials11, "full_block")
check("epoch_coverage_depth returns int", isinstance(depth, int))
check("epoch_coverage_depth >= 0", depth >= 0, f"got {depth}")
check("epoch_coverage_depth > 0 with low target", depth > 0, f"got {depth}")

# ---------------------------------------------------------------------------
# 12. co_datasets as search parameter + augmentation params
# ---------------------------------------------------------------------------
print("\n[12] co_datasets + augmentation search parameters")
from adaptive_layers.analysis import (
    BASE_SEARCH_PARAMETERS,
    CO_DATASET_CHOICES,
    AnalysisSettings,
    _search_parameters,
)
from adaptive_layers.data import DATASETS

# Augmentation params should be in BASE_SEARCH_PARAMETERS for all families.
augment_names = {
    "augment_rotation_deg",
    "augment_color_jitter",
    "augment_vflip",
    "augment_cutout_prob",
}
found_augment = {p.name for p in BASE_SEARCH_PARAMETERS if p.name in augment_names}
check(
    "all 4 augmentation params in BASE_SEARCH_PARAMETERS",
    found_augment == augment_names,
    f"missing: {augment_names - found_augment}",
)
for aug in augment_names:
    p = next((x for x in BASE_SEARCH_PARAMETERS if x.name == aug), None)
    check(f"{aug} applies to full_block", p is not None and p.applies_to("full_block"))
    check(f"{aug} applies to pop_up_graph", p is not None and p.applies_to("pop_up_graph"))

# co_datasets is always the dataset search dimension.
s_default = AnalysisSettings()
params_default = _search_parameters(s_default)
param_names = {p.name for p in params_default}
check("'co_datasets' param always present in _search_parameters", "co_datasets" in param_names)
check("'dataset' param no longer in _search_parameters", "dataset" not in param_names)
co_param = next((p for p in params_default if p.name == "co_datasets"), None)
# Single-dataset choices should include each dataset on its own.
for ds_name in sorted(DATASETS):
    check(
        f"co_datasets includes single '{ds_name}'",
        co_param is not None and ds_name in co_param.choices,
    )
# At least one multi-dataset combination should be present.
multi = [c for c in (co_param.choices if co_param else ()) if "," in c]
check("co_datasets includes multi-dataset combinations", len(multi) > 0, f"got {multi[:3]}")
# CO_DATASET_CHOICES should cover size-1, size-2, size-3 subsets.
import itertools as _it

_names = sorted(DATASETS)
_expected_count = sum(len(list(_it.combinations(_names, k))) for k in range(1, 4))
check(
    f"CO_DATASET_CHOICES has {_expected_count} entries",
    len(CO_DATASET_CHOICES) == _expected_count,
    f"got {len(CO_DATASET_CHOICES)}",
)

# data_fraction and category_fraction are search dimensions.
check("'data_fraction' param in _search_parameters", "data_fraction" in param_names)
check("'category_fraction' param in _search_parameters", "category_fraction" in param_names)
_df_param = next((p for p in params_default if p.name == "data_fraction"), None)
_cf_param = next((p for p in params_default if p.name == "category_fraction"), None)
check("data_fraction minimum <= 0.1", _df_param is not None and _df_param.minimum <= 0.1)
check("data_fraction maximum == 1.0", _df_param is not None and _df_param.maximum == 1.0)
check("category_fraction minimum <= 0.1", _cf_param is not None and _cf_param.minimum <= 0.1)
check("category_fraction maximum == 1.0", _cf_param is not None and _cf_param.maximum == 1.0)

# _apply_parameters_to_config wires them into DataConfig.
from adaptive_layers.analysis import AnalysisSettings, _apply_parameters_to_config

_s = AnalysisSettings()
_p = {
    "co_datasets": "cifar10",
    "epochs": 10,
    "batch_size": 32,
    "data_fraction": 0.5,
    "category_fraction": 0.4,
    "optimizer": "adamw",
    "learning_rate": 1e-3,
    "weight_decay": 1e-4,
    "label_smoothing": 0.0,
    "dropout": 0.0,
    "width_scale": 1.0,
    "stage_blocks_0": 2,
    "stage_blocks_1": 2,
    "stage_blocks_2": 2,
    "augment_rotation_deg": 0.0,
    "augment_color_jitter": 0.0,
    "augment_vflip": False,
    "augment_cutout_prob": 0.0,
}
_cfg = _apply_parameters_to_config(_s, "full_block", _p)
check(
    "_apply_parameters_to_config sets data_fraction=0.5",
    abs(_cfg.data.data_fraction - 0.5) < 1e-9,
    f"got {_cfg.data.data_fraction}",
)
check(
    "_apply_parameters_to_config sets category_fraction=0.4",
    abs(_cfg.data.category_fraction - 0.4) < 1e-9,
    f"got {_cfg.data.category_fraction}",
)

# --- seeded random class selection ---
from adaptive_layers.data import _MappedClassSubset, _select_classes

# _select_classes: returns sorted tuple of correct length
_sc = _select_classes(100, 10, seed=42)
check("_select_classes returns 10 classes", len(_sc) == 10, f"got {len(_sc)}")
check("_select_classes returns sorted tuple", _sc == tuple(sorted(_sc)))
check("_select_classes all in range", all(0 <= c < 100 for c in _sc))
check("_select_classes no duplicates", len(set(_sc)) == len(_sc))

# Different seeds produce different selections (with very high probability)
_sc2 = _select_classes(100, 10, seed=99)
check("different seeds give different class sets", _sc != _sc2)

# Same seed is reproducible
_sc3 = _select_classes(100, 10, seed=42)
check("same seed is reproducible", _sc == _sc3)

# When n_keep == num_classes, all classes returned unchanged
_sc_all = _select_classes(10, 10, seed=0)
check("n_keep==num_classes returns all classes", _sc_all == tuple(range(10)))

# _MappedClassSubset: labels are remapped to 0..n_keep-1
import torch as _torch


class _FakeDataset(_torch.utils.data.Dataset):
    """Tiny in-memory dataset: label i for sample i."""

    def __init__(self, n):
        self._n = n

    def __len__(self):
        return self._n

    def __getitem__(self, i):
        return _torch.zeros(1), i


_fake = _FakeDataset(10)
_kept = (2, 5, 7)
_targets = list(range(10))
_mapped = _MappedClassSubset(_fake, _kept, _targets)
check("_MappedClassSubset filters to kept classes", len(_mapped) == 3)
_labels_out = [_mapped[i][1] for i in range(len(_mapped))]
check("_MappedClassSubset remaps labels to 0,1,2", _labels_out == [0, 1, 2])

# ---------------------------------------------------------------------------
# 13. Dataset ceiling normalization in objective_score
# ---------------------------------------------------------------------------
print("\n[13] Dataset ceiling normalization")
from adaptive_layers.analysis import objective_score

# CIFAR-100 at 75% (≈ 91% of ceiling=0.82) should score higher than
# CIFAR-10 at 80% (≈ 84% of ceiling=0.95) under 'accuracy'.
cifar100_good = {
    "best_val_accuracy": 0.75,
    "run_seconds": 60.0,
    "active_parameter_count": 500_000,
    "params": {"co_datasets": "cifar100"},
}
cifar10_ok = {
    "best_val_accuracy": 0.80,
    "run_seconds": 60.0,
    "active_parameter_count": 500_000,
    "params": {"co_datasets": "cifar10"},
}
score_c100 = objective_score(cifar100_good, "accuracy")
score_c10 = objective_score(cifar10_ok, "accuracy")
check(
    "cifar100@75% scores higher than cifar10@80% after ceiling normalisation",
    score_c100 > score_c10,
    f"cifar100={score_c100:.3f}  cifar10={score_c10:.3f}",
)

# Trial without a dataset key falls back to cifar10 ceiling (0.95).
no_dataset_trial = {
    "best_val_accuracy": 0.90,
    "run_seconds": 60.0,
    "active_parameter_count": 500_000,
}
score_no_ds = objective_score(no_dataset_trial, "accuracy")
expected = min(0.90 / 0.95, 1.0)
check(
    "trial with no dataset key uses cifar10 ceiling",
    abs(score_no_ds - expected) < 1e-6,
    f"got {score_no_ds:.4f}, expected {expected:.4f}",
)

# ---------------------------------------------------------------------------
# 14. DataConfig augmentation fields + DatasetSpec expected_ceiling
# ---------------------------------------------------------------------------
print("\n[14] DataConfig augmentation fields + DatasetSpec ceilings")
from adaptive_layers.config import DataConfig
from adaptive_layers.data import DATASETS

dc = DataConfig()
check("DataConfig has augment_rotation_deg", hasattr(dc, "augment_rotation_deg"))
check("DataConfig augment_rotation_deg default 0.0", dc.augment_rotation_deg == 0.0)
check("DataConfig has augment_color_jitter", hasattr(dc, "augment_color_jitter"))
check("DataConfig has augment_vflip", hasattr(dc, "augment_vflip") and dc.augment_vflip is False)
check("DataConfig has augment_cutout_prob", hasattr(dc, "augment_cutout_prob"))

for name, spec in DATASETS.items():
    check(f"{name} has expected_ceiling > 0", spec.expected_ceiling > 0.0)
    check(f"{name} expected_ceiling <= 1.0", spec.expected_ceiling <= 1.0)

# cifar100 ceiling < cifar10 ceiling (harder task)
check(
    "cifar100 ceiling < cifar10 ceiling",
    DATASETS["cifar100"].expected_ceiling < DATASETS["cifar10"].expected_ceiling,
)

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# 15. pop_up_graph parameter coverage and sensitivity
# ---------------------------------------------------------------------------
print("\n[15] pop_up_graph parameter coverage and sensitivity")
import random as _rng15_mod

from adaptive_layers.analysis import (
    BASE_SEARCH_PARAMETERS,
    AnalysisSettings,
    _sample_candidate,
    _search_parameters,
    param_importance,
)

# Every parameter that declares pop_up_graph in its families must be present
# in BASE_SEARCH_PARAMETERS and must actually apply to the family.
_all_pg_params = [p for p in BASE_SEARCH_PARAMETERS if p.applies_to("pop_up_graph")]
_pg_names = {p.name for p in _all_pg_params}
# batch_size is injected dynamically by _search_parameters(), not BASE_SEARCH_PARAMETERS.
# Use the full runtime list for the presence check so both paths are covered.
_s15 = AnalysisSettings()
_runtime_pg_names = {p.name for p in _search_parameters(_s15) if p.applies_to("pop_up_graph")}

# These are the pop_up_graph-exclusive parameters we expect to find.
_expected_pg_exclusive = [
    "node_bank_size",
    "initial_active_ratio",
    "max_levels",
    "dead_nodes_per_group",
    "allow_shared_dead_nodes",
    "max_groups_per_dead_node",
    "dead_node_share_threshold",
    "target_group_size",
    "min_group_size",
    "max_group_size",
    "tightness",
    "attention_weight",
    "overlap",
    "max_memberships_per_node",
    "cofire_threshold",
    "merge_threshold",
    "split_threshold",
    "push_weight",
    "pull_weight",
    "usage_weight",
    "signal_attention_weight",
    "novelty_weight",
    "saturation_weight",
    "redundancy_weight",
    "group_size_weight",
    "ema_decay",
    "node_wake_threshold",
    "promote_threshold",
    "node_retire_threshold",
    "demote_threshold",
    "consensus_checks",
    "base_cost",
    "node_exponent",
    "group_exponent",
    "level_exponent",
    "soft_node_budget",
    "cooldown_epochs",
    "proposal_limit",
    "validation_batches",
    "accept_loss_increase",
    "accept_accuracy_drop",
    "push_node_strategy",
    "connectivity_mode",
    "level_fanout",
    "grow_threshold",
]
# Shared params that must also apply to pop_up_graph.
_expected_pg_shared = [
    "learning_rate",
    "min_learning_rate",
    "weight_decay",
    "scheduler",
    "dropout",
    "label_smoothing",
    "width_scale",
    "optimizer",
    "stage_blocks_0",
    "stage_blocks_1",
    "stage_blocks_2",
    "batch_size",
    "augment_rotation_deg",
    "augment_color_jitter",
    "augment_vflip",
    "augment_cutout_prob",
]

for _pname in _expected_pg_exclusive + _expected_pg_shared:
    check(
        f"pop_up_graph has SearchParameter: {_pname}",
        _pname in _runtime_pg_names,
        "missing from BASE_SEARCH_PARAMETERS for pop_up_graph",
    )

# Sensitivity: sample 20 candidate pop_up_graph configs with different RNG seeds,
# build synthetic trial records, and verify param_importance returns results for
# the family — confirming every param flows into the sensitivity engine.
_rng15 = _rng15_mod.Random(42)
_pg_trials: list[dict] = []
_used15: set[str] = set()
for _i in range(20):
    _cand = _sample_candidate(_s15, "pop_up_graph", _rng15, _used15)
    # Synthetic accuracy that correlates positively with learning_rate so
    # param_importance has a real signal to detect.
    _acc = min(
        0.95, 0.5 + float(_cand.get("learning_rate", 1e-3)) * 50.0 + _rng15.uniform(-0.05, 0.05)
    )
    _pg_trials.append(
        {
            "model_family": "pop_up_graph",
            "status": "completed",
            "best_val_accuracy": _acc,
            "run_seconds": 60.0,
            "active_parameter_count": 500_000,
            "params": _cand,
        }
    )

_imp15 = param_importance(_pg_trials, "pop_up_graph", "accuracy")
check("pop_up_graph param_importance returns a list", isinstance(_imp15, list))
check(
    "pop_up_graph param_importance has entries",
    len(_imp15) > 0,
    "got empty list — no params varied across synthetic trials",
)
if _imp15:
    check(
        "pop_up_graph sensitivity entries have parameter/rho/n keys",
        all({"parameter", "rho", "n"}.issubset(r.keys()) for r in _imp15),
    )
    check(
        "pop_up_graph sensitivity rho values in [-1, 1]",
        all(-1.0 <= r["rho"] <= 1.0 for r in _imp15),
        f"sample: {_imp15[:2]}",
    )
    _covered = {r["parameter"] for r in _imp15}
    # Every param sampled by _sample_candidate should appear in sensitivity
    # output (some may be filtered if all 20 samples happen to be identical,
    # but exclusive params should virtually always vary).
    _missing_from_sensitivity = [
        n for n in _expected_pg_exclusive if n not in _covered and n in _cand
    ]
    check(
        "pop_up_graph exclusive params all appear in sensitivity output",
        len(_missing_from_sensitivity) == 0,
        f"missing: {_missing_from_sensitivity}",
    )
    check(
        "pop_up_graph sensitivity sorted by |rho| descending",
        all(abs(_imp15[i]["rho"]) >= abs(_imp15[i + 1]["rho"]) for i in range(len(_imp15) - 1)),
    )

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------
print()
if _failures:
    print(f"{'=' * 50}")
    print(f"  {len(_failures)} test(s) FAILED: {', '.join(_failures)}")
    print(f"{'=' * 50}")
    sys.exit(1)
else:
    n = 15  # number of sections
    print(f"  All smoke tests passed ({n} sections).")
