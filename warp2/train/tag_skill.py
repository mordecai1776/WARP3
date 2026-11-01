# WARP2/warp2/train/tag_skill.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/tag_skill.py
#  Used by   : warp2/train/dataset.py (every dataset carries the tag skill).
#  Uses      : warp2/tags/dehydrate.py, warp2/tags/grounding.py (rows weighted by
#              how the fact is known), the store (live facts, read only).
#  Description:
#    Reading and writing dehydrated tags, taught as a skill of its own: real
#    facts from the KG, each as two rows — say it as a tag, and say what a tag
#    means. Every row is checked by code before it is kept (the tag read back
#    must be the same fact), so it is as proven as any other row.
#  User intention (Andrew, 2026-09-24): "All of the models should be trained
#    to work through dehydrated tags".
# ============================================================================
from __future__ import annotations

from warp2.tags import grounding
from warp2.tags.dehydrate import KEY, fact, parse


def plain(row: dict) -> str:
    """Intention: a fact in plain words."""
    if row["relation"] == "has":
        return f"{row['subject']} has {row['attr']}" + (f" {row['value']}" if row.get("value") else "")
    return f"{row['subject']} {row['relation']} {row['object']}"


def _same(row: dict, said: dict) -> bool:
    """Intention: whether a tag read back is exactly the fact it was made from."""
    keys = ("subject", "relation", "object", "attr", "value")
    return all((row.get(k) or None) == (said.get(k) or None) for k in keys)


def rows(store, count: int) -> list:
    """Intention: up to 2 × count checked rows from the newest live facts (terms and machinery left out)."""
    if store is None or count <= 0:
        return []
    found = store.view.query(
        "SELECT subject, relation, object, attr, value, proof FROM fact WHERE valid_to IS NULL "
        "AND subject NOT LIKE 'point:%' AND subject NOT LIKE 'phrase:%' AND subject NOT LIKE 'tag:%' "
        "AND (value IS NULL OR length(value) <= 120) ORDER BY id DESC LIMIT ?", (int(count),))
    out = []
    for row in found:
        tag = fact(row["subject"], row["relation"], row.get("object"), row.get("attr"), row.get("value"))
        read = parse(tag)
        if len(read) != 1 or not _same(row, read[0]):
            continue
        words = plain(row)
        # Intention: a fact counts as much as how well it is known — ground truth whole.
        weight = grounding.weight(grounding.of(row))
        out.append({"instruction": f"{KEY}\nSay this as one dehydrated tag: {words}", "response": tag,
                    "kind": "tag_form", "verification": "tag_form", "weight": weight})
        out.append({"instruction": f"{KEY}\nSay in plain words what this tag means: {tag}", "response": words,
                    "kind": "tag_form", "verification": "tag_form", "weight": weight})
    return out
