# WARP3/warp2/refine/block.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/refine/block.py
#  Used by   : warp2/refine/refinery.py; warp2/train/runner.py (reads a
#              block's weights and what it removed).
#  Uses      : warp2/util.py (atomic_write_bytes); stdlib gzip, json, pathlib.
#  Description:
#    What a refinement leaves on disk, under state/refine/<name>/:
#      block.jsonl     the rows that help, each with its group and weight
#      cold.jsonl.gz   the rows that make no difference, compressed, with
#                      their group scores — kept, not trained on
#      removed.json    the ids of rows in groups that train the wrong way,
#                      with the score that removed them; their text is dropped
#      web.json        the training web: every group, its rows' ids, the
#                      sources each row came from, and each group's verdict
#      manifest.json   the counts, the level expected, the settings used
#  User intention (Andrew, 2026-09-23): "train on weighted groups of those and
#    then compress the rest of the dataset and be able to get rid of the parts
#    of them that just don't make a difference or train in the wrong way".
# ============================================================================
from __future__ import annotations

import gzip
import json
from pathlib import Path

from warp2.util import atomic_write_bytes


class BlockFiles:
    """Writes and reads one refinement's files."""

    def __init__(self, state_dir, name: str) -> None:
        """Intention: set this refinement's folder, with a name every system accepts."""
        import re
        # Intention: a folder name every system accepts — Windows refuses | : * ? " < > in names.
        self.home = Path(state_dir) / "refine" / re.sub(r"[^\w .-]", "_", str(name).replace("/", "__"))

    def write(self, kept: list, cold: list, removed: list, web: dict, manifest: dict) -> dict:
        """Intention: each file written whole, so a reader never sees half a refinement."""
        self.home.mkdir(parents=True, exist_ok=True)
        # Intention (2026-10-09, check G3): "written whole" was only said;
        # each file is now written whole and moved into place, and the
        # manifest last, so a reader that finds a manifest finds every file.
        whole = lambda name, text: atomic_write_bytes(self.home / name, text.encode("utf-8"))
        whole("block.jsonl", "".join(json.dumps(r, sort_keys=True) + "\n" for r in kept))
        atomic_write_bytes(self.home / "cold.jsonl.gz", gzip.compress(
            "".join(json.dumps(r, sort_keys=True) + "\n" for r in cold).encode("utf-8")))
        whole("removed.json", json.dumps(removed, sort_keys=True))
        whole("web.json", json.dumps(web, sort_keys=True))
        whole("manifest.json", json.dumps(manifest, sort_keys=True, indent=1))
        return {"home": str(self.home)}

    def manifest(self) -> dict:
        """Intention: the last refinement's summary; {} before there is one."""
        try:
            return json.loads((self.home / "manifest.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def kept(self) -> list:
        """The kept rows, as written; [] when none have been.

        Intention: read back by warp2/refine/built.py, so what a built
        dataset kept goes into the training web in the KG.
        """
        path = self.home / "block.jsonl"
        try:
            return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        except (OSError, ValueError):
            return []

    def weights(self) -> dict:
        """{row id: weight} of the kept rows."""
        try:
            lines = (self.home / "block.jsonl").read_text(encoding="utf-8").splitlines()
        except OSError:
            return {}
        return {row["id"]: float(row["weight"]) for row in (json.loads(l) for l in lines if l.strip())}

    def groups(self) -> dict:
        """{row id: group} of every kept and compressed row — where each row sits in the web."""
        import gzip
        out = {}
        try:
            for line in (self.home / "block.jsonl").read_text(encoding="utf-8").splitlines():
                if line.strip():
                    row = json.loads(line)
                    out[row["id"]] = row.get("group", "")
            with gzip.open(self.home / "cold.jsonl.gz", "rt", encoding="utf-8") as handle:
                for line in handle:
                    if line.strip():
                        row = json.loads(line)
                        out[row["id"]] = row.get("group", "")
        except (OSError, ValueError):
            pass
        return out

    def removed(self) -> set:
        """Intention: the ids a refinement found training the wrong way."""
        try:
            return {one["id"] for one in json.loads((self.home / "removed.json").read_text(encoding="utf-8"))}
        except (OSError, ValueError):
            return set()
