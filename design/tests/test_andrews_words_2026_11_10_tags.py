# WARP3/design/tests/test_andrews_words_2026_11_10_tags.py
#
# ============================================================================
#  Pathway   : WARP3/design/tests/test_andrews_words_2026_11_10_tags.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : design/ANDREW_DESIGN.md (his words).
#  Description:
#    Andrew's words of the evening of 2026-11-10 kept in his design file as
#    he sent them: the three names of pairs, a synthetic pair for every
#    token, one pair across all modalities, a sentence's concepts trained
#    before a reply, the knowledge graph read directly, and the whole graph
#    dehydrated into tags and web tags in two layers. None of it is built
#    yet; this test only keeps his words from being lost. Plain text checks.
#  User intention (Andrew, 2026-10-25): "When a new order of his arrives,
#    add his exact words to ANDREW_DESIGN.md and a test for it in the same
#    run." BUILD_LOG 1501.
# ============================================================================
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

HIS_WORDS = (
    "if it does not use the concept network pairs it is wrong and useless",
    "it learns slower because it only has 60 concepts",
    "not to mention inflection and thousands of other things",
    "it should be making a concept pair for each word",
    "it should train on each one of those concepts before it tries to make a reply",
    "you just have to show it examples of where it is used and how it is used",
    "so instead of turning it into a synthetic concept like it should",
    "it should use that same concept pair on all modalities",
    "if you don't know how something can be built the way i'm describing, ask me",
    "there are systems that are supposed to sit there and make concepts merge into one",
    "anything that is given a token gets a synthetic pair",
    "if it's not a concept pair, or a hidden concept pair, it is a synthetic pair",
    "you are a private extension of that notion, not some outside source",
    "build a program to explicitly search out through the knowledge graph",
    "the graph itself should be all dehydrated",
    "there should be no text at all in the knowledge graph",
    "an entire segment that does nothing but build out web tags",
    "one of the crown jewels of this program is the tag system",
    "tag webs are for things like logic and code to keep similar things together",
    "web tags that are meant to replace large groups of connected tags",
    "two layers of it the raw and the connection which sits on top of it",
    "web tags and tag webs are two completely separate things",
    "one is a group that sits on the connection layer",
    "the other one is a mechanism to replace parts that are repeated in the tags",
    "we don't need to throw any of that out",
    "there should also be a tag creation system for specialty tags",
    "the eye itself is meant to run on a dehydrated system",
    "it should learn those tags, sort of like tokens",
    "specialty tags are stuff like time tags",
    "mandatory tags are tags that have to be put on a file in order for it to exist",
    "there should be a kind of tag for almost any kind of mechanism that could be proposed",
    "maybe a limited use until proven system",
    "there should be alteration logs for every file",
    "we need to automate it for every time anything touches a file",
    "is there a system to look for better designs for web tags",
    "now we need to get everything training and working on the dehydrated forms",
    "it should not change what it sees just make it all in dehydrated tag forms",
    "we need to train a lora for the models",
    "this should dramaticly shorten everything that uses them in the time they take",
    "the warp should have ran on them before check the kg for what we should be expecting from the change",
    "look at the kg of warp1 to see if there is data in there for it",
    "the warp should not be running anything until this is done and in",
    "it should also only get the part of the kg it needs",
    "what wasted time tonight is some if not all of you not following my said design",
    "build it all in and have it active as needed in it building itself",
    "the first for now",
    "and why did you not build it all in as i told you to",
    "build it all in and we will work form there as it breaks",
    "what about the training and laura's",
    "put it all of it in there to fire as it needed",
)


def test_his_words_of_the_evening_of_2026_11_10_are_kept_as_the_design():
    """Intention: each of his statements sits in his design file as he sent it, not a summary."""
    words = (ROOT / "design" / "ANDREW_DESIGN.md").read_text(encoding="utf-8", errors="replace").lower()
    for said in HIS_WORDS:
        assert said in words, said
