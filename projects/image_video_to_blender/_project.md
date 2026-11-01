# Project: image_video_to_blender

**Path:** projects/image_video_to_blender/_project.md

- **What it is for:** turn images or video into finished Blender 3D objects with geometry, textures, materials, and render-ready output
- **State:** open
- **Areas:** 22 (22 files present, 100%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| approval_and_human_review | pause for review when quality or confidence is below threshold and record approval, rejection, and requested corrections | `projects/image_video_to_blender/approval_and_human_review.py` | yes |
| artifact_contracts | define the files, metadata, schemas, and handoff rules produced between every pipeline stage | `projects/image_video_to_blender/artifact_contracts.py` | yes |
| blender_asset_build | automate Blender import, cleanup, normals, origin, scale, UV setup, scene organization, and saved blend creation | `projects/image_video_to_blender/blender_asset_build.py` | yes |
| blender_material_pipeline | bring the reconstruction into Blender, build materials and textures, clean the asset, and produce a usable blend and render | `projects/image_video_to_blender/blender_material_pipeline.py` | yes |
| environment_and_compute_probe | detect Blender, FFmpeg, reconstruction tools, GPU, VRAM, storage, and available degraded execution paths | `projects/image_video_to_blender/environment_and_compute_probe.py` | yes |
| evaluation_corpus | maintain representative image and video samples with expected quality checks for regression testing | `projects/image_video_to_blender/evaluation_corpus.py` | yes |
| export_and_delivery | produce blend, GLB/GLTF, FBX, OBJ, textures, preview renders, and a human-readable delivery report | `projects/image_video_to_blender/export_and_delivery.py` | yes |
| formula_and_rule_extraction | derive interpretable formulas or governing rules from validated simulations and observations, with dimensional and held-out checks | `projects/image_video_to_blender/formula_and_rule_extraction.py` | yes |
| frame_quality_and_coverage | score blur, duplicates, obstruction, lighting, viewpoint coverage, and object visibility before reconstruction | `projects/image_video_to_blender/frame_quality_and_coverage.py` | yes |
| geometry_texture_validation | measure mesh completeness, normals, scale, UVs, texture coverage, resolution, and missing regions | `projects/image_video_to_blender/geometry_texture_validation.py` | yes |
| input_ingestion | accept image sets or video, extract usable frames, and validate coverage and quality | `projects/image_video_to_blender/input_ingestion.py` | yes |
| interstellar_observation_research | research and implement sparse-observation interstellar and deep-space reconstruction using stereo, stereophotoclinometry, silhouettes, rotation, radar or lidar constraints, uncertainty, and provenance | `projects/image_video_to_blender/interstellar_observation_research.py` | yes |
| material_generation | create and connect physically based material nodes, image textures, masks, roughness, normal, and displacement data | `projects/image_video_to_blender/material_generation.py` | yes |
| multiscale_physics_simulation | connect optical and microscopic observations to simulated material structure across scales and preserve uncertainty between levels | `projects/image_video_to_blender/multiscale_physics_simulation.py` | yes |
| photogrammetry_reconstruction | reconstruct a textured 3D object from images or video and export geometry, cameras, and texture data | `projects/image_video_to_blender/photogrammetry_reconstruction.py` | yes |
| probabilistic_atomic_structure_model | infer atomic or near-atomic structure as probability distributions over geometry, bonds, defects, and states rather than claiming one certain reconstruction | `projects/image_video_to_blender/probabilistic_atomic_structure_model.py` | yes |
| probability_provenance_and_tests | track priors, likelihoods, posterior uncertainty, assumptions, reproducibility, and falsification tests for every inferred structure | `projects/image_video_to_blender/probability_provenance_and_tests.py` | yes |
| provenance_and_reproducibility | record input hashes, selected frames, tool versions, settings, seeds, artifacts, warnings, and rerun information | `projects/image_video_to_blender/provenance_and_reproducibility.py` | yes |
| reconstruction_modes | support multi-image/video photogrammetry plus a lower-confidence single-image fallback, with the method and confidence recorded | `projects/image_video_to_blender/reconstruction_modes.py` | yes |
| rerun_and_recovery | resume from the last valid artifact, cache completed stages, isolate failures, and rerun deterministically | `projects/image_video_to_blender/rerun_and_recovery.py` | yes |
| structure_formation_prediction | learn when observed conditions will form or transform a structure during use, with time, environment, and confidence recorded | `projects/image_video_to_blender/structure_formation_prediction.py` | yes |
| synthetic_atomic_training_data | generate controlled synthetic structures, observations, noise, occlusion, and sensor models for training and held-out evaluation | `projects/image_video_to_blender/synthetic_atomic_training_data.py` | yes |

This card is written from the store every time it changes, so it cannot say something the store does not.
