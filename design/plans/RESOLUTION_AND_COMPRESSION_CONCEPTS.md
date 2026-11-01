# Plan: concept pairs for resolution changes and compression

Andrew (2026-10-26): "we also need to make a plan to have concept pairs in this space that go with resolution changes and different kinds of code compression and how they can change the image from ground truth that it sees."

Reading taken: "code compression" = codecs (the ways a picture or video is squeezed into a file). To check with Andrew: does it mean video codecs too, or pictures only?

## Where it stands now
- Already in the error set: **resize jaggies** (nearest-pixel resize only) and **compression** (JPEG quality only).
- The well also shows each picture smaller (area-averaged) and brings it back with one fixed blend. That is one way of changing resolution, not a concept of its own.
- Each kind is its own concept pair: the **positive** learns the true picture, the **negative** learns the error itself (shown minus truth). Each kind goes strongest first, and must pass at 1/8, 1/4, 1/2 and full size.

## Part 1: resolution changes, each its own pair
Every resize is a different "soul": each leaves its own pattern.

| Pair | Made by | Strengths (strongest first) | What it leaves |
|---|---|---|---|
| nearest resize | down and back up, nearest pixel | 8x down to 1.25x, non-whole factors too | jagged steps, dropped lines |
| area resize | down by averaging, back up | same | soft, even blur |
| bilinear resize | down and up, straight-line blend | same | blur plus slight aliasing |
| bicubic resize | down and up, bicubic | same | blur plus thin halos |
| lanczos resize | down and up, Lanczos | same | sharp, with ringing at edges |
| upscale only | truth made small first, then upscaled by each method (each method its own pair) | 2x to 8x | detail that was never there, guessed |
| colour resolution | colour halved, brightness kept (4:2:0, 4:2:2) | 4:2:0, then 4:2:2 | colour bleeding at edges |
| sub-pixel shift | picture moved a fraction of a pixel and resampled | 0.5 px down to 0.1 px | soft edges, phase shift |
| resize chain | two resizes, different methods | most harmful pairs first | mixed patterns |

- Replace "resize jaggies" with the nearest-resize pair; the old one is archived and kept.
- Factors are fractions of the picture's own size, never fixed pixel counts (no fixed resolution).

## Part 2: compression, each codec its own pair
| Pair | Made by | Strengths (strongest first) | What it leaves |
|---|---|---|---|
| JPEG | quality 5 up to 95 | 5 → 95 | 8x8 blocks, ringing, colour smear |
| JPEG colour squeeze | same quality, colour subsampling on/off | on, then off | colour blocks |
| double JPEG | saved twice, different quality, grid moved | biggest change first | two block grids |
| WebP lossy | quality 5 up to 95 | 5 → 95 | smooth smear, 4x4 blocks |
| AVIF / HEIF | quality ladder | low → high | waxy smoothing |
| JPEG 2000 | rate ladder | low → high | blur and ringing, no blocks |
| colour palette | 256 down to 8 colours, with and without dithering (each its own pair) | 8 → 256 | banding, or dither dots |
| bit depth | 8 bits down to 3 per colour | 3 → 7 | banding in smooth areas |
| video intra frame | H.264 / H.265 / AV1 keyframe, quality ladder (each codec its own pair) | low → high | blocks, deblocking smear |
| video moving frame | same codecs, frames predicted from the last | low → high | smear that follows motion, block drift |
| lossless (PNG) | saved and read back | one strength | must learn "nothing changed" (a control) |

- Every codec is run for real (the actual encoder), so each lesson's truth and error are exact.
- To check on Andrew's PC before building: which encoders his Python has (WebP, AVIF, JPEG 2000 in PIL; ffmpeg for video).

## Part 3: how they change the picture from ground truth
- **Order matters.** "Resize then compress" and "compress then resize" leave different errors. Chains are lessons of their own, after each single pair has passed.
- **Each pair learns only its own part.** In a chain, each negative must give its own share of the error; together the shares must add up to the whole error. That is checked every chain lesson (like off_split now).
- **Same truth for all.** Every positive must give the same true picture, whatever chain made the shown picture.
- **Leftovers go to suspects.** What no pair explains, after their steps have passed, goes to the suspect check (unknown codecs, unknown resizers).
- **Metadata later.** File headers (JPEG quality tables, format, size) can confirm which codec was used. That's the later metadata level, not this one.

## Part 4: order in the well
Light path first, then the file: lens → movement → sensor → processing → **resolution** → **compression**. Single pairs first, chains last. Strongest first within each, the size ladder for each, as now.

## Part 5: build steps
1. Check which encoders exist on Andrew's PC.
2. Resolution makers + tests (each must change the picture, stronger changes it more, same every time, exact formula where there is one).
3. Codec makers + tests (the same checks, plus lossless must be exact).
4. Add them to the well in order; archive "resize jaggies" and "compression".
5. Chains: a chain lesson, the share check, tests.
6. Design checks, CHECK_FIXES, BUILD_LOG.

## Questions for Andrew
1. "Code compression": codecs, video included?
2. Chains: build them now, or once the single pairs pass?
