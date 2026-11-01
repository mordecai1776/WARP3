# WARP2/projects/centering_image/tests/test_a_verdict_names_its_judge.py
#
# ============================================================================
#  Pathway   : WARP2/projects/centering_image/tests/test_a_verdict_names_its_judge.py
#  Used by   : pytest (the centering_image test run); CHECK_FIXES.bat.
#  Uses      : projects/centering_image/readers.py (OllamaReader, judge_of,
#              combine, model_digest), projects/centering_image/yes_chance.py.
#  Description:
#    Every reader verdict carries its judge: the model name and a short hash
#    of the questions it was asked. A changed question is a changed judge;
#    the panel's evidence lists the judges that sat. Since 2026-10-17 (relay
#    muse-20) a changed request setting or re-pulled weights (digest) is a
#    changed judge too.
#  User intention (Andrew, 2026-10-16 approved direction): reality and
#    history are the judges, read as temperatures - a slope only means
#    something while the judge stays the same (relay muse-16, 2026-10-17).
# ============================================================================
import tempfile
from pathlib import Path

from PIL import Image

import readers
import yes_chance
from readers import OllamaReader, combine, judge_of


def _picture() -> str:
    """Intention: any small picture; the verdict's fields, not the picture, are under test."""
    path = Path(tempfile.mkdtemp()) / 'p.png'
    Image.new('RGB', (16, 16), color=(120, 110, 70)).save(path)
    return str(path)


def _answers(self, body, which):
    """Intention: a stand-in for the model service - "yes" to the question, a caption to the describe ask."""
    said = 'yes' if which == 'yes' else '{"observation": "a cat", "score": 0.9}'
    return {'content': said, 'logprobs': [], 'done_reason': 'stop', 'model': self.name, 'total_duration': 0}


def test_a_reading_names_its_judge(monkeypatch):
    """Intention: the old reader returned no judge; the new one names model and question hash."""
    monkeypatch.setattr(OllamaReader, '_with_room', _answers)
    monkeypatch.setattr(readers, '_tags', lambda endpoint: [])
    read = OllamaReader('llava:7b').read(_picture(), 'cat')
    assert read['judge'] == judge_of('llava:7b', False)
    assert read['judge'].startswith('llava:7b#') and len(read['judge'].split('#')[1]) == 12


def test_a_changed_question_is_a_changed_judge(monkeypatch):
    """Intention: same model, different question - a different judge."""
    before = judge_of('llava:7b', False)
    monkeypatch.setattr(yes_chance, 'question', lambda s: f'Is {s} here? yes or no.')
    assert judge_of('llava:7b', False) != before


def test_the_panel_lists_who_sat():
    """Intention: the evidence names the judges whose verdicts counted, and only those."""
    seen = [{'score': 0.5, 'judge': 'a#1'}, {'score': 0.7, 'judge': 'b#2'},
            {'error': 'down', 'judge': 'c#3'}]
    assert combine(seen, expected=3)['judges'] == ['a#1', 'b#2']


def test_new_weights_are_a_new_judge(monkeypatch):
    """Intention: the same tag pulled again (a new digest) reads as a different judge, and the reading carries it."""
    assert judge_of('llava:7b', False, 'sha256:aaa') != judge_of('llava:7b', False, 'sha256:bbb')
    monkeypatch.setattr(OllamaReader, '_with_room', _answers)
    monkeypatch.setattr(readers, '_tags', lambda endpoint: [{'name': 'llava:7b', 'digest': 'sha256:aaa'}])
    assert OllamaReader('llava:7b').read(_picture(), 'cat')['judge'] == judge_of('llava:7b', False, 'sha256:aaa')


def test_a_changed_setting_is_a_changed_judge(monkeypatch):
    """Intention: same questions, a different request setting (here temperature) - a different judge."""
    before = judge_of('llava:7b', False)
    built = readers._yes_body
    monkeypatch.setattr(readers, '_yes_body', lambda *a: dict(built(*a), options={'temperature': 0.7}))
    assert judge_of('llava:7b', False) != before


def test_the_reader_sends_what_its_judge_hashes(monkeypatch):
    """Intention: the yes request sent is the one built for the judge id, not a copy that can drift."""
    sent = []
    monkeypatch.setattr(OllamaReader, '_with_room', lambda self, body, which: sent.append(body) or _answers(self, body, which))
    monkeypatch.setattr(readers, '_tags', lambda endpoint: [])
    OllamaReader('llava:7b').read(_picture(), 'cat')
    image = sent[0]['messages'][0]['images'][0]
    assert sent[0] == readers._yes_body('llava:7b', False, yes_chance.question('cat'), [image])


def test_the_digest_comes_from_the_service(monkeypatch):
    """Intention: model_digest reads the service's list; an unknown model or a down service gives ''."""
    monkeypatch.setattr(readers, '_tags', lambda endpoint: [{'name': 'llava:7b', 'digest': 'sha256:abc'}])
    assert readers.model_digest('http://x/', 'llava:7b') == 'sha256:abc'
    assert readers.model_digest('http://x', 'other:1b') == ''
