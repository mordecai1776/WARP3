# WARP3/projects/photogrammetry_to_blender_adoption/random_materials.py
#
# ============================================================================
#  Pathway   : WARP3/projects/photogrammetry_to_blender_adoption/random_materials.py
#  Used by   : warp2/work/side/blender.py (BlenderStep, one turn at a time),
#              warp2/refine/wants.py (`wanted` — what it looks for online).
#  Uses      : projects/image_video_to_blender/random_training.py
#              (RandomTraining — random scenes, Blender, the Eye),
#              projects/image_video_to_blender/random_scene.py (FINISHES).
#  Description:
#    This project's random training: the same random Blender scenes, with the
#    Eye asked and taught about how each surface is finished — matte, glossy
#    or metal — which is what adopting materials into Blender is about. The
#    Eye is this project's model, the same one Eye as everywhere else.
#  User intention (Andrew):
#    2026-09-24: the Eye "should be in the 2 blender projects as a model and
#    those should be doing random training."
# ============================================================================
from __future__ import annotations

try:
    from projects.image_video_to_blender.random_scene import FINISHES
    from projects.image_video_to_blender.random_training import RandomTraining
except ImportError:
    from image_video_to_blender.random_scene import FINISHES
    from image_video_to_blender.random_training import RandomTraining


class RandomMaterials(RandomTraining):
    """Random scenes, asked about their surface finish."""

    name = "photogrammetry_to_blender_adoption"
    questions = (("finish", [f"{f} finish" for f in sorted(FINISHES)]),)
    # Intention: what this project looks for online (warp2/refine/wants.py).
    wanted = ("pbr material textures", "material photographs roughness metallic",
              "photogrammetry textures", "surface normal maps")
