# `projects/image_video_to_blender`

20 files of code (3,284 lines), 6 test files (608 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `projects/image_video_to_blender/approval_and_human_review.py` (18 lines)

_(no description in its header)_


### `projects/image_video_to_blender/batch_pace.py` (116 lines)

The pace of the random Blender training, learned from its own log. The batch grows smoothly when turns go well (at most double the last one) and halves after a turn that ran out of time. Blender's wait is learned the way TCP learns its retransmission timer (RFC 6298): a smoothed time per scene plus four times its spread, doubled for each time-out in a row, and falling back once a turn finishes again.

- **Used by:** random_training.py (RandomTraining.turn — how many scenes a turn makes, and how long Blender may take for them).
- **Uses:** stdlib json, math, pathlib.
- **User intention:** "instead of hard limits there should be a design to make the need to have said limit not exist"; model and tool limits "adaptive — when everything fails, try again with more time". Found 2026-10-09: a turn sized by all the time since the last turn asked Blender for thousands of scenes and held the warp for about 10 hours.

### `projects/image_video_to_blender/blender_material_pipeline.py` (71 lines)

_(no description in its header)_


### `projects/image_video_to_blender/blender_training_bridge.py` (289 lines)

Bridge Blender 3D rendering and synthetic photogrammetry outputs directly into the Behemoth Eye training curriculum and visual learning store.

- **Used by:** warp2/work/side/blender.py (BlenderStep — teaching the Eye real Blender renders), random_training.py, the photogrammetry project's random_materials.py, Behemoth Eye training loop, centering_image curriculum.
- **Uses:** random_scene.py (batch_script), bounded_run.py (run_bounded — Blender held to its time, its whole tree ended); json, math, os, pathlib, subprocess, sys, typing; PIL (whether a picture came out whole); environment_and_compute_probe.py (loaded on bridge construction, not topic metadata reads).
- **User intention:** "get the eye and other models training on them... where it just retrains until it passes."

### `projects/image_video_to_blender/bounded_run.py` (83 lines)

Runs an outside program (Blender) for at most the time it was given, and when that time is up ends the program AND everything it started. Its output goes to a file, not a pipe, so nothing left holding a pipe can keep the warp waiting after the kill.

- **Used by:** blender_training_bridge.py (BlenderTrainingBridge.render_scenes).
- **Uses:** stdlib os, signal, subprocess, sys, tempfile, time.
- **User intention:** long waits for a possible failure are not acceptable. Found 2026-10-09: the warp sat about 10 hours inside one Blender render; `subprocess.run(..., timeout=)` with captured output can hang after the kill while another process still holds the pipe (cpython issue #82388).

### `projects/image_video_to_blender/environment_and_compute_probe.py` (161 lines)

Detect Blender, FFmpeg, reconstruction tools, GPU, VRAM, storage, and available degraded execution paths across Windows and cross-platform.

- **Used by:** pipeline runners, diagnostics, and build checks.
- **Uses:** os, pathlib, platform, psutil, shutil, subprocess, sys.
- **User intention:** Honest capability assessment of host environment so workloads are routed to GPU or CPU fallbacks appropriately.

### `projects/image_video_to_blender/evaluation_corpus.py` (138 lines)

maintain representative image and video samples with expected quality checks for regression testing

- **Used by:** regression testing pipelines
- **Uses:** os, pathlib, pandas, typing.
- **User intention:** maintain representative image and video samples with expected quality checks for regression testing

### `projects/image_video_to_blender/export_and_delivery.py` (194 lines)

produce blend, GLB/GLTF, FBX, OBJ, textures, preview renders, and a human-readable delivery report

- **Used by:** projects/image_video_to_blender/tests/test_image_video_blender.py
- **Uses:** json os pathlib shutil typing uuid
- **User intention:** produce blend, GLB/GLTF, FBX, OBJ, textures, preview renders, and a human-readable delivery report (from: stated)

### `projects/image_video_to_blender/eye_model.py` (52 lines)

The Eye as the model of the Blender projects: it is asked what a picture is (which of the names it knows fits best), taught what a picture really is, and saved. There is one Eye for the whole machine — this is that Eye, reached from here, not a copy of it.

- **Used by:** projects/image_video_to_blender/random_training.py, projects/photogrammetry_to_blender_adoption/random_materials.py.
- **Uses:** projects/behemoth_eye/eye/warp_pictures.py (EyePictures — the WARP's one Eye, as a picture model); stdlib pathlib.
- **User intention:** 2026-09-24: the Eye "should be in the 2 blender projects as a model"; the point of the Eye is to take over all of the jobs, with the other models as backup.

### `projects/image_video_to_blender/geometry_texture_validation.py` (598 lines)

measure mesh completeness, normals, scale, UVs, texture coverage, resolution, and missing regions

- **Used by:** nothing yet — it is new.
- **Uses:** math, typing.
- **User intention:** measure mesh completeness, normals, scale, UVs, texture coverage, resolution, and missing regions (from stated)

### `projects/image_video_to_blender/input_ingestion.py` (61 lines)

Validated image/video input preparation for the reconstruction pipeline.


### `projects/image_video_to_blender/interstellar_observation_research.py` (247 lines)

Research and implement sparse-observation interstellar and deep-space reconstruction using stereo, stereophotoclinometry, silhouettes, rotation, radar/lidar constraints, uncertainty, and provenance.

- **Used by:** multiscale_physics_simulation.py, probabilistic_atomic_structure_model.py, tests.
- **Uses:** json, math, os, pathlib, typing.
- **User intention:** Enable robust shape and trajectory reconstruction for distant or interstellar bodies from sparse, tumbling, and multi-sensor space observations without falsely claiming certainty where coverage is lacking.

### `projects/image_video_to_blender/material_generation.py` (170 lines)

Create and connect physically based material nodes, image textures, masks, roughness, normal, and displacement data.

- **Used by:** blender_material_pipeline.py, export_and_delivery.py, tests.
- **Uses:** json, os, pathlib, typing. (bpy when running in Blender)
- **User intention:** Turn raw photographic surface captures into physically accurate PBR shader networks that render realistically in Blender Cycles and EEVEE.

### `projects/image_video_to_blender/multiscale_physics_simulation.py` (120 lines)

connect optical and microscopic observations to simulated material structure across scales and preserve uncertainty between levels

- **Used by:** nothing yet — it is new.
- **Uses:** numpy, image_video_to_blender.common, image_video_to_blender.microscopic, image_video_to_blender.coarse, image_video_to_blender.physical.
- **User intention:** connect optical and microscopic observations to simulated material structure across scales and preserve uncertainty between levels (from stated)

### `projects/image_video_to_blender/photogrammetry_reconstruction.py` (68 lines)

Photogrammetry handoff and reconstruction planning.

- **Used by:** nothing yet; written for its work unit
- **Uses:** json shutil pathlib
- **User intention:** reconstruct a textured 3D object from images or video and export geometry, cameras, and texture data (from: stated)

### `projects/image_video_to_blender/provenance_and_reproducibility.py` (83 lines)

_(no description in its header)_


### `projects/image_video_to_blender/random_scene.py` (257 lines)

Random Blender scenes: a shape at a random size and turn, in a random colour and finish, lit from a random side and seen from a random place. Each scene says what it is (shape, colour, finish) so what the Eye is taught is always true of the picture. And the Blender script that renders a whole batch of them in one start of Blender.

- **Used by:** projects/image_video_to_blender/random_training.py, projects/photogrammetry_to_blender_adoption/random_materials.py, projects/image_video_to_blender/tests.
- **Uses:** projects/image_video_to_blender/blender_training_bridge.py (PRIMITIVES — the shapes Blender makes on its own); stdlib dataclasses, pathlib, random.
- **User intention:** 2026-09-24: the Eye "should be in the 2 blender projects as a model and those should be doing random training."

### `projects/image_video_to_blender/random_training.py` (173 lines)

One turn of random training for this project's model, the Eye: a batch of random scenes is rendered by Blender, the Eye is asked what each is, then taught what each really is — its shape, its colour and its finish. How often it was already right is written down each turn, so whether it is learning is a number anyone can read. The batch is as big as the turn's time allows, measured from what the last batch cost.

- **Used by:** warp2/work/side/blender.py (BlenderStep, one turn at a time), warp2/refine/wants.py (`wanted` — what it looks for online), projects/photogrammetry_to_blender_adoption/random_materials.py (the same turn, asked about finishes instead of shapes).
- **Uses:** random_scene.py (RandomScene), batch_pace.py (BatchPace — batch size and Blender's wait, learned), blender_training_bridge.py (BlenderTrainingBridge.render_scenes), eye_model.py (BlenderEye); stdlib json, pathlib, time.
- **User intention:** 2026-09-24: the Eye "should be in the 2 blender projects as a model and those should be doing random training."

### `projects/image_video_to_blender/reconstruction_modes.py` (273 lines)

Support multi-image/video photogrammetry plus a lower-confidence single-image fallback, with the method and confidence recorded.

- **Used by:** input_ingestion.py, photogrammetry_reconstruction.py, pipeline tests.
- **Uses:** json, math, os, pathlib, typing.
- **User intention:** Allow flexible reconstruction across whatever visual evidence is available: high-confidence multi-view tracks when possible, or single-image monocular estimation when only a single frame exists, always recording the confidence.

### `projects/image_video_to_blender/structure_formation_prediction.py` (112 lines)

_(no description in its header)_


## Tests

- `projects/image_video_to_blender/tests/test_a_blender_turn_ends_when_its_time_does.py` - BUILD_LOG 931.
- `projects/image_video_to_blender/tests/test_a_half_written_render_is_not_taught.py` - BUILD_LOG 1054. Blender cut off mid-write leaves a 0-byte or broken picture.
- `projects/image_video_to_blender/tests/test_batch_pace.py` - The Blender batch grows smoothly and shrinks after a time-out; Blender's wait is learned (RFC 6298) and doubles after time-outs; a run past its time is ended with everything it started, and the call returns.
- `projects/image_video_to_blender/tests/test_image_video_blender.py` - Unit tests for image_video_to_blender pipeline components.
- `projects/image_video_to_blender/tests/test_metadata_imports.py` - topic reads avoid compute dependencies; real bridge creation probes.
- `projects/image_video_to_blender/tests/test_random_training.py` - Random scenes say what they are; a turn asks the Eye first, teaches it the truth, writes down how often it was already right, sizes the next batch from what this one cost, and teaches nothing Blender did not draw.
