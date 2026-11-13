# WARP2/projects/behemoth_eye/eye/heads/tag_tokens.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/heads/tag_tokens.py
#  Used by   : heads/web.py (the web head reads tags through this).
#  Uses      : numpy; (stdlib) hashlib, json, dataclasses, collections.abc.
#  Description:
#    Reading tags as tokens. A tag — WARP2's formed tag {name, says, why,
#    weight, holds}, or a plain named number — becomes a TagToken: its
#    name, its weight, what it holds (tokens too), and everything else it
#    carries kept exactly (`rest`). How tokens become the Eye's input — a
#    web seen as a link grid — is heads/web.py.
#  User intention (Andrew, 2026-09-19):
#    "tags are tokens". The KG's rule (architectural_rule_universal_tag_
#    tokens): "every input token ... is a self-defining tag carrying
#    explicit metadata, content SHA-256 references, confidence scores, and
#    structural history."
# ============================================================================
"""Tags read as tokens."""
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass, field

import numpy as np


# Intention: the keys a formed tag has that are read as the pixel or its
# nesting; every other key it carries is kept whole on the metadata side.
PIXEL_KEYS = ("name", "weight", "holds")


@dataclass
class TagToken:
    """One tag as a token.

    Intention: `rest` is everything else the tag carries (says, why,
    confidence, history, links, and any key added later), kept exactly.
    """

    name: str
    weight: float = 1.0
    holds: list = field(default_factory=list)
    rest: dict = field(default_factory=dict)

    def formed(self) -> dict:
        """Intention: the tag back as plain data, in the form it came in."""
        return {**self.rest, "name": self.name, "weight": self.weight,
                "holds": [h.formed() for h in self.holds]}

    def sha(self) -> str:
        """Intention: the SHA-256 of the whole tag (what it holds included) — the same tag, the same SHA."""
        raw = json.dumps(self.formed(), sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def is_dehydrated_records(tags) -> bool:
    """Intention: whether `tags` is a dehydrated Tree record list ([['s', val], ['t', type, data], ...])."""
    return (isinstance(tags, (list, tuple)) and bool(tags)
            and all(isinstance(r, (list, tuple)) and len(r) in (2, 3) and r[0] in ("s", "t") for r in tags))


def is_web_tag_entry(item) -> bool:
    """Intention: whether `item` is a dehydrated web-tag entry ({'web_tag': '<wt:N>', 'alterations': ...})."""
    return isinstance(item, Mapping) and "name" not in item and bool(item.get("web_tag"))


def is_dehydrated_entry(item) -> bool:
    """Intention: whether `item` is a dehydrated TagLane entry ({'tags': [...], 'act': ...}) without a web_tag."""
    return (isinstance(item, Mapping) and "name" not in item and not item.get("web_tag")
            and "tags" in item and is_dehydrated_records(item.get("tags")))


def is_media_tag_entry(item) -> bool:
    """Intention: whether `item` is a dehydrated media or dataset tag entry ({'media_tag': '<mt:...>', ...})."""
    return (isinstance(item, Mapping) and not item.get("web_tag") and "holds" not in item
            and bool(item.get("media_tag") or (item.get("dehydrated") and item.get("samples") is not None)))


def _tree_tokens(records: list) -> list:
    """Intention: a dehydrated Tree record list ([['s', ...], ['t', ...]]) read as nested TagTokens."""
    built: list[TagToken] = []
    used: set[int] = set()
    for place, record in enumerate(records):
        if record[0] == "s":
            built.append(TagToken(str(record[1]), 1.0, [], {"tag_kind": "s", "place": place}))
            continue
        type_ref, data_ref = record[1], record[2]
        if isinstance(type_ref, int):
            used.add(type_ref)
        if isinstance(data_ref, int):
            used.add(data_ref)
        right = (built[data_ref] if isinstance(data_ref, int) and 0 <= data_ref < len(built)
                 else TagToken(str(data_ref), 1.0, [], {"tag_kind": "base"}))
        if isinstance(type_ref, str):
            built.append(TagToken(type_ref, 1.0, [right],
                                  {"tag_kind": "t", "place": place, "type_ref": type_ref, "data_ref": data_ref}))
        else:
            left = (built[type_ref] if 0 <= type_ref < len(built)
                    else TagToken(str(type_ref), 1.0, [], {"tag_kind": "base"}))
            built.append(TagToken(f"t:{place}", 1.0, [left, right],
                                  {"tag_kind": "t", "place": place, "type_ref": type_ref, "data_ref": data_ref}))
    roots = [built[i] for i in range(len(built)) if i not in used]
    return roots or (built[-1:] if built else [])


def token_of(item) -> TagToken:
    """Intention: one formed tag, dehydrated web-tag entry, dehydrated lane entry, or TagToken as a token."""
    if isinstance(item, TagToken):
        return item
    if is_web_tag_entry(item):
        raw = dict(item)
        holds = [TagToken(str(val), 1.0, [], {"place": int(place), "kind": "alteration"})
                 for place, val in (raw.get("alterations") or ())]
        weight = float(raw["weight"]) if "weight" in raw else 1.0
        return TagToken(str(raw["web_tag"]), weight, holds,
                        {"dehydrated_web_tag": raw, "fixed": list(raw.get("fixed") or ()),
                         "alterations": list(raw.get("alterations") or ())})
    if is_dehydrated_entry(item):
        raw = dict(item)
        act = raw.get("act")
        kind = str(act[0]) if isinstance(act, (list, tuple)) and act else "entry"
        weight = float(raw["weight"]) if "weight" in raw else 1.0
        return TagToken(kind, weight, _tree_tokens(raw["tags"]),
                        {"dehydrated_entry": raw, "act": act})
    if is_media_tag_entry(item):
        raw = dict(item)
        holds: list[TagToken] = []
        if raw.get("subject"):
            holds.append(TagToken(f"subject:{raw['subject']}", 1.0, [], {"kind": "subject"}))
        if raw.get("modality"):
            holds.append(TagToken(f"modality:{raw['modality']}", 1.0, [], {"kind": "modality"}))
        flower = raw.get("flower") if isinstance(raw.get("flower"), Mapping) else {}
        if flower.get("flower_tag"):
            fl_children = [
                TagToken(f"angle:{flower.get('angle_deg', 0.0)}", 1.0, [], {"kind": "angle"}),
                TagToken(f"scale:{flower.get('scale', 1.0)}", 1.0, [], {"kind": "scale"}),
            ]
            for idx, r_val in enumerate(flower.get("radial_rings") or ()):
                fl_children.append(TagToken(f"ring:{idx}", float(r_val), [], {"kind": "ring"}))
            holds.append(TagToken(str(flower["flower_tag"]), 1.0, fl_children, {"kind": "flower", "flower": dict(flower)}))
        for frame in (raw.get("time_tags") or ()):
            if isinstance(frame, Mapping) and frame.get("tag"):
                holds.append(TagToken(str(frame["tag"]), 1.0, [], {"kind": "time_frame", "frame": dict(frame)}))
        for sample_tag in (raw.get("samples") or ()):
            holds.append(TagToken(str(sample_tag), 1.0, [], {"kind": "dataset_sample"}))
        head_name = str(raw.get("media_tag") or f"dataset:{raw.get('id', 'set')}")
        weight = float(raw["weight"]) if "weight" in raw else 1.0
        return TagToken(head_name, weight, holds, {"dehydrated_media_tag": raw})
    item = dict(item)
    if "name" not in item:
        raise ValueError(f"a tag needs a name, got keys {sorted(item)}")
    return TagToken(str(item["name"]), float(item.get("weight", 1.0)),
                    [token_of(h) for h in item.get("holds", []) or []],
                    {k: v for k, v in item.items() if k not in PIXEL_KEYS})


def is_named_numbers(tags) -> bool:
    """Intention: a plain {name: number} record, as the WARP's parts were given, rather than a formed tag."""
    return (isinstance(tags, Mapping) and "name" not in tags
            and not is_web_tag_entry(tags) and not is_dehydrated_entry(tags) and not is_media_tag_entry(tags)
            and all(isinstance(v, (int, float, bool, np.number)) for v in tags.values()))


def tokens_of(tags) -> tuple:
    """Any accepted form as (tokens, the form it came in).

    Intention: named numbers are each a tag with that weight; dehydrated web
    tags, media tags, and dehydrated Tree records keep their dehydrated
    structure; one formed tag is a line of one; a list is a line of many.
    """
    if is_named_numbers(tags):
        return [TagToken(str(k), float(v)) for k, v in tags.items()], "named numbers"
    if is_web_tag_entry(tags):
        return [token_of(tags)], "dehydrated web tag"
    if is_dehydrated_entry(tags):
        return [token_of(tags)], "dehydrated entry"
    if is_media_tag_entry(tags):
        return [token_of(tags)], "dehydrated media tag"
    if is_dehydrated_records(tags):
        records = [list(r) for r in tags]
        roots = _tree_tokens(records)
        if roots:
            roots[0].rest = {**roots[0].rest, "dehydrated_tags": records}
        return roots, "dehydrated tags"
    if isinstance(tags, (Mapping, TagToken)):
        return [token_of(tags)], "one tag"
    items = list(tags)
    if items and all(is_web_tag_entry(t) for t in items):
        return [token_of(t) for t in items], "dehydrated web tags"
    if items and all(is_dehydrated_entry(t) for t in items):
        return [token_of(t) for t in items], "dehydrated entries"
    if items and all(is_media_tag_entry(t) for t in items):
        return [token_of(t) for t in items], "dehydrated media tags"
    return [token_of(t) for t in items], "tags"
