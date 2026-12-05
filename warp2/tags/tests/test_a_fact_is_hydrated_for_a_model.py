# WARP3/warp2/tags/tests/test_a_fact_is_hydrated_for_a_model.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/tests/test_a_fact_is_hydrated_for_a_model.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/tags/dehydrate.py (in_words, hydrated, of_item, trees).
#  Description:
#    BUILD_LOG 2648. The same fact that is stored as a dehydrated tag is said to a language model in plain
#    words: no bracket of a tag is in it, and why it is there and how it is known follow it.
#  User intention (Andrew, 2026-12-04 18:51): "the dehydrated tags should just need to be hydrated they should
#    not need a adapter and trying to use then in the dehydrated form with anything other than the eye will
#    just make them do worse."
# ============================================================================
"""A stored tag is said to a language model in plain words."""
from __future__ import annotations

from warp2.tags.dehydrate import IN_WORDS, KEY, hydrate_text, hydrated, in_words, of_item, trees

HAS = {"subject": "a.py", "relation": "has", "attr": "status", "value": "built"}
LINK = {"subject": "a.py", "relation": "depends_on", "object": "b.py"}
MARK = {"subject": "a.py", "relation": "has", "attr": "flag", "value": None}


def test_each_shape_of_fact_is_said_in_words():
    """Intention: the three shapes the tag form has, each as the file's own header reads it out."""
    assert of_item(HAS) == "[[status built] a.py]" and in_words(HAS) == "a.py has status: built"
    assert in_words(LINK) == "a.py depends on b.py"
    assert in_words(MARK) == "a.py has the mark flag"


def test_what_a_model_reads_holds_no_tag_and_says_why_and_how_known():
    """Intention: one line a fact, the reason and the grounding after it, and nothing the tag reader would read."""
    lines = hydrated([dict(HAS, why="the thing itself", proof=None), dict(LINK, why="")])
    assert lines == ["- a.py has status: built   (the thing itself)", "- a.py depends on b.py"]
    assert not trees("\n".join(lines))


def test_a_kept_prompt_in_the_tag_form_is_hydrated_line_by_line():
    """Intention (BUILD_LOG 2649): the key becomes the plain line, each one-tag line becomes its fact in words with
    its reason kept, and every other line is left as it was."""
    old = "\n".join(["# context for a.py (2 of 2 facts)", KEY, "- [[status built] a.py]   (the thing itself; stated)",
                      "- [[depends_on b.py] a.py]", "- proven code for a: recipe   [already passed its test]",
                      "Write the test."])
    assert hydrate_text(old).splitlines() == [
        "# context for a.py (2 of 2 facts)", IN_WORDS, "- a.py has status: built   (the thing itself; stated)",
        "- a.py depends on b.py", "- proven code for a: recipe   [already passed its test]", "Write the test."]
    assert hydrate_text("plain words only") == "plain words only" and hydrate_text("") == ""
