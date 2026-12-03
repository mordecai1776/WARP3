# WARP3/warp2/vault/check.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/vault/check.py
#  Used by   : a person, from a shell:
#                python -m warp2.vault.check <vault-dir> [--seconds N] [--restart]
#  Uses      : warp2/vault/reader.py, warp2/vault/verify.py, warp2/record/stop.py
#              (for where the cursor lives), warp2/util.py.
#  Description:
#    The runnable deep verify. Keeps its place between runs, so the check can be
#    finished in one long sitting or in a hundred short ones, and writes a
#    receipt saying exactly what was established.
#  User intention (Andrew):
#    The vault holds the only copy of THE_LOOM. WARP listed a deep verify
#    receipt as never having been produced. A verification nobody can run is
#    the same as one nobody has run, so this is a command with one argument.
#  Where the cursor lives: with the other volatile runtime state, NEVER in the
#  vault. A check that writes into the thing it is checking is not a check.
# ============================================================================
from __future__ import annotations

import json
import sys
from pathlib import Path

from warp2.record.stop import runtime_dir
from warp2.util import atomic_write_bytes, now_iso
from warp2.vault import manifest as M
from warp2.vault import verify as V
from warp2.vault.reader import Vault


# Intention: one cursor file per vault, named from the vault's own location, so
# two vaults on one machine can never share a place in the walk — and it lives
# with the volatile runtime state, never inside the vault being checked.
def state_path(vault_root: Path) -> Path:
    from warp2.util import sha256_hex
    tag = sha256_hex(str(Path(vault_root).resolve()).encode("utf-8"))[:12]
    return runtime_dir() / "vault" / f"check-{tag}.json"


# Intention: a cursor file that will not parse must not stop the check — the
# worst case is starting the walk again, which costs time and loses nothing.
def load_state(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"objects_cursor": "", "refs_cursor": {}, "failed": [], "missing": [],
                "checked": 0, "bytes": 0, "started": now_iso()}


# Intention: written whole or not at all, so a run interrupted mid-write
# resumes from the last complete cursor rather than from a torn one.
def save_state(path: Path, state: dict) -> None:
    atomic_write_bytes(path, json.dumps(state, indent=1).encode("utf-8"))


def run(vault_root: Path, seconds: float = 60.0, restart: bool = False) -> dict:
    """One bite of the check, resuming where the last one stopped.

    Intention: objects first, because that is where damage would be; then the
    reference walk per root, which is cheap and catches the hole the object
    walk cannot see — a file pointing at an object that is not there.
    """
    vault = Vault(vault_root)
    path = state_path(vault_root)
    state = {"objects_cursor": "", "refs_cursor": {}, "entry_cursor": {}, "failed": [],
             "missing": [], "drifted": [], "checked": 0, "bytes": 0,
             "started": now_iso()} if restart else load_state(path)
    state.setdefault("entry_cursor", {})
    state.setdefault("drifted", [])

    # Intention: the manifest check runs FIRST and always. It is the strongest
    # thing available — the independent record written at capture, hashed
    # against what the roots table recorded then — and it costs under a second
    # for 642,307 entries, so there is no reason to make it optional or to make
    # anyone wait for the object walk to hear about it.
    state["manifests"] = [M.check_root(vault, r["name"]) for r in vault.roots()]
    state["tag_manifests"] = [M.check_tags(vault, r["name"]) for r in vault.roots()]

    objects = V.verify_objects(vault, after=state["objects_cursor"], seconds=float(seconds))
    state["objects_cursor"] = objects["cursor"]
    state["checked"] += objects["checked"]
    state["bytes"] += objects["bytes"]
    state["failed"].extend(objects["failed"])

    references = {"files": 0, "missing": [], "done": True}
    if objects["done"]:
        # Intention: only walk references once the objects are done, so the
        # cheap check reports against a set that has actually been verified.
        for root in vault.roots():
            name = root["name"]
            got = V.verify_references(vault, name, after=state["refs_cursor"].get(name, ""),
                                      seconds=float(seconds) / max(1, len(vault.roots())))
            state["refs_cursor"][name] = got["cursor"]
            references["files"] += got["files"]
            references["missing"].extend(got["missing"])
            references["done"] = references["done"] and got["done"]

            # Intention: the third walk — the manifest read line by line against
            # the index rows. The digest above proves the manifest has not
            # changed; this proves the INDEX still agrees with it, entry by
            # entry. It is the slow one (642,307 lookups for one root), so it
            # carries its own cursor and takes its share of the same budget.
            drift = M.compare_entries(vault, name, after=state["entry_cursor"].get(name, ""),
                                      seconds=float(seconds) / max(1, len(vault.roots())))
            state["entry_cursor"][name] = drift["cursor"]
            state["drifted"].extend(
                [{"root": name, "path": p, "how": "differs"} for p in drift["differs"]] +
                [{"root": name, "path": p, "how": "absent"} for p in drift["absent"]])
            references["done"] = references["done"] and drift["done"]
        state["missing"] = references["missing"]

    plan = V.object_plan(vault)
    state["updated"] = now_iso()
    state["receipt"] = V.receipt(vault, {**objects, "checked": state["checked"],
                                         "bytes": state["bytes"],
                                         "failed": state["failed"]}, references)
    state["receipt"]["entries_drifted"] = len(state["drifted"])
    save_state(path, state)
    vault.close()
    return {"plan": plan, "state_file": str(path), **state["receipt"],
            "manifests": state["manifests"], "tag_manifests": state["tag_manifests"],
            "objects_cursor": state["objects_cursor"]}


# Intention: the command a person types. Prints progress a human can read and
# exits non-zero if anything failed, so it can be trusted in a script later.
def main(argv: list) -> int:
    if not argv:
        print("usage: python -m warp2.vault.check <vault-dir> [--seconds N] [--restart]")
        return 2
    root = Path(argv[0])
    seconds = 60.0
    if "--seconds" in argv:
        try:
            seconds = float(argv[argv.index("--seconds") + 1])
        except (IndexError, ValueError):
            print("--seconds needs a number")
            return 2
    result = run(root, seconds=seconds, restart="--restart" in argv)
    done = result["objects_checked"]
    total = result["objects_total"]
    share = (done / total * 100.0) if total else 0.0
    print(f"vault {root}")
    print(f"  objects  {done:,} / {total:,}  ({share:.1f}%)")
    print(f"  verified {result['bytes_verified'] / 1e9:.2f} GB")
    print(f"  failed   {result['objects_failed']}")
    print(f"  missing  {result['chunks_missing']}")
    print(f"  drifted  {result.get('entries_drifted', 0)}")
    for got in result.get("manifests") or []:
        mark = "ok" if got["ok"] else f"FAILED — {got.get('reason', '')}"
        print(f"  manifest {got['root']}: {mark} "
              f"({got.get('manifest_lines', 0):,} entries, recorded "
              f"{got.get('recorded_sha256', '')})")
    for got in result.get("tag_manifests") or []:
        mark = "ok" if got["ok"] else f"FAILED — {got.get('reason', '')}"
        print(f"  tag-web  {got['root']}: {mark} ({got.get('manifest_tags', 0):,} tags)")
    print(f"  complete {result['complete']}")
    print(f"  {result['establishes']}")
    print(f"  cursor kept in {result['state_file']}")
    bad_manifest = (any(not g["ok"] for g in (result.get("manifests") or []))
                    or any(not g["ok"] for g in (result.get("tag_manifests") or [])))
    return 1 if (result["objects_failed"] or result["chunks_missing"]
                 or result.get("entries_drifted") or bad_manifest) else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
