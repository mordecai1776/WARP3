import os
import bpy
from bpy.props import StringProperty, EnumProperty
from bpy.types import Operator
from bpy_extras.io_utils import ImportHelper
from bpy_extras.nodes import NodeTree
from bpy_extras.image_utils import ImageData
from math import radians, sin, cos, tan, sqrt, pi
from collections import defaultdict

# Define the module's real work
class BlenderAssetBuilder(Operator):
    """Automates Blender import, cleanup, normals, origin, scale, UV setup, scene organization, and saved blend creation."""
    bl_idname = "asset_builder"
    bl_label = "Blender Asset Builder"
    bl_options = {"REGISTER", "UNDO"}

    # Define properties for the operator
    file_path: StringProperty(
        name="File Path",
        description="Path to the image/video file to import",
        default="",
        subtype="FILE_PATH"
    )
    use_normals: EnumProperty(
        name="Use Normals",
        description="Whether to use normals from the source",
        default="AUTO",
        items=[("AUTO", "Auto", "Auto"), ("ON", "On", "On"), ("OFF", "Off")]
    )
    use_uv: EnumProperty(
        name="Use UVs",
        description="Whether to use UVs from the source",
        default="AUTO",
        items=[("AUTO", "Auto", "Auto"), ("ON", "On", "On"), ("OFF", "Off")]
    )
    use_scale: EnumProperty(
        name="Use Scale",
        description="Whether to use scale from the source",
        default="AUTO",
        items=[("AUTO", "Auto", "Auto"), ("ON", "On", "On"), ("OFF", "Off")]
    )
    use_origin: EnumProperty(
        name="Use Origin",
        description="Whether to use origin from the source",
        default="AUTO",
        items=[("AUTO", "Auto", "Auto"), ("ON", "On", "On"), ("OFF", "Off")]
    )

    def execute(self, context):
        """Main execution function for the operator."""
        # Check if a file path is provided
        if not self.file_path:
            self.report({'WARNING'}, "Please provide a file path")
            return {"FINISHED"}

        # Get the file path
        file_path = self.file_path

        # Create a new scene
        scene = context.scene
        scene.render.filepath = file_path
        scene.render.resolution_x = 1024
        scene.render.resolution_y = 768
        scene.render.resolution_percentage = 100
        scene.render.fps = 24
        scene.render.frame_start = 1
        scene.render.frame_end = 100
        scene.render.frame_step = 1
        scene.render.use_render_all = True
        scene.render.use_render_frame = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
        scene.render.use_render_frame_all = True
