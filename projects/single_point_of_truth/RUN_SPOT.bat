@echo off
rem ==========================================================================
rem  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/RUN_SPOT.bat
rem  Used by   : Andrew (double-click).
rem  Uses      : spot/run_all.py -> spot/expressible.py (preflight)
rem              -> spot/deep.py + live GUI.
rem  Description: PROTOCOL 10. THE DEEP RUN + live GUI.
rem
rem    READ FIRST: CLAUDE.md, then docs/ANALYSIS_PLAN.md (what may be claimed).
rem
rem  ------------------------------------------------------------------------
rem   EVERY FIGURE STANDS ON ITS OWN. THE VOID IS THE ONLY NEGATIVE.
rem  ------------------------------------------------------------------------
rem
rem    Andrew 2026-08-02: "all the platonic solids and the sphere and the 2d
rem    images should stand on their own", and "the only thing that should be a
rem    negative during training is the fucking void."
rem
rem    THREE THINGS WERE REMOVED, and each had been quietly deciding results:
rem
rem      THE PARTNER. Every figure had one declared other figure as its
rem      counterpart - cube with octahedron, icosahedron with dodecahedron. It
rem      drove the training negative, the total-line-length match, and which
rem      figures counted as "unseen". But a cube and an octahedron are duals:
rem      they share vertex structure, edge count, and at small sizes they share
rem      PIXELS. That overlap is the premise, not a problem. "one solid is
rem      never the opposite of another they all have parts of each other and it
rem      creates a unwanted seperation point that fucks the rest of the data."
rem
rem      THE INK MATCH. Every figure was scaled so its total line length equalled
rem      its partner's - including when drawn ALONE on void, matched against a
rem      figure that was not in the picture. It only ever shrank the figure.
rem      Measured: a cube reached the test surface with a 14 px extent, under
rem      the 51 px floor at which a cube is distinguishable at all.
rem
rem      THE SURFACE NEGATIVE. Bare pattern tiles were 25% of negatives. That
rem      was a FINDING being trained away: a surface scored +0.927 while the
rem      truth figure scored -0.428, which says the model learned "a coherent
rem      coloured region is interesting". Training on surfaces did not fix that,
rem      it stopped the number reporting it. The surface is still in the TEST
rem      scene, where it is the question rather than the answer.
rem
rem    So: one figure, on random void, every pixel of its outline +1 and
rem    everything else -1. The void is inexhaustible and is therefore the
rem    COMPLETE negative. Nothing is downloaded.
rem
rem  ------------------------------------------------------------------------
rem   SCALE IS PER FIGURE, AND IT IS DERIVED (this prints first, ~40 s)
rem  ------------------------------------------------------------------------
rem
rem    A triangle is unmistakably itself at 36 px; a hypercube6 is not until
rem    176. One global 16 px floor trained one of those well inside its readable
rem    range and the other well below it, so a ladder read across those cells
rem    was comparing rungs that did not mean the same thing.
rem
rem    spot/expressible.py measures each figure's own floor as a DUAL:
rem
rem      BOTTOM-UP  measured, by rasterising - how well the best rival figure,
rem                 at any orientation, can account for this figure's fine
rem                 structure. Weighted toward the smallest parts, because a
rem                 plain area overlap lets the dense middle swamp the handful
rem                 of pixels that actually tell two figures apart.
rem      TOP-DOWN   derived, closed form - how much of the figure is still in
rem                 the frame once it outgrows it.
rem
rem    Their crossing is that figure's readable band. BAND A, the floor to ten
rem    times it, is TRAINED. 20x-100x, 100x-1000x and outward are MEASURED and
rem    never trained - past 20x the figure is bigger than the canvas, so a
rem    positive there would label one edge as the whole figure. The far search
rem    fades its sampling per decade and stops itself when the answer settles,
rem    or at the largest raster that can exist in known space (the observable
rem    universe in Planck lengths, ~5.4e61 px).
rem
rem    It prints at startup and writes runs\SCALE.txt. Its anomaly list is where
rem    a broken measurement announces itself BEFORE three days of training.
rem
rem  ------------------------------------------------------------------------
rem   THE GRID
rem  ------------------------------------------------------------------------
rem
rem    4 node widths x 23 figures x 4 seeds, batch fixed at 1. Every regular
rem    figure the code can draw is trained - 1D through 6D, all five Platonic
rem    solids, the circle and the sphere, every regular polytope at every higher
rem    dimension. There is no "spanning subset" any more; a ladder read across
rem    gaps is not a ladder.
rem
rem    THE ANGLE ARM. 9 more figures crossing three families with three rotation
rem    dimensions, 4 seeds each at one node width. It exists to settle the one
rem    live signal from v8: angle ordering rose with rotation dimension, but the
rem    octahedron read backwards - and it is the cube's dual with the same SO(3)
rem    and the same 12 edges, which a law in the dimension cannot produce.
rem
rem    COLOUR TWINS. Every positive enters its batch twice - identical void,
rem    size, placement, orientation, width and target, different stroke colour.
rem    Colour was the last non-shape cue left: across the v8 grid it moved the
rem    score 7 to 27 times more than any property of the shape.
rem
rem  ------------------------------------------------------------------------
rem   WHAT IS MEASURED
rem  ------------------------------------------------------------------------
rem
rem      REFORM       does the PICTURE re-form in the mask. Inside the figure's
rem                   own extent, do the strokes outscore the holes? Reported
rem                   exact AND registered, and converted to an equivalent BLUR
rem                   RADIUS in stroke widths (spot/smear.py) - because 0.789
rem                   was once read as a re-formation when it was a 4 px smear
rem                   on a 3 px stroke.
rem      FINDS        can it point at the figure at all.
rem      FALSE ALARM  does a figure it has never met read like its own. The
rem                   unseen set is now the PROBES - uniform prisms and
rem                   antiprisms, never in any batch in any role - because every
rem                   regular figure is trained.
rem      SHAPE RULER  does response fall with rendered shape difference, swept
rem                   over five surface periods from 6 to 48 rendered pixels.
rem      ANGLE RULER  does response fall with rendered angular difference.
rem
rem    EVERY MEASUREMENT CARRIES PROVEN ENDPOINTS. A location-only map must read
rem    reform 0.00 and a perfect re-formation 1.00, on that row's own scenes. If
rem    any control leaves its value the run is broken and the row says so.
rem
rem    NOTHING IS CLAIMED FROM A CELL. spot/analysis.py is the only thing
rem    allowed to call a result significant: one pre-registered primary, a
rem    corrected secondary family, everything else exploratory.
rem
rem  ------------------------------------------------------------------------
rem   RUNNING IT
rem  ------------------------------------------------------------------------
rem
rem    Resumable; closing the window loses no completed checkpoint. If you only
rem    want the SCALE table, let it print and close the window - the table is
rem    cached and the run will reuse it.
rem
rem    Run state goes to LOCALAPPDATA\BEHEMOTH_EYE\SPOT, never into this
rem    OneDrive tree - see spot/paths.py for the incident that moved it.
rem    Checkpoint directories are named by the config sha, so a changed
rem    experiment cannot resume an old one; it starts fresh and the old
rem    directories are simply orphaned. Delete them by hand when disk matters.
rem  User intention (Andrew 2026-07-26): "DO NOT SEPRATE THE BATS EVER THE
rem    PROGRAM SOULD ONLY HAVE ONE THAT IT RUNS FROM".
rem ==========================================================================
setlocal
cd /d "%~dp0"
set "PYTHONPYCACHEPREFIX=%LOCALAPPDATA%\BEHEMOTH_EYE\SPOT\pycache"
rem PURGE STALE BYTECODE: on this OneDrive tree a cached .pyc has been seen
rem shadowing an edited .py, so a fixed source can still run the old broken
rem code. The cache is disposable - always start from the real source.
if exist "%PYTHONPYCACHEPREFIX%" rd /s /q "%PYTHONPYCACHEPREFIX%" 2>nul
rem AND ANY __pycache__ THAT LANDED IN THE TREE ITSELF, from a launch that did
rem not set the prefix. 126 such files were found in the tree on 2026-08-02,
rem which is exactly the hazard the line above exists to prevent.
for /d /r "%~dp0" %%d in (__pycache__) do @if exist "%%d" rd /s /q "%%d" 2>nul
py -3.11 -m spot.run_all
if errorlevel 1 pause
endlocal
