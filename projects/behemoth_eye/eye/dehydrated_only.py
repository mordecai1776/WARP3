# WARP3/projects/behemoth_eye/eye/dehydrated_only.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/dehydrated_only.py
#  Used by   : eye/warp_eye.py (WarpEye - when it opens); eye/tests/test_an_eye_started_again_takes_only_tags.py.
#  Uses      : eye/heads (WEB, Heads.refused), eye/heads/picture_changes_reader.py (PICTURE_CHANGES),
#              eye/heads/sound_changes_reader.py (SOUND_CHANGES), eye/heads/array_changes_reader.py (VIDEO_CHANGES,
#              VOLUME_CHANGES); (stdlib) pathlib.
#  Description:
#    AN EYE THAT TAKES THE DEHYDRATED FORM ONLY. An Eye's folder that carries the mark `dehydrated_only.json`
#    (written when the warp starts its Eye again, warp2/control/eye_reset.py) is an Eye taught from nothing on
#    dehydrated tags. When it opens, its heads are told to refuse every kind of input but two: tags (the web
#    head), and its own record of what it has just done (previous actions - made by the Eye, not given to it).
#    So a picture, a sound, a video or plain text is refused wherever it is offered - at the warp's door and
#    inside the Eye's own picture, sound and video machinery alike. An Eye with no mark (every test's, and any
#    Eye kept from before) is as it was.
#  User intention (Andrew, 2026-12-03 20:16): every concept "not trained on dehydrated forms is useles to the
#    dehydrated form ... any place they are left in will poision the network". (16:45): "IT NEEDS TO RUN IN A
#    DEHYDRATED FOR AND TAKE IN AND GIVE DEHYDRATED FORMS".
# ============================================================================
"""An Eye whose folder is marked dehydrated-only refuses every kind of input but tags and its own actions."""
from __future__ import annotations

from pathlib import Path

MARK = "dehydrated_only.json"
ITS_OWN = "previous actions"   # Intention: what the Eye made itself - its last actions - is not something given to it.


def marked(home) -> bool:
    """Intention: whether this Eye's folder says it takes the dehydrated form only."""
    return home is not None and (Path(home) / MARK).is_file()


def hold(home, heads) -> bool:
    """Intention: a marked Eye's heads told what to refuse - every kind but tags and its own actions; whether it
    was marked."""
    if not marked(home):
        return False
    from .heads import WEB
    from .heads.picture_changes_reader import PICTURE_CHANGES
    from .heads.sound_changes_reader import SOUND_CHANGES
    from .heads.array_changes_reader import VIDEO_CHANGES, VOLUME_CHANGES
    # Intention (BUILD_LOG 2758): a picture's dehydrated form (its changes, checked smaller) is taken too; and a
    # sound's (Andrew 2026-12-08 23:47: dehydration the universal input).
    heads.refused = {kind for kind in heads.readers
                     if kind not in (WEB, ITS_OWN, PICTURE_CHANGES, SOUND_CHANGES, VIDEO_CHANGES, VOLUME_CHANGES)}
    return True
