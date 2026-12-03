# WARP3/projects/image_video_to_blender/material_generation.py
#
# ============================================================================
#  Pathway   : WARP3/projects/image_video_to_blender/material_generation.py
#  Used by   : blender_material_pipeline.py, export_and_delivery.py, tests.
#  Uses      : json, os, pathlib, typing. (bpy when running in Blender)
#  Description:
#    Create and connect physically based material nodes, image textures, masks,
#    roughness, normal, and displacement data.
#  User intention (Andrew):
#    Turn raw photographic surface captures into physically accurate PBR shader
#    networks that render realistically in Blender Cycles and EEVEE.
# ============================================================================
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

try:
    import bpy
    HAS_BPY = True
except ImportError:
    bpy = None
    HAS_BPY = False


class PBRMaterialChannels:
    """Carries file paths and parameters for PBR texture channels."""

    def __init__(
        self,
        name: str,
        albedo_path: Optional[str | Path] = None,
        roughness_path: Optional[str | Path] = None,
        normal_path: Optional[str | Path] = None,
        displacement_path: Optional[str | Path] = None,
        metallic_path: Optional[str | Path] = None,
        alpha_path: Optional[str | Path] = None,
        base_roughness: float = 0.5,
        base_metallic: float = 0.0,
    ) -> None:
        self.name = name
        self.albedo_path = str(albedo_path) if albedo_path else None
        self.roughness_path = str(roughness_path) if roughness_path else None
        self.normal_path = str(normal_path) if normal_path else None
        self.displacement_path = str(displacement_path) if displacement_path else None
        self.metallic_path = str(metallic_path) if metallic_path else None
        self.alpha_path = str(alpha_path) if alpha_path else None
        self.base_roughness = max(0.0, min(1.0, float(base_roughness)))
        self.base_metallic = max(0.0, min(1.0, float(base_metallic)))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "albedo_path": self.albedo_path,
            "roughness_path": self.roughness_path,
            "normal_path": self.normal_path,
            "displacement_path": self.displacement_path,
            "metallic_path": self.metallic_path,
            "alpha_path": self.alpha_path,
            "base_roughness": self.base_roughness,
            "base_metallic": self.base_metallic,
        }


