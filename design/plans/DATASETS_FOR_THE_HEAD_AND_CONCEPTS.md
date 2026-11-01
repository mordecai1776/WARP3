# Wiring the dataset generation system to the picture head and the concept pairs — plan (2026-10-28)

Andrew, 2026-10-28 03:16: "Let's do 1 and get a broader dataset on it and look for one online that was meant for it and
then look into wiring the dataset generation system to this part of the eye as well as the normal concept pairs."

## What the misses showed (lens bending +0.1, half size, 966 lessons)
- The correction helped NYU 97%, references 84%, Hypersim 63%, curated 60%, DIV2K 58%, image references 56%,
  pulled 23%, Blender renders 4%.
- Blender renders are 192 x 192, one smooth object on a plain background: a faint bend changes almost nothing, so any
  correction only adds error. They come every 8th lesson, so 10 wins in a row almost never happens.
- The quarter of lessons where the bend changed the picture least: 13% helped, much worse than leaving it. The
  quarter where it showed most: 84% helped, 17% of the error taken away.

## Done (BUILD_LOG 835)
- Broader pictures: Flickr2K (2,650 2K photos) and Urban100 (100 city photos, straight lines everywhere) join DIV2K as
  hub sources; listings follow the hub's pages.
- Meant for it: the Lensfun database (6,457 measured distortion profiles of real lenses, the one darktable, Hugin and
  GIMP correct with) — each fitted to the lens model; the lens's second term is now a real lens's.
- Searched and not found: a public dataset of real photos paired with their undistorted truth. The papers' sets
  (GeoProj on Places2, Deep-BrownConrady's CPS) are made by distorting pictures, as ours is, or are not released.

## The dataset generation system as it is
- warp2/train/dataset_curator.py `DatasetCurator`: `discover_and_create_needed(topics)` pulls hub datasets and web
  media for each topic, scores their quality (`compute_image_quality`), keeps the best, and builds
  state/datasets/curated_<topic>/ with a manifest; `ingest_into_visual_learning` puts them in as references.
- The concept pairs use only part of it: warp2/ask/eye_trainer.py `_find_verified_references` calls
  `search_internet_media` for a subject's missing parts, then reader-checks them. `discover_and_create_needed` is not
  called for concepts. The picture head does not use it at all.

## Proposed wiring
1. **The head asks for what each kind needs.** Each kind names the pictures it shows best in (lens: straight lines —
   buildings, rooms, streets; compression: fine texture, text; noise: dark scenes ...). When a kind's misses
   gather on pictures with nothing to see (as above), the lessons ask the curator for those topics; the curated
   datasets become one more picture source in AllPictures, taking their turn.
2. **Nothing to see is not a lesson to fail.** Pictures whose detail is too low for a kind (the curator's own quality
   score, or how much the error changed the picture) still teach, but are left out of the pass streak — the same as
   the head leaving what it cannot see unknown. (This is the pass-rule change; it waits for Andrew's word.)
3. **Concept pairs get whole datasets, not a few references.** When a concept is new or weak, its trainer calls
   `discover_and_create_needed([subject, its parts])`; the curated dataset is taught to the concept, every picture
   first through the picture head so the concept learns the true picture.
4. Each step: archive, a test that fails on the old code, CHECK_FIXES, BUILD_LOG, a restart between turns.
