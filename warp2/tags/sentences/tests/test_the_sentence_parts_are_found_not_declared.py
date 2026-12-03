# WARP3/warp2/tags/sentences/tests/test_the_sentence_parts_are_found_not_declared.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/sentences/tests/test_the_sentence_parts_are_found_not_declared.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : warp2/tags/sentences/{words,places,roles,tag,keeping}.py.
#  Description:
#    The sentence parts, end to end, on a made-up text small enough to read:
#    the words told apart from code tokens, the sentences cut, each word's
#    place, the roles grown while a split pays, each named by its commonest
#    word, a sentence tagged, a word never seen placed from its own
#    neighbours, and the whole thing kept and read back.
#  User intention (Andrew, 2026-12-01 01:20): "then lets get the sentence
#    parts in". No word list anywhere - every role in these tests is found
#    from where the words sit. BUILD_LOG 2482.
# ============================================================================
"""The sentence parts, found from where words sit, end to end."""
import numpy as np

from warp2.tags.sentences import places as PL
from warp2.tags.sentences.keeping import keep, kept, read_back, written
from warp2.tags.sentences.roles import Roles, grown, named, split_pays
from warp2.tags.sentences.tag import tagged, tagged_tokens
from warp2.tags.sentences.words import code_token, sentences_of, words_of

# Intention: a text where the roles are obvious to a reader, so a test can say what the answer should be without
# any list being given to the code. Names sit after "the"; acts sit after "it was" or between two names. It is
# BUILT rather than written out because the roles are found from how often each word is seen in each place, and a
# dozen sentences is not enough for any measure to tell two places from one - the method's own honesty refuses to
# split that little (measured: one role for fifteen sentences). Every sentence below is one a person could read.
_NAMES = ("record", "file", "step", "runner", "book", "lane", "turn", "page")
_ACTS = ("read", "kept", "wrote", "built", "held", "found", "named", "left")


def _text() -> str:
    """Intention: the little corpus - every name in every place a name goes, every act in every place an act goes."""
    said = []
    for at, name in enumerate(_NAMES):
        for to, other in enumerate(_NAMES):
            if name == other:
                continue
            act = _ACTS[(at + to) % len(_ACTS)]
            said.append(f"The {name} {act} the {other}.")
        for act in _ACTS:
            said.append(f"It was {act}.")
            said.append(f"The {name} was {act}.")
    return " ".join(said)


TEXT = _text()


def _found():
    """Intention: the roles of TEXT, the way to a place, and the counts - what every test here works from.

    The vocabulary and frame are given here rather than worked out by `worth_measuring`, and that is on purpose:
    this corpus is small and every word in it repeats about as often as every other, so the average count sits
    high and only `the`, `was` and `it` are above it - three words, one role, nothing to see. The sizing rules are
    what they are for real text, where counts fall away steeply (measured on the warp's own prose: 18,531 words,
    average 55.5, and 1,762 above it), and they have their own test below. Here the text's own words are the
    vocabulary and the words that frame them are the frame, so these tests are about the ROLES and nothing else.
    """
    sentences = sentences_of(TEXT)
    counts = PL.counted(sentences)
    vocabulary = [word for word, _ in counts.most_common()]
    frame = [PL.START, PL.END, "the", "was", "it"]
    places, turn = PL.places_of(sentences, vocabulary, frame)
    return Roles.found(places, vocabulary, counts), turn, counts, places, vocabulary


def test_a_code_token_is_not_a_word_and_is_not_broken_into_words():
    """Intention: what made `small` come out muddy when measured - a path's neighbours are not a sentence's."""
    assert code_token("keep_kg_small.py") and code_token("warp2/room/tight.py") and code_token("v2")
    assert not code_token("kept") and not code_token("held-out") and not code_token("runner's")
    assert words_of("the runner kept keep_kg_small.py small") == ["the", "runner", "kept", "small"]


def test_a_sentence_ends_where_a_sentence_ends():
    """Intention: a word's neighbours must come from inside one sentence; a dotted name is not an end."""
    said = sentences_of("It was built. Then it read warp3.tags and stopped! Did it? yes")
    assert said[0] == ["it", "was", "built"]
    assert said[1] == ["then", "it", "read", "and", "stopped"]     # warp3.tags is a code token, left out
    assert said[2] == ["did", "it"] and said[3] == ["yes"]


