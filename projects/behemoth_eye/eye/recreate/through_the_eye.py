# WARP3/projects/behemoth_eye/eye/recreate/through_the_eye.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/recreate/through_the_eye.py
#  Used by   : eye/tools/recreate_through_the_eye.py; recreate/tests.
#  Uses      : eye/eye.py (Eye: see, teach_order - the heads, adapters, concept pairs with their activation nodes,
#              the master, the master's order), eye/painter.py (Painter - the Eye's draw action pair, asked by the
#              master's answer), eye/heads (Metadata), recreate/simpler.py (stages_of); numpy; (stdlib) time.
#  Description:
#    RECREATING A PICTURE THROUGH THE EYE ITSELF (the first trainer in this folder ran beside the Eye and used
#    none of its set up - Andrew, 2026-11-26 16:09: "that tells us fucking nothing"). One lesson on one picture:
#      1. the Eye SEES the picture - heads, adapters, concept pairs woken by their own nodes, the master, the
#         master's order on the action side; looks no concept explains go to the Eye's own hidden finder;
#      2. the Eye's draw pair DRAWS from the master's answer alone;
#      3. the drawing is taken from the picture: the DIFFERENCE, in whole grey steps - kept, so drawing plus
#         difference is the picture exactly;
#      4. the Eye SEES the difference as a picture of its own: what the drawing got wrong is what the Eye does not
#         hold yet, and what of it comes back across pictures becomes hidden concept pairs, by the Eye's own rule;
#      5. the draw pair is TAUGHT the picture from that master's answer, and the master's order is taught the
#         concepts that fired.
#    Pictures are learned simplest first (recreate/simpler.py): each size, pass after pass, while the drawings
#    get nearer or new hidden concepts are found; then twice as fine.
#    (BUILD_LOG 2291) EVERY LESSON IS A TURN OF THE EYE. Outside a turn nothing in the Eye is limited (eye.within):
#    measured 2026-11-26, the second picture's "see the difference" sat for minutes in a hidden pair's learning,
#    which only ends at the turn's end or when it stops getting better. When a time to stop by is given, each
#    lesson's turn is its even share of the time left in the pass, so a pass always ends; a lesson cut short by
#    its turn keeps what it learned and is counted as not finished.
#  User intention (Andrew, 2026-11-26 15:31-15:33): "training where it recreates a exact image ... a way to get all
#    of the smaller concepts in the image that we have not labeled yet"; "simpler and simpler images learned on
#    until it has all concepts in the images and then get more complex from there".
# ============================================================================
"""Recreating a picture through the Eye: see, draw from the master, keep the difference, see the difference, teach."""
from __future__ import annotations

import time

import numpy as np

from ..heads import Metadata
from ..painter import Painter
from ..turn_clock import OutOfTurn
from .simpler import stages_of


def difference_picture(difference: np.ndarray) -> np.ndarray:
    """Intention: a difference (-255..255) as a picture the Eye can look at - nothing wrong is middle grey."""
    return np.clip(np.rint(difference / 2.0 + 127.5), 0, 255).astype(np.uint8)


class EyeRecreation:
    """Intention: lessons of recreating, on one Eye and its draw pair."""

    def __init__(self, eye, painter: Painter | None = None, say=print) -> None:
        """Intention: the Eye that sees, its draw pair (a new one when none is given), where lines are said."""
        self.eye, self.say = eye, say
        self.painter = painter if painter is not None else Painter(device=getattr(eye, "device", "") or "")

    def draw(self, name: str, picture: np.ndarray, master) -> np.ndarray:
        """Intention: the draw pair's drawing from this master's answer, as grey steps the picture's size."""
        _, high, wide = picture.shape
        drawn = self.painter.paint(name, high, wide, seed=0, conditioning=master.detach().cpu().numpy())
        return np.clip(np.rint(drawn.transpose(2, 0, 1) * 255.0), 0, 255).astype(np.uint8)

    def lesson(self, name: str, picture: np.ndarray, teach: bool = True) -> dict:
        """Intention: one picture through the five steps of the file's description; what happened, in plain data."""
        picture = np.asarray(picture, dtype=np.uint8)
        seen = self.eye.see(self.eye.heads.take("picture", picture, Metadata("picture")), quiet=not teach)
        drawing = self.draw(name, picture, seen.master)
        difference = picture.astype(np.int16) - drawing.astype(np.int16)
        if not np.array_equal((drawing.astype(np.int16) + difference).astype(np.uint8), picture):
            raise ValueError(f"{name} did not come back exactly")
        fired = list(dict.fromkeys(n for c in seen.cycles for n in c.get("fired", [])))
        said = {"picture": str(name), "fired": fired, "made": list(seen.made), "action_order": list(seen.action_order),
                "left": float(np.abs(difference).mean()), "made_from_difference": [], "order_taught": 0}
        if teach:
            wrong = self.eye.see(self.eye.heads.take("picture", difference_picture(difference), Metadata("picture")))
            said["made_from_difference"] = list(wrong.made)
            self.painter.learn(str(name), picture.astype(np.float64) / 255.0,
                               conditioning=seen.master.detach().cpu().numpy())
            said["order_taught"] = self.eye.teach_order(seen.master, [n for n in fired if n in self.eye.concepts.pairs])
        return said

    def run(self, pictures: dict, until: float = 0.0, stages: int = 0) -> list:
        """Intention: the curriculum - every picture at its smallest, pass after pass while the drawings get nearer
        or new hidden concepts are found, then twice as fine; `until` a time to stop by (0: none), `stages` how
        many stages to go (0: all). One line said for each pass. Gives every pass."""
        staged = {name: stages_of(picture) for name, picture in pictures.items()}
        deepest = max(len(v) for v in staged.values())
        out = []
        for stage in range(min(deepest, int(stages)) if stages else deepest):
            versions = {name: v[min(stage, len(v) - 1)] for name, v in staged.items()}
            size = max(v.shape[1:] for v in versions.values())
            before, number = None, 0
            while True:
                lessons, cut = [], 0
                for at, name in enumerate(versions):
                    share = (until - time.time()) / (len(versions) - at) if until else None
                    if share is not None and share <= 0.0:
                        cut += 1
                        continue
                    try:
                        with self.eye.within(share):
                            lessons.append(self.lesson(f"{name} at stage {stage}", versions[name]))
                    except OutOfTurn:
                        cut += 1
                if not lessons:
                    break
                left = float(np.mean([s["left"] for s in lessons]))
                made = [n for s in lessons for n in s["made"] + s["made_from_difference"]]
                fired = sorted({n for s in lessons for n in s["fired"]})
                orders = [s["action_order"] for s in lessons if s["action_order"]]
                out.append({"stage": stage, "pass": number, "left": left, "made": made, "fired": fired,
                            "orders": orders})
                self.say(f"stage {stage + 1}/{deepest} (up to {size[0]}x{size[1]}) pass {number + 1}: drawing from the "
                         f"master off by {left:.2f} grey steps; {len(made)} new hidden concepts "
                         f"({len(self.eye.concepts.pairs)} concept pairs held); {len(fired)} concepts fired; "
                         f"the master's order placed {sorted({n for o in orders for n in o})}; every picture back exactly"
                         + (f"; {cut} lessons cut short by their turn" if cut else ""))
                number += 1
                done = not made and before is not None and left >= before
                before = left
                if done or (until and time.time() >= until):
                    break
            if until and time.time() >= until:
                self.say(f"stopped for time in stage {stage + 1} of {deepest}; what was learned is kept in the Eye")
                break
        return out
