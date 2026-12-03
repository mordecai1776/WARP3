# What the code needs

Every package imported anywhere in the tree that is neither Python's own nor this tree's. Made by `bench/clarity_maps.py` on Python 3.11; the versions are the ones installed on the machine it was run on.

| module | installed as | files that import it | one of them |
|---|---|---:|---|
| `numpy` | numpy 2.4.4 | 469 | `bench/float_fields_bench.py` |
| `torch` | torch 2.11.0+cu128 | 425 | `projects/adaptive_layers_by_attention/front_rig/carried.py` |
| `pytest` | pytest 9.0.3 | 311 | `design/tests/test_every_by_hand_tool_imports.py` |
| `PIL` | pillow 12.2.0 | 123 | `projects/behemoth_eye/eye/augment.py` |
| `PySide6` | PySide6 6.11.2 | 55 | `projects/adaptive_layers_by_attention/src/adaptive_layers/desktop_gui.py` |
| `adaptive_layers` | not installed here | 48 | `projects/adaptive_layers_by_attention/check_status.py` |
| `psutil` | psutil 7.2.2 | 35 | `projects/adaptive_layers_by_attention/src/adaptive_layers/analysis.py` |
| `qfluentwidgets` | PySide6-Fluent-Widgets 1.11.3 | 30 | `warp2/app/pages/capability.py` |
| `transformers` | transformers 4.57.6 | 20 | `warp2/house/held_small/picture_parts.py` |
| `numba` | numba 0.68.1 | 10 | `projects/behemoth_eye/eye/held_small/zipf_lane.py` |
| `pygame` | not installed here | 9 | `projects/game_builder/found/asteroids.py` |
| `safetensors` | safetensors 0.8.0 | 9 | `warp2/house/held_small/tests/test_a_house_model_is_kept_small_and_loaded_from_there.py` |
| `tokenizers` | tokenizers 0.22.2 | 8 | `warp2/house/held_small/tests/test_a_house_model_is_kept_small_and_loaded_from_there.py` |
| `pandas` | not installed here | 7 | `projects/adaptive_layers_by_attention/src/adaptive_layers/desktop_gui.py` |
| `peft` | peft 0.20.0 | 7 | `warp2/house/held_small/adapter_on.py` |
| `accelerate` | accelerate 1.14.0 | 6 | `warp2/house/held_small/filled.py` |
| `bpy` | not installed here | 6 | `projects/image_video_to_blender/blender_material_pipeline.py` |
| `torchvision` | torchvision 0.26.0+cu128 | 6 | `projects/adaptive_layers_by_attention/front_rig/run.py` |
| `cryptography` | cryptography 50.0.2 | 5 | `warp2/nexus/family.py` |
| `small_model` | not installed here | 5 | `projects/centering_image/tests/test_display_rule.py` |
| `diffusers` | diffusers 0.39.0 | 4 | `warp2/house/held_small/picture_parts.py` |
| `tomli_w` | tomli_w 1.2.0 | 4 | `projects/adaptive_layers_by_attention/src/adaptive_layers/config.py` |
| `pyqtgraph` | pyqtgraph 0.14.0 | 3 | `warp2/app/parts/chart.py` |
| `rich` | rich 15.0.0 | 3 | `projects/adaptive_layers_by_attention/src/adaptive_layers/cli.py` |
| `tomli` | not installed here | 3 | `projects/adaptive_layers_by_attention/src/adaptive_layers/config.py` |
| `typer` | typer 0.25.1 | 3 | `projects/adaptive_layers_by_attention/src/adaptive_layers/cli.py` |
| `apex` | not installed here | 2 | `projects/miniapex/src/apex/core/__init__.py` |
| `pypdf` | pypdf 7.1.1 | 2 | `warp2/research/tests/test_a_paper_is_kept_whole_or_says_where_it_is.py` |
| `EMA` | not installed here | 1 | `projects/miniapex/src/miniapex/front.py` |
| `HiddenBank` | not installed here | 1 | `projects/miniapex/src/miniapex/front.py` |
| `OpenGL` | not installed here | 1 | `projects/game_builder/found/pac_man.py` |
| `PopUpGraph` | not installed here | 1 | `projects/miniapex/src/miniapex/front.py` |
| `ai` | not installed here | 1 | `projects/game_builder/found/frogger.py` |
| `airllm` | airllm 3.1.0 | 1 | `warp2/models/airllm.py` |
| `arcade` | not installed here | 1 | `projects/game_builder/found/frogger.py` |
| `artifact` | not installed here | 1 | `projects/miniapex/_retired_phantom_tests/test_001.py` |
| `artifactory` | not installed here | 1 | `projects/miniapex/_retired_phantom_tests/test_001.py` |
| `brain` | not installed here | 1 | `projects/game_builder/found/snake.py` |
| `compositecore` | not installed here | 1 | `projects/game_builder/found/rogue.py` |
| `conf` | not installed here | 1 | `projects/game_builder/found/frogger.py` |
| `config` | not installed here | 1 | `projects/game_builder/found/t.py` |
| `cv2` | not installed here | 1 | `projects/game_builder/found/t.py` |
| `display` | not installed here | 1 | `projects/game_builder/found/frogger.py` |
| `game` | not installed here | 1 | `projects/game_builder/found/frogger.py` |
| `huggingface_hub` | huggingface_hub 0.36.2 | 1 | `warp2/house/fetch_model.py` |
| `igraph` | igraph 1.0.0 | 1 | `warp2/webs/use_webs.py` |
| `leidenalg` | leidenalg 0.12.0 | 1 | `warp2/webs/use_webs.py` |
| `mapa` | not installed here | 1 | `projects/game_builder/found/dig_dug.py` |
| `mathutils` | not installed here | 1 | `projects/image_video_to_blender/blender_material_pipeline.py` |
| `matplotlib` | not installed here | 1 | `projects/adaptive_layers_by_attention/tools/plot_run.py` |
| `mcp` | not installed here | 1 | `warp2/external.py` |
| `mss` | not installed here | 1 | `projects/game_builder/found/t.py` |
| `project` | not installed here | 1 | `projects/adaptive_layers_by_attention/_retired_phantom_tests/test_002.py` |
| `pyflakes` | pyflakes 3.4.0 | 1 | `projects/single_point_of_truth/tests/test_no_undefined_names.py` |
| `scipy` | scipy 1.17.1 | 1 | `projects/behemoth_eye/eye/sound_head/makers.py` |
| `settings` | not installed here | 1 | `projects/game_builder/found/q_bert.py` |
| `source` | not installed here | 1 | `projects/game_builder/found/galaga.py` |
| `test_depth_lessons` | not installed here | 1 | `warp2/work/side/tests/test_depth_receipt_names_the_eye_home.py` |
| `test_hierarchy` | not installed here | 1 | `warp2/app/tests/test_eye_tree.py` |
| `test_reader_yes_chance` | not installed here | 1 | `projects/centering_image/tests/test_a_failed_reader_says_what_it_said.py` |
| `test_training` | not installed here | 1 | `projects/centering_image/tests/test_spaces.py` |
| `typing_extensions` | typing_extensions 4.15.0 | 1 | `projects/adaptive_layers_by_attention/_retired_phantom_tests/test_001.py` |
| `util` | not installed here | 1 | `projects/game_builder/found/asteroids.py` |
| `websockets` | not installed here | 1 | `projects/game_builder/found/dig_dug.py` |
