# WARP3/warp2/tags/dehydrated/tests/test_text_tree.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/dehydrated/tests/test_text_tree.py
#  Used by   : pytest.
#  Uses      : warp2/tags/dehydrated/text_tree.py (records_of, text_of),
#              warp2/train/block_sides.py (side_tags),
#              projects/behemoth_eye/eye/heads/tag_tokens.py (tokens_of).
#  Description:
#    Words become a tag tree and read back the same to the last space; a
#    piece said again is the same signature and a phrase said again the same
#    tag; the Eye's web head takes the tree as tag tokens; and a training
#    block's words reach the Eye as that tree, not as plain words.
#  User intention (Andrew, 2026-11-13 00:08): "Everything should be dehydrated
#    and everything should run from that"; 02:16: "do not stop until it all
#    runs through dehydrated tags". BUILD_LOG 1593c.
# ============================================================================
"""Intention: words as a tag tree - exact, repeating kept once, and what a block gives the Eye."""
from types import SimpleNamespace

from projects.behemoth_eye.eye.heads.tag_tokens import is_dehydrated_records, tokens_of
from warp2.tags.dehydrated.text_tree import records_of, text_of
from warp2.train.block_sides import side_tags

TEXTS = ("", "a", "hello world", "the cat sat on the mat. the cat sat on the mat.\n  ok!",
         "def f(a, b):\n    return a + b\n" * 12, "tab\there  two spaces — dash 漢字 end ", "x" * 40, " \n\t ")


def test_every_text_reads_back_the_same():
    """Intention: nothing is lost or changed - spaces, marks, other scripts, an empty text."""
    for text in TEXTS:
        assert text_of(records_of(text)) == text, repr(text)


def test_the_records_are_the_tag_systems_own_and_point_only_backwards():
    """Intention: signatures and tags, each tag joining records that came before it."""
    for text in TEXTS:
        records = records_of(text)
        assert is_dehydrated_records(records)
        for place, record in enumerate(records):
            assert all(ref < place for ref in record[1:] if isinstance(ref, int))


def test_a_piece_said_again_is_one_signature_and_a_phrase_said_again_is_one_tag():
    """Intention: repeated data is the same tag over and over (Andrew, 2026-10-29)."""
    once = records_of("the cat sat")
    many = records_of("the cat sat " * 32)
    signatures = [record[1] for record in many if record[0] == "s"]
    assert sorted(signatures) == sorted(set(signatures)) and set(signatures) == {"the", "cat", "sat", " "}
    assert len(many) <= len(once) * 4, "32 times the words is a few more tags, not 32 times the records"


def test_the_eyes_web_head_takes_the_tree_as_tag_tokens():
    """Intention: nothing new for the Eye to be taught about its shape - it is tags."""
    tokens, _form = tokens_of(records_of("the cat sat on the mat"))
    assert tokens and all(hasattr(token, "formed") for token in tokens)


def test_a_blocks_words_reach_the_eye_as_a_tag_tree_not_as_plain_words():
    """Intention: no tag the Eye is given says plain words; the words are in what the tag holds, and read back."""
    block = SimpleNamespace(positive="two plus two is four", negative="two plus two is five", features={}, domain="math",
                            provenance=None, subject="")
    for which in ("positive", "negative"):
        tags = side_tags(block, which)
        assert not any("says" in tag for tag in tags)
        held = next(tag for tag in tags if tag["name"] == which)
        assert [text_of(inner["dehydrated_tags"]) for inner in held["holds"]] == [getattr(block, which)]
