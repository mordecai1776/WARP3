# WARP3/warp2/seed/grow.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/seed/grow.py
#  Used by   : warp2/work/side/seed.py (SeedStep — the warp's own turn),
#              warp2/seed/tests/test_the_warp_grows_its_own_seed.py.
#  Uses      : warp2/seed/bloom.py (pack_thin_seed — the signed zip and its
#              manifest; export_light_eye_slice — the Light Eye), warp2/util.py
#              (sha256_hex, atomic_write_bytes, ensure_dir, now_iso),
#              warp2/record/swallowed.py (noted), warp2/seed/card.py (SeedCard),
#              behemoth_eye/eye/held_small/door.py (has_home - the Eye held in its book),
#              warp2/seed/publish.py (SeedPublisher - WARP3's own seed folder, APEX/WARP3_SEED).
#  Description:
#    The warp grows its own seed. Each turn it fingerprints the code tree
#    (every source and config file's path, size and change time — no file is
#    read for this), and when the fingerprint differs from the one the last
#    seed was grown from, or there is no seed, it packs the WHOLE tree's code
#    into state/seed/warp_seed.zip through bloom.pack_thin_seed (so the zip
#    verifies and blooms exactly as before), exports the Light Eye slice
#    beside it, writes state/seed/last.json, and tells the KG what seed exists
#    (seed:warp_seed has manifest). An unchanged tree grows nothing.
#    BUILD_LOG 1467: each seed also gets its signed card (warp2/seed/card.py:
#    maker, share folder, family line, parts), and START_FROM_SEED.bat is put
#    beside it, so a person can start their own, build on it, or build
#    something different (warp2/seed/start.py). last.json says the maker's
#    fingerprint, to read out to whoever builds on it.
#    BUILD_LOG 2243: every turn, grown or not, the whole Eye and the whole
#    public KG are carried into the seed folder beside the zip, signed
#    (warp2/seed/carried.py).
#  User intention (Andrew, 2026-11-25): "It should have the current eye and the
#    public kg"; "I have never said to limit the eye nor not the kg on the public side."
#  User intention (Andrew, 2026-10-18, muse-70 & muse-85): "The warp seed: a
#    package that spins up the warp on any computer ... The seed is a zip in
#    the Drive." Andrew, 2026-11-02: "we need to get it building the warp
#    seed" — the warp itself, as one of its own side steps.
# ============================================================================
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from warp2.record.swallowed import noted

# Intention: what a seed carries — the code and the plain files that run it.
# No state, no checkpoints, no pictures: those are the Nexus's, not the seed's.
SEED_SUFFIXES = (".py", ".toml", ".bat", ".ps1", ".json", ".md", ".txt", ".cfg", ".ini")
# Intention: the folders a seed never carries. `x` and `_to_delete` are
# Andrew's own scratch; `state`, `archive` and `.git` are the record, not the code.
SKIPPED_FOLDERS = {"__pycache__", ".git", ".pytest_cache", "state", "archive", "_to_delete", "x",
                   "node_modules", ".venv", "venv"}
# Intention: the folders whose code is the warp. Root files are taken too.
SEED_FOLDERS = ("warp2", "projects", "design", "docs")
SEED_ROOT_FILES = ("pyproject.toml", "conftest.py", "run_tests.py", "models.json", "README.md",
                   "requirements-gui.txt", "setup.ps1", "WARP3.bat", "RUN_TESTS.bat", "CHECK_FIXES.bat",
                   "ALL_STOP.bat", "OPEN_WINDOW.bat", "RESTART_GUI.bat",
                   "INSTALL_RESTART_WATCHER.bat", "INSTALL_RESTART_WATCHER.ps1",
                   "FREE_STUCK_WATCHER.bat", "FREE_STUCK_WATCHER.ps1")