class MaterialGeneration:
    """Generates physically based material node trees in Blender or pure metadata."""

    def __init__(self, material_name: str = "PBR_Material") -> None:
        self.material_name = material_name

    def build_pbr_node_graph(self, channels: PBRMaterialChannels) -> Dict[str, Any]:
        """Construct the node graph specification or wire it live inside Blender."""
        spec = {
            "material_name": channels.name,
            "shader": "Principled BSDF",
            "nodes": [
                {"name": "Material Output", "type": "OUTPUT_MATERIAL"},
                {"name": "Principled BSDF", "type": "BSDF_PRINCIPLED", "inputs": {
                    "Roughness": channels.base_roughness,
                    "Metallic": channels.base_metallic,
                }},
            ],
            "links": [
                {"from_node": "Principled BSDF", "from_socket": "BSDF", "to_node": "Material Output", "to_socket": "Surface"}
            ],
            "textures": {},
        }

        # Texture slots
        if channels.albedo_path:
            spec["nodes"].append({"name": "Albedo Image", "type": "TEX_IMAGE", "filepath": channels.albedo_path, "color_space": "sRGB"})
            spec["links"].append({"from_node": "Albedo Image", "from_socket": "Color", "to_node": "Principled BSDF", "to_socket": "Base Color"})
            spec["textures"]["albedo"] = channels.albedo_path

        if channels.roughness_path:
            spec["nodes"].append({"name": "Roughness Image", "type": "TEX_IMAGE", "filepath": channels.roughness_path, "color_space": "Non-Color"})
            spec["links"].append({"from_node": "Roughness Image", "from_socket": "Color", "to_node": "Principled BSDF", "to_socket": "Roughness"})
            spec["textures"]["roughness"] = channels.roughness_path

        if channels.normal_path:
            spec["nodes"].append({"name": "Normal Image", "type": "TEX_IMAGE", "filepath": channels.normal_path, "color_space": "Non-Color"})
            spec["nodes"].append({"name": "Normal Map", "type": "NORMAL_MAP", "strength": 1.0})
            spec["links"].append({"from_node": "Normal Image", "from_socket": "Color", "to_node": "Normal Map", "to_socket": "Color"})
            spec["links"].append({"from_node": "Normal Map", "from_socket": "Normal", "to_node": "Principled BSDF", "to_socket": "Normal"})
            spec["textures"]["normal"] = channels.normal_path

        if channels.displacement_path:
            spec["nodes"].append({"name": "Displacement Image", "type": "TEX_IMAGE", "filepath": channels.displacement_path, "color_space": "Non-Color"})
            spec["nodes"].append({"name": "Displacement Node", "type": "DISPLACEMENT", "scale": 0.05})
            spec["links"].append({"from_node": "Displacement Image", "from_socket": "Color", "to_node": "Displacement Node", "to_socket": "Height"})
            spec["links"].append({"from_node": "Displacement Node", "from_socket": "Displacement", "to_node": "Material Output", "to_socket": "Displacement"})
            spec["textures"]["displacement"] = channels.displacement_path

        if channels.alpha_path:
            spec["nodes"].append({"name": "Alpha Image", "type": "TEX_IMAGE", "filepath": channels.alpha_path, "color_space": "Non-Color"})
            spec["links"].append({"from_node": "Alpha Image", "from_socket": "Color", "to_node": "Principled BSDF", "to_socket": "Alpha"})
            spec["textures"]["alpha"] = channels.alpha_path

        # If running inside Blender, wire the actual nodes
        if HAS_BPY and bpy.data:
            mat = bpy.data.materials.new(name=channels.name)
            mat.use_nodes = True
            nodes = mat.node_tree.nodes
            links = mat.node_tree.links
            nodes.clear()

            output_node = nodes.new(type="ShaderNodeOutputMaterial")
            output_node.location = (400, 0)

            principled = nodes.new(type="ShaderNodeBsdfPrincipled")
            principled.location = (0, 0)
            if hasattr(principled.inputs.get("Roughness"), "default_value"):
                principled.inputs["Roughness"].default_value = channels.base_roughness
            if hasattr(principled.inputs.get("Metallic"), "default_value"):
                principled.inputs["Metallic"].default_value = channels.base_metallic

            links.new(principled.outputs["BSDF"], output_node.inputs["Surface"])

            x_offset = -400
            if channels.albedo_path and os.path.exists(channels.albedo_path):
                tex_node = nodes.new(type="ShaderNodeTexImage")
                tex_node.location = (x_offset, 200)
                tex_node.image = bpy.data.images.load(channels.albedo_path)
                links.new(tex_node.outputs["Color"], principled.inputs["Base Color"])

            if channels.normal_path and os.path.exists(channels.normal_path):
                norm_img = nodes.new(type="ShaderNodeTexImage")
                norm_img.location = (x_offset - 300, -200)
                norm_img.image = bpy.data.images.load(channels.normal_path)
                if hasattr(norm_img.image, "colorspace_settings"):
                    norm_img.image.colorspace_settings.name = "Non-Color"
                norm_map = nodes.new(type="ShaderNodeNormalMap")
                norm_map.location = (x_offset, -200)
                links.new(norm_img.outputs["Color"], norm_map.inputs["Color"])
                links.new(norm_map.outputs["Normal"], principled.inputs["Normal"])

            spec["blender_material"] = mat.name

        return spec

    def export_material_manifest(self, spec: Dict[str, Any], output_path: str | Path) -> str:
        """Write the material specification to a JSON manifest."""
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(spec, indent=2), encoding="utf-8")
        return str(out)
