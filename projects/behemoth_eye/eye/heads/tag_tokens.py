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


def token_of(item) -> TagToken:
    """Intention: one formed tag (or a TagToken) as a token; its holds become tokens too."""
    if isinstance(item, TagToken):
        return item
    item = dict(item)
    if "name" not in item:
        raise ValueError(f"a tag needs a name, got keys {sorted(item)}")
    return TagToken(str(item["name"]), float(item.get("weight", 1.0)),
                    [token_of(h) for h in item.get("holds", []) or []],
                    {k: v for k, v in item.items() if k not in PIXEL_KEYS})


def is_named_numbers(tags) -> bool:
    """Intention: a plain {name: number} record, as the WARP's parts were given, rather than a formed tag."""
    return (isinstance(tags, Mapping) and "name" not in tags
            and all(isinstance(v, (int, float, bool, np.number)) for v in tags.values()))


def tokens_of(tags) -> tuple:
    """Any accepted form as (tokens, the form it came in).

    Intention: named numbers are each a tag with that weight; one formed tag
    is a line of one; a list is a line of many.
    """
    if is_named_numbers(tags):
        return [TagToken(str(k), float(v)) for k, v in tags.items()], "named numbers"
    if isinstance(tags, (Mapping, TagToken)):
        return [token_of(tags)], "one tag"
    return [token_of(t) for t in tags], "tags"
