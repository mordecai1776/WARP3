# WARP2/projects/centering_image/tests/test_reader_yes_chance.py
#
# ============================================================================
#  Pathway   : WARP2/projects/centering_image/tests/test_reader_yes_chance.py
#  Used by   : pytest (the centering_image test run).
#  Uses      : projects/centering_image/readers.py (OllamaReader),
#              projects/centering_image/reader_call.py,
#              projects/centering_image/yes_chance.py.
#  Description:
#    A reader's score is its own chance of "yes" to "does this picture show
#    the subject" — not a number written in free text, and never whether the
#    subject's word appears in a caption. Its answer streams, so it is never
#    cut off while still writing, and a reply that ran out of room is asked
#    again with more room, which the reader keeps.
#  User intention (Andrew, 2026-10-09): "ok lets get it done" — fixes 3.2 and
#    3.8 of claude/warp2_fix_plan_2026_10_09.md (checks B3, F4).
# ============================================================================
import io
import json
import math
import tempfile
from pathlib import Path
from unittest import mock

from PIL import Image

import readers
from readers import OllamaReader


def _picture() -> str:
    """Intention: any small picture; the replies, not the picture, are under test."""
    path = Path(tempfile.mkdtemp()) / 'p.png'
    Image.new('RGB', (16, 16), color=(120, 110, 70)).save(path)
    return str(path)


class _Service:
    """Intention: a stand-in model service — answers the yes/no question one way and the describe ask another, streamed."""

    def __init__(self, answer='yes', chances=None, captions=('A cat.',), lengths=()):
        self.answer, self.chances = answer, chances
        self.captions, self.lengths = list(captions), list(lengths)
        self.sent, self.waits = [], []

    def __call__(self, request, timeout=None):
        body = json.loads(request.data)
        self.sent.append(body)
        self.waits.append(timeout)
        if 'yes or no' in body['messages'][0]['content']:
            return self._stream(self.answer, self._logprobs(), 'stop')
        reason = self.lengths.pop(0) if self.lengths else 'stop'
        caption = self.captions.pop(0) if len(self.captions) > 1 else self.captions[0]
        return self._stream(caption, [], reason)

    def _logprobs(self):
        """Intention: token chances as the service gives them, when this test wants them."""
        if not self.chances:
            return []
        top = [{'token': w, 'logprob': math.log(p)} for w, p in self.chances.items()]
        return [{'token': self.answer, 'logprob': top[0]['logprob'], 'top_logprobs': top}]

    @staticmethod
    def _stream(content, logprobs, reason):
        """Intention: the reply in pieces, one JSON line each, as the service streams it."""
        half = len(content) // 2
        lines = [{'message': {'content': content[:half]}, 'logprobs': logprobs, 'done': False},
                 {'message': {'content': content[half:]}, 'done': True, 'done_reason': reason,
                  'total_duration': 2_000_000_000}]
        return io.BytesIO(''.join(json.dumps(x) + '\n' for x in lines).encode())


def _fresh(monkeypatch):
    """Intention: no room remembered from another test."""
    monkeypatch.setattr(OllamaReader, '_rooms', {})


def test_a_caption_that_mentions_the_word_is_not_a_pass(monkeypatch):
    """Intention: check B3 — "Hard to tell if there is a cat" scored 1.0 by word match."""
    _fresh(monkeypatch)
    service = _Service(answer='No', captions=('Hard to tell if there is a cat in this blur.',))
    with mock.patch('urllib.request.urlopen', side_effect=service):
        got = OllamaReader('moondream:latest').read(_picture(), 'cat')
    assert got['score'] == 0.0 and got['answer'] == 'no'


def test_the_score_is_the_readers_chance_of_yes(monkeypatch):
    """Intention: the score is read from the token chances (VQAScore), not written by the reader."""
    _fresh(monkeypatch)
    service = _Service(answer='Yes', chances={'Yes': 0.8, 'No': 0.2},
                       captions=('{"observation": "a cat", "score": 1.0}',))
    with mock.patch('urllib.request.urlopen', side_effect=service):
        got = OllamaReader('qwen-vision:9b').read(_picture(), 'cat')
    assert abs(got['score'] - 0.8) < 1e-6
    assert got['score_kind'] == 'explicit' and 'VQAScore' in got['basis']
    assert service.sent[0]['logprobs'] is True


def test_a_reply_out_of_room_is_asked_again_with_more_and_the_room_is_kept(monkeypatch):
    """Intention: check F4 — a 350-token limit cut replies off; the room grows and is remembered."""
    _fresh(monkeypatch)
    whole = '{"observation": "a cat", "score": 0.9, "difference": "none"}'
    service = _Service(answer='Yes', captions=('{"observation": "a c', whole), lengths=('length',))
    with mock.patch('urllib.request.urlopen', side_effect=service):
        OllamaReader('qwen-vision:9b').read(_picture(), 'cat')
        described = [b for b in service.sent if 'yes or no' not in b['messages'][0]['content']]
        first, again = described[0]['options']['num_predict'], described[1]['options']['num_predict']
        assert again == 2 * first
        OllamaReader('qwen-vision:9b').read(_picture(), 'cat')
    later = [b for b in service.sent if 'yes or no' not in b['messages'][0]['content']][-1]
    assert later['options']['num_predict'] == again


def test_answers_stream_and_wait_only_on_silence(monkeypatch):
    """Intention: no fixed time for a whole answer — the wait is between pieces, none by default."""
    _fresh(monkeypatch)
    service = _Service(answer='Yes', captions=('{"observation": "a cat", "score": 0.9}',))
    with mock.patch('urllib.request.urlopen', side_effect=service):
        OllamaReader('qwen-vision:9b').read(_picture(), 'cat')
    assert all(b['stream'] is True for b in service.sent)
    assert all(w is None for w in service.waits)
