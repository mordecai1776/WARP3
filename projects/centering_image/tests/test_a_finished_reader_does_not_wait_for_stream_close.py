# WARP2/projects/centering_image/tests/test_a_finished_reader_does_not_wait_for_stream_close.py
#
#  Pathway   : WARP2/projects/centering_image/tests/test_a_finished_reader_does_not_wait_for_stream_close.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : projects/centering_image/reader_call.py (ask); stdlib json, pytest.
#  Description: a completed model reply returns without waiting for the HTTP stream to close.
#  User intention: Andrew's model-call direction: keep running answers alive and check whether the model has finished.
"""The explicit terminal model message ends a reply; socket closure is not another piece of the answer."""
import json

import pytest

from projects.centering_image import reader_call


class _OpenStream:
    """Intention: a service sends a complete reply and leaves the connection open afterwards."""

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def __init__(self, reason):
        self.reason = reason

    def __iter__(self):
        yield b'\n'
        yield json.dumps({'message': {'content': 'done is a word; '}, 'done': False}).encode()
        yield json.dumps({'message': {'content': 'the answer'}, 'done': True, 'done_reason': self.reason,
                          'model': 'reader', 'total_duration': 123, 'logprobs': [{'token': 'answer'}]}).encode()
        raise AssertionError('read beyond the terminal model message')


@pytest.mark.parametrize('reason', ['stop', 'length'])
def test_a_terminal_message_returns_its_whole_answer_without_another_read(monkeypatch, reason):
    """Intention: terminal text/chances/reason survive; ordinary text and nonterminal pieces do not end the reply."""
    waits = []

    def service(request, timeout):
        waits.append(timeout)
        assert json.loads(request.data)['stream'] is True
        return _OpenStream(reason)

    monkeypatch.setattr(reader_call.urllib.request, 'urlopen', service)
    answer = reader_call.ask('http://localhost:11434', {'model': 'reader'}, None)
    assert answer == {'content': 'done is a word; the answer', 'logprobs': [{'token': 'answer'}],
                      'done_reason': reason, 'model': 'reader', 'total_duration': 123}
    assert waits == [None]
