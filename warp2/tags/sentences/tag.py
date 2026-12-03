# WARP3/warp2/tags/sentences/tag.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/sentences/tag.py
#  Used by   : warp2/tags/sentences/keeping.py (what is kept is what this
#              reads with), warp2/work/side/sentence_roles.py (the turn that
#              learns and applies them), warp2/tags/sentences/tests/.
#  Uses      : warp2/tags/sentences/words.py (sentences and words),
#              warp2/tags/sentences/places.py (profiles, Turn - the kept way
#              from counts to a place), warp2/tags/sentences/roles.py (Roles);
#              numpy.
#  Description:
#    THE ROLE OF EACH WORD OF A SENTENCE. A word the roles were found from has
#    its role already. A word they never saw is placed from ITS OWN NEIGHBOURS
#    IN THE SENTENCE IT IS IN, counted over the same frame and sent the same
#    way through (places.Turn), then given the role whose middle is nearest -
#    so a word met for the first time still gets a role, from where it sits,
#    which is the whole idea rather than an exception to it.
#    A code token is not a sentence part and is said so (role ""), because its
#    neighbours are not a sentence's; words.py tells them apart by shape.
#    What this cannot do, and it matters: A WORD HAS ONE ROLE. `turns` sits
#    where a plural name sits and where a verb sits, and it comes out with
#    whichever it does more often (measured 2026-12-01: the verb class). Where
#    that is not good enough, `in_place` reads the role from the sentence in
#    hand instead of the kept one, and gives the word two answers to compare.
#  User intention (Andrew, 2026-12-01): the sentence parts, in the tag system.
#    BUILD_LOG 2482.
# ============================================================================
"""The role of each word of a sentence - kept for words known, from its place for words not."""
from __future__ import annotations

import numpy as np

from warp2.tags.sentences.places import END, START
from warp2.tags.sentences.words import WORD, code_token, sentences_of, tokens


def counts_in(sentences, words, frame) -> dict:
    """Intention: raw left/right counts over the frame for each of `words`, from these sentences only - what a
    word the roles never saw is placed from."""
    place = {word: at for at, word in enumerate(frame)}
    wide = len(frame)
    found = {word: np.zeros(2 * wide, dtype=np.float64) for word in words}
    for sentence in sentences:
        for at, word in enumerate(sentence):
            row = found.get(word)
            if row is None:
                continue
            before = place.get(sentence[at - 1] if at else START)
            after = place.get(sentence[at + 1] if at + 1 < len(sentence) else END)
            if before is not None:
                row[before] += 1.0
            if after is not None:
                row[wide + after] += 1.0
    return found


def in_place(sentences, words, roles, turn) -> dict:
    """Intention: the role each of `words` takes IN THESE SENTENCES - its own neighbours here, walked the kept way
    and given the nearest role's name. A word with no frame word beside it anywhere here gets no role rather than
    a guessed one."""
    out = {}
    for word, row in counts_in(sentences, words, turn.frame).items():
        if float(row.sum()) <= 0.0:
            continue
        out[word] = roles.nearest_role(turn.place_of(row))
    return out


def tagged(text: object, roles, turn) -> list:
    """Intention: the text as sentences, each a list of (word, role) in order.

    A word whose role is kept gets it. A word that is not gets the role its place in this text gives it. A word
    that cannot be placed at all gets "", which says plainly that nothing is known rather than naming a role.
    """
    sentences = sentences_of(text)
    unknown = {word for sentence in sentences for word in sentence if not roles.role_of(word)}
    here = in_place(sentences, unknown, roles, turn) if unknown else {}
    return [[(word, roles.role_of(word) or here.get(word, "")) for word in sentence] for sentence in sentences]


def tagged_tokens(text: object, roles, turn) -> list:
    """Intention: every token of the text as it stands, with its role - a code token marked as one.

    The sentence reading above drops code tokens, which is right for learning and wrong for tagging a line of
    the record, where a path or a name is most of what is being said. Here nothing is dropped: (token, role,
    is_code) in the order written, so the caller can tag a whole line and still know which parts were not words.
    """
    roles_here = {}
    sentences = sentences_of(text)
    unknown = {word for sentence in sentences for word in sentence if not roles.role_of(word)}
    if unknown:
        roles_here = in_place(sentences, unknown, roles, turn)
    out = []
    for token in tokens(text):
        if code_token(token):
            out.append((token, "", True))
            continue
        for match in WORD.finditer(token):
            word = match.group(0).lower()
            out.append((match.group(0), roles.role_of(word) or roles_here.get(word, ""), False))
    return out
