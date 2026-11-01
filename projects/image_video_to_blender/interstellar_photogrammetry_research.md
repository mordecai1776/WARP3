# Interstellar and deep-space photogrammetry research brief

## Scope

For a truly interstellar object, ordinary terrestrial photogrammetry assumptions
break: observations are sparse, the object may rotate or tumble, illumination
changes, scale may be uncertain, and the camera trajectory and timing are part
of the reconstruction. The practical engineering target is therefore a
multi-sensor, uncertainty-aware shape-reconstruction pipeline that can still
produce a Blender asset when coverage is incomplete.

## Methods the pipeline must support

### 1. Stereophotogrammetry and landmark bundle adjustment

Match stable surface landmarks across calibrated observations and jointly solve
camera pose, object pose, landmark positions, and shape. Keep the observation
time, camera calibration, ephemeris, and residual error with every landmark.
NASA/JPL work on Bennu demonstrates that stereo matching can merge observations
with different resolutions and can recover geometry without prior camera
calibration in some mission conditions.

### 2. Stereophotoclinometry (SPC)

Use changes in illumination as well as viewpoint. SPC builds local maplets from
stereo images and photometric slope cues, then registers those maplets onto a
global shape. ESA's Rosetta shape work used landmarks and maplets for navigation
and science, making this especially relevant when full stereo coverage is not
available.

### 3. Silhouette and visual-hull constraints

Extract the object's limb from each view and intersect the resulting cones to
constrain the global envelope. This is robust at long range but cannot recover
concavities hidden from every silhouette, so it must be marked as a lower-detail
prior rather than a complete mesh.

### 4. Active range, laser, and radar constraints

Where available, merge laser altimetry, delay-Doppler radar, or other range data
with imagery. NASA's Bennu products combine imagery with OLA-derived terrain,
and radar shape inversion has recovered multi-lobed asteroid models when signal,
orientation coverage, and spatial resolution are sufficient.

### 5. Rotation and light-curve constraints

Treat time as geometry: estimate spin state, tumbling, and phase angle, then use
light curves and repeated views to constrain unseen shape. A tumbling body needs
a time-varying pose model, not a single static camera ring.

### 6. Uncertainty and incomplete coverage

Every vertex, texture region, and inferred surface must carry coverage and
confidence metadata. Regions with weak stereo, weak photometric signal, or no
observation must be visibly marked in Blender and must not be silently filled in
as measured truth.

## Required WARP2 additions

- Store camera calibration, ephemeris, timestamps, illumination geometry, and
  sensor provenance in the artifact contract.
- Add a time-varying pose/rotation stage before mesh fusion.
- Keep a global coarse shape and local high-resolution maplets as separate
  resolutions that can be refined independently.
- Support silhouette-only, stereo, SPC, and sensor-fusion quality levels.
- Use bundle-adjustment residuals, landmark reprojection error, stereo coverage,
  and sensor agreement as objective quality metrics.
- Export uncertainty masks and coverage heatmaps into the Blender scene.
- Preserve multiple hypotheses when the data is insufficient to choose one
  shape, instead of collapsing uncertainty into one confident mesh.
- Use synthetic mission-like test scenes with sparse views, changing lighting,
  tumbling motion, missing data, and mixed sensor resolutions.

## Primary references

- NASA PDS, DART stereophotoclinometry shape-model bundle (2023): calibrated
  DRACO/LUKE images plus SPICE ancillary data and derived shape/topography.
- ESA Rosetta, “A shape model – what’s that?”: silhouette carving, landmarks,
  maplets, and stereophotoclinometry for comet 67P.
- NASA/JPL, NEAR Shoemaker Eros shape model: thousands of stereo measurements
  and landmarks used to build a global mathematical surface.
- NASA OSIRIS-REx Bennu products: laser-derived terrain, imagery overlays,
  Poisson reconstruction, and exportable OBJ/GLB models.
- Hudson & Ostro, “Shape of asteroid 4769 Castalia” (Science, 1994):
  constrained least-squares inversion of delay-Doppler radar images.

## Boundary of the claim

This research supports a system for reconstructing distant small bodies from
remote observations. It does not imply that a single photograph of an unknown
interstellar object contains enough information for a unique physical model.
The system must distinguish measured geometry, constrained inference, and
artistically completed regions in both its report and Blender output.

