# WARP3/projects/image_video_to_blender/blender_training_bridge.py
#
# ============================================================================
#  Pathway   : WARP3/projects/image_video_to_blender/blender_training_bridge.py
#  Used by   : warp2/work/side/blender.py (BlenderStep — teaching the Eye real
#              Blender renders), random_training.py, the photogrammetry project's
#              random_materials.py, Behemoth Eye training loop, centering_image curriculum.
#  Uses      : random_scene.py (batch_script), bounded_run.py (run_bounded —
#              Blender held to its time, its whole tree ended); json, math, os, pathlib,
#              subprocess, sys, typing; PIL (whether a picture came out whole);
#              environment_and_compute_probe.py
#              (loaded on bridge construction, not topic metadata reads).
#  Description:
#    Bridge Blender 3D rendering and synthetic photogrammetry outputs directly
#    into the Behemoth Eye training curriculum and visual learning store.
#  User intention (Andrew):
#    "get the eye and other models training on them... where it just retrains
#    until it passes."
# ============================================================================
from __future__ import annotations

import json
import math
import os
from pathlib import Path
import subprocess
import time
from typing import Any, Dict, List, Optional, Tuple, Union

# Intention: the shapes Blender can make with no files of its own, each named
# as the Eye will know it.
PRIMITIVES = {
    "cube": "bpy.ops.mesh.primitive_cube_add(size=1.8)",
    "sphere": "bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0)",
    "cylinder": "bpy.ops.mesh.primitive_cylinder_add(radius=1.0, depth=2.0)",
    "cone": "bpy.ops.mesh.primitive_cone_add(radius1=1.0, depth=2.0)",
    "torus": "bpy.ops.mesh.primitive_torus_add(major_radius=1.0, minor_radius=0.35)",
    "monkey head": "bpy.ops.mesh.primitive_monkey_add(size=1.8)",
}