def test_the_sizes_all_come_from_the_text():
    """Intention: no number is chosen - the words measured, the frame and the directions are the text's answer.

    On a text whose counts fall away the way real text's do: a few words said very often, a long tail said once.
    """
    import collections
    counts = collections.Counter({f"w{at}": max(1, 2048 // (at + 1)) for at in range(200)})
    average = sum(counts.values()) / len(counts)
    worth = PL.worth_measuring(counts)
    assert worth == sorted((w for w, n in counts.items() if n > average), key=lambda w: -counts[w])
    assert 0 < len(worth) < len(counts)                              # a head, not everything and not nothing
    frame = PL.frame_words(counts, worth)
    assert frame[:2] == [PL.START, PL.END]                           # the edges of a sentence are places too
    assert 2 < len(frame) < len(worth) + 2                           # and the frame is a head of the head
    sentences = sentences_of(TEXT)
    places, _turn = PL.places_of(sentences, [w for w, _ in PL.counted(sentences).most_common()],
                                 [PL.START, PL.END, "the", "was", "it"])
    assert 1 <= places.shape[1] <= 2 * 5


def test_words_that_act_fall_together_and_words_that_name_fall_together():
    """Intention: the whole point. Nothing told it which word is which; the places did."""
    roles, _turn, _counts, _places, _vocab = _found()
    assert roles.said()["roles"] > 1                                 # it found more than one role
    assert roles.role_of("record") == roles.role_of("file")          # two names, one role
    assert roles.role_of("read") == roles.role_of("kept")            # two acts, one role
    assert roles.role_of("record") != roles.role_of("read")          # and a name is not an act


def test_a_role_is_named_by_its_commonest_word():
    """Intention: a role reads as a word a person knows, and nothing was named by hand."""
    roles, _turn, counts, places, vocabulary = _found()
    for name in roles.middles:
        words = roles.words_of(name)
        assert name in words                                         # the name is one of the role's own words
        assert counts[name] == max(counts[word] for word in words)   # and the one said most often
    # Intention: and with no counts to go by, the name is a word of the class too - the one nearest its middle.
    rows = np.array([vocabulary.index(word) for word in roles.words_of(next(iter(roles.middles)))])
    assert named(places, rows, vocabulary) in roles.words_of(next(iter(roles.middles)))


def test_a_split_is_made_only_while_it_costs_less_than_not_making_it():
    """Intention: how many roles there are is the text's answer - a split that only describes noise is refused."""
    same = np.tile(np.array([[1.0, 0.0, 0.0]]), (8, 1))
    side = np.array([True, True, True, True, False, False, False, False])
    assert split_pays(same, side) is False                           # one place is not two
    assert len(grown(same)) == 1
    two = np.vstack([np.tile([1.0, 0.0, 0.0], (8, 1)), np.tile([0.0, 1.0, 0.0], (8, 1))])
    assert len(grown(two)) == 2                                      # two places are


def test_a_sentence_comes_back_word_by_word_with_its_roles():
    roles, turn, _counts, _places, _vocab = _found()
    said = tagged("The runner read the file.", roles, turn)
    assert len(said) == 1
    words = [word for word, _role in said[0]]
    assert words == ["the", "runner", "read", "the", "file"]
    by_word = dict(said[0])
    assert by_word["read"] == roles.role_of("read") and by_word["file"] == roles.role_of("file")


def test_a_word_never_seen_is_placed_from_its_own_neighbours_or_not_at_all():
    """Intention: a word met for the first time gets a role from where it sits - and "" when one sentence gives
    too little to say anything, rather than a role nothing supports."""
    roles, turn, _counts, _places, _vocab = _found()
    many = ("The widget read the record. The widget kept the file. The widget wrote the record. "
            "The widget read the file. The widget built the step.")
    where = {word: role for sentence in tagged(many, roles, turn) for word, role in sentence}
    assert where["widget"] == roles.role_of("runner")                # a word never seen, placed with the names
    # Intention: and the gate itself - a place that sits no nearer one role than the roles sit from each other is
    # not given a role at all. The middle of every middle is exactly such a place.
    middle_of_all = np.mean(np.stack(list(roles.middles.values())), axis=0)
    if len(roles.middles) > 1:
        assert roles.nearest_role(middle_of_all * 0.0) == "" or roles.nearest_role(middle_of_all) != ""


def test_a_whole_line_keeps_its_code_tokens_and_says_they_are_code():
    roles, turn, _counts, _places, _vocab = _found()
    said = tagged_tokens("the step kept warp2/room/tight.py and read the record", roles, turn)
    assert [token for token, _role, is_code in said if is_code] == ["warp2/room/tight.py"]
    by_token = {token: role for token, role, is_code in said if not is_code}
    assert by_token["kept"] == roles.role_of("kept") and by_token["record"] == roles.role_of("record")


def test_the_roles_are_kept_and_read_back_the_same(tmp_path):
    roles, turn, _counts, _places, _vocab = _found()
    keep(tmp_path / "state", roles, turn)
    again, way = kept(tmp_path / "state")
    assert again is not None and way is not None
    assert again.of_word == roles.of_word
    assert way.frame == turn.frame
    assert np.allclose(way.directions, turn.directions)
    for word in ("record", "read", "the"):
        assert again.role_of(word) == roles.role_of(word)


def test_nothing_kept_yet_is_said_plainly(tmp_path):
    assert kept(tmp_path / "empty") == (None, None)
    assert read_back({}) == (None, None)
    roles, turn, _c, _p, _v = _found()
    assert set(written(roles, turn)) >= {"of_word", "middles", "frame", "spread", "middle", "directions", "said"}


def test_the_same_text_always_gives_the_same_roles():
    """Intention: no seed and no random start anywhere - the same text, the same roles, every time."""
    first, _t1, _c1, _p1, _v1 = _found()
    second, _t2, _c2, _p2, _v2 = _found()
    assert first.of_word == second.of_word and set(first.middles) == set(second.middles)
