# WARP3/warp2/chat_learning/eye_said.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/chat_learning/eye_said.py
#  Used by   : warp2/chat_learning/learning.py (_act: every turn the Eye
#              answered); warp2/chat_learning/tests/.
#  Uses      : warp2/chat_learning/files.py (read_json, write_json).
#  Description:
#    WHAT THE EYE ITSELF SAID IN CHAT, KEPT. The ledger scores the models and
#    the datasets, and the Eye was in none of it: measured 2026-11-30, 27
#    speakers were scored and the Eye was not one of them, because the taggers
#    never agreed a tag on its answer. So nothing said how the Eye's own
#    talking was going, and "no agreed judgments for the Eye" was the whole
#    record.
#    This keeps the plain facts of its answers: how many times it was asked,
#    how many times it said nothing, how many times its answer was ONE WORD
#    REPEATED, the longest reply it has given, and the last thing it said.
#    Measured the same day: asked to say something, it answered "Health"
#    repeated 1,164 times - which is why no tag was ever agreed on it.
#    NOTHING HERE IS A SCORE. An answer no tagger agreed on earns no weight;
#    putting a nought in the ledger for it would be a measure nobody made.
#    What is kept is what happened, so the gap is visible instead of absent.
#  User intention (Andrew, 2026-11-30 16:25): "get it all done" - of the ways
#    to improve things, judging the Eye's own chat answer, because it answers
#    every turn and earns nothing.
# ============================================================================
"""The plain facts of what the Eye said in chat, kept turn by turn."""
from __future__ import annotations

from pathlib import Path

from warp2.chat_learning.files import read_json, write_json

FILE = "eye_said.json"


def one_word_repeated(text: str) -> bool:
    """Intention: whether a reply is one word said again and again - the shape a collapsed say pair gives, and the
    reason no tag can be agreed on it. Two words or more, however short, is not this."""
    words = [word for word in str(text).split() if word]
    return len(words) > 1 and len({word.lower() for word in words} ) == 1


def note(home, text: str, agreed: int) -> dict:
    """Intention: one answer of the Eye's written down - what it was, and whether anything was agreed on it. What
    the record now holds."""
    home = Path(home)
    kept = read_json(home / FILE, {}, expected=dict) or {}
    words = [word for word in str(text).split() if word]
    kept["asked"] = int(kept.get("asked", 0)) + 1
    if not words:
        kept["said_nothing"] = int(kept.get("said_nothing", 0)) + 1
    if one_word_repeated(text):
        kept["one_word_repeated"] = int(kept.get("one_word_repeated", 0)) + 1
    if int(agreed) > 0:
        kept["agreed_on"] = int(kept.get("agreed_on", 0)) + 1
    kept["longest_words"] = max(int(kept.get("longest_words", 0)), len(words))
    kept["last_said"] = str(text)[:300]   # fault: ok how much of the last answer is kept to read; the whole of
    # a 1,164-word reply in a record read every turn is noise, and the count of words beside it says the rest
    kept["last_words"] = len(words)
    home.mkdir(parents=True, exist_ok=True)
    write_json(home / FILE, kept, indent=1)
    return kept


def read(home) -> dict:
    """Intention: the Eye's own chat record as it stands."""
    return read_json(Path(home) / FILE, {}, expected=dict) or {}


def said(home) -> str:
    """Intention: the record in one line, for the step's own words in the thread."""
    kept = read(home)
    if not kept:
        return "the Eye has not been asked to say anything in chat yet"
    return (f"the Eye was asked {kept.get('asked', 0)} time(s): "
            f"{kept.get('agreed_on', 0)} answer(s) had a tag agreed on them, "
            f"{kept.get('said_nothing', 0)} were nothing, "
            f"{kept.get('one_word_repeated', 0)} were one word repeated; "
            f"longest {kept.get('longest_words', 0)} word(s)")
