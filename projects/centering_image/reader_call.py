# WARP3/projects/centering_image/reader_call.py
#
# ============================================================================
#  Pathway   : WARP3/projects/centering_image/reader_call.py
#  Used by   : projects/centering_image/readers.py (OllamaReader — every
#              question a vision reader is asked).
#  Uses      : stdlib json, urllib.request.
#  Description:
#    One streamed chat call to the local model service. The answer arrives in
#    pieces, and the wait applies between pieces: a model that is still
#    writing is never cut off, and one that has gone silent is. A done marker
#    finishes the reply without waiting for socket closure. Hands back the
#    whole text, the token chances when the service gives them, and why it
#    stopped ("length" means it ran out of room).
#  User intention (Andrew, 2026-09-24): "model calls must have no time out,
#    just a check that the model is still running." And 2026-10-09: "ok lets
#    get it done" — fix 3.8 of claude/warp2_fix_plan_2026_10_09.md (check F4:
#    a reader got a flat 45 s for its whole answer).
# ============================================================================
from __future__ import annotations

import json
import urllib.request


def ask(endpoint: str, body: dict, silence: float | None) -> dict:
    """Send one chat request and read its streamed answer.

    Intention: `silence` is how long the service may say nothing before the
    call is given up — the socket's own read wait, which every new piece
    resets. None waits as long as the service keeps the connection open.
    """
    sent = dict(body, stream=True)
    request = urllib.request.Request(endpoint.rstrip('/') + '/api/chat', data=json.dumps(sent).encode(),
                                     headers={'Content-Type': 'application/json'})
    said = {'content': '', 'logprobs': [], 'done_reason': '', 'model': body.get('model', ''),
            'total_duration': 0}
    with urllib.request.urlopen(request, timeout=silence) as response:
        for line in response:
            if line.strip():
                piece = json.loads(line)
                _take(said, piece)
                if piece.get('done'):
                    break
    return said


# Intention: one streamed piece folded into the answer so far.
def _take(said: dict, piece: dict) -> None:
    """Add a piece's text and token chances; keep the ending's reason and timing."""
    message = piece.get('message') or {}
    said['content'] += str(message.get('content') or '')
    said['logprobs'].extend(piece.get('logprobs') or [])
    if piece.get('done'):
        said['done_reason'] = str(piece.get('done_reason') or '')
        said['total_duration'] = piece.get('total_duration', 0)
        said['model'] = piece.get('model', said['model'])
