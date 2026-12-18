# `projects/photogrammetry_to_blender_adoption`

6 files of code (1,066 lines), 1 test files (81 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `projects/photogrammetry_to_blender_adoption/method_transfer.py` (135 lines)

identify which photogrammetry methods are proven and define their reusable Blender interfaces

- **Used by:** nothing yet; written for its work unit
- **Uses:** os re dataclasses typing
- **User intention:** identify which photogrammetry methods are proven and define their reusable Blender interfaces (from: stated)

### `projects/photogrammetry_to_blender_adoption/random_materials.py` (37 lines)

This project's random training: the same random Blender scenes, with the Eye asked and taught about how each surface is finished — matte, glossy or metal — which is what adopting materials into Blender is about. The Eye is this project's model, the same one Eye as everywhere else.

- **Used by:** warp2/work/side/blender.py (BlenderStep, one turn at a time), warp2/refine/wants.py (`wanted` — what it looks for online).
- **Uses:** projects/image_video_to_blender/random_training.py (RandomTraining — random scenes, Blender, the Eye), projects/image_video_to_blender/random_scene.py (FINISHES).
- **User intention:** 2026-09-24: the Eye "should be in the 2 blender projects as a model and those should be doing random training."

### `projects/photogrammetry_to_blender_adoption/reconstruction_import.py` (406 lines)

bring meshes, cameras, textures, confidence maps, and reconstruction metadata into Blender

- **Used by:** nothing yet — it is new.
- **Uses:** bpy, json, os, pathlib, shutil.
- **User intention:** bring meshes, cameras, textures, confidence maps, and reconstruction metadata into Blender (from stated)

### `projects/photogrammetry_to_blender_adoption/reusable_blender_tools.py` (203 lines)

Package the adopted photogrammetry process as repeatable Blender scripts, operators, scene templates, and export rules.

- **Used by:** Blender asset workflows, CLI runners, and pipeline tests.
- **Uses:** json, os, pathlib, typing. (bpy when running inside Blender)
- **User intention:** Make photogrammetry adoption into Blender reproducible, automated, and repeatable across varied input captures.

### `projects/photogrammetry_to_blender_adoption/utils.py` (132 lines)

Common utility functions for photogrammetry reconstruction data, matrix transformations, confidence normalization, and inspection.

- **Used by:** uncertainty_visualization.py, validation_and_roundtrip.py, tests.
- **Uses:** json, math, pathlib, typing.
- **User intention:** Clean shared helpers across Blender photogrammetry adoption modules.

### `projects/photogrammetry_to_blender_adoption/validation_and_roundtrip.py` (153 lines)

render, compare, and round-trip Blender outputs against reconstruction evidence and source observations

- **Used by:** nothing yet — it is new.
- **Uses:** photogrammetry_to_blender_adoption, blender_exporter, reconstruction.
- **User intention:** render, compare, and round-trip Blender outputs against reconstruction evidence and source observations (from stated)

## Tests

- `projects/photogrammetry_to_blender_adoption/tests/test_photogrammetry_adoption.py` - Unit tests for photogrammetry adoption into Blender workflows.