class TreeFingerprint:
    """The code tree's files, and one digest over their names, sizes and change times.

    Intention: cheap enough to run every turn on OneDrive — nothing is read,
    only listed. A changed byte changes the size or the time, so a seed is
    grown again when the code moved and not otherwise.
    """

    def __init__(self, root: Path) -> None:
        """Intention: the tree at `root`, listed when asked."""
        self.root = Path(root)

    def files(self) -> list:
        """Intention: every seed file's path from the root, in one fixed order."""
        found = []
        for name in SEED_ROOT_FILES:
            if (self.root / name).is_file():
                found.append(name)
        for folder in SEED_FOLDERS:
            top = self.root / folder
            if not top.is_dir():
                continue
            for path in sorted(top.rglob("*")):
                if not path.is_file() or path.suffix.lower() not in SEED_SUFFIXES:
                    continue
                if SKIPPED_FOLDERS & set(path.relative_to(self.root).parts[:-1]):
                    continue
                found.append(path.relative_to(self.root).as_posix())
        return found

    def digest(self, files: list | None = None) -> str:
        """Intention: sha256 over (path, size, mtime) of every seed file — the tree's own fingerprint."""
        lines = []
        for rel in (files if files is not None else self.files()):
            try:
                stat = (self.root / rel).stat()
            except OSError:
                continue
            lines.append(f"{rel}\t{stat.st_size}\t{stat.st_mtime_ns}")
        return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


class SeedRecord:
    """Intention: state/seed/last.json — the fingerprint the last seed was grown from, and what was grown."""

    def __init__(self, state: Path) -> None:
        """Intention: the record lives beside the seed."""
        self.folder = Path(state) / "seed"
        self.path = self.folder / "last.json"

    def read(self) -> dict:
        """Intention: the last record, or nothing when there is none or it cannot be read."""
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def write(self, record: dict) -> None:
        """Intention: the record written whole (warp2/util.py atomic_write_bytes)."""
        from warp2.util import atomic_write_bytes, ensure_dir
        ensure_dir(self.folder)
        atomic_write_bytes(self.path, json.dumps(record, indent=1, sort_keys=True).encode("utf-8"))


def card_why(card: dict) -> str:
    """Intention: why a seed has no card, in a word or a sentence."""
    return str(card.get("why") or "no card (a stand-in packer)")


def _door_part(name: str):
    """Intention (2026-11-22): one part of the Eye's book door (behemoth_eye/eye/held_small/door.py), under either
    name the Eye's code goes by on the path; None when neither is there."""
    import importlib
    for module in ("behemoth_eye.eye.held_small.door", "projects.behemoth_eye.eye.held_small.door"):
        try:
            return getattr(importlib.import_module(module), name)
        except ImportError:  # fault: ok - that name is not on the path; the other is tried
            continue
    return None


