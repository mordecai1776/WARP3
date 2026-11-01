# WARP2/projects/centering_image/tests/test_subject_proposal_waits_on_silence.py
#
# ============================================================================
#  Pathway   : WARP2/projects/centering_image/tests/test_subject_proposal_waits_on_silence.py
#  Used by   : pytest (the centering_image test run).
#  Uses      : projects/centering_image/experiment.py (proposed_subject).
#  Description:
#    Asking a model for a new subject to draw streams the answer and waits
#    only while the model is silent — no flat 30 s — and an answer that ran
#    out of room is asked again with more.
#  User intention (Andrew, 2026-10-09): "ok lets get it done" — fix 3.8 of
#    claude/warp2_fix_plan_2026_10_09.md (check F4: experiment.py:240).
# ============================================================================
import io
import json
from unittest import mock


def _stream(content, reason):
    """Intention: one streamed reply, as the model service sends it."""
    piece = {'message': {'content': content}, 'done': True, 'done_reason': reason}
    return io.BytesIO((json.dumps(piece) + '\n').encode())


def test_the_proposal_streams_waits_on_silence_and_grows_its_room():
    """Intention: a 30 s cap and 80 tokens of room cut a working model off."""
    from experiment import proposed_subject
    sent, waits = [], []
    replies = iter([_stream('{"subject": "a red', 'length'), _stream('{"subject": "A Red Kite"}', 'stop')])

    def service(request, timeout=None):
        sent.append(json.loads(request.data))
        waits.append(timeout)
        return next(replies)

    with mock.patch('urllib.request.urlopen', side_effect=service):
        assert proposed_subject(['cat']) == 'a red kite'
    assert all(body['stream'] is True for body in sent) and waits == [None, None]
    assert sent[1]['options']['num_predict'] == 2 * sent[0]['options']['num_predict']
