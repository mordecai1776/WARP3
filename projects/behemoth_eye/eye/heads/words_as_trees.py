# WARP3/projects/behemoth_eye/eye/heads/words_as_trees.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/heads/words_as_trees.py
#  Used by   : eye/warp_eye.py (WarpEye.piece - the warp's door to the Eye
#              for tags), eye/tests/test_words_reach_the_eye_as_tag_trees.py.
#  Uses      : eye/heads/tag_tokens.py (TagToken, tokens_of);
#              warp2/tags/dehydrated/text_tree.py (records_of, text_of) when
#              the warp is beside this code.
#  Description:
#    WHAT A FORMED TAG SAYS, AND WHY, AS TAG TREES. A formed tag carried its
#    words as plain strings (`says`, `why`), and the web head made each word
#    a token of kind "word". Here, before the head reads them, those words
#    become what the tag system itself keeps: the text as records - each
#    different piece a signature kept once, tags joining them, a phrase said
#    again the same tag (text_tree.py) - held by the tag:
#      * what it says: the tree, first among what the tag holds;
#      * why: a tag named "why" that holds the tree of the reason;
#      * what it already held: after those, each made the same way.
#    The text reads back exactly from the records, which ride on the tree's
#    top token (`dehydrated_tags`); a tree that does not read back as its
#    words is never given to the Eye as them.
#    A PLAIN TEXT (2026-12-03) is made its records too, checked to read back
#    exactly - text of every form reaches the Eye dehydrated.
#    Unchanged, and handed back as the very thing given: named numbers,
#    dehydrated entries, and tags that carry no words. The project on its own, with no warp beside it, has no
#    tag system to make the records, and its tags keep their words.
#    Measured 2026-11-13 on 300 real block texts: a tree is about three
#    tokens for each one the words were (spaces are pieces too); the head's
#    room is about 3,450 tokens, so a text up to about 1,100 words is seen
#    whole (as words: about 2,800).
#  User intention (Andrew, 2026-11-13 00:08): "Everything should be dehydrated
#    and everything should run from that"; 02:16: "do not stop until it all
#    runs through dehydrated tags". BUILD_LOG 1598c.
# ============================================================================
"""What a formed tag says and why, as tag trees - before the Eye's web head reads the tag."""
from __future__ import annotations

from collections.abc import Mapping

from .tag_tokens import TagToken, tokens_of

WORDS = ("says", "why")
FORMS = ("tags", "one tag")


def _text_tree():
    """Intention: the tag system's text tree (warp2/tags/dehydrated/text_tree.py), or None for the project alone."""
    try:
        from warp2.tags.dehydrated import text_tree
    except ImportError:  # fault: ok - the project alone has no tag system beside it; its tags keep their words
        return None
    return text_tree


def _has_words(token) -> bool:
    """Intention: whether this tag, or anything it holds, carries plain words."""
    return any(str(token.rest.get(key) or "") for key in WORDS) or any(_has_words(held) for held in token.holds)


def _tree(words: str, text_tree) -> list:
    """Intention: a text as the tokens of its tag tree; it must read back as the text before it counts."""
    records = text_tree.records_of(words)
    if text_tree.text_of(records) != words:
        raise ValueError("a text's tag tree does not read back as the text")
    return tokens_of(records)[0]


def _as_trees(token, text_tree) -> TagToken:
    """Intention: one tag with what it says and why as trees it holds, and everything it held made the same way."""
    front = []
    said = str(token.rest.get("says") or "")
    if said:
        front.extend(_tree(said, text_tree))
    why = str(token.rest.get("why") or "")
    if why:
        front.append(TagToken("why", 1.0, _tree(why, text_tree), {"words_of": "why"}))
    rest = {key: value for key, value in token.rest.items() if key not in WORDS}
    return TagToken(token.name, token.weight, front + [_as_trees(held, text_tree) for held in token.holds], rest)


def tree_formed(tags):
    """Formed tags with every `says` and `why` as tag trees; anything else handed back as it was given.

    Intention: the one change made at the warp's door to the Eye (WarpEye.piece), so every maker of formed tags -
    chat turns, the makers' and judges' lessons, the formed store - reaches the Eye in the tag system's own form.
    """
    # Intention (Andrew, 2026-12-03 17:19: "text of all forms should be dehydrated"): A PLAIN TEXT IS DEHYDRATED AT
    # THE DOOR TOO. Until now a bare string was "the text modality" and was handed back as it was given, so the
    # web head read it as plain words - a lesson that came through the Eye's door as text while every tag's own
    # words came as trees. A text becomes the tag system's records for it (each different piece a signature kept
    # once, tags joining them), checked to read back as the text before it counts; the web head reads records as
    # the dehydrated tags they are. The project alone, with no tag system beside it, keeps the text as given.
    if isinstance(tags, str):
        text_tree = _text_tree()
        if text_tree is None or not tags:
            return tags
        records = text_tree.records_of(tags)
        if text_tree.text_of(records) != tags:
            raise ValueError("a text's tag tree does not read back as the text")
        return records
    if not isinstance(tags, (list, tuple, Mapping, TagToken)):
        return tags
    text_tree = _text_tree()
    if text_tree is None:
        return tags
    tokens, form = tokens_of(tags)
    if form not in FORMS or not any(_has_words(token) for token in tokens):
        return tags
    trees = [_as_trees(token, text_tree) for token in tokens]
    return trees[0] if form == "one tag" else trees
