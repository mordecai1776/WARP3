# WARP2/projects/image_video_to_blender/random_scene.py
#
# ============================================================================
#  Pathway   : WARP2/projects/image_video_to_blender/random_scene.py
#  Used by   : projects/image_video_to_blender/random_training.py,
#              projects/photogrammetry_to_blender_adoption/random_materials.py,
#              projects/image_video_to_blender/tests.
#  Uses      : projects/image_video_to_blender/blender_training_bridge.py
#              (PRIMITIVES — the shapes Blender makes on its own); stdlib
#              dataclasses, pathlib, random.
#  Description:
#    Random Blender scenes: a shape at a random size and turn, in a random
#    colour and finish, lit from a random side and seen from a random place.
#    Each scene says what it is (shape, colour, finish) so what the Eye is
#    taught is always true of the picture. And the Blender script that renders
#    a whole batch of them in one start of Blender.
#  User intention (Andrew):
#    2026-09-24: the Eye "should be in the 2 blender projects as a model and
#    those should be doing random training."
# ============================================================================
from __future__ import annotations

import random
from dataclasses import dataclass, field
from pathlib import Path

try:
    from projects.image_video_to_blender.blender_training_bridge import PRIMITIVES
except ImportError:
    from image_video_to_blender.blender_training_bridge import PRIMITIVES

# Intention: colours by the name a person would give them, so a colour the
# Eye learns is a word it can be asked about.
COLOURS = {
    "red": (0.80, 0.08, 0.08), "green": (0.10, 0.65, 0.15), "blue": (0.08, 0.20, 0.85),
    "yellow": (0.90, 0.80, 0.10), "orange": (0.95, 0.45, 0.05), "purple": (0.50, 0.12, 0.70),
    "white": (0.92, 0.92, 0.92), "black": (0.04, 0.04, 0.04), "grey": (0.45, 0.45, 0.45),
}

# Intention: how a surface looks, as (roughness, metallic) — the three a
# person tells apart at a glance.
FINISHES = {"matte": (0.95, 0.0), "glossy": (0.08, 0.0), "metal": (0.25, 1.0)}


@dataclass
class Scene:
    """One random scene and everything true about it."""

    shape: str
    colour: str
    finish: str
    scale: float
    turn: tuple
    azimuth: float
    elevation: float
    distance: float
    light: tuple
    energy: float
    path: str = ""
    labels: list = field(default_factory=list)


@dataclass
class TemporalScene:
    """A 4D spatio-temporal scene with dynamic motion over time frames."""

    shape: str
    colour: str
    finish: str
    scale: float
    turn: tuple
    azimuth: float
    elevation: float
    distance: float
    light: tuple
    energy: float
    time_steps: int = 4
    spin_velocity: tuple = (15.0, 10.0, 5.0)  # degrees per time step
    drift_velocity: tuple = (0.05, 0.0, 0.0)   # 3D translation delta per time step
    frame_paths: list = field(default_factory=list)
    labels: list = field(default_factory=list)


