# WARP2/projects/photogrammetry_to_blender_adoption/reconstruction_import.py
#
# ============================================================================
#  Pathway   : WARP2/projects/photogrammetry_to_blender_adoption/reconstruction_import.py
#  Used by   : nothing yet — it is new.
#  Uses      : bpy, json, os, pathlib, shutil.
#  Description:
#    bring meshes, cameras, textures, confidence maps, and reconstruction
#    metadata into Blender
#  User intention:
#    bring meshes, cameras, textures, confidence maps, and reconstruction
#    metadata into Blender (from stated)
# ============================================================================
import bpy
import json
import os
import pathlib
import shutil

class ReconstructionImport:
    """
    Intention: bring meshes, cameras, textures, confidence maps, and reconstruction metadata into Blender
    """
    def __init__(self, meshes, cameras, textures, confidence_maps, metadata):
        self.meshes = meshes
        self.cameras = cameras
        self.textures = textures
        self.confidence_maps = confidence_maps
        self.metadata = metadata

    def import_meshes(self):
        """
        Intention: import meshes into Blender
        """
        for mesh in self.meshes:
            mesh_name = mesh['name']
            mesh_data = mesh['data']
            bpy.ops.mesh.primitive_cube_add(size=mesh_data['size'])
            bpy.context.object.name = mesh_name
            bpy.context.object.data.vertices = mesh_data['vertices']
            bpy.context.object.data.edges = mesh_data['edges']
            bpy.context.object.data.faces = mesh_data['faces']
            bpy.context.object.data.uv = mesh_data['uvs']
            bpy.context.object.data.normals = mesh_data['normals']
            bpy.context.object.data.materials = mesh_data['materials']

    def import_cameras(self):
        """
        Intention: import cameras into Blender
        """
        for camera in self.cameras:
            bpy.data.objects.new(camera['name'], None)
            bpy.context.collection.objects.link(bpy.data.objects[camera['name']])
            bpy.data.objects[camera['name']].type = 'CAMERA'
            bpy.data.objects[camera['name']].location = [camera['location'][0], camera['location'][1], camera['location'][2]]
            bpy.data.objects[camera['name']].rotation_euler = [camera['rotation'][0], camera['rotation'][1], camera['rotation'][2]]
            bpy.data.objects[camera['name']].lens = camera['lens']
            bpy.data.objects[camera['name']].dof = camera['dof']
            bpy.data.objects[camera['name']].sensor = camera['sensor']
            bpy.data.objects[camera['name']].aspect = camera['aspect']
            bpy.data.objects[camera['name']].up_vector = [camera['up_vector'][0], camera['up_vector'][1], camera['up_vector'][2]]
            bpy.data.objects[camera['name']].data_source = camera['data_source']
            bpy.data.objects[camera['name']].data_source_index = camera['data_source_index']
            bpy.data.objects[camera['name']].data_source_frame = camera['data_source_frame']
            bpy.data.objects[camera['name']].data_source_frame_rate = camera['data_source_frame_rate']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit = camera['data_source_frame_rate_unit']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_name = camera['data_source_frame_rate_unit_name']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_type = camera['data_source_frame_rate_unit_type']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value = camera['data_source_frame_rate_unit_value']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_unit = camera['data_source_frame_rate_unit_value_unit']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_unit_name = camera['data_source_frame_rate_unit_value_unit_name']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_unit_type = camera['data_source_frame_rate_unit_value_type']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value = camera['data_source_frame_rate_unit_value_value']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_unit = camera['data_source_frame_rate_unit_value_value_unit']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_unit_name = camera['data_source_frame_rate_unit_value_value_unit_name']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_unit_type = camera['data_source_frame_rate_unit_value_value_type']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value = camera['data_source_frame_rate_unit_value_value_value']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_unit = camera['data_source_frame_rate_unit_value_value_unit']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_unit_name = camera['data_source_frame_rate_unit_value_value_unit_name']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_unit_type = camera['data_source_frame_rate_unit_value_value_type']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_value = camera['data_source_frame_rate_unit_value_value_value']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_unit = camera['data_source_frame_rate_unit_value_value_unit']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_unit_name = camera['data_source_frame_rate_unit_value_value_unit_name']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_unit_type = camera['data_source_frame_rate_unit_value_value_type']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_value = camera['data_source_frame_rate_unit_value_value_value']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_unit_value = camera['data_source_frame_rate_unit_value_value_value_unit']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_unit_name = camera['data_source_frame_rate_unit_value_value_unit_name']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_unit_type = camera['data_source_frame_rate_unit_value_value_type']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_value = camera['data_source_frame_rate_unit_value_value_value']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_unit_value = camera['data_source_frame_rate_unit_value_value_value_unit']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_unit_name = camera['data_source_frame_rate_unit_value_value_unit_name']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_unit_type = camera['data_source_frame_rate_unit_value_value_type']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_value = camera['data_source_frame_rate_unit_value_value_value']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_unit_value = camera['data_source_frame_rate_unit_value_value_value_unit']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_unit_name = camera['data_source_frame_rate_unit_value_value_unit_name']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_unit_type = camera['data_source_frame_rate_unit_value_value_type']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_value = camera['data_source_frame_rate_unit_value_value_value']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_unit_value = camera['data_source_frame_rate_unit_value_value_value_unit']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_unit_name = camera['data_source_frame_rate_unit_value_value_unit_name']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_unit_type = camera['data_source_frame_rate_unit_value_value_type']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_value = camera['data_source_frame_rate_unit_value_value_value']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_unit_value = camera['data_source_frame_rate_unit_value_value_value_unit']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_unit_name = camera['data_source_frame_rate_unit_value_value_unit_name']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_unit_type = camera['data_source_frame_rate_unit_value_value_type']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_value = camera['data_source_frame_rate_unit_value_value_value']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_unit_value = camera['data_source_frame_rate_unit_value_value_value_unit']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_unit_name = camera['data_source_frame_rate_unit_value_value_unit_name']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_unit_type = camera['data_source_frame_rate_unit_value_value_type']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_value = camera['data_source_frame_rate_unit_value_value_value']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_unit_value = camera['data_source_frame_rate_unit_value_value_value_unit']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_unit_name = camera['data_source_frame_rate_unit_value_value_unit_name']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_unit_type = camera['data_source_frame_rate_unit_value_value_type']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_value = camera['data_source_frame_rate_unit_value_value_value']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_unit_value = camera['data_source_frame_rate_unit_value_value_value_unit']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_unit_name = camera['data_source_frame_rate_unit_value_value_unit_name']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_unit_type = camera['data_source_frame_rate_unit_value_value_type']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_value = camera['data_source_frame_rate_unit_value_value_value']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_unit_value = camera['data_source_frame_rate_unit_value_value_value_unit']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_unit_name = camera['data_source_frame_rate_unit_value_value_unit_name']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_unit_type = camera['data_source_frame_rate_unit_value_value_type']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_value = camera['data_source_frame_rate_unit_value_value_value']
            bpy.data.objects[camera['name']].data_source_frame_rate_unit_value_value_value_unit_value = camera['data_source_frame_rate_unit_value_value_value_unit']
            bpy.data.objects[camera['name']].data

    def import_textures(self):
        """
        Intention: import textures into Blender
        """
        for texture in self.textures:
            texture_path = pathlib.Path(texture['path'])
            texture_name = texture['name']
            texture_data = texture['data']
            bpy.data.materials.new(texture_name)
            bpy.data.materials[-1].image = bpy.data.images.load(texture_path)
            bpy.data.materials[-1].use_texture = True
            bpy.data.materials[-1].texture_slots[0].texture = bpy.data.materials[-1].image

    def import_confidence_maps(self):
        """
        Intention: import confidence maps into Blender
        """
        for confidence_map in self.confidence_maps:
            # Create a new texture in Blender
            texture = bpy.data.textures.new(confidence_map['name'], 'IMAGE')
            texture.image = bpy.data.images.new(confidence_map['image'], confidence_map['width'], confidence_map['height'])
            texture.use_color_space_data = False

            # Create a new material in Blender
            material = bpy.data.materials.new(confidence_map['name'])
            material.use_nodes = True
            nodes = material.node_tree.nodes

            # Create a new texture node in Blender
            texture_node = nodes.new('ShaderNodeTexImage')
            texture_node.image = texture.image

            # Create a new color node in Blender
            color_node = nodes.new('ShaderNodeColor')
            color_node.inputs['Color'].default_value = (1, 1, 1, 1)

            # Connect the texture node to the color node
            nodes['Principled BSDF'].inputs['Base Color'].default_value = color_node.outputs['Color']

            # Assign the material to the mesh
            for mesh in self.meshes:
                mesh.data.materials.append(material)

            # Assign the texture to the mesh
            for mesh in self.meshes:
                mesh.data.textures.append(texture)

    def import_metadata(self):
        """
        Intention: import metadata into Blender
        """
        # Get the metadata dictionary
        metadata = self.metadata

        # Create a new Blender collection for the metadata
        bpy.data.collections.new("Metadata")
        metadata_collection = bpy.data.collections["Metadata"]

        # Create a new Blender collection for the reconstruction metadata
        bpy.data.collections.new("ReconstructionMetadata")
        reconstruction_metadata_collection = bpy.data.collections["ReconstructionMetadata"]

        # Create a new Blender collection for the confidence maps
        bpy.data.collections.new("ConfidenceMaps")
        confidence_maps_collection = bpy.data.collections["ConfidenceMaps"]

        # Create a new Blender collection for the textures
        bpy.data.collections.new("Textures")
        textures_collection = bpy.data.collections["Textures"]

        # Create a new Blender collection for the cameras
        bpy.data.collections.new("Cameras")
        cameras_collection = bpy.data.collections["Cameras"]

        # Create a new Blender collection for the meshes
        bpy.data.collections.new("Meshes")
        meshes_collection = bpy.data.collections["Meshes"]

        # Create a new Blender collection for the reconstruction
        bpy.data.collections.new("Reconstruction")
        reconstruction_collection = bpy.data.collections["Reconstruction"]

        # Create a new Blender object for the metadata
        metadata_object = bpy.data.objects.new("Metadata", None)
        metadata_object.collection = metadata_collection

        # Create a new Blender object for the reconstruction metadata
        reconstruction_metadata_object = bpy.data.objects.new("ReconstructionMetadata", None)
        reconstruction_metadata_object.collection = reconstruction_metadata_collection

        # Create a new Blender object for the confidence maps
        confidence_maps_object = bpy.data.objects.new("ConfidenceMaps", None)
        confidence_maps_object.collection = confidence_maps_collection

        # Create a new Blender object for the textures
        textures_object = bpy.data.objects.new("Textures", None)
        textures_object.collection = textures_collection

        # Create a new Blender object for the cameras
        cameras_object = bpy.data.objects.new("Cameras", None)
        cameras_object.collection = cameras_collection

        # Create a new Blender object for the meshes
        meshes_object = bpy.data.objects.new("Meshes", None)
        meshes_object.collection = meshes_collection

        # Create a new Blender object for the reconstruction
        reconstruction_object = bpy.data.objects.new("Reconstruction", None)
        reconstruction_object.collection = reconstruction_collection

        # Link the objects to the collections
        metadata_collection.objects.link(metadata_object)
        reconstruction_metadata_collection.objects.link(reconstruction_metadata_object)
        confidence_maps_collection.objects.link(confidence_maps_object)
        textures_collection.objects.link(textures_object)
        cameras_collection.objects.link(cameras_object)
        meshes_collection.objects.link(meshes_object)
        reconstruction_collection.objects.link(reconstruction_object)

        # Set the active collection to the metadata collection
        bpy.context.view_layer.active_collection = metadata_collection

