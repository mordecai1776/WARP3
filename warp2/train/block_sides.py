# WARP3/warp2/train/block_sides.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/block_sides.py
#  Used by   : warp2/train/block_pairs.py (train_pairs — each domain's pair),
#              projects/behemoth_eye/eye/warp_eye.py (sync_from_kg_blocks),
#              warp2/train/tests/test_block_sides.py.
#  Uses      : projects/behemoth_eye/pairs/fronts.py (flat_features),
#              warp2/record/evidence.py (the prompt and answer bytes, by
#              digest), warp2/tags/dehydrated/text_tree.py (records_of - a
#              side's words as a tag tree); (stdlib) re.
#  Description:
#    ONE BLOCK AS THE EXAMPLES THE EYE LEARNS FROM — right and wrong, as tags.
#    Measured 2026-10-29 (BUILD_LOG 931): the Eye's `blocks: <domain>` parts
#    sat at a coin flip after 4,403 answer blocks, because (1) an answer
#    block names its prompt and answer by their evidence DIGESTS, so the Eye
#    was reading sha strings, never the words; (2) its negative side is
#    empty, so the same features were taught as both "right" and "wrong";
#    and (3) the grade the judges and the gate gave (3,594 of them) never
#    became the label. Now: a digest side is read back from the evidence
#    store and the Eye reads the words; an empty side is no example; an
#    answer block's side is RIGHT when its grade passed, WRONG when it failed,
#    and nothing at all while it is ungraded — the truth decides the label.
#  User intention (Andrew, 2026-10-29): "All of the things that have been
#    done should be training. So there should be no lack of that."; "The
#    entire point of the knowledge graph and saving everything is to have a
#    massive corpus to sit there and train off of."
# ============================================================================
"""One training block as the Eye's examples: tags with the real words, labelled by the grade."""
from __future__ import annotations

import re

RIGHT, WRONG = "right", "wrong"
# Intention: an evidence digest — sha256 hex — as the record writes it.
DIGEST = re.compile(r"^[0-9a-f]{64}$")
# Intention: the sides an answer block names by digest (warp2/train/outputs_web.py kept_block).
DIGEST_FIELDS = ("prompt", "answer")


# Intention (BUILD_LOG 936): the one grade that never trains — a held-out check is the ruler the training is measured
# with, and training on the ruler breaks it. Everything else that has been done trains (Andrew, 2026-10-29: "All of the
# things that have been done should be training. So there should be no lack of that"). Codex 237 had also kept
# candidate checks, benchmark checks, fleet trials and anything flagged "measurement_only" out, under a rule it gave
# as Andrew's ("self-tests measure and store only") that no entry has in his words; those train now.
HELD_OUT = ("held-out check", "held_out_check", "held-out")


def measurement_only(block, graded_by=()) -> bool:
    """Intention (BUILD_LOG 936): True only for a held-out check (its kind, how, or who graded it), or for a block a
    caller marked `training_allowed: False` by hand — the only examples that are not training examples."""
    holders = [block] if isinstance(block, dict) else [getattr(block, "provenance", None),
                                                       getattr(block, "features", None)]
    for holder in holders:
        if not isinstance(holder, dict):
            continue
        if holder.get("training_allowed") is False:
            return True
        if any(str(holder.get(key) or "").strip().lower() in HELD_OUT for key in ("kind", "how", "graded_by")):
            return True
    return any(str(value or "").strip().lower() in HELD_OUT for value in graded_by)


def is_answer_block(block) -> bool:
    """Intention: a block made from a kept answer (outputs_web.py) — its id starts with "out-"."""
    return str(getattr(block, "block_id", "") or "").startswith("out-")


def grade_of(block):
    """Intention: True / False when the block's grade is known (features, then provenance), else None."""
    for holder in (getattr(block, "features", None), getattr(block, "provenance", None)):
        if isinstance(holder, dict) and "passed" in holder and holder["passed"] is not None:
            value = holder["passed"]
            if isinstance(value, str):
                return value.strip().lower() in ("true", "1", "yes")
            return bool(value)
    return None


def _words(evidence, digest: str) -> str:
    """Intention: the bytes a digest names, as text; "" when they cannot be read."""
    if evidence is None or not isinstance(digest, str) or not DIGEST.match(digest):
        return ""
    try:
        return str(evidence.text(digest))
    except Exception:  # noqa: BLE001 — missing or corrupt evidence is no words, not a stop
        return ""


