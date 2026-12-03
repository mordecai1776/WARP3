# WARP3/warp2/tags/sentences/learn.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/sentences/learn.py
#  Used by   : warp2/work/side/sentence_roles.py (the turn that runs it),
#              warp2/tags/sentences/tests/.
#  Uses      : warp2/tags/sentences/{words,places,roles,keeping}.py;
#              (stdlib) pathlib, time.
#  Description:
#    THE ROLES LEARNED FROM THE WARP'S OWN WORDS. The text is every sentence
#    the warp has written about itself - the build log and the intention notes
#    in every file - which is the largest body of real sentences it holds
#    (measured 2026-12-01: 108,986 sentences, 1,027,952 word tokens, 18,531
#    distinct words). Learning them is one pass: cut the sentences, count the
#    words, profile the places, grow the classes, name each by its commonest
#    word, keep the lot.
#    IT IS LEARNED AGAIN ONLY WHEN THE TEXT HAS CHANGED. What is kept says how
#    many sentences it was found from; a turn that counts the same number does
#    nothing, which costs the lane one count instead of one whole pass.
#  User intention (Andrew, 2026-12-01 01:20): "then lets get the sentence parts
#    in". BUILD_LOG 2482.
# ============================================================================
"""The roles learned from the warp's own sentences, and kept."""
from __future__ import annotations

import time
from pathlib import Path

from warp2.tags.sentences import keeping, places, roles as role_classes
from warp2.tags.sentences.words import sentences_of

NOTE = 40   # fault: ok a comment shorter than this says nothing a sentence could be found in (a divider, a tag)


def prose(root) -> list:
    """Intention: the warp's own sentences - its build log, and every intention note in its own files.

    Why these: they are real sentences, written by people and by the warp's own sessions, about the thing the tag
    system tags. A role found from them is a role the record's own words are in.
    """
    root = Path(root)
    found = []
    log = root / "docs" / "BUILD_LOG.md"
    if log.is_file():
        found.append(log.read_text(encoding="utf-8", errors="replace"))
    for path in sorted((root / "warp2").rglob("*.py")):
        text = path.read_text(encoding="utf-8", errors="replace")
        found.extend(line.strip().lstrip("#").strip() for line in text.splitlines()
                     if line.strip().startswith("#") and len(line.strip()) > NOTE)
    return found


def sentences(root) -> list:
    """Intention: all of that cut into sentences of real words."""
    out = []
    for text in prose(root):
        out.extend(sentences_of(text))
    return out


def found_in(said) -> dict:
    """Intention: the roles of these sentences and the way to a place, with what it came to - everything a turn
    needs to keep and to say. Every size comes from the text (places.worth_measuring, frame_words, above_noise)."""
    counts = places.counted(said)
    vocabulary = places.worth_measuring(counts)
    if not vocabulary:
        return {"did": "nothing", "why": "no word is said often enough to have a place worth measuring"}
    frame = places.frame_words(counts, vocabulary)
    where, turn = places.places_of(said, vocabulary, frame)
    these = role_classes.Roles.found(where, vocabulary, counts)
    return {"did": "found", "roles": these, "turn": turn, "sentences": len(said),
            "words": len(vocabulary), "frame": len(frame), "directions": int(where.shape[1]),
            "said": these.said()}


def turn(root, state) -> dict:
    """Intention: one turn - the sentences counted, and the roles found and kept only if the text has changed.

    What it says: what was found, or that nothing needed finding. The count of sentences is the whole test for
    "changed": a note added or a build log entry written moves it, and nothing else has to be watched.
    """
    began = time.monotonic()
    said = sentences(root)
    before, _way = keeping.kept(state)
    if before is not None:
        from warp2.record.kept_file import read_kept
        kept_said = (read_kept(keeping.where(state), dict) or {}).get("said") or {}
        if int(kept_said.get("sentences", -1)) == len(said):
            return {"did": "unchanged", "sentences": len(said), "roles": int(kept_said.get("roles", 0)),
                    "seconds": round(time.monotonic() - began, 1)}
    outcome = found_in(said)
    if outcome.get("did") != "found":
        return {**outcome, "seconds": round(time.monotonic() - began, 1)}
    told = dict(outcome["said"], sentences=outcome["sentences"], words=outcome["words"],
                frame=outcome["frame"], directions=outcome["directions"])
    keeping.keep(state, outcome["roles"], outcome["turn"], told)
    return {"did": "found", "sentences": outcome["sentences"], "words": outcome["words"],
            "frame": outcome["frame"], "directions": outcome["directions"],
            "roles": told["roles"], "each": told["each"], "seconds": round(time.monotonic() - began, 1)}