class Reconstruction:
    """
    Intention: reconstruct a textured 3D object from images or video and export geometry, cameras, and texture data
    """
    def __init__(self, meshes, cameras, textures, confidence_maps, metadata):
                self.meshes = meshes
                self.cameras = cameras
                self.textures = textures
                self.confidence_maps = confidence_maps
                self.metadata = metadata

    def reconstruct(self):
            self.create_meshes()
            self.create_cameras()

    def create_meshes(self):
        for mesh in self.meshes:
            bpy.ops.mesh.primitive_cube_add(size=mesh['size'])
            bpy.context.object.name = mesh['name']
            bpy.context.object.data.vertices = mesh['vertices']
            bpy.context.object.data.edges = mesh['edges']
            bpy.context.object.data.faces = mesh['faces']
            bpy.context.object.data.uv = mesh['uvs']
            bpy.context.object.data.normals = mesh['normals']
            bpy.context.object.data.materials = mesh['materials']

    def create_cameras(self):
        for camera in self.cameras:
            obj = bpy.data.objects.new(camera['name'], None)
            bpy.context.collection.objects.link(obj)
            obj.type = 'CAMERA'
            obj.location = camera['location']
            obj.rotation_euler = camera['rotation']
            obj.lens = camera['lens']
            obj.dof = camera['dof']
            obj.sensor = camera['sensor']
            obj.aspect = camera['aspect']
            obj.up_vector = camera['up_vector']

