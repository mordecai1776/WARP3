# WARP3/projects/photogrammetry_to_blender_adoption/method_transfer.py
#
# ============================================================================
#  Pathway   : WARP3/projects/photogrammetry_to_blender_adoption/method_transfer.py
#  Used by   : nothing yet; written for its work unit
#  Uses      : os
#              re
#              dataclasses
#              typing
#  Description:
#    identify which photogrammetry methods are proven and define their
#    reusable Blender interfaces
#  User intention:
#    identify which photogrammetry methods are proven and define their
#    reusable Blender interfaces (from: stated)
# ============================================================================
import os
import re
from dataclasses import dataclass
from typing import List, Dict

@dataclass
class PhotogrammetryMethod:
    name: str
    description: str
    blender_interface: str

@dataclass
class BlenderInterface:
    name: str
    description: str
    method: PhotogrammetryMethod

class MethodTransfer:
    """
    Intention: identify which photogrammetry methods are proven and define their reusable Blender interfaces
    """
    def __init__(self, proven_methods: List[PhotogrammetryMethod]):
        self.proven_methods = proven_methods

    def get_blender_interfaces(self) -> List[BlenderInterface]:
        """
        Returns a list of reusable Blender interfaces for the proven photogrammetry methods
        """
        blender_interfaces = [
            BlenderInterface(
                name="Colmap Blender Interface", 
                description="Blender interface for Colmap photogrammetry method",
                method=PhotogrammetryMethod(
                    name="Colmap", 
                    description="Colmap is a photogrammetry software that uses structure from motion (SfM) and multi-view stereo (MVS) techniques to estimate 3D models from 2D images.",
                    blender_interface="colmap_blender_interface"
                )
            ),
            BlenderInterface(
                name="OpenMVG Blender Interface", 
                description="Blender interface for OpenMVG photogrammetry method",
                method=PhotogrammetryMethod(
                    name="OpenMVG", 
                    description="OpenMVG is a photogrammetry software that uses structure from motion (SfM) and multi-view stereo (MVS) techniques to estimate 3D models from 2D images.",
                    blender_interface="openmvg_blender_interface"
                )
            ),
            BlenderInterface(
                name="Agisoft Metashape Blender Interface", 
                description="Blender interface for Agisoft Metashape photogrammetry method",
                method=PhotogrammetryMethod(
                    name="Agisoft Metashape", 
                    description="Agisoft Metashape is a photogrammetry software that uses structure from motion (SfM) and multi-view stereo (MVS) techniques to estimate 3D models from 2D images.",
                    blender_interface="metashape_blender_interface"
                )
            ),
            # Add more interfaces as needed
        ]
        return blender_interfaces

    def validate_method(self, method: PhotogrammetryMethod) -> bool:
        """
        Validates a photogrammetry method by checking if it has a proven recipe
        """
        return method in self.proven_methods

    def get_method_by_name(self, name: str) -> PhotogrammetryMethod:
        """
        Returns a photogrammetry method by its name

        This method iterates over the proven methods and returns the first one that matches the given name.
        If no method is found, it returns None.
        """
        for method in self.proven_methods:
            if method.name == name:
                return method
        return None

class MethodValidator:
    """
    Intention: validate photogrammetry methods and their recipes
    """
    def __init__(self, proven_methods: List[PhotogrammetryMethod]):
        self.proven_methods = proven_methods

    def validate_method(self, method: PhotogrammetryMethod) -> bool:
        """
        Validates a photogrammetry method by checking if it has a proven recipe
        """
        return method in self.proven_methods

    def get_proven_methods(self) -> List[PhotogrammetryMethod]:
        """
        Returns a list of proven photogrammetry methods
        """
        proven_methods = [
            PhotogrammetryMethod(
                name="Structure from Motion (SfM)", 
                description="A photogrammetry method that uses multiple images to estimate the 3D structure of a scene.",
                blender_interface="sfm_blender_interface"
            ),
            PhotogrammetryMethod(
                name="Multi-View Stereo (MVS)", 
                description="A photogrammetry method that uses multiple images to estimate the 3D structure of a scene.",
                blender_interface="mvs_blender_interface"
            ),
            PhotogrammetryMethod(
                name="Bundle Adjustment", 
                description="A photogrammetry method that uses a bundle adjustment algorithm to optimize the 3D reconstruction from multiple images.",
                blender_interface="bundle_adjustment_blender_interface"
            ),
            PhotogrammetryMethod(
                name="Point Cloud Registration", 
                description="A photogrammetry method that uses point cloud registration to align multiple point clouds and estimate the 3D structure of a scene.",
                blender_interface="point_cloud_registration_blender_interface"
            ),
        ]
        return proven_methods
