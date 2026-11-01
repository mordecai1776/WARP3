# WARP2/projects/centering_image/tests/test_reader_cut_off_reply.py
#
# ============================================================================
#  Pathway   : WARP2/projects/centering_image/tests/test_reader_cut_off_reply.py
#  Used by   : pytest (the centering_image test run).
#  Uses      : projects/centering_image/readers.py (OllamaReader, _cut_off_json).
#  Description:
#    A reader's JSON reply that was cut off before the end keeps the score the
#    reader gave. The reply below is the real one from 2026-10-08 that turned
#    a score of 0.0 into a "passed" cat at 1.0.
#  User intention (Andrew, 2026-10-08): "does the pic look like a cat" - it
#    did not, and the reader had said so.
# ============================================================================
import io
import json
import tempfile
from pathlib import Path
from unittest import mock

from PIL import Image

from readers import OllamaReader, _cut_off_json

# Intention: the reply exactly as the reader sent it - cut off inside the
# list of other things it saw, so it is not whole JSON.
CUT_OFF = ('{\n  "observation": "A blurry, textured surface with a grid-like pattern. '
           'No clearly defined object is present.",\n  "score": 0.0,\n  "difference": '
           '"The subject ‘cat’ is not visibly present — the image lacks feline '
           'features such as ears, eyes, whiskers.",\n  "confidence": 0.4,\n  '
           '"detected_concepts": [\n    {\n      "concept": "woven texture",\n      "confidence": 0.7\n    },\n    {\n      "concept": "grid pattern",\n      "confidence": 0.5')


def _reply(content: str):
    """Intention: what the local model service would hand back for this content, fresh for every call.

    (2026-10-09, fix 3.2: a reader now asks twice — yes/no, then describe.)
    """
    return lambda *a, **k: io.BytesIO(json.dumps({'message': {'content': content}}).encode())


def _picture() -> str:
    """Intention: any small picture; the reply, not the picture, is under test."""
    path = Path(tempfile.mkdtemp()) / 'blur.png'
    Image.new('RGB', (16, 16), color=(120, 110, 70)).save(path)
    return str(path)


def test_a_cut_off_reply_keeps_the_readers_own_score():
    """Intention: the reader said 0.0; the cut-off reply must not become 1.0."""
    with mock.patch('urllib.request.urlopen', side_effect=_reply(CUT_OFF)):
        got = OllamaReader('qwen-vision:9b').read(_picture(), 'cat')
    assert got['score'] == 0.0
    assert 'not visibly present' in got['difference']


def test_the_cut_off_parts_are_read_as_written():
    """Intention: the score, what it saw and what was missing come out unchanged."""
    said = _cut_off_json(CUT_OFF)
    assert said['score'] == 0.0 and said['cut_off'] is True
    assert said['observation'].startswith('A blurry')
    assert '‘cat’' in said['difference']


def test_a_reply_with_no_score_gives_nothing():
    """Intention: no score in the reply means none is made up."""
    assert _cut_off_json('{"observation": "a blur') is None
    assert _cut_off_json('a plain caption about a cat') is None