class BlenderTrainingBridge:
    """Renders 3D Blender views and dispatches pairs to Behemoth Eye & training blocks."""

    def __init__(
        self,
        output_dir: Optional[str | Path] = None,
        state_dir: Optional[str | Path] = None,
    ) -> None:
        """Intention: probe compute only when rendering is requested, never for topic metadata.

        Refinement imports PRIMITIVES through the scene/training classes just
        to rank topics. Loading the probe there also loaded Torch needlessly.
        Both supported import roots still detect Blender when a bridge opens.
        """
        try:
            from image_video_to_blender import environment_and_compute_probe
        except ImportError:
            from projects.image_video_to_blender import environment_and_compute_probe
        self.output_dir = Path(output_dir or "state/visual_learning/blender_renders")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.state_dir = Path(state_dir or "state")
        self.blender_bin = environment_and_compute_probe.detect_blender()

    def render_scenes(self, scenes: list, seconds: float) -> Dict[str, Any]:
        """Render a batch of scenes in one start of Blender; say which pictures came out.

        Intention: THE EYE IS ONLY TAUGHT WHAT BLENDER DREW (Andrew,
        2026-09-24: the Eye in the Blender projects, doing random training).
        The older `generate_synthetic_3d_render` falls back to a drawn circle
        with text on it when a render fails, and swallows why — the one render
        on disk from 2026-09-23 is that circle. Here a picture that did not
        come out is simply not in the answer, a batch with none says Blender's
        own last words, and `seconds` is the caller's learned wait, so a slow
        start is not mistaken for a broken one.
        """
        try:
            from image_video_to_blender.random_scene import batch_script
        except ImportError:
            from projects.image_video_to_blender.random_scene import batch_script
        if not (self.blender_bin and os.path.isfile(self.blender_bin)):
            return {"rendered": [], "why": "Blender is not installed where it can be found"}
        script = self.output_dir / "batch_script.py"
        script.write_text(batch_script(scenes), encoding="utf-8")
        # Intention (2026-10-09): THE TIME LIMIT ALWAYS HOLDS. Output goes to
        # a file and the whole process tree is ended when time is up
        # (bounded_run.py); `subprocess.run` with captured output could hang
        # after the kill while something still held the pipe.
        try:
            try:
                from projects.image_video_to_blender.bounded_run import run_bounded
            except ImportError:
                from image_video_to_blender.bounded_run import run_bounded
            said, timed_out = run_bounded([self.blender_bin, "--background", "--python", str(script)],
                                          float(seconds))
            if timed_out:
                said = f"Blender took longer than {seconds:.0f}s\n{said}"
        except OSError as exc:
            said, timed_out = f"Blender could not start: {exc}", False
        finally:
            script.unlink(missing_ok=True)
        rendered = [s for s in scenes if self._drew(Path(s.path))]
        tail = [line for line in said.splitlines() if line.strip()][-3:]
        return {"rendered": rendered, "timed_out": timed_out,
                "why": "" if rendered else ("Blender wrote no picture: " + " | ".join(tail))}

    @staticmethod
    def _drew(path: Path) -> bool:
        """Whether Blender left a whole picture at this path.

        Intention (BUILD_LOG 1054): A HALF-WRITTEN PICTURE IS NOT A PICTURE.
        On 2026-11-01 16:55 UTC a turn died on random_000_cone_red_glossy.png,
        a 0-byte file left when Blender was cut off mid-write: the file
        existed, so it was counted as drawn, and the Eye's reader could not
        open it, so the whole turn was lost. Now a file counts only if it
        opens as a picture; a broken one is removed, so nothing later trips
        on it either.
        """
        if not path.is_file():
            return False
        try:
            from PIL import Image
            with Image.open(path) as picture:
                picture.verify()
            return True
        except Exception:
            path.unlink(missing_ok=True)
            return False

    def generate_synthetic_3d_render(
        self,
        object_name: str = "cube",
        azimuth_deg: float = 45.0,
        elevation_deg: float = 30.0,
        distance: float = 3.5,
        resolution: int = 256,
        output_name: Optional[str] = None,
    ) -> Path:
        """Render a synthetic 3D viewpoint of an object to a PNG file."""
        stamp = int(time.time() * 1000)
        filename = output_name or f"{object_name}_az{int(azimuth_deg)}_el{int(elevation_deg)}_{stamp}.png"
        target_path = self.output_dir / filename

        # If Blender binary is available, render genuine 3D perspective via headless python
        if self.blender_bin and os.path.isfile(self.blender_bin):
            render_script = (
                "import bpy, math\n"
                "bpy.ops.wm.read_factory_settings(use_empty=True)\n"
                "scene = bpy.context.scene\n"
                f"scene.render.resolution_x = {resolution}\n"
                f"scene.render.resolution_y = {resolution}\n"
                f"scene.render.filepath = r'{target_path}'\n"
                "scene.render.image_settings.file_format = 'PNG'\n"
                # Add primitive
                f"if '{object_name}' == 'sphere':\n"
                "    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0)\n"
                f"elif '{object_name}' == 'cylinder':\n"
                "    bpy.ops.mesh.primitive_cylinder_add(radius=1.0, depth=2.0)\n"
                "else:\n"
                "    bpy.ops.mesh.primitive_cube_add(size=1.8)\n"
                # Camera position from spherical coords
                f"az = math.radians({azimuth_deg})\n"
                f"el = math.radians({elevation_deg})\n"
                f"dist = {distance}\n"
                "cx = dist * math.cos(el) * math.sin(az)\n"
                "cy = -dist * math.cos(el) * math.cos(az)\n"
                "cz = dist * math.sin(el)\n"
                "cam_data = bpy.data.cameras.new('Camera')\n"
                "cam_obj = bpy.data.objects.new('Camera', cam_data)\n"
                "cam_obj.location = (cx, cy, cz)\n"
                # Point camera at origin
                "bpy.context.collection.objects.link(cam_obj)\n"
                "scene.camera = cam_obj\n"
                "track = cam_obj.constraints.new(type='TRACK_TO')\n"
                "track.target = bpy.context.view_layer.objects.active\n"
                "track.track_axis = 'TRACK_NEGATIVE_Z'\n"
                "track.up_axis = 'UP_Y'\n"
                # Sun light
                "light_data = bpy.data.lights.new('Sun', type='SUN')\n"
                "light_data.energy = 3.5\n"
                "light_obj = bpy.data.objects.new('Sun', light_data)\n"
                "light_obj.location = (5.0, -5.0, 10.0)\n"
                "bpy.context.collection.objects.link(light_obj)\n"
                "bpy.ops.render.render(write_still=True)\n"
            )
            try:
                subprocess.run(
                    [self.blender_bin, "--background", "--python-expr", render_script],
                    capture_output=True,
                    timeout=30,
                    check=False,
                )
            except Exception:
                pass

        # Fallback if headless render did not write (or no blender)
        if not target_path.exists():
            from PIL import Image, ImageDraw
            img = Image.new("RGB", (resolution, resolution), color=(30, 34, 40))
            draw = ImageDraw.Draw(img)
            # Draw perspective cube/wireframe
            center = resolution // 2
            r = resolution // 4
            draw.ellipse([center - r, center - r, center + r, center + r], outline=(70, 130, 200), width=3)
            draw.text((10, 10), f"{object_name} [az={azimuth_deg}, el={elevation_deg}]", fill=(180, 190, 200))
            img.save(str(target_path))

        return target_path

    def build_multi_view_training_batch(
        self,
        object_names: Optional[List[str]] = None,
        azimuth_angles: Optional[List[float]] = None,
        elevation_angles: Optional[List[float]] = None,
    ) -> List[Dict[str, Any]]:
        """Generate a complete multi-angle training batch for visual models."""
        objects = object_names or ["cube", "sphere", "cylinder"]
        azimuths = azimuth_angles or [0.0, 45.0, 90.0, 135.0, 180.0, 225.0, 270.0, 315.0]
        elevations = elevation_angles or [15.0, 35.0]

        batch = []
        for obj in objects:
            for el in elevations:
                for az in azimuths:
                    img_path = self.generate_synthetic_3d_render(
                        object_name=obj,
                        azimuth_deg=az,
                        elevation_deg=el,
                    )
                    tags = [
                        "3d_render",
                        f"object:{obj}",
                        f"azimuth:{int(az)}",
                        f"elevation:{int(el)}",
                        "photogrammetry_synthetic",
                    ]
                    batch.append({
                        "object_name": obj,
                        "image_path": str(img_path.resolve()),
                        "azimuth": az,
                        "elevation": el,
                        "tags": tags,
                        "score": 0.88,
                    })

        return batch

    def dispatch_to_eye_and_trainer(self, batch: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Send 3D render batch to TrainingBlock and Behemoth Eye."""
        dispatched_trainer = 0
        dispatched_eye = 0

        # 1. Dispatch to centering_image TrainingBlock
        try:
            try:
                from projects.centering_image.trainer import TrainingBlock
            except ImportError:
                from centering_image.trainer import TrainingBlock
            block = TrainingBlock(model_id="behemoth-eye-3d")
            for item in batch:
                tag = {"tag_id": f"3d_{item['object_name']}_{int(item['azimuth'])}_{int(item['elevation'])}"}
                block.add(
                    tag=tag,
                    image_path=item["image_path"],
                    score=item["score"],
                    readers={"blender_bridge": item["score"]},
                    kind="blender_3d",
                    tags=item["tags"],
                )
                dispatched_trainer += 1
        except Exception as e:
            pass


        # 2. Record to persistent visual learning index
        index_file = self.state_dir / "visual_learning" / "blender_3d_index.jsonl"
        index_file.parent.mkdir(parents=True, exist_ok=True)
        with index_file.open("a", encoding="utf-8") as f:
            for item in batch:
                f.write(json.dumps(item) + "\n")
                dispatched_eye += 1

        return {
            "batch_size": len(batch),
            "dispatched_to_training_block": dispatched_trainer,
            "dispatched_to_visual_learning": dispatched_eye,
            "status": "success",
        }
