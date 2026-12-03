# WARP3/projects/master/tests/test_veracity.py
#
# ============================================================================
#  Pathway   : WARP3/projects/master/tests/test_veracity.py
#  Used by   : pytest; the gate's proof runner, which puts the artifact's own
#              folder on the path so `import veracity` is the plain name.
#  Uses      : projects/master/veracity.py. Stdlib only otherwise.
#  Description:
#    The truth tag held to the four things that make it honest: ten copies of
#    one story are one voice, a split is unresolved rather than weakly true,
#    age moves a claim toward nothing rather than toward false, and certainty
#    is unreachable from the open web whatever the evidence looks like.
#  User intention (Andrew, 2026-08-31):
#    A truth tag from -1 to 1 for online research, under the standing law that
#    outside evidence informs and never proves.
# ============================================================================
from __future__ import annotations

import veracity


def _for(source, strength=1.0, prior=0.8, text="", upstream=""):
    return veracity.Evidence(source=source, stance=1, strength=strength,
                             prior=prior, text=text, upstream=upstream)


def _against(source, strength=1.0, prior=0.8, text="", upstream=""):
    return veracity.Evidence(source=source, stance=-1, strength=strength,
                             prior=prior, text=text, upstream=upstream)


# Intention: wording nothing else shares, so that a test about counting voices
# is testing the counting and not accidentally testing the duplicate detector.
# Built from the number itself so every one differs in every word.
_NOUNS = ("parser", "linker", "cache", "kernel", "planner", "shim", "quota", "lease")
_VERBS = ("refuses", "widens", "retires", "folds", "splits", "seals", "defers", "hoists")
_THINGS = ("bounds", "frames", "leases", "shards", "spans", "slots", "cursors", "tokens")


def _distinct(n: int) -> str:
    return (f"{_NOUNS[n % 8]}{n} {_VERBS[(n // 8) % 8]}{n * 3} "
            f"{_THINGS[(n // 64) % 8]}{n * 7} under condition{n * 11}")


def test_ten_copies_of_one_story_are_one_voice():
    """THE WHOLE POINT OF THE FILE.

    Intention: independent sources rarely share the same wording, so shared
    wording is evidence they copied rather than evidence they agree. Counting
    copies as corroboration is the arithmetic that turns a rumour into a fact.
    """
    wire = "the compiler now rejects unreachable generic bounds at parse time"
    copied = [_for(f"https://outlet{n}.example.com/story", text=wire)
              for n in range(10)]
    result = veracity.veracity(copied)
    assert result.clusters == 1, result.clusters

    distinct = [
        _for("https://a.example.com/x", text="unreachable generic bounds are refused when parsed"),
        _for("https://b.example.org/y", text="the parser will not accept bounds that cannot be reached"),
        _for("https://c.example.net/z", text="bounds nothing can satisfy are an error before typing"),
    ]
    assert veracity.veracity(distinct).clusters == 3
    # And three real voices outweigh ten copies of one.
    assert veracity.veracity(distinct).tag > result.tag


def test_one_publication_speaking_twice_is_still_one_voice():
    """Intention: two pages of one publication are one publisher, however
    different the paths look, and an upstream citation shared between two
    outlets means both are carrying the same original."""
    same_site = [_for("https://news.example.com/a", text="one"),
                 _for("https://news.example.com/b", text="two")]
    assert veracity.veracity(same_site).clusters == 1

    same_upstream = [_for("https://left.example.com/a", upstream="doi:10.1/x", text="one"),
                     _for("https://right.example.org/b", upstream="doi:10.1/x", text="two")]
    assert veracity.veracity(same_upstream).clusters == 1


def test_a_split_is_unresolved_not_weakly_true():
    """Intention: a claim the sources fight over has not earned a position.
    Clamping it toward zero is the difference between "we do not know" and "it
    is probably true", and those must not read the same to whatever comes next.
    """
    split = [_for("https://a.example.com/1", text="alpha states it holds"),
             _for("https://b.example.org/2", text="beta agrees that it holds"),
             _against("https://c.example.net/3", text="gamma finds it does not hold"),
             _against("https://d.example.io/4", text="delta could not reproduce it")]
    result = veracity.veracity(split)
    assert result.contested is True
    assert abs(result.direction) <= veracity.CONTESTED_CEILING
    assert "disagree" in result.why
    # And nothing contested may be trained on, whichever way it leans.
    assert veracity.may_train_on(result) is False


