# WARP3/warp2/seed/tests/test_seed_bloom.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/seed/tests/test_seed_bloom.py
#  Used by   : pytest (RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : warp2/seed/bloom.py, warp2/store/store.py.
#  Description:
#    Verifies the Warp Seed (`muse-70` & `muse-85`): hardware profiling, tier
#    fitting across `nexus` (home computer), `light` (phone-scale light warp),
#    and `relay_failsafe`, thin seed zip packaging with sha256 manifest,
#    tamper quarantine on boot, and hardware temperature recording in the KG.
#  User intention (Andrew, 2026-10-18, muse-70 & muse-85):
#    "The seed is a zip in the Drive. It blooms. On boot the seed unpacks and
#    fits itself to the machine it's on... Signed seeds, verified provenance,
#    quarantine on boot... The phone is the lightest warp; the home computer
#    is its Nexus."
# ============================================================================
from __future__ import annotations

import zipfile

from warp2.seed import bloom
from warp2.store.store import Store, store_home


def test_hardware_fitter_separates_nexus_light_phone_and_relay_tiers():
    """Intention: a home computer becomes a Nexus, a phone-sized machine becomes a Light Warp, and tiny iron becomes a relay."""
    nexus_plan = bloom.fit_hardware(
        {"machine_id": "home01", "ram_total_mb": 32768, "disk_free_gb": 120.0, "cpu_cores": 12, "gpu": {"available": True}},
        variation_salt="a",
    )
    assert nexus_plan["tier"] == bloom.NEXUS_TIER
    assert nexus_plan["is_nexus"] is True
    assert nexus_plan["eye_mode"] == "full"
    assert nexus_plan["device"] == "cuda"
    assert nexus_plan[" deferred_to_nexus"] if " deferred_to_nexus" in nexus_plan else nexus_plan["deferred_to_nexus"] == []

    phone_plan = bloom.fit_hardware(
        {"machine_id": "phone01", "ram_total_mb": 4096, "disk_free_gb": 4.0, "cpu_cores": 6, "gpu": {"available": False}},
        variation_salt="b",
    )
    assert phone_plan["tier"] == bloom.LIGHT_TIER
    assert phone_plan["is_nexus"] is False
    assert phone_plan["eye_mode"] == "light"
    assert phone_plan["max_active_pairs"] == 3
    assert "prime" in phone_plan["local_eye_keys"]
    assert "tasks" in phone_plan["deferred_to_nexus"]
    assert "concept_relations" in phone_plan["deferred_to_nexus"]

    relay_plan = bloom.fit_hardware(
        {"machine_id": "tiny01", "ram_total_mb": 512, "disk_free_gb": 0.2, "cpu_cores": 1, "gpu": {"available": False}},
    )
    assert relay_plan["tier"] == bloom.RELAY_TIER
    assert relay_plan["eye_mode"] == "relay"
    assert relay_plan["max_active_pairs"] == 0


