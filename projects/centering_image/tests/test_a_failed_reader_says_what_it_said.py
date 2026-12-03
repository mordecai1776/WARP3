# WARP3/projects/centering_image/tests/test_a_failed_reader_says_what_it_said.py
#
# ============================================================================
#  Pathway   : WARP3/projects/centering_image/tests/test_a_failed_reader_says_what_it_said.py
#  Used by   : pytest (the centering_image test run, CHECK_FIXES.bat).
#  Uses      : projects/centering_image/readers.py (OllamaReader),
#              tests/test_reader_yes_chance.py (_Service, _picture).
#  Description:
#    A reader that gives no score and no yes or no fails, as before — but its
#    error now quotes what it did say, how many token chances came back and
#    the first token's options, so a reader failing for weeks shows why in
#    the record. The old words stay at the start of the message.
#  User intention (Andrew, defect rule 7): no silent degradation; 2026-10-16
#    focus "get everything in working order" (moondream unusable since 10-06).
# ============================================================================
from unittest import mock

from readers import OllamaReader
from test_reader_yes_chance import _Service, _picture


def test_a_reader_with_no_answer_says_what_it_said():
    """Intention: the error names the reply, so the cause is read, not guessed."""
    OllamaReader._rooms = {}
    service = _Service(answer='The image shows a brown shape', captions=('A brown shape.',))
    with mock.patch('urllib.request.urlopen', side_effect=service):
        try:
            OllamaReader('moondream:latest').read(_picture(), 'cat')
        except ValueError as exc:
            said = str(exc)
        else:
            raise AssertionError('a reader with no score and no yes or no must fail')
    assert said.startswith('Reader gave no score and no yes or no')
    assert 'The image shows a brown shape' in said
    assert '0 token chances' in said


def test_a_reader_that_answers_still_scores():
    """Intention: the change only adds words to a failure; a plain yes is still read."""
    OllamaReader._rooms = {}
    service = _Service(answer='Yes', captions=('A cat.',))
    with mock.patch('urllib.request.urlopen', side_effect=service):
        got = OllamaReader('moondream:latest').read(_picture(), 'cat')
    assert got['score'] == 1.0 and got['answer'] == 'yes'