class RandomScene:
    """Random scenes from one seed, so any batch can be made again exactly."""

    def __init__(self, seed: int) -> None:
        self.rng = random.Random(int(seed))

    def one(self, where: Path, index: int) -> Scene:
        """Intention: every choice drawn from the seed; the picture's path is where it will be written."""
        r = self.rng
        shape = r.choice(sorted(PRIMITIVES))
        colour = r.choice(sorted(COLOURS))
        finish = r.choice(sorted(FINISHES))
        scene = Scene(shape=shape, colour=colour, finish=finish,
                      scale=r.uniform(0.6, 1.3),
                      turn=(r.uniform(0, 360), r.uniform(0, 360), r.uniform(0, 360)),
                      # Intention: far enough that the whole shape is in the
                      # picture, low enough that its side shows (first real
                      # renders, 2026-09-24: a cube filled the frame, a cone
                      # was seen from straight above).
                      azimuth=r.uniform(0, 360), elevation=r.uniform(5, 50),
                      distance=r.uniform(5.0, 7.5),
                      light=(r.uniform(0, 360), r.uniform(20, 80)), energy=r.uniform(2.0, 5.0))
        scene.path = str(Path(where) / f"random_{index:03d}_{shape.replace(' ', '_')}_{colour}_{finish}.png")
        scene.labels = [shape, f"{colour} colour", f"{finish} finish"]
        return scene

    def one_temporal(self, where: Path, index: int, time_steps: int = 4) -> TemporalScene:
        """Intention: one random 4D temporal scene undergoing continuous 3D motion across time steps."""
        r = self.rng
        shape = r.choice(sorted(PRIMITIVES))
        colour = r.choice(sorted(COLOURS))
        finish = r.choice(sorted(FINISHES))
        spin = (r.uniform(-25.0, 25.0), r.uniform(-25.0, 25.0), r.uniform(-25.0, 25.0))
        drift = (r.uniform(-0.08, 0.08), r.uniform(-0.08, 0.08), r.uniform(-0.04, 0.04))
        frame_paths = [
            str(Path(where) / f"temporal_{index:03d}_t{t:02d}_{shape.replace(' ', '_')}_{colour}_{finish}.png")
            for t in range(time_steps)
        ]
        scene = TemporalScene(
            shape=shape, colour=colour, finish=finish,
            scale=r.uniform(0.7, 1.2),
            turn=(r.uniform(0, 360), r.uniform(0, 360), r.uniform(0, 360)),
            azimuth=r.uniform(0, 360), elevation=r.uniform(10, 45),
            distance=r.uniform(5.5, 7.0),
            light=(r.uniform(0, 360), r.uniform(30, 75)), energy=r.uniform(2.5, 4.5),
            time_steps=time_steps,
            spin_velocity=spin,
            drift_velocity=drift,
            frame_paths=frame_paths,
            labels=[shape, f"{colour} colour", f"{finish} finish", "4d motion sequence"],
        )
        return scene

    def batch(self, where: Path, count: int) -> list:
        """Intention: `count` scenes in a row from the same seed."""
        return [self.one(where, i) for i in range(max(1, int(count)))]

    def batch_temporal(self, where: Path, count: int, time_steps: int = 4) -> list:
        """Intention: `count` 4D temporal scenes in a row from the same seed."""
        return [self.one_temporal(where, i, time_steps=time_steps) for i in range(max(1, int(count)))]


def batch_script(scenes: list, resolution: int = 192) -> str:
    """One Blender script that renders every scene in the batch, each from an empty start.

    Intention: ONE START OF BLENDER A BATCH. Starting Blender is most of what
    one picture costs; renders inside one start cost a fraction of that.
    """
    body = ["import bpy, math",
            "def one(add, rgb, rough, metal, scale, turn, az, el, dist, laz, lel, energy, out):",
            "    bpy.ops.wm.read_factory_settings(use_empty=True)",
            "    scene = bpy.context.scene",
            f"    scene.render.resolution_x = {int(resolution)}",
            f"    scene.render.resolution_y = {int(resolution)}",
            "    scene.render.image_settings.file_format = 'PNG'",
            "    scene.render.filepath = out",
            "    exec(add)",
            "    shape = bpy.context.active_object",
            "    shape.scale = (scale, scale, scale)",
            "    shape.rotation_euler = tuple(math.radians(a) for a in turn)",
            "    mat = bpy.data.materials.new('surface')",
            "    mat.use_nodes = True",
            "    bsdf = mat.node_tree.nodes.get('Principled BSDF')",
            "    bsdf.inputs['Base Color'].default_value = (rgb[0], rgb[1], rgb[2], 1.0)",
            "    bsdf.inputs['Roughness'].default_value = rough",
            "    bsdf.inputs['Metallic'].default_value = metal",
            "    shape.data.materials.append(mat)",
            "    a, e = math.radians(az), math.radians(el)",
            "    cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera'))",
            "    cam.location = (dist*math.cos(e)*math.sin(a), -dist*math.cos(e)*math.cos(a), dist*math.sin(e))",
            "    bpy.context.collection.objects.link(cam)",
            "    scene.camera = cam",
            "    aim = cam.constraints.new(type='TRACK_TO')",
            "    aim.target = shape",
            "    aim.track_axis = 'TRACK_NEGATIVE_Z'",
            "    aim.up_axis = 'UP_Y'",
            "    sun = bpy.data.objects.new('Sun', bpy.data.lights.new('Sun', type='SUN'))",
            "    sun.data.energy = energy",
            "    sun.rotation_euler = (math.radians(90 - lel), 0.0, math.radians(laz))",
            "    bpy.context.collection.objects.link(sun)",
            "    world = bpy.data.worlds.new('World')",
            # Intention: a lit world, so metal has something to reflect and
            # shows its colour instead of going dark.
            "    world.color = (0.35, 0.36, 0.38)",
            "    scene.world = world",
            "    bpy.ops.render.render(write_still=True)",
            ]
    for s in scenes:
        rgb = COLOURS[s.colour]
        rough, metal = FINISHES[s.finish]
        body.append(f"one({PRIMITIVES[s.shape]!r}, {rgb!r}, {rough}, {metal}, {s.scale:.4f}, "
                    f"{tuple(round(t, 3) for t in s.turn)!r}, {s.azimuth:.3f}, {s.elevation:.3f}, "
                    f"{s.distance:.3f}, {s.light[0]:.3f}, {s.light[1]:.3f}, {s.energy:.3f}, r'{s.path}')")
    return "\n".join(body) + "\n"


