# WARP3/warp2/refine/sources.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/refine/sources.py
#  Used by   : warp2/refine/refinery.py.
#  Uses      : warp2/train/outputs_rows.py (every graded answer),
#              warp2/chat_learning/datasets.py (hub_rows, local_rows,
#              get_json, HUB — the hub and local files, no library needed),
#              warp2/train/dataset_curator.py (DatasetCurator — pictures made
#              for a topic when none are found), warp2/refine/rows.py; stdlib
#              json, pathlib, urllib.
#  Description:
#    Where rows come from: the warp's own work (the verified training set it
#    already builds), local files, and Hugging Face datasets read a page at a
#    time. Each gives rows in one shape (warp2/refine/rows.py), tagged with
#    where they came from.
#  User intention (Andrew, 2026-09-23): "find and create its own datasets from
#    work use or online search".
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path

from warp2.refine.rows import row_of

# Intention: how many rows one page of the hub's viewer returns — its own size.
PAGE = 100


class Sources:
    """Rows from the warp's work, local files and the hub."""

    def __init__(self, state_dir, get=None) -> None:
        """Intention: keep the state folder and the function used to get rows from the hub."""
        from warp2.chat_learning import datasets
        self.state_dir = Path(state_dir)
        self.get = get or datasets.get_json

    def work(self, skill: str = "gate_compliance") -> list:
        """Intention: the warp's own verified examples — what its work has proven — as rows."""
        out = []
        for split in ("train", "test"):
            path = self.state_dir / "datasets" / skill / f"{split}.jsonl"
            try:
                lines = path.read_text(encoding="utf-8").splitlines()
            except OSError:
                continue
            for line in lines:
                if line.strip():
                    raw = json.loads(line)
                    # Intention: rows another skill lent the training
                    # (warp2/refine/combine.py) are that skill's, not the work's.
                    if raw.get("kind") == "skill":
                        continue
                    got = row_of({"instruction": raw.get("instruction"), "output": raw.get("response")},
                                 f"work:{skill}")
                    if got:
                        got["example"] = raw
                        out.append(got)
        return out

    def outputs(self) -> list:
        """Intention: every graded answer any model gave, as rows — the same examples training takes (warp2/train/outputs_rows.py), so the refinery weighs them and thins what teaches least."""
        from warp2.train.outputs_rows import OutputsRows
        out = []
        for example in OutputsRows(self.state_dir).examples():
            got = row_of({"instruction": example["instruction"], "output": example["response"]},
                         f"outputs:{example.get('kind')}")
            if got:
                got["example"] = example
                out.append(got)
        return out

    def local(self, folder=None) -> list:
        """Intention: every row of every .jsonl/.json under state/datasets/local."""
        from warp2.chat_learning import datasets
        found = datasets.local_rows(Path(folder) if folder else self.state_dir / "datasets" / "local")
        return [r for r in (row_of(raw, f"local:{Path(where).name}") for where, raw in found) if r]

    def hub_names(self, words: str, modality: str = "") -> list:
        """The hub's datasets for these words in one modality ("" for any), most downloaded first.

        Intention: EVERY MODALITY IS LOOKED FOR (Andrew, 2026-09-23) — the hub
        tags each dataset with its modalities, and each is searched on its own.
        """
        import urllib.parse
        from warp2.chat_learning import datasets
        asked = {"search": words, "sort": "downloads", "direction": "-1", "limit": "20"}
        if modality:
            asked["filter"] = f"modality:{modality}"
        found = self.get(f"{datasets.HUB}?{urllib.parse.urlencode(asked)}") or []
        return [d["id"] for d in found if isinstance(d, dict) and d.get("id")]

    def curated(self, topic: str) -> list:
        """Pictures for a topic MADE when the hub has none: searched on the web, judged, kept.

        Intention: "if it doesn't have the things for it it should try to make
        it" — the curator Andrew asked for on 2026-09-22
        (warp2/train/dataset_curator.py) searches media for the topic, keeps
        the best, and packages them; its rows come back here as image rows.
        """
        from warp2.train.dataset_curator import DatasetCurator
        curator = DatasetCurator(self.state_dir.parent, self.state_dir)
        out = []
        for manifest in curator.discover_and_create_needed([topic]):
            for sample in list(manifest.get("train_samples") or []) + list(manifest.get("test_samples") or []):
                got = row_of({"text": sample.get("topic", topic), "image": {"path": sample.get("image_path")}},
                             f"made:{topic}")
                if got:
                    out.append(got)
        return out

    def hub_page(self, name: str, page: int) -> list:
        """Intention: one page of a hub dataset's rows; [] at its end or when it cannot be read."""
        from warp2.chat_learning import datasets
        raw = datasets.hub_rows(name, page * PAGE, PAGE, self.get)
        return [r for r in (row_of(one, f"hub:{name}") for one in raw) if r]
