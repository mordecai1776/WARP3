# WARP3/warp2/seed/publish.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/seed/publish.py
#  Used by   : warp2/seed/grow.py (SeedGrower.turn - after every turn, grown or not),
#              warp2/seed/tests/test_warp3_has_its_own_seed_folder.py.
#  Uses      : warp2/util.py (atomic_write_bytes, ensure_dir), warp2/record/kept_file.py (read_kept);
#              (stdlib) os, pathlib, shutil.
#  Description:
#    WARP3's own seed folder, kept up to date. The seed the warp grows lives
#    in state/seed/ (warp_seed.zip, START_FROM_SEED.bat, light_eye.pt,
#    last.json). This puts a copy of those beside the warp, in APEX/WARP3_SEED
#    (or the folder named by WARP3_SEED_DIR), with a SEED_NOTES.txt written
#    from the seed's own record, so a person can take the folder to another
#    machine. The copy is made whenever the folder's seed is not the one in
#    state/seed (its manifest differs, or a file is missing) - after every
#    grown seed, and on the first turn after this was put in. Each file is
#    written under a temporary name and then put in place, so the folder never
#    holds half a zip. The old APEX/WARP_SEED (WARP2's, 2026-11-09) is left
#    as it is: history.
#    BUILD_LOG 2243: the notes also say what the seed carries beside the zip
#    (the whole Eye, the whole public KG; warp2/seed/carried.py), and are
#    kept true every turn.
#  User intention (Andrew, 2026-11-22 21:49): "Ok the warp 3 needs its own warp
#    seed get that in there and updating."
# ============================================================================
"""WARP3's own seed folder: the grown seed copied beside the warp, with its notes."""
from __future__ import annotations

import os
import shutil
from pathlib import Path

# Intention: the setting that names another folder for the published seed; unset, it is APEX/WARP3_SEED.
SEED_DIR_SETTING = "WARP3_SEED_DIR"
# Intention: the files that travel with a seed, as the grower leaves them in state/seed.
CARRIED = ("warp_seed.zip", "START_FROM_SEED.bat", "light_eye.pt", "last.json")


class SeedFolder:
    """Where WARP3's seed is published, and what is there now."""

    def __init__(self, root, folder=None) -> None:
        """Intention: the folder given, else the setting, else WARP3_SEED beside the warp's own folder."""
        chosen = folder or os.environ.get(SEED_DIR_SETTING, "")
        self.dir = Path(chosen) if chosen else Path(root).resolve().parent / "WARP3_SEED"

    def manifest(self) -> str:
        """Intention: the manifest of the seed published here; "" when none is (or its record cannot be read)."""
        from warp2.record.kept_file import read_kept
        said = read_kept(self.dir / "last.json", None)
        return str(said.get("manifest_sha256", "")) if isinstance(said, dict) else ""


