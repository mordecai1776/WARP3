# WARP3/projects/behemoth_eye/eye/tools/see_pictures_with_nodes.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tools/see_pictures_with_nodes.py
#  Used by   : by hand (BUILD_LOG 2253 image check).
#  Uses      : eye/__init__.py (Eye), eye/heads/readers.py (PictureReader via eye.heads.readers).
#  Description:
#    A fresh Eye taught one concept on real pictures (the first picture is it, the others are not), then shown each
#    picture: which concepts fired before the master (each cycle), which concepts were woken on the action side
#    after it, and every concept node's answer. Shows the detached activation nodes working on real pictures.
#    (BUILD_LOG 2279): the "say" action is then taught on each picture ("it" on the first, "not it" on the others),
#    which also teaches the master's order (the concepts that fired, then the action); each picture is shown again
#    and the order the master built on the action side is printed.
#  User intention (Andrew, 2026-11-25 18:28): "ok get it done and test it out on a image".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[2]))
sys.path.insert(0, str(HERE.parents[3]))   # projects, for the behemoth_eye package (BUILD_LOG 2288)
sys.path.insert(0, str(HERE.parents[4]))   # WARP3, for warp2 when started from anywhere (BUILD_LOG 2288)

# Intention: this tool's Eye is a new one for looking at, not the warp's. What an Eye captures as it looks is filed
# in the warp's own state and written into its KG unless another folder is named (concept_cycle.py) - found
# 2026-11-26: a tool's Eye sat waiting on the running warp's store. So a folder of its own is named, first.
import os  # noqa: E402
import tempfile  # noqa: E402
os.environ.setdefault("WARP3_RAW_CAPTURE_DIR", tempfile.mkdtemp(prefix="eye_tool_capture_"))

from behemoth_eye.eye import Eye  # noqa: E402


def _pictures(folder: Path) -> list:
    """Intention: the pictures to use, in name order."""
    return sorted(folder.glob("*.png"))


def _small(eye, path):
    """Intention: a picture read and taken in by the picture head, cut to a size a fresh Eye sees quickly."""
    data, meta = eye.heads.readers["picture"].read_file(path)
    step = max(1, max(data.shape[1], data.shape[2]) // 48)
    return eye.heads.take("picture", data[:3, ::step, ::step].copy(), meta)


def main(folder: str, rounds: int) -> None:
    """Intention: teach, then look, and say what fired on each side."""
    paths = _pictures(Path(folder))
    eye = Eye(slots=8, device="cpu")
    name = "pic:" + paths[0].stem
    eye.define(name, "the first picture", "Andrew")
    eye.need_action("say", ["it", "not it"])
    taken = [(p, _small(eye, p)) for p in paths]
    for r in range(rounds):
        for i, (p, t) in enumerate(taken):
            eye.teach(name, t, i == 0)
        print(f"round {r + 1}/{rounds} taught", flush=True)
    for p, t in taken:
        seen = eye.see(t)
        before = [list(c["fired"]) for c in seen.cycles]
        state = seen.first_state
        nodes = eye.activation_nodes.answers(state, eye.concept_activation.own) if state is not None else {}
        _, woke = eye.readings(t)      # the data-only read - the same state the lessons teach on
        print(f"{p.name}: read woke {sorted(woke)}; before master {before}; action side woke {[(u['concept'], round(u['strength'], 3)) for u in seen.concepts_used]}; "
              f"actions {[(s['action'], s['choice']) for s in seen.actions]}; "
              f"node answers {{{', '.join(f'{k}: {v:.3f}' for k, v in nodes.items())}}}", flush=True)
    for r in range(rounds):
        for i, (p, t) in enumerate(taken):
            eye.teach_action("say", eye.see(t, quiet=True), "it" if i == 0 else "not it")
    print("the master's order taught:", eye.master_order.next.seen, "places", flush=True)
    for p, t in taken:
        seen = eye.see(t, quiet=True)
        print(f"{p.name}: before master {[list(c['fired']) for c in seen.cycles]}; "
              f"action side order {seen.action_order}; "
              f"concepts that fired there {[(u['concept'], round(u['strength'], 3)) for u in seen.concepts_used]}; "
              f"actions {[(s['action'], s['choice']) for s in seen.actions]}", flush=True)
    print("action side networks:", {n: a.kind for n, a in eye.actions.pairs.items()},
          "| action nodes:", eye.action_activation.among())
    print("nodes:", len(eye.activation_nodes), "taken:", int(eye.activation_nodes.taken[:len(eye.activation_nodes)].sum()))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else str(HERE.parents[3] / "single_point_of_truth" / "photos"),
         int(sys.argv[2]) if len(sys.argv) > 2 else 20)