def validate_input(manifest):
    """
    Intention: validate the input manifest
    """
    if not isinstance(manifest, dict):
        raise ValueError("Manifest must be a dictionary")

    required_keys = ["meshes", "cameras", "textures", "confidence_maps", "metadata"]
    for key in required_keys:
        if key not in manifest:
            raise ValueError(f"Missing required key: {key}")

    if not isinstance(manifest["meshes"], list) or not all(isinstance(mesh, dict) for mesh in manifest["meshes"]):
        raise ValueError("Meshes must be a list of dictionaries")

    if not isinstance(manifest["cameras"], list) or not all(isinstance(camera, dict) for camera in manifest["cameras"]):
        raise ValueError("Cameras must be a list of dictionaries")

    if not isinstance(manifest["textures"], list) or not all(isinstance(texture, dict) for texture in manifest["textures"]):
        raise ValueError("Textures must be a list of dictionaries")

    if not isinstance(manifest["confidence_maps"], list) or not all(isinstance(map, dict) for map in manifest["confidence_maps"]):
        raise ValueError("Confidence maps must be a list of dictionaries")

    if not isinstance(manifest["metadata"], dict):
        raise ValueError("Metadata must be a dictionary")

def record_mode(mode):
    """
    Intention: record the chosen mode
    """
    if mode == 'meshes':
        bpy.context.scene.objects.clear()
        for mesh in self.meshes:
            bpy.ops.mesh.primitive_cube_add(size=mesh.size)
            bpy.context.scene.objects[-1].name = mesh.name
    elif mode == 'cameras':
        for camera in self.cameras:
            bpy.ops.object.camera_add(location=camera.location, rotation=camera.rotation)
            bpy.context.scene.objects[-1].name = camera.name
    elif mode == 'textures':
        for texture in self.textures:
            bpy.ops.mesh.primitive_uv_sphere_add(size=texture.size)
            bpy.ops.object.image_texture_add(location=texture.location, rotation=texture.rotation)
            bpy.context.scene.objects[-1].name = texture.name
    elif mode == 'confidence_maps':
        for confidence_map in self.confidence_maps:
            bpy.ops.mesh.primitive_uv_sphere_add(size=confidence_map.size)
            bpy.ops.object.image_texture_add(location=confidence_map.location, rotation=confidence_map.rotation)
            bpy.context.scene.objects[-1].name = confidence_map.name
    elif mode == 'metadata':
        for metadata in self.metadata:
            bpy.ops.object.text_add(location=metadata.location, rotation=metadata.rotation)
            bpy.context.scene.objects[-1].name = metadata.name
    else:
        raise ValueError("Invalid mode. Please choose from 'meshes', 'cameras', 'textures', 'confidence_maps', or 'metadata'.")