def _dehydrated_tokens(item) -> list:
    """Intention: a dehydrated web-tag, media-tag, lane entry, or Tree record list as formed TagToken dicts."""
    try:
        from projects.behemoth_eye.eye.heads.tag_tokens import (is_dehydrated_entry, is_dehydrated_records,
                                                                is_media_tag_entry, is_web_tag_entry, tokens_of)
    except ImportError:
        from behemoth_eye.eye.heads.tag_tokens import (is_dehydrated_entry, is_dehydrated_records,
                                                       is_media_tag_entry, is_web_tag_entry, tokens_of)
    if is_web_tag_entry(item) or is_media_tag_entry(item) or is_dehydrated_entry(item) or is_dehydrated_records(item):
        tokens, _form = tokens_of(item)
        return [t.formed() for t in tokens]
    if isinstance(item, (list, tuple)) and item and all(
        is_web_tag_entry(x) or is_media_tag_entry(x) or is_dehydrated_entry(x) or is_dehydrated_records(x) for x in item
    ):
        out = []
        for x in item:
            tokens, _form = tokens_of(x)
            out.extend(t.formed() for t in tokens)
        return out
    return []


def _words_tag(name: str, words: str, holds=()) -> dict:
    """Intention (Andrew, 2026-11-13 00:08: "Everything should be dehydrated and everything should run from that";
    02:16: "do not stop until it all runs through dehydrated tags"; BUILD_LOG 1593c): WORDS GO TO THE EYE AS A TAG
    TREE, NOT AS PLAIN WORDS. The tag keeps its name (which side or field the words are); what it holds is the text as
    the tag system's own records - each piece a signature kept once, tags joining them, a phrase said again the same
    tag (warp2/tags/dehydrated/text_tree.py) - and then whatever else it held. The text reads back the same."""
    from warp2.tags.dehydrated.text_tree import records_of, text_of
    words = str(words)
    records = records_of(words)
    # Intention: read back before it counts - a tree that is not the words is never given to the Eye as the words.
    if text_of(records) != words:
        raise ValueError(f"the tag tree of {name!r} does not read back as its words")
    tree = _dehydrated_tokens(records) if words else []
    return {"name": name, "weight": 1.0, "holds": tree + list(holds)}


DEHYDRATED_SIDE_KEYS = ("dehydrated_tags", "dehydrated_entry", "web_tag_entry", "dehydrated_media")


def side_tags(block, which: str, evidence=None, context_tags: list | None = None) -> list:
    """One side of a block as tags for the Eye's web; [] when the side is empty.

    Intention: the block's own features go with both sides (what the block is about); a record side becomes named
    numbers, each a tag; a words side is one tag that says them; dehydrated web tags, media tags, and dehydrated tag
    trees stay in their dehydrated tag form. A digest field is read back as its words, so the Eye reads the prompt and
    the answer, not their names.
    """
    from projects.behemoth_eye.pairs.fronts import flat_features
    side = getattr(block, which, None)
    if side is None or side == "" or side == {} or side == []:
        return []
    direct = _dehydrated_tokens(side)
    says = {}
    extra_dehydrated = list(direct)
    plain = side
    if not direct and isinstance(side, dict):
        for dkey in DEHYDRATED_SIDE_KEYS:
            if dkey in side:
                extra_dehydrated.extend(_dehydrated_tokens(side[dkey]))
        plain = {k: v for k, v in side.items()
                 if k not in DIGEST_FIELDS and k not in DEHYDRATED_SIDE_KEYS}
        for field in DIGEST_FIELDS:
            words = _words(evidence, side.get(field))
            if words:
                says[field] = words
            elif side.get(field) and not DIGEST.match(str(side.get(field))):
                says[field] = str(side[field])
    prov = getattr(block, "provenance", None)
    if isinstance(prov, dict):
        for dkey in ("dehydrated_tags", "dehydrated_media"):
            if dkey in prov:
                extra_dehydrated.extend(_dehydrated_tokens(prov[dkey]))
    features = flat_features(plain, which) if (isinstance(plain, dict) and not direct) else {}
    features.update({f"about.{k}": float(v) for k, v in (getattr(block, "features", None) or {}).items()
                     if isinstance(v, (int, float)) and not isinstance(v, bool)})
    features[f"domain={getattr(block, 'domain', '') or 'general'}"] = 1.0
    tags = [{"name": name, "weight": float(value), "holds": []} for name, value in features.items()]
    tags.extend(extra_dehydrated)
    if context_tags:
        tags.append(_words_tag("known", str(getattr(block, "subject", "") or ""), context_tags))
    if not isinstance(side, dict) and not direct:
        tags.append(_words_tag(which, str(side)))
    for field, words in says.items():
        tags.append(_words_tag(field, words))
    return tags


def sides(block, evidence=None, context_tags: list | None = None) -> list:
    """Intention: [(tags, label, weight)] for one block — the examples it holds, none for what cannot be labelled."""
    if measurement_only(block):
        return []
    weight = max(0.0, float(getattr(block, "weight", 1.0) or 0.0))
    out = []
    positive = side_tags(block, "positive", evidence, context_tags=context_tags)
    if positive:
        if is_answer_block(block):
            grade = grade_of(block)
            if grade is not None:
                out.append((positive, RIGHT if grade else WRONG, weight))
        else:
            out.append((positive, RIGHT, weight))
    negative = side_tags(block, "negative", evidence, context_tags=context_tags)
    if negative:
        out.append((negative, WRONG, weight))
    return out
