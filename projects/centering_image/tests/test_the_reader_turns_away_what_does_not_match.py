# WARP2/projects/centering_image/tests/test_the_reader_turns_away_what_does_not_match.py
# Pathway   : projects/centering_image/tests/test_the_reader_turns_away_what_does_not_match.py
# Used by   : pytest.
# Uses      : readers.test_searched_image.
# Description: The refusing half of the searched-image check. The passing half
#              is covered by test_searched_images_reader_and_tags.py; nothing
#              covered what happens when a reference does NOT match, which is
#              the half that decides what gets trained on.
# User intention (Andrew, 2026-09-08): "The reader also needs to test the
#              searched images". And 2026-09-12: "The reader should check the
#              internet data as well and only give what matches."
#              `test_searched_image` had gone missing from readers.py while
#              three places still imported it, so every search for new
#              reference data raised ImportError before anything was judged.
from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from readers import MATCH_AT, test_searched_image


class Reader:
    """A reader that says what the test tells it to."""
    def __init__(self, name, score=None, observation='', blow_up=''):
        self.name = name
        self.score = score
        self.observation = observation
        self.blow_up = blow_up

    def read(self, image_path, tag):
        if self.blow_up:
            raise RuntimeError(self.blow_up)
        return {'name': self.name, 'score': self.score,
                'observation': self.observation}


class TheReaderTurnsAwayWhatDoesNotMatch(unittest.TestCase):

    def setUp(self):
        self._home = TemporaryDirectory()
        self.image = Path(self._home.name) / 'candidate.png'
        self.image.write_bytes(b'bytes that no reader in this test opens')

    def tearDown(self):
        self._home.cleanup()

    def test_one_reader_saying_no_keeps_it_out(self):
        """Only what matches. One reader saying it is not the subject is
        enough, because a reference is trained on AS IF it were the subject."""
        got = test_searched_image(self.image, {'name': 'a red bicycle'},
                                  readers=[Reader('r1', 0.95, 'a bicycle'),
                                           Reader('r2', 0.10, 'a dog')])
        self.assertFalse(got['passed'])
        self.assertEqual(got['lowest'], 0.10)

    def test_the_bar_is_not_perfection(self):
        """A reference only has to BE of the subject; the generated image has
        to BE what was asked for. Held to 1.0 the way the finished image is,
        almost no real photograph would ever be admitted and the loop would
        search the internet for ever and train on nothing."""
        got = test_searched_image(self.image, {'name': 'a red bicycle'},
                                  readers=[Reader('r1', MATCH_AT, 'a bicycle')])
        self.assertTrue(got['passed'])

    def test_a_reader_that_fell_over_is_evidence_about_the_reader(self):
        """Errors are kept and never counted as a score. A reader that crashed
        has said nothing at all about the image."""
        got = test_searched_image(self.image, {'name': 'a red bicycle'},
                                  readers=[Reader('r1', 0.9, 'a bicycle'),
                                           Reader('r2', blow_up='connection refused')])
        self.assertTrue(got['passed'])
        self.assertEqual(len(got['readers']), 2)
        self.assertTrue(any(one.get('error') for one in got['readers']))

    def test_nobody_able_to_look_is_not_a_pass(self):
        """Silence is not agreement. Admitting a reference no reader could
        judge is exactly the hole this check exists to close."""
        got = test_searched_image(self.image, {'name': 'a red bicycle'},
                                  readers=[Reader('r1', blow_up='no vision model')])
        self.assertFalse(got['passed'])
        self.assertEqual(got['score'], 0.0)
        self.assertIn('no reader', got['said'])

    def test_a_missing_file_is_answered_and_not_raised(self):
        """This runs inside a search over whatever a provider handed back, and
        one bad download must not end the round."""
        got = test_searched_image(Path(self._home.name) / 'gone.png',
                                  {'name': 'a red bicycle'})
        self.assertFalse(got['passed'])
        self.assertIn('no such image', got['said'])

    def test_a_bare_subject_string_is_accepted_as_the_tag(self):
        """visual.py passes {'name': subject} and media.py passes a formed tag.
        Both are the same question and both have to work."""
        got = test_searched_image(self.image, 'a red bicycle',
                                  readers=[Reader('r1', 0.8, 'a bicycle')])
        self.assertTrue(got['passed'])


class TheReaderSWordsOutrankItsNumber(unittest.TestCase):
    """MEASURED ON ANDREW'S LIVE RUN, 2026-09-12.

    A photograph of a stone wall scored 0.8 for the subject 'cat' while the
    same answer's difference read "The primary subject 'cat' is not visibly
    present". A close-up of human skin scored 0.85 saying "the difference lies
    in the absence of" the cat. Both were admitted and trained on as cats. The
    model was scoring how good the picture is, not whether the subject is in
    it, so the number alone cannot be the gate.
    """

    def setUp(self):
        self._home = TemporaryDirectory()
        self.image = Path(self._home.name) / 'candidate.png'
        self.image.write_bytes(b'bytes that no reader in this test opens')

    def tearDown(self):
        self._home.cleanup()

    def _reader(self, score, difference, observation=''):
        class Said:
            name = 'r1'
            def read(self, image_path, tag):
                return {'name': 'r1', 'score': score, 'difference': difference,
                        'observation': observation}
        return Said()

    def test_a_high_score_cannot_admit_what_the_reader_says_is_absent(self):
        got = test_searched_image(self.image, {'name': 'cat'}, readers=[self._reader(
            0.8, "The primary subject 'cat' is not visibly present; the focus "
                 "is on the sign and the architectural wall.")])
        self.assertFalse(got['passed'])
        self.assertIn('not visibly present', got['absent'])

    def test_absence_stated_the_other_way_round_is_caught_too(self):
        got = test_searched_image(self.image, {'name': 'cat'}, readers=[self._reader(
            0.85, "If the requested subject was 'cat', then the difference "
                  "lies in the absence of any feline.")])
        self.assertFalse(got['passed'])

    def test_absence_of_something_else_is_not_a_refusal(self):
        """"absence of background clutter" is praise. A rule that matched the
        phrase alone would throw away good references — the subject's own words
        have to sit in the same sentence."""
        got = test_searched_image(self.image, {'name': 'cat'}, readers=[self._reader(
            0.9, "A clean shot with a welcome absence of background clutter.")])
        self.assertTrue(got['passed'])

    def test_a_real_one_still_passes(self):
        got = test_searched_image(self.image, {'name': 'cat'}, readers=[self._reader(
            0.9, "The primary subject is clearly a feline, but it is a wildcat "
                 "rather than a generic domestic cat.")])
        self.assertTrue(got['passed'])
        self.assertEqual(got['absent'], '')


if __name__ == '__main__':
    unittest.main()
