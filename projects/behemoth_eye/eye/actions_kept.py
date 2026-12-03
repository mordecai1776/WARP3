# WARP3/projects/behemoth_eye/eye/actions_kept.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/actions_kept.py
#  Used by   : eye/warp_eye.py (WarpEye.save_actions, _write_all, and the Eye's opening),
#              eye/tests/test_actions_are_saved_alone.py.
#  Uses      : eye/actions.py (ActionPair), pairs/pop_pair.py (PopPair).
#  Description:
#    The Eye's actions (each action pair and its choices) and the action side's activation layer, kept in their own
#    small file beside the Eye (actions_taught.pt), the way the depth pair is (depth_action.pt). A child that taught
#    the actions writes this file at once, without the whole Eye's save (26-160 s); the whole save writes it too, right
#    after eye.pt, so it is never older than the actions inside eye.pt. When the Eye opens, the file's actions are put
#    over the ones read from eye.pt.
#  User intention (Andrew, 2026-11-22 16:50): "we need to get the action side fixed". Measured 2026-11-23: answers.json
#    showed draw/depth did 0 after 1,070 answers; the depth child taught the actions, then its paced save was held
#    back and never written. Muse 2200: "Save the actions' answers and pairs alone, the way the depth pair is."
# ============================================================================
"""The Eye's actions kept alone."""
from __future__ import annotations

ACTIONS_FILE = "actions_taught.pt"


def actions_kept(eye) -> dict:
    """Intention: what is kept of the action side - each action's choices and pair, and the activation layer."""
    layer = getattr(getattr(eye, "action_activation", None), "pair", None)
    return {"actions": {name: {"choices": list(a.choices), "pair": a.pair.kept(), "kind": a.kind, "place": a.place}
                        for name, a in eye.actions.pairs.items()},
            "action_activation": layer.kept() if layer is not None else None}


def actions_back(eye, kept, device) -> list:
    """Intention: the kept actions put over the Eye's own (they were written later than, or with, eye.pt);
    returns the names put back. Nothing kept, nothing changed."""
    if not isinstance(kept, dict):
        return []
    from ..pairs.pop_pair import PopPair
    from .actions import ActionPair
    back = []
    for name, a in dict(kept.get("actions") or {}).items():
        eye.actions.pairs[name] = ActionPair(name, list(a["choices"]), PopPair.restore(a["pair"], device), None,
                                             str(a.get("kind", "action")), a.get("place"))
        back.append(name)
    layer = kept.get("action_activation")
    if layer is not None and getattr(eye, "action_activation", None) is not None:
        eye.action_activation.pair = PopPair.restore(layer, device)
    return back
