# WARP2/warp2/train/focus.py
# Pathway   : WARP2/warp2/train/focus.py
# Used by   : train/runner.py, work/side/step.py, Eye image integration.
# Uses      : stdlib json/pathlib.
# Description: reversible, live-read human training focus; no model deletion.
# User intention (Andrew, 2026-10-20): pause small/specialist training; Eye images first.
from __future__ import annotations

import json
from pathlib import Path

PAUSED_STEPS = frozenset({
    "learn_code", "learn_logic", "learn_math", "train_chat", "train_wise_men",
    "make_and_play_game", "train_pairs", "train_eye", "try_eye_on_tasks",
    "teach_eye_what_was_made", "practice_what_is_weakest", "test_the_fleet",
    "tend_the_fleet", "refine_datasets", "inflate_training_web", "train_eye_blender",
    # Intention (BUILD_LOG 936): evolve_on_graph is NOT here. Codex 222 added it under the 2026-10-20 Eye-images
    # focus; Andrew asked for the graph self-play himself (2026-10-28, BUILD_LOG 894: "try to add that in too"), and
    # on 2026-10-29: "All of the things that have been done should be training." A step a person wants paused is
    # named in the focus file's "paused_steps" (step_paused), not held here.
})


def policy(state) -> dict:
    """Intention: read at each dispatch so a human pause is reversible without weight edits."""
    if state is None:
        return {}
    path = Path(state) / "control" / "training_focus.json"
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        # A malformed control must not silently resume external training.
        return {"pause_external_training": True, "pause_specialization": True,
                "mode": "eye_images", "reason": f"training focus unreadable: {exc}"}
    return value if isinstance(value, dict) else {"mode": "eye_images", "pause_external_training": True}


def external_paused(state) -> bool:
    """Intention: the single entrypoint for pretrained/specialization training obeys the pause."""
    current = policy(state)
    return bool(current.get("pause_external_training") or current.get("pause_specialization"))


def only_side_steps(state) -> bool:
    """Intention (Andrew, 2026-11-10 21:27, asked whether the warp should run with every other step paused so only the
    steps that build the knowledge graph run: "The first for now"; BUILD_LOG 1505): while the focus file says
    "only_side_steps", a pass of the loop is one side turn and nothing else - no queued work, no phase of the cycle.
    Which side steps run is still the focus file's "paused_steps"."""
    return bool(policy(state).get("only_side_steps"))


def step_paused(state, verb: str) -> bool:
    """Intention: keep image learning and maintenance, pause other training projects.

    Intention (Andrew, 2026-10-26: depth paused while stage 1, the true
    image, is built — "Yeah, that's probably a good idea"; BUILD_LOG 685):
    a step named in the focus file's "paused_steps" is paused too, so a
    pause is set and lifted in the file, without a code change.
    """
    current = policy(state)
    if str(verb) in {str(v) for v in (current.get("paused_steps") or [])}:
        return True
    return current.get("mode") == "eye_images" and str(verb) in PAUSED_STEPS
