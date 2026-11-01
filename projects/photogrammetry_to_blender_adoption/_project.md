# Project: photogrammetry_to_blender_adoption

**Path:** projects/photogrammetry_to_blender_adoption/_project.md

- **What it is for:** adopt validated photogrammetry, probabilistic reconstruction, uncertainty, materials, and provenance methods into Blender asset workflows
- **State:** open
- **Areas:** 7 (7 files present, 100%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| material_and_texture_adoption | transfer calibrated textures, masks, normals, roughness, and material hypotheses into Blender node graphs | `projects/photogrammetry_to_blender_adoption/material_and_texture_adoption.py` | yes |
| method_transfer | identify which photogrammetry methods are proven and define their reusable Blender interfaces | `projects/photogrammetry_to_blender_adoption/method_transfer.py` | yes |
| multiscale_asset_representation | preserve coarse, detailed, microscopic, and probabilistic representations as linked Blender asset levels | `projects/photogrammetry_to_blender_adoption/multiscale_asset_representation.py` | yes |
| reconstruction_import | bring meshes, cameras, textures, confidence maps, and reconstruction metadata into Blender | `projects/photogrammetry_to_blender_adoption/reconstruction_import.py` | yes |
| reusable_blender_tools | package the adopted process as repeatable Blender scripts, operators, scene templates, and export rules | `projects/photogrammetry_to_blender_adoption/reusable_blender_tools.py` | yes |
| uncertainty_visualization | show coverage, confidence, missing regions, and inferred versus measured geometry inside Blender | `projects/photogrammetry_to_blender_adoption/uncertainty_visualization.py` | yes |
| validation_and_roundtrip | render, compare, and round-trip Blender outputs against reconstruction evidence and source observations | `projects/photogrammetry_to_blender_adoption/validation_and_roundtrip.py` | yes |

This card is written from the store every time it changes, so it cannot say something the store does not.
