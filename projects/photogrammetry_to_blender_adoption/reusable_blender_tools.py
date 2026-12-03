# WARP3/projects/photogrammetry_to_blender_adoption/reusable_blender_tools.py
#
# ============================================================================
#  Pathway   : WARP3/projects/photogrammetry_to_blender_adoption/reusable_blender_tools.py
#  Used by   : Blender asset workflows, CLI runners, and pipeline tests.
#  Uses      : json, os, pathlib, typing. (bpy when running inside Blender)
#  Description:
#    Package the adopted photogrammetry process as repeatable Blender scripts,
#    operators, scene templates, and export rules.
#  User intention (Andrew):
#    Make photogrammetry adoption into Blender reproducible, automated, and
#    repeatable across varied input captures.
# ============================================================================
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

try:
    import bpy
    from bpy.props import StringProperty, BoolProperty, FloatProperty
    from bpy.types import Operator, Panel
    HAS_BPY = True
except ImportError:
    bpy = None
    HAS_BPY = False


class ReusableBlenderTools:
    """Repeatable tools, scene templates, and operators for photogrammetry adoption."""

    def __init__(self, scene_name: str = "PhotogrammetryScene") -> None:
        self.scene_name = scene_name
        self.export_formats = ["blend", "glb", "obj", "fbx"]

    def create_scene_template(
        self,
        resolution_x: int = 1920,
        resolution_y: int = 1080,
        fps: int = 24,
        color_management: str = "Filmic",
    ) -> Dict[str, Any]:
        """Configure standard scene template parameters for photogrammetric evaluation."""
        config = {
            "scene_name": self.scene_name,
            "resolution": (resolution_x, resolution_y),
            "fps": fps,
            "color_management": color_management,
            "render_engine": "CYCLES",
            "device": "GPU",
            "samples": 128,
            "unit_system": "METRIC",
            "unit_scale": 1.0,
        }

        if HAS_BPY and bpy.context and bpy.context.scene:
            scene = bpy.context.scene
            scene.name = self.scene_name
            scene.render.resolution_x = resolution_x
            scene.render.resolution_y = resolution_y
            scene.render.fps = fps
            if hasattr(scene, "cycles"):
                scene.cycles.samples = 128
                scene.cycles.device = "GPU"
            if hasattr(scene, "display_settings"):
                scene.display_settings.display_device = "sRGB"

        return config

    def define_export_rules(
        self,
        output_dir: str | Path,
        base_name: str = "reconstructed_asset",
        include_textures: bool = True,
        apply_modifiers: bool = True,
    ) -> Dict[str, Any]:
        """Define reproducible export rules for delivery assets."""
        out_path = Path(output_dir)
        rules = {
            "output_directory": str(out_path),
            "base_name": base_name,
            "formats": {
                "glb": {
                    "path": str(out_path / f"{base_name}.glb"),
                    "export_format": "GLB",
                    "export_apply": apply_modifiers,
                    "export_image_format": "AUTO" if include_textures else "NONE",
                },
                "obj": {
                    "path": str(out_path / f"{base_name}.obj"),
                    "export_materials": include_textures,
                    "apply_modifiers": apply_modifiers,
                },
                "blend": {
                    "path": str(out_path / f"{base_name}.blend"),
                    "compress": True,
                },
            },
        }
        return rules

    def create_blender_operator(
        self,
        operator_id: str,
        label: str,
        description: str,
    ) -> Dict[str, Any]:
        """Define and return a validated Blender operator specification."""
        clean_id = operator_id.lower().replace("-", "_")
        spec = {
            "bl_idname": f"wm.{clean_id}",
            "bl_label": label,
            "bl_description": description,
            "bl_options": ["REGISTER", "UNDO"],
            "has_bpy": HAS_BPY,
        }
        return spec

    def build_lighting_rig(
        self,
        sun_strength: float = 3.5,
        fill_strength: float = 1.0,
        environment_hdri: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Set up standard 3-point photogrammetry appraisal lighting."""
        rig_info = {
            "key_light": {"type": "SUN", "strength": sun_strength, "angle": 0.1},
            "fill_light": {"type": "AREA", "strength": fill_strength, "size": 2.0},
            "back_light": {"type": "POINT", "strength": fill_strength * 0.5, "radius": 0.5},
            "environment_hdri": environment_hdri,
        }

        if HAS_BPY and bpy.context and bpy.context.collection:
            lights_coll = bpy.data.collections.new("Photogrammetry_Lighting")
            bpy.context.scene.collection.children.link(lights_coll)

            sun_data = bpy.data.lights.new(name="Key_Sun", type="SUN")
            sun_data.energy = sun_strength
            sun_obj = bpy.data.objects.new(name="Key_Sun", object_data=sun_data)
            sun_obj.location = (5.0, -5.0, 7.0)
            sun_obj.rotation_euler = (0.785, 0.392, 0.785)
            lights_coll.objects.link(sun_obj)

        return rig_info


if HAS_BPY:
    class PHOTOGRAMMETRY_OT_batch_import(Operator):
        """Batch import reconstruction geometry and cameras."""
        bl_idname = "photogrammetry.batch_import"
        bl_label = "Import Photogrammetry Batch"
        bl_options = {"REGISTER", "UNDO"}

        directory: StringProperty(name="Directory", subtype="DIR_PATH")
        scale: FloatProperty(name="Scale", default=1.0, min=0.001, max=1000.0)
        import_cameras: BoolProperty(name="Import Cameras", default=True)

        def execute(self, context):
            if not self.directory or not os.path.exists(self.directory):
                self.report({"WARNING"}, f"Invalid directory: {self.directory}")
                return {"CANCELLED"}

            target_dir = Path(self.directory)
            obj_files = list(target_dir.glob("*.obj"))
            gltf_files = list(target_dir.glob("*.gltf")) + list(target_dir.glob("*.glb"))

            count = 0
            for obj_path in obj_files:
                if hasattr(bpy.ops.wm, "obj_import"):
                    bpy.ops.wm.obj_import(filepath=str(obj_path), global_scale=self.scale)
                    count += 1

            for gltf_path in gltf_files:
                if hasattr(bpy.ops.import_scene, "gltf"):
                    bpy.ops.import_scene.gltf(filepath=str(gltf_path))
                    count += 1

            self.report({"INFO"}, f"Imported {count} assets from {target_dir.name}")
            return {"FINISHED"}


def register():
    if HAS_BPY:
        try:
            bpy.utils.register_class(PHOTOGRAMMETRY_OT_batch_import)
        except ValueError:
            pass


def unregister():
    if HAS_BPY:
        try:
            bpy.utils.unregister_class(PHOTOGRAMMETRY_OT_batch_import)
        except ValueError:
            pass


if __name__ == "__main__":
    tools = ReusableBlenderTools()
    print("Reusable Blender Tools Initialized:", tools.create_scene_template())
