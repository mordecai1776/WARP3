# WARP2/projects/image_video_to_blender/eye_model.py
#
# ============================================================================
#  Pathway   : WARP2/projects/image_video_to_blender/eye_model.py
#  Used by   : projects/image_video_to_blender/random_training.py,
#              projects/photogrammetry_to_blender_adoption/random_materials.py.
#  Uses      : projects/behemoth_eye/eye/warp_pictures.py (EyePictures — the
#              WARP's one Eye, as a picture model); stdlib pathlib.
#  Description:
#    The Eye as the model of the Blender projects: it is asked what a picture
#    is (which of the names it knows fits best), taught what a picture really
#    is, and saved. There is one Eye for the whole machine — this is that
#    Eye, reached from here, not a copy of it.
#  User intention (Andrew):
#    2026-09-24: the Eye "should be in the 2 blender projects as a model";
#    the point of the Eye is to take over all of the jobs, with the other
#    models as backup.
# ============================================================================
from __future__ import annotations

from pathlib import Path


class BlenderEye:
    """The WARP's one Eye, as the Blender projects use it."""

    def __init__(self, state_dir) -> None:
        """Intention: the one Eye for this state folder, opened once per process."""
        from projects.behemoth_eye.eye.warp_pictures import EyePictures
        self.pictures = EyePictures(Path(state_dir))

    def guess(self, path: str, names: list) -> str:
        """Which of these names the Eye thinks the picture is, or "" when it knows none of them.

        Intention: asked BEFORE it is taught, so what it got right is a
        measure of what it had already learned, not of what it was just told.
        """
        known = [n for n in names if n in self.pictures.eye.concepts.pairs]
        if not known:
            return ""
        taken, _ = self.pictures._picture(path)
        strengths = self.pictures.eye.readings(taken, known)[0]
        return max(known, key=lambda n: strengths.get(n, float("-inf")))

    def teach(self, path: str, name: str) -> None:
        """Intention: the picture taught as what it is — the concept, the painter, and its tensegrity set."""
        self.pictures.train_example({"image_path": str(path), "tag": {"name": name}, "score": 1.0})

    def save(self) -> None:
        """Intention: the Eye written back beside the state, once a turn."""
        self.pictures.warp.save()
