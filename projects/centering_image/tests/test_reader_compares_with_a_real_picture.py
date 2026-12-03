# WARP3/projects/centering_image/tests/test_reader_compares_with_a_real_picture.py
#
# ============================================================================
#  Pathway   : WARP3/projects/centering_image/tests/test_reader_compares_with_a_real_picture.py
#  Used by   : pytest (the centering_image test run).
#  Uses      : projects/centering_image/readers.py (OllamaReader, combine),
#              projects/centering_image/yes_chance.py.
#  Description:
#    Given a real picture of the subject, a reader is also asked whether the
#    made picture shows the same kind of thing — both pictures side by side —
#    and a "no" there counts as the reader saying the subject is not there.
#  User intention (Andrew, 2026-10-09): "ok lets get it done" — fix 3.3 of
#    claude/warp2_fix_plan_2026_10_09.md. Method: MLLM judges agree with
#    people far better on comparisons than on lone scores (Chen et al. 2024,
#    MLLM-as-a-Judge, arXiv 2402.04788).
# ============================================================================
import io
import json
import tempfile
from pathlib import Path
from unittest import mock

from PIL import Image

from readers import OllamaReader, combine


def _picture(name, colour) -> str:
    """Intention: a small picture on disk."""
    path = Path(tempfile.mkdtemp()) / name
    Image.new('RGB', (16, 16), color=colour).save(path)
    return str(path)


def _service(compare_answer):
    """Intention: a model service that says yes alone, and `compare_answer` when shown two pictures."""
    sent = []

    def reply(request, timeout=None):
        body = json.loads(request.data)
        sent.append(body)
        message = body['messages'][0]
        content = compare_answer if len(message.get('images') or []) == 2 else (
            'Yes' if 'yes or no' in message['content'] else '{"observation": "a cat", "score": 0.9}')
        piece = {'message': {'content': content}, 'done': True, 'done_reason': 'stop'}
        return io.BytesIO((json.dumps(piece) + '\n').encode())
    return reply, sent


def test_a_reader_shown_a_real_picture_is_asked_to_compare(monkeypatch):
    """Intention: the comparison is asked with both pictures, and its answer is kept."""
    monkeypatch.setattr(OllamaReader, '_rooms', {})
    reply, sent = _service('No')
    tag = {'name': 'cat', 'data': {'reference': _picture('real.png', (10, 10, 10))}}
    with mock.patch('urllib.request.urlopen', side_effect=reply):
        got = OllamaReader('qwen-vision:9b').read(_picture('made.png', (200, 100, 50)), tag)
    assert any(len(b['messages'][0].get('images') or []) == 2 for b in sent)
    assert got['reference_answer'] == 'no'
    assert combine([got], 1, subject='cat')['absent']


def test_no_real_picture_means_no_comparison(monkeypatch):
    """Intention: with nothing real to compare against, the reader is asked as before."""
    monkeypatch.setattr(OllamaReader, '_rooms', {})
    reply, sent = _service('No')
    with mock.patch('urllib.request.urlopen', side_effect=reply):
        got = OllamaReader('qwen-vision:9b').read(_picture('made.png', (200, 100, 50)), 'cat')
    assert all(len(b['messages'][0].get('images') or []) == 1 for b in sent)
    assert got.get('reference_answer', '') == '' and not combine([got], 1, subject='cat')['absent']