def test_age_moves_a_claim_toward_nothing_and_never_toward_false():
    """Intention: a fact that was true and has been superseded is out of scope,
    not refuted. Decaying it toward -1 would teach the opposite of what was
    once measured, which is worse than forgetting it."""
    agreeing = [_for("https://a.example.com/1", text="alpha"),
                _for("https://b.example.org/2", text="beta"),
                _for("https://c.example.net/3", text="gamma")]
    fresh = veracity.veracity(agreeing)
    stale = veracity.veracity(agreeing, age=400.0, half_life=30.0)
    assert 0.0 < stale.tag < fresh.tag
    assert stale.tag > 0.0, "decay must approach zero, never cross it"


def test_certainty_is_unreachable_from_the_open_web():
    """THE STANDING LAW, MADE ARITHMETIC.

    Intention: outside evidence informs, it never proves. No quantity of
    agreement from any number of sources of any standing may produce a tag in
    the band reserved for executable tests, proofs, and what Andrew states
    himself. This test is the law; the caps are its implementation.
    """
    # Each voice must genuinely be its own — the first draft of this test used
    # fifty near-identical sentences and the clustering correctly called them
    # ONE voice, which is the file doing its job on its own test.
    overwhelming = [_for(f"https://source{n}.example{n}.com/x", strength=1.0,
                         prior=veracity.MAX_PRIOR, text=_distinct(n))
                    for n in range(50)]
    result = veracity.veracity(overwhelming)
    assert result.clusters == 50
    assert result.tag <= veracity.POSITIVE_CAP
    assert result.tag < 0.9

    refuting = [_against(f"https://source{n}.example{n}.com/x", strength=1.0,
                         prior=veracity.MAX_PRIOR, text=_distinct(n + 500))
                for n in range(50)]
    assert veracity.veracity(refuting).tag >= veracity.NEGATIVE_CAP
    # Refutation earns more magnitude than confirmation, because it is the
    # measurably easier judgement to make.
    assert abs(veracity.NEGATIVE_CAP) > veracity.POSITIVE_CAP


def test_no_evidence_and_balanced_evidence_are_different_records():
    """Intention: the reason two numbers are stored instead of one. Both of
    these have a direction near zero, and treating them the same is how a
    system stops being able to say "I do not know"."""
    silence = veracity.veracity([])
    assert silence.mass == 0.0 and silence.tag == 0.0
    assert "nothing was found" in silence.why

    balanced = veracity.veracity([
        _for("https://a.example.com/1", text="alpha holds"),
        _against("https://b.example.org/2", text="beta does not hold"),
    ])
    assert balanced.mass > 0.5, "evidence was found, even though it cancels"
    assert balanced.contested is True
    assert silence.mass != balanced.mass


def test_a_negative_tag_is_never_a_negative_gradient():
    """Intention: the commonest confusion in every measured verification
    pipeline is between "refuted" and "not enough evidence", and a single
    scalar puts them next to each other. Anything leaning refuted goes to a
    person rather than into the optimizer."""
    refuted = veracity.veracity([
        _against("https://a.example.com/1", text="alpha refutes it plainly"),
        _against("https://b.example.org/2", text="beta could not reproduce anything"),
        _against("https://c.example.net/3", text="gamma withdrew the original claim"),
    ])
    assert refuted.tag < -0.3
    assert veracity.may_train_on(refuted) is False

    supported = veracity.veracity([
        _for("https://a.example.com/1", text="alpha confirms it plainly"),
        _for("https://b.example.org/2", text="beta reproduced the result"),
        _for("https://c.example.net/3", text="gamma reports the same finding"),
    ])
    assert veracity.may_train_on(supported) is True


def test_an_unrated_source_is_not_a_punished_source():
    """Intention: trust and popularity were measured to be almost orthogonal,
    and accurate tail sources are common. An unknown source starts in the
    middle; a reputation may shade the evidence and may never be the evidence.
    """
    unrated = veracity.Evidence(source="https://someone.example.com/x", stance=1,
                                text="a finding stated once")
    assert unrated.prior == veracity.UNRATED_PRIOR
    assert veracity.veracity([unrated]).tag > 0.0
    # A perfect reputation cannot lift one voice past what one voice can earn.
    rated = veracity.Evidence(source="https://known.example.org/x", stance=1,
                              prior=veracity.MAX_PRIOR, text="the same finding, differently worded")
    assert veracity.veracity([rated]).tag < veracity.POSITIVE_CAP
