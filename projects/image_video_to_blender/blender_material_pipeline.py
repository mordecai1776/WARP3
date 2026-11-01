import bpy
import os
import sys
import json
import mathutils
from pathlib import Path

class BlenderMaterialPipeline:
    def __init__(self, blend_file, material_info):
        self.blend_file = blend_file
        self.material_info = material_info
        
    def create_material(self, material_name, base_color, roughness, normal, displacement):
        # Create new material
        mat = bpy.data.materials.create(name=material_name)
        
        # Set base color
        mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = base_color
        
        # Set roughness
        mat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = roughness
        
        # Set normal
        if normal:
            normal_node = mat.node_tree.nodes.new(type="ShaderNodeNormalMap")
            normal_node.inputs[0].default_value = normal
            mat.node_tree.nodes["Principled BSDF"].inputs[1].default_value = normal_node.outputs[0]
        
        # Set displacement
        if displacement:
            disp_node = mat.node_tree.nodes.new(type="ShaderNodeDisplacement")
            disp_node.inputs[0].default_value = displacement
            mat.node_tree.nodes["Principled BSDF"].inputs["Displacement"].default_value = disp_node.outputs[0]
        
        return mat

    def assign_materials(self, obj_list, material_info):
        for obj in obj_list:
            obj.data.material_slots[0].material = self.create_material(
                material_name=material_info["name"], 
                base_color=material_info["base_color"],
                roughness=material_info["roughness"],
                normal=material_info.get("normal", None),
                displacement=material_info.get("displacement", None)
            )

    def export_blend(self, output_path):
        # Save blend file
        bpy.ops.wm.save_as_main_file(filepath=self.blend_file)
        # Render output
        bpy.context.scene.render.filepath = output_path
        bpy.ops.render.render(write_still=True)

if __name__ == "__main__":
    # Load material info from JSON
    with open("material_info.json", "r") as f:
        material_info = json.load(f)
        
    # Load blend file
    bpy.ops.wm.open_mainfile(filepath="input.blend")
    
    # Get object list
    obj_list = [obj for obj in bpy.data.objects if "material" in obj]
    
    # Create and assign materials
    pipeline = BlenderMaterialPipeline(blend_file="output.blend", material_info=material_info)
    pipeline.assign_materials(obj_list=obj_list, material_info=material_info)
    
    # Export blend and render
    pipeline.export_blend("output_render.png")