def batch_temporal_script(scenes: list, resolution: int = 192) -> str:
    """One Blender script that renders 4D spatio-temporal scenes across all keyframes."""
    body = [
        "import bpy, math",
        "def render_time_sequence(add, rgb, rough, metal, scale, turn, spin, drift, az, el, dist, laz, lel, energy, steps, out_paths):",
        "    bpy.ops.wm.read_factory_settings(use_empty=True)",
        "    scene = bpy.context.scene",
        f"    scene.render.resolution_x = {int(resolution)}",
        f"    scene.render.resolution_y = {int(resolution)}",
        "    scene.render.image_settings.file_format = 'PNG'",
        "    exec(add)",
        "    shape = bpy.context.active_object",
        "    shape.scale = (scale, scale, scale)",
        "    mat = bpy.data.materials.new('surface')",
        "    mat.use_nodes = True",
        "    bsdf = mat.node_tree.nodes.get('Principled BSDF')",
        "    bsdf.inputs['Base Color'].default_value = (rgb[0], rgb[1], rgb[2], 1.0)",
        "    bsdf.inputs['Roughness'].default_value = rough",
        "    bsdf.inputs['Metallic'].default_value = metal",
        "    shape.data.materials.append(mat)",
        "    a, e = math.radians(az), math.radians(el)",
        "    cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera'))",
        "    cam.location = (dist*math.cos(e)*math.sin(a), -dist*math.cos(e)*math.cos(a), dist*math.sin(e))",
        "    bpy.context.collection.objects.link(cam)",
        "    scene.camera = cam",
        "    aim = cam.constraints.new(type='TRACK_TO')",
        "    aim.target = shape",
        "    aim.track_axis = 'TRACK_NEGATIVE_Z'",
        "    aim.up_axis = 'UP_Y'",
        "    sun = bpy.data.objects.new('Sun', bpy.data.lights.new('Sun', type='SUN'))",
        "    sun.data.energy = energy",
        "    sun.rotation_euler = (math.radians(90 - lel), 0.0, math.radians(laz))",
        "    bpy.context.collection.objects.link(sun)",
        "    world = bpy.data.worlds.new('World')",
        "    world.color = (0.35, 0.36, 0.38)",
        "    scene.world = world",
        "    init_rot = tuple(turn)",
        "    for t, out in enumerate(out_paths):",
        "        cur_rot = (init_rot[0] + spin[0] * t, init_rot[1] + spin[1] * t, init_rot[2] + spin[2] * t)",
        "        shape.rotation_euler = tuple(math.radians(deg) for deg in cur_rot)",
        "        shape.location = (drift[0] * t, drift[1] * t, drift[2] * t)",
        "        scene.render.filepath = out",
        "        bpy.ops.render.render(write_still=True)",
    ]
    for s in scenes:
        rgb = COLOURS[s.colour]
        rough, metal = FINISHES[s.finish]
        turn_tup = tuple(round(t, 3) for t in s.turn)
        spin_tup = tuple(round(t, 3) for t in s.spin_velocity)
        drift_tup = tuple(round(t, 4) for t in s.drift_velocity)
        body.append(
            f"render_time_sequence({PRIMITIVES[s.shape]!r}, {rgb!r}, {rough}, {metal}, {s.scale:.4f}, "
            f"{turn_tup!r}, {spin_tup!r}, {drift_tup!r}, {s.azimuth:.3f}, {s.elevation:.3f}, "
            f"{s.distance:.3f}, {s.light[0]:.3f}, {s.light[1]:.3f}, {s.energy:.3f}, {s.time_steps}, "
            f"{s.frame_paths!r})"
        )
    return "\n".join(body) + "\n"
