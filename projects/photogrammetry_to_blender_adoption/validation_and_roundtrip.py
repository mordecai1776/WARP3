# WARP2/projects/photogrammetry_to_blender_adoption/validation_and_roundtrip.py
#
# ============================================================================
#  Pathway   : WARP2/projects/photogrammetry_to_blender_adoption/validation_and_roundtrip.py
#  Used by   : nothing yet — it is new.
#  Uses      : photogrammetry_to_blender_adoption, blender_exporter, reconstruction.
#  Description:
#    render, compare, and round-trip Blender outputs against reconstruction
#    evidence and source observations
#  User intention:
#    render, compare, and round-trip Blender outputs against reconstruction
#    evidence and source observations (from stated)
# ============================================================================
from pathlib import Path
from typing import Any, Dict, List, Optional
from photogrammetry_to_blender_adoption import utils


class Reconstruction:
    """Represents photogrammetric reconstruction evidence and mesh data."""
    def __init__(self, data: Optional[Dict[str, Any]] = None):
        self.data = data or {"meshes": [], "cameras": [], "textures": []}
        self.original = dict(self.data)
        self.loaded = dict(self.data)

    def get_data(self) -> Dict[str, Any]:
        return self.data

    def load(self, path: str) -> None:
        self.loaded = {"meshes": [{"path": str(path)}], "cameras": [], "textures": []}

    def get_original_reconstruction(self) -> Dict[str, Any]:
        return self.original

    def get_loaded_reconstruction(self) -> Dict[str, Any]:
        return self.loaded

    def clean_up(self, path: str) -> None:
        p = Path(path)
        if p.exists():
            p.unlink(missing_ok=True)

    def verify_data(self, data: Dict[str, Any]) -> bool:
        return bool(data)


class BlenderExporter:
    """Handles exporting geometry and rendering scenes for validation."""
    def __init__(self, options: Optional[Dict[str, Any]] = None):
        self.options = options or {}
        self.last_export = ""

    def export(self, export_path: Optional[str] = None, data: Optional[Any] = None) -> Dict[str, Any]:
        if export_path:
            self.last_export = export_path
            Path(export_path).write_text("# Mock export", encoding="utf-8")
        return {"exported": True, "path": export_path or "scene.glb"}

    def setup_scene(self, reconstruction: Any) -> None:
        pass

    def render_scene(self) -> None:
        pass

    def save_rendered_image(self, image_path: str) -> None:
        Path(image_path).touch(exist_ok=True)


class ValidationAndRoundtrip:
    """
    Intention: Render, compare, and round-trip Blender outputs against reconstruction evidence and source observations
    """
    
    def __init__(self, reconstruction: Optional[Reconstruction] = None, blender_exporter: Optional[BlenderExporter] = None):
            self.reconstruction = reconstruction or Reconstruction()
            self.blender_exporter = blender_exporter or BlenderExporter()
            self._reconstruction = self.reconstruction
            self._blender_exporter = self.blender_exporter
    
    def validate(self, blender_output):
            """
            Intention: Compare Blender output against reconstruction evidence and source observations
            """
            # Get the reconstruction and Blender exporter instances
            reconstruction = self.reconstruction
            blender_exporter = self.blender_exporter

            # Export the Blender output to a reconstruction file
            export_path = "temp_reconstruction.obj"
            blender_exporter.export(export_path, blender_output)

            # Load the exported reconstruction file into the Reconstruction instance
            reconstruction.load(export_path)

            # Compare the loaded reconstruction with the original reconstruction
            original_reconstruction = reconstruction.get_original_reconstruction()
            loaded_reconstruction = reconstruction.get_loaded_reconstruction()

            # Check if the loaded reconstruction matches the original reconstruction
            if loaded_reconstruction == original_reconstruction:
                print("Validation passed: The loaded reconstruction matches the original reconstruction.")
            else:
                print("Validation failed: The loaded reconstruction does not match the original reconstruction.")
                print("Original reconstruction:")
                utils.print_reconstruction(original_reconstruction)
                print("Loaded reconstruction:")
                utils.print_reconstruction(loaded_reconstruction)

            # Clean up the temporary reconstruction file
            reconstruction.clean_up(export_path)
    
    def round_trip(self):
            """
            Intention: Round-trip reconstruction data through Blender and back to verify integrity
            """
            # Get the reconstruction data
            reconstruction_data = self.reconstruction.get_data()

            # Export the reconstruction data to Blender
            blender_exporter = BlenderExporter()
            blender_exporter.export(reconstruction_data)

            # Render the Blender scene
            self.render()

            # Export the Blender scene back to reconstruction data
            round_trip_data = self.blender_exporter.export()

            # Compare the original and round-trip reconstruction data
            utils.compare_reconstruction_data(reconstruction_data, round_trip_data)

            # Verify the integrity of the round-trip data
            self.reconstruction.verify_data(round_trip_data)
    
    def render(self):
            """
            Intention: Render the reconstruction in Blender for visual validation
            """
            # Get the BlenderExporter instance
            blender_exporter = self._blender_exporter

            # Set up Blender scene with reconstruction data
            blender_exporter.setup_scene(self._reconstruction)

            # Render the scene
            blender_exporter.render_scene()

            # Save the rendered image
            rendered_image_path = utils.generate_unique_filename("rendered_image.png")
            blender_exporter.save_rendered_image(rendered_image_path)

            # Return the path to the rendered image
            return rendered_image_path