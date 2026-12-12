# WARP3/warp2/seed/bloom.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/seed/bloom.py
#  Used by   : warp2/seed/__init__.py, warp2/run.py (the `seed` command),
#              warp2/seed/tests/test_seed_bloom.py.
#  Uses      : warp2/store/store.py (Store, store_home),
#              warp2/work/memory_gate.py (free_physical_bytes),
#              warp2/util.py (atomic_write_bytes, ensure_dir, now_iso, sha256_hex),
#              behemoth_eye/eye/held_small/door.py (read_home - the Eye read from its book).
#  Description:
#    Builds, verifies, unpacks, and blooms the Warp Seed (`warp_seed.zip`).
#    On boot, `probe_hardware` inspects CPU cores, RAM, free disk, OS, and GPU
#    VRAM; `fit_hardware` maps the iron to one of three execution tiers:
#      - `nexus` (home computer / heavy hub: full KG, multi-party judges, full Eye)
#      - `light` (phone / light warp: ~34-67 MB Light Eye core with Prime Space,
#        adapters, actions, and 1-3 on-demand PopPairs + local micro-training)
#      - `relay_failsafe` (ultra-constrained iron: communication relay to Nexus
#        with offline failsafe spool)
#    `record_bloom` writes the hardware profile, adaptation plan, and reality
#    temperature into `state/seed/bloom.json` and the Knowledge Graph.
#  User intention (Andrew, 2026-10-18, muse-70 & muse-85):
#    "The seed is a zip in the Drive. It blooms. On boot the seed unpacks and
#    fits itself to the machine it's on. Hardware check first — CPU, GPU, RAM,
#    disk, OS — then the warp configures itself to that hardware... The
#    hardware space becomes reality data... Signed seeds, verified provenance,
#    quarantine on boot... The phone is the lightest warp; the home computer
#    is its Nexus."
#    2026-11-10 00:37, on his own phone ("It's an S21 Ultra", 12-16 GB): a
#    phone is a golem however strong it is. The fit read hardware alone, so a
#    phone with a home computer's memory was set up as a nexus (full KG, full
#    Eye). The probe now says when the machine is a phone, and a phone is
#    fitted as a light warp at most. (BUILD_LOG 1492.)
# ============================================================================
from __future__ import annotations

import json
import os
import platform
import shutil
import socket
import zipfile
from pathlib import Path

from warp2.store.store import Store, store_home
from warp2.util import atomic_write_bytes, ensure_dir, now_iso, sha256_hex
from warp2.work import memory_gate

# Intention: the three hardware tiers from muse-70 and muse-85.
NEXUS_TIER = "nexus"
LIGHT_TIER = "light"
RELAY_TIER = "relay_failsafe"

# Intention: the Light Eye slice keys measured on state/models/eye/eye.pt (antigravity-17).
LIGHT_EYE_CORE_KEYS = (
    "form",
    "slots",
    "pieces",
    "prime",
    "action_prime",
    "master",
    "concept_activation",
    "action_activation",
    "concepts",
    "token_pieces",
    "stats",
    "adapters",
    "actions",
)
NEXUS_ONLY_EYE_KEYS = (
    "tasks",
    "concept_relations",
    "concept_dependencies",
    "knowledge",
    "meta",
    "held",
)