class SeedNotes:
    """SEED_NOTES.txt for one grown seed, in plain words, from its record."""

    @staticmethod
    def text(record: dict) -> str:
        """Intention: what is in the folder, who made it, how to start from it - all read from the record."""
        light = record.get("light_eye") or {}
        size_mb = int(record.get("size_bytes", 0) or 0) / 1e6
        lines = [
            f"WARP3 SEED - grown {record.get('grown_at', '')} (UTC)",
            "=" * 60,
            "",
            "IN THIS FOLDER",
            f"- warp_seed.zip: {record.get('files', 0)} files of WARP3's code, {size_mb:.1f} MB, card {record.get('card', '')}.",
            "- START_FROM_SEED.bat: double-click it to start a warp from the seed.",
            ("- light_eye.pt: the small Eye, cut from WARP3's Eye."
             if light.get("exported") else
             f"- light_eye.pt: not cut with this seed ({light.get('why', 'no reason given')})."),
            "- last.json: the seed's record.",
        ] + SeedNotes.carried_lines(record.get("carried") or {}) + [
            "This folder is kept up to date by WARP3 itself: every time its code changes, a new seed",
            "is grown in WARP3\\state\\seed\\ and copied here.",
            "",
            "THE MAKER",
            f"- Machine: {record.get('maker', '')}",
            f"- Fingerprint: {record.get('maker_fingerprint', '')}",
            f"- Manifest: {record.get('manifest_sha256', '')}",
            "",
            "THREE WAYS TO START (START_FROM_SEED.bat asks which)",
            "1. Start your own - every part comes, the new warp gets its own key, no tie back.",
            "2. Build on it - every part comes; type the maker's fingerprint above; the new warp",
            "   reads the maker's public KG through the share folder once the maker approves it.",
            "3. Build something different - pick the parts; the core and what they need come too.",
            "Every file is checked against the manifest, and the card against the maker's",
            "signature, before anything is unpacked.",
            "",
            "CAVEATS",
            "- No private key: a new warp makes its own.",
            "- Needs Python with torch and cryptography, Ollama with the models in models.json,",
            "  and PySide6 for the window.",
            "",
            "TO USE",
            "- Put warp_seed.zip and START_FROM_SEED.bat in one folder and double-click the .bat.",
            "- Keep the eye and public_kg folders and carried.json beside the zip: the start checks every",
            "  file against the maker's signature and puts the Eye and the public KG in the new warp.",
            "- Then run RUN_TESTS.bat in the new warp, then WARP3.bat.",
            "",
        ]
        return "\r\n".join(lines)

    @staticmethod
    def carried_lines(carried: dict) -> list:
        """Intention (BUILD_LOG 2243): what the seed carries beside the zip - the whole Eye and the whole public KG."""
        if carried.get("did") != "carried":
            return [f"- eye, public_kg: not carried with this seed ({carried.get('why', 'not tried yet')})."]
        eye, kg = carried.get("eye") or {}, carried.get("public_kg") or {}
        return [f"- eye\\: the whole Eye, {eye.get('files', 0)} files, {int(eye.get('bytes', 0)) / 1e9:.2f} GB"
                + ("" if eye.get("whole") else f" - NOT WHOLE yet ({eye.get('why', '')})") + ".",
                f"- public_kg\\: the whole public KG, {kg.get('chunks', 0)} signed chunks, "
                f"{int(kg.get('bytes', 0)) / 1e6:.0f} MB" + ("" if kg.get("whole") else " - NOT WHOLE yet") + ".",
                "- carried.json: every carried file's size and sha256, signed by the maker."]


class SeedPublisher:
    """The grown seed copied into WARP3's seed folder when the folder's copy is not that seed."""

    def __init__(self, root, state, folder=None) -> None:
        """Intention: where the seed is grown (state/seed) and where it is published."""
        self.source = Path(state) / "seed"
        self.folder = SeedFolder(root, folder)

    def turn(self, record: dict) -> dict:
        """Intention: copy when the published manifest differs or a carried file is missing; say what was done."""
        manifest = str(record.get("manifest_sha256", ""))
        if not manifest or not (self.source / "warp_seed.zip").is_file():
            return {"did": "nothing", "why": "no grown seed yet", "folder": str(self.folder.dir)}
        present = [name for name in CARRIED if (self.source / name).is_file()]
        missing = [name for name in present if not (self.folder.dir / name).is_file()]
        if self.folder.manifest() == manifest and not missing:
            self._notes(record)   # BUILD_LOG 2243: what is carried changes every turn, so the notes are kept true
            return {"did": "up to date", "folder": str(self.folder.dir), "manifest_sha256": manifest}
        from warp2.util import ensure_dir
        ensure_dir(self.folder.dir)
        # Intention: last.json goes last, so a copy cut part way still reads as the older seed and is redone.
        for name in [n for n in present if n != "last.json"] + [n for n in present if n == "last.json"]:
            self._put(self.source / name, self.folder.dir / name)
        self._notes(record)
        return {"did": "published", "folder": str(self.folder.dir), "files": present,
                "manifest_sha256": manifest}

    def _notes(self, record: dict) -> None:
        """Intention: SEED_NOTES.txt written from the record, only when what it says changed."""
        from warp2.util import atomic_write_bytes
        text = SeedNotes.text(record).encode("utf-8")
        path = self.folder.dir / "SEED_NOTES.txt"
        if not path.is_file() or path.read_bytes() != text:
            atomic_write_bytes(path, text)

    @staticmethod
    def _put(source: Path, target: Path) -> None:
        """Intention: the file written under a temporary name beside its place, then moved in - never half a file."""
        temp = target.with_name(target.name + ".part")
        shutil.copyfile(source, temp)
        os.replace(temp, target)
