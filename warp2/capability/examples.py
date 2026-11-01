# WARP2/warp2/capability/examples.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/capability/examples.py
#  Used by   : warp2/capability/trial.py, warp2/capability/tests.
#  Uses      : warp2/chat_learning/datasets.py (VIEWER, get_json — the hub's
#              dataset viewer); stdlib random, urllib.
#  Description:
#    A task's examples from one hub dataset: rows read from spread-out places
#    in its first readable split (a split is often sorted by answer, so the
#    first page alone can hold one answer only), and what they ask — the
#    column that is the input (a picture or a text) and the column that is
#    the answer (a named class). When a dataset is not shaped as input-and-
#    answer, it says so in words instead.
#  User intention (Andrew):
#    2026-09-24: "it should look for anything a model has been trained to do
#    and try to get the eye to do it and take notes on how it does."
# ============================================================================
from __future__ import annotations

import random
import urllib.parse

# Intention: rows per read from the viewer — the most it gives at once.
PAGE = 100


def _kind(feature: dict) -> str:
    """Intention: a column's type as the viewer names it ("Image", "ClassLabel", "Value", …)."""
    kind = (feature or {}).get("type") or {}
    return str(kind.get("_type") or "") if isinstance(kind, dict) else ""


class HubRows:
    """Rows of one hub dataset, from spread-out places, with its column types."""

    def __init__(self, get=None) -> None:
        """Intention: keep the hub JSON getter (the real one unless a test passes its own) and the dataset viewer
        address.
        """
        from warp2.chat_learning import datasets
        self.get = get or datasets.get_json
        self.viewer = datasets.VIEWER

    def read(self, dataset: str, wanted: int, seed: int) -> dict:
        """{features, rows, split} of about `wanted` rows, or {"why": …} when it cannot be read."""
        splits = self.get(f"{self.viewer}/splits?" + urllib.parse.urlencode({"dataset": dataset})) or {}
        for split in splits.get("splits", []) if isinstance(splits, dict) else []:
            ask = {"dataset": dataset, "config": split["config"], "split": split["split"]}
            first = self.get(f"{self.viewer}/rows?" + urllib.parse.urlencode(dict(ask, offset="0", length=str(PAGE))))
            if not (isinstance(first, dict) and first.get("rows")):
                continue
            total = int(first.get("num_rows_total") or len(first["rows"]))
            rows = [r["row"] for r in first["rows"]]
            rng = random.Random(int(seed))
            # Intention: MORE PAGES FROM SPREAD-OUT PLACES so diverse classes are reached across the split.
            tries = 0
            needed = max(int(wanted), min(total, 200) if total > PAGE else int(wanted))
            while len(rows) < needed and total > PAGE and tries < 5:
                tries += 1
                at = rng.randrange(0, max(1, total - PAGE))
                page = self.get(f"{self.viewer}/rows?" + urllib.parse.urlencode(dict(ask, offset=str(at), length=str(PAGE))))
                if isinstance(page, dict) and page.get("rows"):
                    rows += [r["row"] for r in page["rows"]]
            rng.shuffle(rows)
            return {"features": first.get("features") or [], "rows": rows[:int(wanted)],
                    "split": f"{split['config']}/{split['split']}", "total": total}
        return {"why": f"{dataset}: the hub's viewer could not read any split (gated, private or too big)"}


def shaped(features: list, rows: list) -> dict:
    """What the rows ask, as {kind, pairs, classes} — or {"why": …} in words.

    Intention: THE ANSWER IS A NAMED CLASS — the one shape the Eye's parts
    already learn. A picture or a text in, a class out. Any other shape is
    said plainly, so the notes show what the Eye cannot take yet, and a
    project can be made for it.
    """
    answer = next((f for f in features if _kind(f) == "ClassLabel"), None)
    if answer is None:
        answer = next((f for f in features if str((f or {}).get("name") or "").lower() in ("label", "labels", "target", "category", "class", "sentiment")
                       and _kind(f) == "Value"), None)
    picture = next((f for f in features if _kind(f) == "Image"), None)
    text = next((f for f in features if _kind(f) == "Value"
                 and str((f.get("type") or {}).get("dtype")) == "string" and f is not answer), None)
    if answer is None:
        kinds = sorted({_kind(f) for f in features if _kind(f)})
        return {"why": f"no column is a named class (columns are {', '.join(kinds) or 'unknown'}) — "
                       "the answer is not a label the Eye's parts can learn yet"}
    source = picture or text
    if source is None:
        kinds = sorted({_kind(f) for f in features if _kind(f)})
        return {"why": f"the input is not a picture or a text (columns are {', '.join(kinds)}) — "
                       "the Eye has no head for it here yet"}
    names = list((answer.get("type") or {}).get("names") or [])
    pairs = []
    for row in rows:
        value, label = row.get(source["name"]), row.get(answer["name"])
        if value in (None, ""):
            continue
        if names:
            if not isinstance(label, int) or not 0 <= label < len(names):
                continue
            lbl_str = str(names[label])
        else:
            lbl_str = str(label)
        pairs.append((value, lbl_str))
    seen = sorted({label for _, label in pairs})
    if len(seen) < 2:
        return {"why": f"only {len(seen)} answer came up in {len(pairs)} rows — nothing to tell apart"}
    return {"kind": "image" if picture is not None else "text", "pairs": pairs, "classes": seen,
            "input": source["name"], "answer": answer["name"]}