def test_thin_seed_packs_verifies_blooms_and_quarantines_tampered_bytes(tmp_path):
    """Intention: a valid thin seed blooms and records hardware temperature in the KG; a tampered seed is quarantined on boot."""
    src_root = tmp_path / "src_warp"
    (src_root / "warp2" / "seed").mkdir(parents=True)
    (src_root / "pyproject.toml").write_text("[project]\nname = 'warp2'\n", encoding="utf-8")
    (src_root / "warp2" / "util.py").write_text("# util\n", encoding="utf-8")
    (src_root / "warp2" / "seed" / "bloom.py").write_text("# bloom\n", encoding="utf-8")

    seed_zip = tmp_path / "drive" / "warp_seed.zip"
    packed = bloom.pack_thin_seed(src_root, seed_zip, author="andrew")
    assert packed["file_count"] == 3 and packed["size_bytes"] > 0

    dest_dir = tmp_path / "bloomed_machine"
    state_dir = dest_dir / "state"
    res = bloom.verify_and_bloom(seed_zip, dest_dir, state_dir=state_dir, temperature=0.72)
    assert res["bloomed"] is True and res["quarantined"] is False
    assert (dest_dir / "pyproject.toml").is_file()

    # Second temperature reading computes a continuous delta (muse-70 & muse-83).
    rec2 = bloom.record_bloom(state_dir, res["receipt"]["profile"], res["receipt"]["plan"], temperature=0.81)
    assert rec2["previous_temperature"] == 0.72
    assert rec2["temperature_delta"] == 0.09

    # Check the KG store recorded the hardware profile and temperature.
    store = Store(store_home(state_dir))
    try:
        mid = res["receipt"]["profile"]["machine_id"]
        attrs = {f["attr"]: f["value"] for f in store.current(subject=f"hardware:{mid}")}
        assert attrs.get("kind") == "hardware_profile"
        assert attrs.get("temperature") == "0.81"
        assert attrs.get("temperature_delta") == "0.09"
    finally:
        store.close()

    # Tamper with one file inside the seed zip -> verify_and_bloom must quarantine and refuse to unpack.
    tampered_zip = tmp_path / "drive" / "tampered_seed.zip"
    with zipfile.ZipFile(seed_zip, "r") as zin, zipfile.ZipFile(tampered_zip, "w") as zout:
        for item in zin.infolist():
            raw = zin.read(item.filename)
            if item.filename == "pyproject.toml":
                raw = b"tampered = true\n"
            zout.writestr(item, raw)

    bad_dest = tmp_path / "quarantined_machine"
    bad_res = bloom.verify_and_bloom(tampered_zip, bad_dest)
    assert bad_res["bloomed"] is False and bad_res["quarantined"] is True
    assert "digest mismatch" in bad_res["why"]
    assert not (bad_dest / "pyproject.toml").exists()


def test_seed_gives_device_recommendations_spawns_nexus_or_golem_and_exports_light_eye_slice(tmp_path):
    """Intention: the seed gives concrete device/model recommendations, spawns a Nexus or Golem wherever it blooms, and exports the Light Eye slice."""
    import json

    nexus_prof = {"machine_id": "home01", "ram_total_mb": 32768, "disk_free_gb": 120.0, "cpu_cores": 12, "gpu": {"available": True, "vram_mb": 16384}}
    nexus_plan = bloom.fit_hardware(nexus_prof)
    nexus_rec = bloom.recommend_for_device(nexus_prof, nexus_plan)
    assert nexus_rec["recommended_role"] == "nexus_and_golem"
    assert nexus_rec["recommended_model_tier"] == "14b-32b_gpu"
    assert nexus_rec["eye_footprint_mb"] == 542

    light_prof = {"machine_id": "phone01", "ram_total_mb": 4096, "disk_free_gb": 4.0, "cpu_cores": 6, "gpu": {"available": False, "vram_mb": 0}}
    light_plan = bloom.fit_hardware(light_prof)
    light_rec = bloom.recommend_for_device(light_prof, light_plan)
    assert light_rec["recommended_role"] == "surface_golem_light"
    assert light_rec["eye_footprint_mb"] == 67

    spawned_nexus = bloom.spawn_instance(tmp_path / "nexus_box", tmp_path / "nexus_state", nexus_prof, nexus_plan)
    assert len(spawned_nexus["spawned_instances"]) == 2
    regimes = {x["regime"] for x in spawned_nexus["spawned_instances"]}
    assert "nexus_contained" in regimes and "golem_wild" in regimes

    spawned_light = bloom.spawn_instance(tmp_path / "phone_box", tmp_path / "phone_state", light_prof, light_plan)
    assert len(spawned_light["spawned_instances"]) == 1
    assert spawned_light["spawned_instances"][0]["regime"] == "golem_wild"

    fake_eye = tmp_path / "full_eye.json"
    fake_eye.write_text(
        json.dumps({"prime": [1, 2, 3], "master": [4, 5], "tasks": [9, 9, 9], "concept_relations": [8, 8]}),
        encoding="utf-8",
    )
    light_eye = tmp_path / "light_eye.json"
    sliced = bloom.export_light_eye_slice(fake_eye, light_eye)
    assert sliced["exported"] is True
    assert "prime" in sliced["kept_keys"] and "master" in sliced["kept_keys"]
    assert "tasks" in sliced["removed_keys"] and "concept_relations" in sliced["removed_keys"]