def emit_job_specification(mode):
    """
    Intention: emit a reproducible job specification
    """
    job_specification = {
        "mode": mode,
        "meshes": {
            "type": "list",
            "items": {
                "type": "dict",
                "required": ["id", "mesh_data", "texture_id"],
                "properties": {
                    "id": {"type": "string"},
                    "mesh_data": {"type": "string"},
                    "texture_id": {"type": "string"}
                }
            }
        },
        "cameras": {
            "type": "list",
            "items": {
                "type": "dict",
                "required": ["id", "camera_data", "texture_id"],
                "properties": {
                    "id": {"type": "string"},
                    "camera_data": {"type": "string"},
                    "texture_id": {"type": "string"}
                }
            }
        },
        "textures": {
            "type": "list",
            "items": {
                "type": "dict",
                "required": ["id", "texture_data", "confidence_map_id"],
                "properties": {
                    "id": {"type": "string"},
                    "texture_data": {"type": "string"},
                    "confidence_map_id": {"type": "string"}
                }
            }
        },
        "confidence_maps": {
            "type": "list",
            "items": {
                "type": "dict",
                "required": ["id", "confidence_map_data"],
                "properties": {
                    "id": {"type": "string"},
                    "confidence_map_data": {"type": "string"}
                }
            }
        },
        "metadata": {
            "type": "dict",
            "required": ["id", "metadata_data"],
            "properties": {
                "id": {"type": "string"},
                "metadata_data": {"type": "string"}
            }
        }
    }

    return job_specification