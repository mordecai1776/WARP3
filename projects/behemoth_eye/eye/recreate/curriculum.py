# WARP3/projects/behemoth_eye/eye/recreate/curriculum.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/recreate/curriculum.py
#  Used by   : eye/tools/recreate_pictures.py; recreate/tests.
#  Uses      : recreate/recreation.py, recreate/simpler.py; numpy; (stdlib) time.
#  Description:
#    Simplest pictures first. Every picture is taken at its smallest (recreate/simpler.py) and recreated, pass
#    after pass, until a pass finds no new concept - the book then holds every concept that comes back in the
#    pictures at that size. Then the pictures twice as fine, and so on up to whole. Each pass goes through the
#    pictures in a different order, so different pictures follow each other (the finder keeps a group only while
#    it comes back in the picture it sees next). Every recreation is checked exact as it is made. One line is said
#    for each pass. A time to stop by may be given: the stage it stopped in is said, and what was learned is kept.
#    (BUILD_LOG 2283) With a grouping (recreate/grouping.py), each recreated picture's arrangements are learned too;
#    a stage ends on a pass that finds neither a new one-look concept nor a new bigger one.
#  User intention (Andrew, 2026-11-26 15:33): "we need to have simpler and simpler images learned on until it has
#    all concepts in the images and then get more complex from there".
# ============================================================================
"""Recreating pictures simplest first, each size until nothing new is found."""
from __future__ import annotations

import time

import numpy as np

from .recreation import Recreation
from .simpler import stages_of


class Curriculum:
    """Intention: the stages, simplest first, each learned until a pass finds nothing new."""

    def __init__(self, recreation: Recreation, say=print, grouping=None) -> None:
        """Intention: what recreates, where each pass's line is said, and (if given) what finds the bigger
        concepts."""
        self.recreation, self.say, self.grouping = recreation, say, grouping

    def one_pass(self, stage: int, number: int, versions: dict) -> dict:
        """Intention: every picture of the stage recreated once (the order drawn from the pass's number), each
        checked exact; what the pass found."""
        names = list(versions)
        order = np.random.default_rng(number).permutation(len(names)) if number else np.arange(len(names))
        said = {"stage": stage, "pass": number, "made": [], "rows": 0, "explained": 0, "unexplained": 0, "left": [],
                "groups_made": [], "arrangements": 0, "arrangements_held": 0, "accounted": 0.0, "size": 0.0}
        for at in order:
            name = names[int(at)]
            drawn = self.recreation.draw(f"{name} at stage {stage}", versions[name])
            if not np.array_equal(drawn.picture(), versions[name]):
                raise ValueError(f"{name} at stage {stage} did not come back exactly")
            said["made"] += drawn.made
            said["rows"] += drawn.rows
            said["explained"] += drawn.explained
            said["unexplained"] += drawn.unexplained
            said["left"].append(drawn.left())
            if self.grouping is not None:
                grouped = self.grouping.learn(drawn)
                said["groups_made"] += grouped["made"]
                said["arrangements"] += grouped["arrangements"]
                said["arrangements_held"] += grouped["held"]
                said["accounted"] += grouped["accounted"]
                said["size"] += grouped["size"]
        return said

    def run(self, pictures: dict, until: float = 0.0, stages: int = 0) -> list:
        """Intention: the whole curriculum over these pictures ({name: (channels, high, wide) grey steps}); `until`
        a time to stop by (0: none); `stages` how many stages to go, from the simplest (0: all, up to the whole
        pictures). Gives every pass's finding."""
        staged = {name: stages_of(picture) for name, picture in pictures.items()}
        deepest = max(len(v) for v in staged.values())
        out = []
        for stage in range(min(deepest, int(stages)) if stages else deepest):
            versions = {name: v[min(stage, len(v) - 1)] for name, v in staged.items()}
            size = max(v.shape[1:] for v in versions.values())
            number = 0
            while True:
                found = self.one_pass(stage, number, versions)
                out.append(found)
                asked = found["explained"] + found["unexplained"]
                self.say(f"stage {stage + 1}/{deepest} (up to {size[0]}x{size[1]}) pass {number + 1}: "
                         f"{len(found['made'])} new concepts ({len(self.recreation.book)} held); "
                         f"{found['explained']} of {asked} places held by concepts; "
                         f"drawing off by {float(np.mean(found['left'])):.2f} grey steps; every picture back exactly"
                         + (f"; bigger concepts: {len(found['groups_made'])} new ({len(self.grouping.book)} held), "
                            f"{found['arrangements_held']} of {found['arrangements']} arrangements held, giving back "
                            f"{100.0 * found['accounted'] / found['size'] if found['size'] else 0.0:.0f}% of what they show"
                            if self.grouping is not None else ""))
                if not found["made"] and not found["groups_made"]:
                    break
                number += 1
                if until and time.time() >= until:
                    break
            if until and time.time() >= until:
                self.say(f"stopped for time in stage {stage + 1} of {deepest}; what was found is kept")
                break
        return out
