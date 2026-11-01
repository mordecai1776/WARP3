# Plan: a concept pair for every alteration a picture can go through

Andrew (2026-10-27): "We also need camera and compression models as well as every problem or alteration the image can go through."
Earlier: "There needs to be a pair for each kind of error."

Reading taken (to confirm): **"camera models"** means each kind of camera (phone, DSLR, webcam, action camera, security camera, film) learned as its own concept: the usual chain of alterations that camera puts on a picture. **"Compression models"** means each codec, and each way a file is squeezed. If either word means something else, this plan changes.

Every alteration below is its own concept pair, built like lens bending:
- the **negative** is its point of origin (where each pixel came from, and what was changed there);
- the **positive** is the true picture.

Each is made by exact arithmetic or the real encoder, so the truth is always known. Each goes strongest first, strengths drawn anywhere between the steps, through the size ladder, and joins the error activation layer.

## Where it stands
- Built (15): lens bending (real lens: 2nd term, off-centre, tilt), defocus blur, colour fringing, vignetting, flare, motion blur, rolling shutter, sensor noise, colour mosaic, clipping, white balance, tone curve, sharpening halos, resize jaggies, compression (JPEG quality only).
- Planned (design/plans/RESOLUTION_AND_COMPRESSION_CONCEPTS.md): each resize method, each codec, chains.
- Training: lens bending, 5 of 40 steps passed.

## 1. The light before the lens (the scene's own conditions)
Haze/fog; glare and veiling light; rain or snow on the view; heat shimmer; reflections in glass; light through a window or screen.

## 2. The lens
Lens bending: barrel, pincushion, moustache, fisheye. Defocus (shape of the blur: disk, cat's-eye at the edges). Tilt / plane of focus. Colour fringing (sideways, and lengthwise colour blur). Vignetting (lens and sensor). Flare and ghosts. Sharpness falling off to the edges. Dirt or smudge on the lens. Lens field curvature.

## 3. Movement while capturing
Camera shake (curved paths, not only straight lines). Subject motion blur. Rolling shutter: skew, wobble ("jello"), partial flash bands. Zoom or rotation blur.

## 4. The sensor
Noise by light level: shot noise, read noise, dark current, and how each colour channel differs. Fixed-pattern noise and banding. Hot and dead pixels. Blooming and smear from very bright spots. Clipping (light and dark). Low bit depth. Colour filter mosaic and how it is filled in (each demosaic method its own pair, including the "maze" and false-colour patterns). Moiré from fine patterns. Infrared or UV leak.

## 5. The camera's processing (in-camera)
White balance and colour cast. Colour matrix and saturation. Tone curve, gamma, picture styles. HDR merging and local tone mapping (halos, flat look). Noise reduction (smearing, "watercolour"). Sharpening halos. Lens correction done in camera (stretched corners). Digital zoom. Portrait-mode fake blur (edges cut wrong). Night-mode stacking (ghosts). Beauty filters (skin smoothing, reshaping). AI upscaling or "enhancement" (invented detail).

## 6. Camera models (each camera kind as its own concept: its usual chain)
Phone (small sensor, heavy processing, HDR, noise reduction, lens correction). DSLR / mirrorless (cleaner sensor, real lens bends, less processing). Webcam (low light noise, heavy compression, soft lens). Action camera (fisheye, rolling shutter, strong sharpening). Security camera (low resolution, infrared, heavy compression, timestamp overlay). Dash camera. Drone camera. Scanner. Film camera (grain, colour shift, dust and scratches, halation). Each is learned after its parts, as a chain: it activates the pairs it is made of, in order.

## 7. Resolution changes
Each resize method its own pair: nearest, area, bilinear, bicubic, Lanczos. Upscaling only (each method, and AI upscaling). Colour-only resolution (4:2:0, 4:2:2). Sub-pixel shifts. Repeated resizes.

## 8. Compression models (each codec, and each setting that changes its soul)
JPEG (quality, colour squeeze, progressive, double JPEG with grid moved). WebP. AVIF / HEIF. JPEG 2000. JPEG XL. PNG (lossless control). GIF and palettes (with and without dithering). Bit depth. Video key frames and moving frames: H.264, H.265, VP9, AV1, MPEG-2 (blocks, smear that follows motion, drift).

## 9. Editing after capture
Crop. Rotation and straightening. Perspective correction. Flip. Exposure, contrast, curves, levels. Colour grading, filters, LUTs. Vignette added. Blur or sharpen added. Clone, heal and content-aware fill. Retouching and liquify. Compositing, pasted parts. Text, stickers, watermarks and borders. Collages.

## 10. Passing it along
Social media recompression and resize (each site its own settings). Screenshots (screen scaling, UI around it). Messaging apps. Metadata stripped or changed (a later level: metadata, not camera data).

## 11. Analogue paths
Printing and scanning (halftone dots, paper texture, scanner noise). Photographing a screen (moiré, refresh bands, glare). Photocopying. Film and print ageing (fading, colour shift, dust, scratches, folds). Video signal (interlacing, analogue noise, tape tracking).

## 11b. Corruption of the media (Andrew, 2026-10-27: "We need to get that in there as well")
Broken compressed data (a flipped bit garbles everything after it: blocks moved sideways, colour wrong from there on). Cut-off files (the rest grey). Lost blocks (filled from what was there before, dragged). Rows read wrong (each row slipped a little more: the picture leans). Channels mixed up (red and blue swapped, colours in the wrong order). Dead areas (solid or noise blocks from a bad sector or memory). Header damage (read at the wrong width: diagonal stripes). Sound corruption (clicks, dropouts, repeats, drifting out of time) waits for the sound lessons. Where corruption destroyed what was there, the head says unknown rather than inventing it (BUILD_LOG 820).

## 12. Stacked alterations
Real pictures carry many of these at once, in order. Chains are lessons of their own, after each single pair has passed. In a chain, each pair's negative takes its own share, and every positive must give the same truth. Leftovers no pair explains go to the suspect check.

## Order to build and train
The light path first (lens → movement → sensor → camera processing), then resolution, compression, editing, passing along, analogue paths, then camera models and chains. Within each family, the most common first.

Open questions for Andrew:
1. Is the reading of "camera models" and "compression models" right?
2. Does image work (edges and curves) wait for all of these, or only for those that most change edges: lens, blur, noise, compression?
