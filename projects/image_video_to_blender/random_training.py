# WARP2/projects/image_video_to_blender/random_training.py
#
# ============================================================================
#  Pathway   : WARP2/projects/image_video_to_blender/random_training.py
#  Used by   : warp2/work/side/blender.py (BlenderStep, one turn at a time),
#              warp2/refine/wants.py (`wanted` — what it looks for online),
#              projects/photogrammetry_to_blender_adoption/random_materials.py
#              (the same turn, asked about finishes instead of shapes).
#  Uses      : random_scene.py (RandomScene), batch_pace.py (BatchPace — batch
#              size and Blender's wait, learned), blender_training_bridge.py
#              (BlenderTrainingBridge.render_scenes), eye_model.py (BlenderEye);
#              stdlib json, pathlib, time.
#  Description:
#    One turn of random training for this project's model, the Eye: a batch
#    of random scenes is rendered by Blender, the Eye is asked what each is,
#    then taught what each really is — its shape, its colour and its finish.
#    How often it was already right is written down each turn, so whether it
#    is learning is a number anyone can read. The batch is as big as the
#    turn's time allows, measured from what the last batch cost.
#  User intention (Andrew):
#    2026-09-24: the Eye "should be in the 2 blender projects as a model and
#    those should be doing random training."
# ============================================================================
from __future__ import annotations

import json
import time
from pathlib import Path

try:
    from projects.image_video_to_blender.batch_pace import BatchPace
    from projects.image_video_to_blender.blender_training_bridge import BlenderTrainingBridge, PRIMITIVES
    from projects.image_video_to_blender.eye_model import BlenderEye
    from projects.image_video_to_blender.random_scene import COLOURS, RandomScene
except ImportError:
    from image_video_to_blender.batch_pace import BatchPace
    from image_video_to_blender.blender_training_bridge import BlenderTrainingBridge, PRIMITIVES
    from image_video_to_blender.eye_model import BlenderEye
    from image_video_to_blender.random_scene import COLOURS, RandomScene