class SeedGrower:
    """One turn of growing the seed: nothing when the tree is as it was, the whole seed when it moved.

    Intention: the packer and the slicer are bloom's own (pack_thin_seed and
    export_light_eye_slice), so the seed the warp grows is the seed `seed
    bloom` verifies. They are looked up at the turn, so a test can stand in
    for them and the step's import stays light.
    """

    def __init__(self, root: Path, state: Path, store=None, packer=None, slicer=None) -> None:
        """Intention: the tree, its state, the KG to tell, and the two bloom parts (bloom's own unless given)."""
        self.root = Path(root)
        self.state = Path(state)
        self.store = store
        self.packer = packer
        self.slicer = slicer
        self.fingerprint = TreeFingerprint(self.root)
        self.record = SeedRecord(self.state)

    def zip_path(self) -> Path:
        """Intention: where the seed is — state/seed/warp_seed.zip, as `run.py seed pack` puts it."""
        return self.state / "seed" / "warp_seed.zip"

    def turn(self) -> dict:
        """Intention: grow the seed when the tree moved or no seed exists; say what was done either way."""
        files = self.fingerprint.files()
        digest = self.fingerprint.digest(files)
        last = self.record.read()
        if last.get("tree_sha256") == digest and self.zip_path().is_file():
            # Intention (Andrew, 2026-11-22 21:49: "the warp 3 needs its own warp seed get that in there and
            # updating"): the seed folder beside the warp is brought up to this seed even when nothing was grown, so
            # it is filled on the first turn and mended if a copy was cut (warp2/seed/publish.py).
            carried = self._carry()
            return {"did": "unchanged", "files": len(files), "tree_sha256": digest,
                    "zip": str(self.zip_path()), "carried": carried,
                    "published": self._publish(dict(last, carried=carried))}
        packed = self._pack(files)
        grown_at = self._now()
        card = self._card(files, packed.get("manifest_sha256", ""), grown_at)
        sliced = self._slice()
        record = {"tree_sha256": digest, "files": len(files), "zip": str(self.zip_path()),
                  "manifest_sha256": packed.get("manifest_sha256", ""),
                  "size_bytes": (self.zip_path().stat().st_size if self.zip_path().is_file()
                                 else int(packed.get("size_bytes", 0) or 0)),
                  "maker": (card.get("maker") or {}).get("machine", ""),
                  "maker_fingerprint": (card.get("maker") or {}).get("fingerprint", ""),
                  "card": "signed" if card.get("sig") else card_why(card),
                  "light_eye": sliced, "grown_at": grown_at}
        self.record.write(record)
        self._tell_kg(record)
        carried = self._carry()
        return {"did": "grown", **record, "carried": carried, "published": self._publish(dict(record, carried=carried))}

    def _carry(self) -> dict:
        """Intention (Andrew, 2026-11-25: "It should have the current eye and the public kg"; "I have never said to
        limit the eye nor not the kg on the public side"; BUILD_LOG 2243): the whole Eye and the whole public KG
        carried into the seed folder beside the zip, every turn, signed (warp2/seed/carried.py). A stand-in packer (a
        test) carries nothing; a carry that fails is said, and the seed is kept either way."""
        if self.packer is not None:
            return {"did": "nothing", "why": "a stand-in packer"}
        import sqlite3
        try:
            from warp2.seed.carried import Carrier
            from warp2.seed.publish import SeedFolder
            return dict(Carrier(self.root, self.state, SeedFolder(self.root).dir).turn(), did="carried")
        except (OSError, sqlite3.Error, ValueError) as exc:
            noted("warp2/seed/grow.py:SeedGrower._carry", exc)
            return {"did": "failed", "why": f"{type(exc).__name__}: {exc}"}

    def _publish(self, record: dict) -> dict:
        """Intention (Andrew, 2026-11-22 21:49): the grown seed copied into WARP3's own seed folder (APEX/WARP3_SEED,
        warp2/seed/publish.py) whenever that folder's seed is not this one. A stand-in packer (a test) publishes
        nothing; a copy that fails is said, and the seed in state/seed is kept either way."""
        if self.packer is not None:
            return {"did": "nothing", "why": "a stand-in packer"}
        try:
            from warp2.seed.publish import SeedPublisher
            return SeedPublisher(self.root, self.state).turn(record)
        except OSError as exc:
            noted("warp2/seed/grow.py:SeedGrower._publish", exc)
            return {"did": "failed", "why": f"{type(exc).__name__}: {exc}"}

    def _pack(self, files: list) -> dict:
        """Intention: the signed zip over exactly these files, by bloom's packer (the manifest `seed bloom` checks)."""
        packer = self.packer
        if packer is None:
            from warp2.seed.bloom import pack_thin_seed
            packer = pack_thin_seed
        return packer(self.root, self.zip_path(), author="warp2", include_paths=tuple(files))

    def _card(self, files: list, manifest_sha256: str, grown_at: str) -> dict:
        """The seed's signed card put in the zip, and the starter beside the zip; {} with why, when it cannot be made.

        Intention (Andrew, 2026-11-09 01:40: "start their own ... build off of something else ... build something
        different"; BUILD_LOG 1467): the card says who made the seed, where they share, the family line and the
        parts (warp2/seed/card.py), so a start can take any of the three ways. A seed with no card still blooms.
        """
        if self.packer is not None:
            return {}
        try:
            from warp2.seed.card import SeedCard
            code = {rel: (self.root / rel).read_bytes() for rel in files if rel.endswith(".py")}
            maker = SeedCard(self.root, self.state)
            card = maker.make(code, manifest_sha256, grown_at)
            maker.put_in(self.zip_path(), card)
            starter = self.root / "warp2" / "seed" / "START_FROM_SEED.bat"
            if starter.is_file():
                (self.state / "seed" / "START_FROM_SEED.bat").write_bytes(starter.read_bytes())
            return card
        except Exception as exc:
            noted("warp2/seed/grow.py:SeedGrower._card", exc)
            return {"why": f"{type(exc).__name__}: {exc}"}

    @staticmethod
    def _eye_held(eye) -> bool:
        """Intention (2026-11-22, the Eye from its book alone): whether the Eye's own file is held in its tensor book."""
        # Intention (2026-11-22, measured: every seed since the Eye moved into its book said "no eye.pt yet"): the
        # runner has the Eye's code as projects.behemoth_eye, not behemoth_eye, so both names are tried.
        has_home = _door_part("has_home")
        return bool(has_home(eye)) if has_home is not None else False

    def _slice(self) -> dict:
        """Intention: the Light Eye beside the seed when there is an Eye to slice; an absent Eye is said, not an error."""
        eye = self.state / "models" / "eye" / "eye.pt"
        self._eye_code_on_path()
        if not eye.is_file() and not self._eye_held(eye):
            return {"exported": False, "why": "no eye.pt yet"}
        slicer = self.slicer
        if slicer is None:
            from warp2.seed.bloom import export_light_eye_slice
            slicer = export_light_eye_slice
        self._eye_code_on_path()
        try:
            said = slicer(eye, self.state / "seed" / "light_eye.pt")
        except Exception as exc:
            noted("warp2/seed/grow.py:SeedGrower._slice", exc)
            return {"exported": False, "why": f"{type(exc).__name__}: {exc}"}
        # Intention (BUILD_LOG 1467): why a slice was not made is kept - it was dropped, so a failed slice said nothing.
        got = {"exported": bool(said.get("exported")), "path": str(said.get("path", "")),
               "size_bytes": int(said.get("size_bytes", 0) or 0)}
        return got if got["exported"] else dict(got, why=str(said.get("why", "") or "the slicer gave no reason"))

    def _eye_code_on_path(self) -> list:
        """Every project's src/ folder put on the import path, when it is not there; the ones put.

        Intention (BUILD_LOG 1469): the Eye's file holds objects whose classes live in projects' src/ folders
        (adaptive_layers, measured 2026-11-09: "No module named 'adaptive_layers'"), so torch cannot read it in a
        process that never put them on the path - the slice failed whenever the seed grew outside the runner. The
        same folders run_tests.py puts on the path.
        """
        import sys
        put = []
        for src in sorted((self.root / "projects").glob("*/src")):
            if src.is_dir() and str(src) not in sys.path:
                sys.path.append(str(src))
                put.append(str(src))
        return put

    def _tell_kg(self, record: dict) -> None:
        """Intention: the KG knows what seed exists (seed:warp_seed has manifest); a failed write never loses the seed."""
        if self.store is None:
            return
        try:
            self.store.assert_fact(subject="seed:warp_seed", relation="has", attr="manifest", value=record)
        except Exception as exc:
            noted("warp2/seed/grow.py:SeedGrower._tell_kg", exc)

    def _now(self) -> str:
        """Intention: the time the seed was grown, in the tree's own words (warp2/util.py now_iso)."""
        from warp2.util import now_iso
        return now_iso()
