# WARP2/warp2/models/tests/test_sizing.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/models/tests/test_sizing.py
#  Used by   : pytest.
#  Uses      : warp2/models/sizing.py and warp2/run.py.
#  Description:
#    Proves sizing is about exact checkpoint bytes and actual sequence length,
#    and that refusal says what smaller request would fit.
#  User intention (Andrew):
#    GPU first; CPU only as a named degraded fallback, never a silent crawl.
# ============================================================================
from __future__ import annotations

import json

from warp2.models import sizing


def _checkpoint(tmp_path, megabytes=100):
    folder = tmp_path / "model"
    folder.mkdir()
    (folder / "model.safetensors").write_bytes(b"x" * megabytes * 1024 * 1024)
    (folder / "config.json").write_text(json.dumps({
        "num_hidden_layers": 24, "hidden_size": 2048,
        "num_attention_heads": 16, "num_key_value_heads": 4,
    }), encoding="utf-8")
    return folder


def test_exact_weight_bytes_and_decoder_config_are_read(tmp_path):
    folder = _checkpoint(tmp_path, 2)
    assert sizing.checkpoint_bytes(folder) == 2 * 1024 * 1024
    expected = 2 * 24 * 4 * (2048 // 16) * 1024 * int(sizing.KV_DTYPE_BYTES)
    assert sizing.kv_cache_bytes(folder, 1024) == expected


def test_context_cost_grows_and_the_inverse_names_what_fits(tmp_path):
    folder = _checkpoint(tmp_path)
    short = sizing.required_vram_mb(folder, 1024)
    long = sizing.required_vram_mb(folder, 4096)
    assert long > short > 100
    affordable = sizing.affordable_tokens(folder, short)
    assert 1000 <= affordable <= 1030


def test_plan_has_gpu_cpu_degraded_and_refused_as_distinct_answers(tmp_path):
    folder = _checkpoint(tmp_path)
    needed = sizing.required_vram_mb(folder, 2048)
    gpu = sizing.plan(folder, 2048, free_vram_mb=needed)
    refused = sizing.plan(folder, 2048, free_vram_mb=needed - 1)
    cpu = sizing.plan(folder, 2048, free_vram_mb=needed - 1, allow_cpu=True)
    assert gpu["fits"] and gpu["device"] == "cuda" and not gpu["degraded"]
    assert not refused["fits"] and refused["reason"] == "insufficient_vram"
    assert cpu["fits"] and cpu["device"] == "cpu" and cpu["degraded"]


def test_machine_size_is_a_human_callable_surface(tmp_path, capsys):
    from warp2.run import main

    folder = _checkpoint(tmp_path, 1)
    root = tmp_path / "tree"
    root.mkdir()
    code = main(["machine", "size", str(folder), "1024", "--free-mb", "4096",
                 "--root", str(root), "--state", str(tmp_path / "state")])
    said = capsys.readouterr().out
    assert code == 0
    assert "weights:" in said and "required:" in said and "CUDA" in said