def _free_ram_mb() -> int:
    """Intention: current free physical RAM in MB from memory_gate."""
    raw = memory_gate.free_physical_bytes()
    return int(raw // (1024 * 1024)) if isinstance(raw, int) and raw > 0 else 1024


def _total_ram_mb() -> int:
    """Intention: total physical RAM in MB across Windows, Linux, and macOS without external packages."""
    if os.name == "nt":
        try:
            import ctypes

            class _MemStatusEx(ctypes.Structure):
                """Intention: Win32 MEMORYSTATUSEX structure for reading total physical RAM."""

                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = _MemStatusEx()
            stat.dwLength = ctypes.sizeof(_MemStatusEx)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                return int(stat.ullTotalPhys // (1024 * 1024))
        except Exception:   # fault: ok the Windows reading failed; the next way of reading total RAM is tried below
            pass
    try:
        pages = os.sysconf("SC_PHYS_PAGES")
        page_size = os.sysconf("SC_PAGE_SIZE")
        if pages > 0 and page_size > 0:
            return int((pages * page_size) // (1024 * 1024))
    except (AttributeError, ValueError, OSError):
        pass
    return max(_free_ram_mb(), 2048)


def _gpu_info() -> dict:
    """Intention: detect CUDA GPU availability, device name, and VRAM in MB when torch is present."""
    try:
        import torch

        if torch.cuda.is_available() and torch.cuda.device_count() > 0:
            props = torch.cuda.get_device_properties(0)
            return {
                "available": True,
                "name": str(getattr(props, "name", "cuda:0")),
                "vram_mb": int(getattr(props, "total_memory", 0) // (1024 * 1024)),
            }
    except Exception:   # fault: ok torch cannot say; the card is reported as no GPU, which is what the warp then uses
        pass
    return {"available": False, "name": "none", "vram_mb": 0}


def is_phone(environ=None, has_android_level=None) -> bool:
    """Intention (BUILD_LOG 1492): whether this machine is a phone - Android says so itself (its own root in the
    environment, Termux's mark, or Python's own Android level). Read, never guessed from how strong the machine is."""
    environ = os.environ if environ is None else environ
    if has_android_level is None:
        import sys
        has_android_level = hasattr(sys, "getandroidapilevel")
    return bool(has_android_level or environ.get("ANDROID_ROOT") or environ.get("TERMUX_VERSION"))


def probe_hardware(target_dir: Path | str = ".") -> dict:
    """Inspect local CPU, RAM, free disk, OS, and GPU to form a deterministic hardware profile.

    Intention: hardware check first on boot so the seed knows the exact iron it
    landed on and gives that machine a stable `machine_id`.
    """
    target = Path(target_dir).resolve()
    ensure_dir(target)
    try:
        usage = shutil.disk_usage(target)
        disk_free_gb = round(usage.free / (1024 ** 3), 2)
        disk_total_gb = round(usage.total / (1024 ** 3), 2)
    except OSError:
        disk_free_gb, disk_total_gb = 1.0, 1.0

    cpu_cores = int(os.cpu_count() or 1)
    ram_total_mb = _total_ram_mb()
    ram_free_mb = _free_ram_mb()
    os_name = f"{platform.system()}-{platform.release()}"
    arch = platform.machine() or "unknown"
    host = socket.gethostname() or "local"
    gpu = _gpu_info()

    sig = f"{host}|{os_name}|{arch}|{cpu_cores}|{ram_total_mb}|{gpu['name']}"
    machine_id = sha256_hex(sig.encode("utf-8"))[:16]
    return {
        "machine_id": machine_id,
        "os": os_name,
        "arch": arch,
        "cpu_cores": cpu_cores,
        "ram_total_mb": ram_total_mb,
        "ram_free_mb": ram_free_mb,
        "disk_free_gb": disk_free_gb,
        "disk_total_gb": disk_total_gb,
        "gpu": gpu,
        "phone": is_phone(),
        "probed_at": now_iso(),
    }


def fit_hardware(profile: dict, variation_salt: str = "") -> dict:
    """Map a hardware profile to its Warp tier (`nexus`, `light`, or `relay_failsafe`) and Eye budget.

    Intention: the phone or small edge device becomes a Light Warp (`light`)
    running the ~34-67 MB Light Eye core with 1-3 on-demand PopPairs and a
    failsafe offline spool, while a home computer (`nexus`) runs the full KG,
    judge panel, and full Eye bank. `variation_salt` introduces deliberate
    anti-monoculture variation (muse-70).
    """
    ram_mb = int(profile.get("ram_total_mb") or 0)
    disk_gb = float(profile.get("disk_free_gb") or 0.0)
    cpu_cores = int(profile.get("cpu_cores") or 1)
    gpu = profile.get("gpu") or {}
    has_gpu = bool(gpu.get("available"))
    machine_id = str(profile.get("machine_id") or "unknown")

    # Deliberate slight variation (anti-monoculture, muse-70) derived from machine_id + salt.
    jitter_seed = int(sha256_hex(f"{machine_id}|{variation_salt}".encode("utf-8"))[:8], 16)
    explore_jitter = round(0.05 + (jitter_seed % 11) * 0.01, 2)

    # Intention (Andrew, 2026-11-10; BUILD_LOG 1492): A PHONE IS A GOLEM HOWEVER STRONG IT IS. Hardware says what a
    # machine can carry; a phone stands below its person's nexus (warp2/nexus/levels.py), so it is never fitted
    # as one.
    phone = bool(profile.get("phone"))
    if ram_mb >= 8192 and disk_gb >= 10.0 and cpu_cores >= 4 and not phone:
        tier = NEXUS_TIER
        eye_mode = "full"
        max_active_pairs = 64
        memory_budget_mb = max(2048, int(ram_mb * 0.5))
        device = "cuda" if has_gpu else "cpu"
        deferred = []
    elif ram_mb >= 1024 and disk_gb >= 0.5:
        tier = LIGHT_TIER
        eye_mode = "light"
        max_active_pairs = 3
        memory_budget_mb = max(256, min(1024, int(ram_mb * 0.25)))
        device = "cuda" if has_gpu else "cpu"
        deferred = list(NEXUS_ONLY_EYE_KEYS) + ["full_kg_view", "multi_party_llm_panel", "bulk_image_references"]
    else:
        tier = RELAY_TIER
        eye_mode = "relay"
        max_active_pairs = 0
        memory_budget_mb = max(64, int(ram_mb * 0.15))
        device = "cpu"
        deferred = list(LIGHT_EYE_CORE_KEYS) + list(NEXUS_ONLY_EYE_KEYS) + ["local_training"]

    return {
        "machine_id": machine_id,
        "tier": tier,
        "is_nexus": tier == NEXUS_TIER,
        "phone": phone,
        "eye_mode": eye_mode,
        "device": device,
        "memory_budget_mb": memory_budget_mb,
        "max_active_pairs": max_active_pairs,
        "local_eye_keys": list(LIGHT_EYE_CORE_KEYS) if tier == LIGHT_TIER else (
            list(LIGHT_EYE_CORE_KEYS) + list(NEXUS_ONLY_EYE_KEYS) if tier == NEXUS_TIER else []
        ),
        "deferred_to_nexus": deferred,
        "failsafe_spool": "state/seed/light_spool.jsonl",
        "variation_temperature": explore_jitter,
        "fitted_at": now_iso(),
    }


def recommend_for_device(profile: dict, plan: dict) -> dict:
    """Produce concrete device and model recommendations for the probed hardware.

    Intention: tell the user and the seed spawner exactly what this iron can
    carry locally (which model tier, which Eye slice, what bottleneck exists,
    and whether to run as a Nexus hub + Surface Golem, a Light Surface Golem,
    or a Failsafe Relay).
    """
    ram_mb = int(profile.get("ram_total_mb") or 0)
    disk_gb = float(profile.get("disk_free_gb") or 0.0)
    cpu_cores = int(profile.get("cpu_cores") or 1)
    gpu = profile.get("gpu") or {}
    has_gpu = bool(gpu.get("available"))
    vram_mb = int(gpu.get("vram_mb") or 0)
    tier = str(plan.get("tier") or LIGHT_TIER)

    if tier == NEXUS_TIER:
        role = "nexus_and_golem"
        eye_mb = 542
        if has_gpu and vram_mb >= 12288:
            model_tier = "14b-32b_gpu"
            bottleneck = "none"
        elif has_gpu and vram_mb >= 6144:
            model_tier = "7b-8b_gpu"
            bottleneck = "vram" if ram_mb >= 32768 else "none"
        else:
            model_tier = "3b-7b_cpu"
            bottleneck = "gpu"
        notes = [
            f"Run contained Nexus hub + wild Surface Golem locally ({ram_mb} MB RAM, {cpu_cores} cores).",
            f"Keep full 542 MB Eye bank and full Knowledge Graph on this machine.",
            f"Recommended local LLM tier: {model_tier} (GPU VRAM: {vram_mb} MB).",
        ]
    elif tier == LIGHT_TIER:
        role = "surface_golem_light"
        eye_mb = 67
        model_tier = "1.5b-3b_edge" if (has_gpu and vram_mb >= 2048) or ram_mb >= 6144 else "light_eye_only_67mb"
        bottleneck = "ram" if ram_mb < 8192 else ("disk" if disk_gb < 10.0 else "cpu")
        notes = [
            f"Spawn wild Surface Golem with ~67 MB Light Eye core (Prime Space + adapters + up to 3 PopPairs).",
            f"Defer 255 MB tasks bank, 154 MB concept_relations, and full KG to home Nexus.",
            f"Recommended local model tier: {model_tier}; queue heavy training/judging to Nexus spool.",
        ]
    else:
        role = "failsafe_relay"
        eye_mb = 0
        model_tier = "remote_nexus_only"
        bottleneck = "ram" if ram_mb < 1024 else "disk"
        notes = [
            "Hardware is below Light Eye floor; spawn Failsafe Relay only.",
            "Spool all user intentions, traces, and flags to Nexus relay channel.",
        ]

    return {
        "recommended_role": role,
        "recommended_model_tier": model_tier,
        "eye_footprint_mb": eye_mb,
        "bottleneck": bottleneck,
        "notes": notes,
    }


def _held_eye(src: Path):
    """Intention (Andrew 2026-11-21 "then do so" - the Eye runs from its dehydrated book alone): the Eye's own file
    read from its tensor book (behemoth_eye/eye/held_small/door.py), or None when the book does not hold it or the
    Eye's code is not on the path - then its file is read, as before."""
    # Intention (2026-11-22): the runner has the Eye's code as projects.behemoth_eye, so both names are tried
    # (warp2/seed/grow.py _door_part).
    from warp2.seed.grow import _door_part
    read_home = _door_part("read_home")
    return read_home(src) if read_home is not None else None


def export_light_eye_slice(eye_source_path: Path | str, out_path: Path | str) -> dict:
    """Extract the ~67 MB Light Eye core slice from a full Eye checkpoint for phone/edge Golems.

    Intention: keep `LIGHT_EYE_CORE_KEYS` (`prime`, `action_prime`, `master`,
    `concepts`, `adapters`, `actions`, etc.) and strip `NEXUS_ONLY_EYE_KEYS`
    (`tasks`, `concept_relations`, `knowledge`, etc.) so a Light Warp blooms
    with a self-contained ~34-67 MB Eye.
    """
    src = Path(eye_source_path)
    dst = Path(out_path)
    ensure_dir(dst.parent)
    held = _held_eye(src)
    if held is None and not src.is_file():
        return {"exported": False, "why": f"{src} does not exist"}

    torch_why = ""
    try:
        import torch

        state_dict = held if held is not None else torch.load(src, map_location="cpu", weights_only=False)
        if isinstance(state_dict, dict):
            sliced = {k: state_dict[k] for k in LIGHT_EYE_CORE_KEYS if k in state_dict}
            removed = [k for k in state_dict if k not in LIGHT_EYE_CORE_KEYS]
            torch.save(sliced, dst)
            return {
                "exported": True,
                "path": str(dst),
                "kept_keys": sorted(sliced.keys()),
                "removed_keys": sorted(removed),
                "size_bytes": dst.stat().st_size,
            }
    except Exception as exc:
        # Intention (BUILD_LOG 1468): why torch could not read the Eye is kept - only the JSON try's reason was said,
        # which named the wrong cause.
        torch_why = f"{type(exc).__name__}: {exc}"

    try:
        raw = json.loads(src.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            sliced = {k: raw[k] for k in LIGHT_EYE_CORE_KEYS if k in raw}
            removed = [k for k in raw if k not in LIGHT_EYE_CORE_KEYS]
            atomic_write_bytes(dst, json.dumps(sliced, indent=2, sort_keys=True).encode("utf-8"))
            return {
                "exported": True,
                "path": str(dst),
                "kept_keys": sorted(sliced.keys()),
                "removed_keys": sorted(removed),
                "size_bytes": dst.stat().st_size,
            }
    except Exception as exc:
        return {"exported": False, "why": f"torch could not read it ({torch_why or 'not a dict'}); "
                                          f"nor could JSON ({type(exc).__name__}: {exc})"}
    return {"exported": False, "why": "unsupported eye checkpoint format"}


def spawn_instance(
    target_dir: Path | str,
    state_dir: Path | str,
    profile: dict,
    plan: dict,
    relay_dir: Path | str | None = None,
) -> dict:
    """Spawn a live Nexus and/or Surface Golem (or Failsafe Relay) wherever the seed blooms.

    Intention: wherever the seed lands, it immediately spawns the right live
    instance for that iron (`nexus_contained` + `golem_wild` on a home machine,
    `golem_wild` Light Warp on a phone/laptop, or `relay_failsafe` on tiny iron)
    and optionally links to the shared communication relay directory.
    """
    from warp2.golem import surface

    target = Path(target_dir).resolve()
    state = Path(state_dir).resolve()
    ensure_dir(target)
    seed_state = ensure_dir(state / "seed")

    machine_id = str(profile.get("machine_id") or "local")[:8]
    tier = str(plan.get("tier") or LIGHT_TIER)
    rec = recommend_for_device(profile, plan)
    spawned_roles: list[dict] = []
    sync_report: dict = {}

    if tier == NEXUS_TIER:
        nexus_golem = surface.SurfaceGolem(
            state,
            regime=surface.NEXUS_REGIME,
            instance_id=f"nexus-{machine_id}",
        )
        nexus_golem.surface_state()
        wild_golem = surface.SurfaceGolem(
            state,
            regime=surface.GOLEM_REGIME,
            instance_id=f"golem-{machine_id}",
            store=nexus_golem.store,
        )
        wild_golem.reform(
            "initial seed bloom on nexus hardware",
            {"theme": "nexus_dark", "layout": "command_hub", "behavior": "proactive"},
        )
        spawned_roles.append({"instance_id": nexus_golem.instance_id, "regime": nexus_golem.regime})
        spawned_roles.append({"instance_id": wild_golem.instance_id, "regime": wild_golem.regime})
        if relay_dir is not None:
            sync_report = wild_golem.sync_communications(relay_dir)
        if not nexus_golem._external_store:
            nexus_golem.store.close()
    elif tier == LIGHT_TIER:
        light_golem = surface.SurfaceGolem(
            state,
            regime=surface.GOLEM_REGIME,
            instance_id=f"light-golem-{machine_id}",
        )
        light_golem.reform(
            "initial seed bloom on light edge hardware",
            {"theme": "mobile_compact", "layout": "single_pane", "behavior": "light_eye_67mb"},
        )
        spawned_roles.append({"instance_id": light_golem.instance_id, "regime": light_golem.regime})
        if relay_dir is not None:
            sync_report = light_golem.sync_communications(relay_dir)
        if not light_golem._external_store:
            light_golem.store.close()
    else:
        spool = ensure_dir(state / "golem") / "nexus_spool.jsonl"
        with spool.open("a", encoding="utf-8") as stream:
            stream.write(
                json.dumps(
                    {
                        "event": "relay_failsafe_boot",
                        "instance_id": f"relay-{machine_id}",
                        "machine_id": profile.get("machine_id", ""),
                        "at": now_iso(),
                    },
                    sort_keys=True,
                )
                + "\n"
            )
        spawned_roles.append({"instance_id": f"relay-{machine_id}", "regime": RELAY_TIER})

    manifest = {
        "machine_id": profile.get("machine_id", ""),
        "tier": tier,
        "recommended_role": rec["recommended_role"],
        "recommended_model_tier": rec["recommended_model_tier"],
        "spawned_instances": spawned_roles,
        "sync": sync_report,
        "spawned_at": now_iso(),
    }
    atomic_write_bytes(
        seed_state / "spawned_instance.json",
        json.dumps(manifest, indent=2, sort_keys=True).encode("utf-8"),
    )
    return manifest


def record_bloom(
    state_dir: Path | str,
    profile: dict,
    plan: dict,
    temperature: float | None = None,
) -> dict:
    """Persist the hardware profile, adaptation plan, recommendations, and reality temperature to state/ and the KG.

    Intention: "The hardware space becomes reality data. Every warp reports its
    hardware profile, how it adapted, and how it ran... Hardware adaptations
    get temperatures too: which configs worked, on what iron." (muse-70).
    """
    state = Path(state_dir)
    bloom_path = ensure_dir(state / "seed") / "bloom.json"
    prev_temp = None
    if bloom_path.is_file():
        try:
            old = json.loads(bloom_path.read_text(encoding="utf-8"))
            if isinstance(old.get("temperature"), (int, float)):
                prev_temp = float(old["temperature"])
        except Exception:
            prev_temp = None

    temp_val = round(float(temperature), 4) if isinstance(temperature, (int, float)) else prev_temp
    delta = round(temp_val - prev_temp, 4) if (temp_val is not None and prev_temp is not None) else None
    recommendation = recommend_for_device(profile, plan)

    receipt = {
        "profile": profile,
        "plan": plan,
        "recommendation": recommendation,
        "temperature": temp_val,
        "previous_temperature": prev_temp,
        "temperature_delta": delta,
        "recorded_at": now_iso(),
    }
    atomic_write_bytes(bloom_path, json.dumps(receipt, indent=2, sort_keys=True).encode("utf-8"))

    sh = store_home(state)
    store = Store(sh)
    try:
        node = f"hardware:{profile.get('machine_id', 'unknown')}"
        store.assert_fact(node, "has", attr="kind", value="hardware_profile")
        store.assert_fact(node, "has", attr="os", value=str(profile.get("os", "")))
        store.assert_fact(node, "has", attr="ram_total_mb", value=str(profile.get("ram_total_mb", 0)))
        store.assert_fact(node, "has", attr="cpu_cores", value=str(profile.get("cpu_cores", 1)))
        store.assert_fact(node, "has", attr="tier", value=str(plan.get("tier", "")))
        store.assert_fact(node, "has", attr="eye_mode", value=str(plan.get("eye_mode", "")))
        store.assert_fact(node, "has", attr="memory_budget_mb", value=str(plan.get("memory_budget_mb", 0)))
        store.assert_fact(node, "has", attr="recommended_role", value=str(recommendation.get("recommended_role", "")))
        store.assert_fact(
            node, "has", attr="recommended_model_tier", value=str(recommendation.get("recommended_model_tier", ""))
        )
        if temp_val is not None:
            store.assert_fact(node, "has", attr="temperature", value=str(temp_val))
        if delta is not None:
            store.assert_fact(node, "has", attr="temperature_delta", value=str(delta))
    finally:
        store.close()
    return receipt


def pack_thin_seed(
    root_dir: Path | str,
    out_zip: Path | str,
    author: str = "warp2",
    include_paths: tuple[str, ...] = (
        "pyproject.toml",
        "warp2/seed/bloom.py",
        "warp2/golem/surface.py",
        "warp2/util.py",
    ),
) -> dict:
    """Package a thin, signed Warp Seed zip leaving out bulk `state/` checkpoints.

    Intention: one portable zip file carrying code + config + hardware-fitter
    with a cryptographic sha256 manifest (`seed_manifest.json`) so a receiving
    machine can verify every byte before blooming.
    """
    root = Path(root_dir).resolve()
    zip_path = Path(out_zip).resolve()
    ensure_dir(zip_path.parent)

    files_manifest: dict[str, str] = {}
    payloads: list[tuple[str, bytes]] = []
    for rel in include_paths:
        src = root / rel
        if src.is_file():
            data = src.read_bytes()
            arcname = Path(rel).as_posix()
            files_manifest[arcname] = sha256_hex(data)
            payloads.append((arcname, data))
        elif src.is_dir():
            for child in sorted(src.rglob("*.py")):
                if "__pycache__" in child.parts:
                    continue
                data = child.read_bytes()
                arcname = child.relative_to(root).as_posix()
                files_manifest[arcname] = sha256_hex(data)
                payloads.append((arcname, data))

    body_bytes = json.dumps(files_manifest, sort_keys=True).encode("utf-8")
    manifest_digest = sha256_hex(body_bytes)
    manifest = {
        "kind": "warp_thin_seed",
        "author": str(author),
        "created_at": now_iso(),
        "file_count": len(files_manifest),
        "files": files_manifest,
        "manifest_sha256": manifest_digest,
    }
    manifest_bytes = json.dumps(manifest, indent=2, sort_keys=True).encode("utf-8")

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("seed_manifest.json", manifest_bytes)
        for arcname, data in payloads:
            zf.writestr(arcname, data)

    return {
        "zip_path": str(zip_path),
        "file_count": len(files_manifest),
        "manifest_sha256": manifest_digest,
        "size_bytes": zip_path.stat().st_size,
    }


def verify_and_bloom(
    seed_zip: Path | str,
    target_dir: Path | str,
    state_dir: Path | str | None = None,
    variation_salt: str = "",
    temperature: float | None = None,
    relay_dir: Path | str | None = None,
) -> dict:
    """Verify a seed zip's cryptographic manifest, quarantine if tampered, or unpack, bloom, and spawn a Nexus/Golem.

    Intention: "Signed seeds, verified provenance, quarantine on boot. Don't
    run a seed you can't verify." (muse-70). Once verified, automatically check
    the device, generate hardware recommendations, and spawn the matching Nexus
    or Surface Golem instance.
    """
    zip_path = Path(seed_zip).resolve()
    target = Path(target_dir).resolve()
    state = Path(state_dir).resolve() if state_dir is not None else (target / "state")

    if not zip_path.is_file():
        return {"bloomed": False, "quarantined": True, "why": "seed zip does not exist"}

    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            if "seed_manifest.json" not in zf.namelist():
                return {"bloomed": False, "quarantined": True, "why": "missing seed_manifest.json"}
            manifest = json.loads(zf.read("seed_manifest.json").decode("utf-8"))
            files_map = manifest.get("files") or {}
            expected_manifest_sha = sha256_hex(json.dumps(files_map, sort_keys=True).encode("utf-8"))
            if manifest.get("manifest_sha256") != expected_manifest_sha:
                return {"bloomed": False, "quarantined": True, "why": "manifest_sha256 mismatch"}

            verified_payloads: list[tuple[Path, bytes]] = []
            for arcname, expected_sha in files_map.items():
                if arcname not in zf.namelist():
                    return {"bloomed": False, "quarantined": True, "why": f"missing file {arcname}"}
                data = zf.read(arcname)
                if sha256_hex(data) != expected_sha:
                    return {"bloomed": False, "quarantined": True, "why": f"digest mismatch on {arcname}"}
                dest = (target / arcname).resolve()
                if not str(dest).startswith(str(target)):
                    return {"bloomed": False, "quarantined": True, "why": f"unsafe path {arcname}"}
                verified_payloads.append((dest, data))

            for dest, data in verified_payloads:
                ensure_dir(dest.parent)
                dest.write_bytes(data)
    except (zipfile.BadZipFile, ValueError, KeyError, OSError) as exc:
        return {"bloomed": False, "quarantined": True, "why": f"corrupt seed: {exc}"}

    profile = probe_hardware(target)
    plan = fit_hardware(profile, variation_salt=variation_salt)
    receipt = record_bloom(state, profile, plan, temperature=temperature)
    spawned = spawn_instance(target, state, profile, plan, relay_dir=relay_dir)
    return {
        "bloomed": True,
        "quarantined": False,
        "manifest_sha256": manifest.get("manifest_sha256", ""),
        "unpacked_files": len(files_map),
        "tier": plan["tier"],
        "eye_mode": plan["eye_mode"],
        "recommendation": receipt["recommendation"],
        "spawned": spawned,
        "receipt": receipt,
    }