class RandomTraining:
    """Random scenes, rendered and taught to the Eye, one turn at a time."""

    # Intention: what this project asks the Eye about — shape and colour. The
    # photogrammetry project asks about finish (random_materials.py).
    name = "image_video_to_blender"
    questions = (("shape", sorted(PRIMITIVES)),
                 ("colour", [f"{c} colour" for c in sorted(COLOURS)]))
    # Intention: WHAT THIS PROJECT LOOKS FOR ONLINE (Andrew, 2026-09-24:
    # "those projects should also look for datasets and be able to make their
    # own like elsewhere"). Read by warp2/refine/wants.py, so the dataset
    # system searches for them the same way it searches for everything else.
    wanted = ("3d object renders", "multi view 3d objects", "photogrammetry images",
              "image to 3d reconstruction", "4d spatio temporal meshes", "3d motion sequences")

    def __init__(self, state_dir) -> None:
        self.state = Path(state_dir)
        # Intention: THE PROJECT'S OWN DATASET lives where the dataset system
        # reads local datasets (warp2/refine/sources.py `local`), so what it
        # makes is refined, weighed and crossed with everything else.
        self.renders = self.state / "datasets" / "local" / "blender" / self.name
        self.made = self.state / "datasets" / "local" / f"blender_{self.name}.jsonl"
        self.log = self.state / "visual_learning" / "blender_random.jsonl"

    def answer(self, scene, question: str) -> str:
        """Intention: the true answer to a question about a scene, from what the scene was made of."""
        return {"shape": scene.shape, "colour": f"{scene.colour} colour",
                "finish": f"{scene.finish} finish"}[question]

    def how_many(self, seconds: float) -> int:
        """How many scenes fit in this turn's time.

        Intention: MEASURED AND SMOOTH (batch_pace.py). What one scene cost
        last turn divides the time there is, but the batch at most doubles
        the last finished one and halves after a turn that ran out of time;
        with nothing measured yet it is a small batch, so the first turn
        finds out the cost cheaply.
        """
        return BatchPace(self.log, self.name).size(seconds)

    def turn(self, seconds: float, wait: float, seed: int) -> dict:
        """Render, ask, teach, save, and write the turn down.

        Intention: `seconds` is the time this turn has, which sets how many
        scenes are made; Blender's own wait is learned from past renders
        (batch_pace.py, RFC 6298), and `wait` — the caller's learned wait —
        is only used before anything has been measured.
        """
        self.renders.mkdir(parents=True, exist_ok=True)
        pace = BatchPace(self.log, self.name)
        scenes = RandomScene(seed).batch(self.renders, pace.size(seconds))
        began = time.monotonic()
        made = BlenderTrainingBridge(output_dir=self.renders, state_dir=self.state).render_scenes(
            scenes, seconds=pace.wait(len(scenes), unmeasured=float(wait)))
        rendered = made["rendered"]
        render_seconds = time.monotonic() - began
        if not rendered:
            said = {"project": self.name, "rendered": 0, "of": len(scenes),
                    "why": made.get("why", ""), "timed_out": bool(made.get("timed_out"))}
            # Intention: a turn that ran out of time is written down too, so
            # the next one asks for less and waits longer (batch_pace.py).
            if said["timed_out"]:
                self._write_down({"project": self.name, "when": time.strftime("%Y-%m-%dT%H:%M:%S"),
                                  "seed": int(seed), "rendered": 0, "of": len(scenes),
                                  "timed_out": True, "seconds": round(render_seconds, 1)})
            return said
        eye = BlenderEye(self.state)
        right = {question: 0 for question, _ in self.questions}
        still_to_learn = []
        # Intention (BUILD_LOG 932): THE TURN ENDS WHEN ITS TIME DOES. Teaching
        # one scene grew to ~10 min as the Eye grew, so 8 scenes ran 76 min
        # past a 600 s turn, and a restart cut it before the one save at the
        # end: all of it lost, and no row written, so the next turn was sized
        # from stale costs. Now at least one scene is taught, then no new
        # scene is started once the turn's time is spent; the ones not taught
        # are kept in the dataset (still to learn), and the Eye is saved.
        taught = []
        for scene in rendered:
            if taught and time.monotonic() - began >= float(seconds):
                still_to_learn.append(scene)
                continue
            taught.append(scene)
            missed = False
            for question, names in self.questions:
                truth = self.answer(scene, question)
                if eye.guess(scene.path, names) == truth:
                    right[question] += 1
                else:
                    missed = True
                eye.teach(scene.path, truth)
            if missed:
                still_to_learn.append(scene)
        eye.save()
        self._keep(still_to_learn, seed)
        spent = time.monotonic() - began
        row = {"project": self.name, "when": time.strftime("%Y-%m-%dT%H:%M:%S"), "seed": int(seed),
               "rendered": len(rendered), "of": len(scenes), "taught": len(taught),
               "right_before": {q: round(n / len(taught), 3) for q, n in right.items()},
               "seconds": round(spent, 1), "seconds_each": round(spent / len(taught), 4),
               "render_each": round(render_seconds / len(scenes), 4)}
        self._write_down(row)
        # Intention: A PICTURE THE EYE ALREADY KNEW IS LET GO; one it got
        # wrong is kept in the project's own dataset. So the dataset holds
        # what is still worth learning, and it shrinks by itself as the Eye
        # gets better instead of piling up.
        kept = {s.path for s in still_to_learn}
        for scene in rendered:
            if scene.path not in kept:
                Path(scene.path).unlink(missing_ok=True)
        row["kept_in_dataset"] = len(kept)
        return row

    def _write_down(self, row: dict) -> None:
        """Intention: one turn's row appended to the log the pace is learned from."""
        self.log.parent.mkdir(parents=True, exist_ok=True)
        with self.log.open("a", encoding="utf-8") as out:
            out.write(json.dumps(row) + "\n")

    def _keep(self, scenes: list, seed: int) -> None:
        """Intention: each scene the Eye got wrong, as a dataset row — the picture and every true thing about it."""
        if not scenes:
            return
        self.made.parent.mkdir(parents=True, exist_ok=True)
        with self.made.open("a", encoding="utf-8") as out:
            for scene in scenes:
                out.write(json.dumps({
                    "question": "what is in this picture",
                    "answer": f"a {scene.colour} {scene.finish} {scene.shape}",
                    "image": {"src": scene.path},
                    "shape": scene.shape, "colour": scene.colour, "finish": scene.finish,
                    "made_by": f"blender random training ({self.name}), seed {int(seed)}"}) + "\n")
