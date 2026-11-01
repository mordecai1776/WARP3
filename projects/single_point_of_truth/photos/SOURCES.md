# The photographs

Five real images, shown in the run's PHOTOS tab at every measured rung beside an
untrained control. **Nothing here is scored** — a photograph has no target mask,
so there is no AUC, no excess and no p-value, and nothing from this folder
reaches a row, a report or any test. See `spot/photos.py` and the EXPLORATORY
section of `docs/ANALYSIS_PLAN.md`.

They were chosen to differ in the KIND of structure they carry, because the
question is what the per-pixel map keys on:

| file | structure | why it earns a slot |
|---|---|---|
| `01_coast_rock.png` | natural, mixed | dense rock texture, smooth sky, wet reflections — many scales at once |
| `02_old_growth_forest.png` | organic, high-frequency | bark, moss and foliage; almost no straight lines anywhere |
| `03_ornate_facade.png` | man-made, straight | cornices, window frames, roof tiles — the closest thing to a wireframe |
| `04_locomotive_gear.png` | man-made, near-monochrome | connecting rods and spoked wheels; also a colour-invariance probe |
| `05_motherboard.png` | man-made, fine repeated | traces and packages at the finest scale of the five |

## Provenance

`01_coast_rock.png` is a crop of the desktop wallpaper on this machine.

The other four are from Wikimedia Commons, captured on screen because the image
bytes could not be fetched directly:

- [File:Old growth forest scenic.jpg](https://commons.wikimedia.org/wiki/File:Old_growth_forest_scenic.jpg)
- [File:Ornate facade (6016209115).jpg](https://commons.wikimedia.org/wiki/File:Ornate_facade_(6016209115).jpg)
- [File:Steam locomotive running gear.jpg](https://commons.wikimedia.org/wiki/File:Steam_locomotive_running_gear.jpg)
- [File:Computer Motherboard Closeup.jpg](https://commons.wikimedia.org/wiki/File:Computer_Motherboard_Closeup.jpg)

Check each file page for its licence before reusing these outside this project.

## Adding your own

Drop any `.png/.jpg/.jpeg/.bmp/.webp` into this folder. They appear at the next
measured rung with no code change, sorted by filename — so prefix with a number
if you want a particular order. Keep the set FIXED once a run is going: the
whole point is that a change between rung 147 and rung 100,000 is the model
changing and never the picture.
