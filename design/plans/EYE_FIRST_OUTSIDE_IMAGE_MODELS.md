# The Eye first; outside image models only fill in

Written 2026-11-04 (Claude, asked by Andrew). Plan only — nothing here is built yet.

## His words

- 2026-11-04 23:43: "We have two main jobs one synthetic data and the other to step in where the eye cant yet so the
  focus should be on turning the eye into a decent image model while the others fill in when the user ask and the eye
  cant do so yet."
- 2026-11-04 23:23: "look into having image models in the warp for general reasons and have them in the program if
  needed."
- Kept from before: the purpose of the whole system is to adapt SMALL models (2026-09-12); only graduate when it can
  do the work, and use what it promotes; use "the best ones that it had" (2026-10-18); no set numbers (2026-10-26);
  real measured data first (2026-10-25); for images, only what matches should be used (2026-09-12).

## What this means

1. The Eye is the image model being built. Training time stays with the Eye.
2. Outside models have two jobs and no others:
   - **Synthetic data** — pictures (and depth) made to train the Eye on.
   - **Stand-in** — when a person asks for a picture the Eye cannot make yet, an outside model makes it, so the person
     is not left waiting. The Eye still tries too, and learns from the gap.
3. An outside model is never the answer once the Eye can do the job.

## The models (all fit the 8 GB card one at a time)

| Model | Job | Size | Licence | How it is had |
|---|---|---|---|---|
| FLUX.2 klein 4B | synthetic pictures; stand-in pictures | ~6-8 GB at FP8/NVFP4, with offload | Apache 2.0 | Hugging Face, diffusers (Flux2KleinPipeline) |
| Qwen3-VL 4B (2B when tight) | checks every made picture matches what was asked; judges stand-in and Eye pictures | ~2-3 GB | Apache 2.0 | Ollama |
| Depth Anything 3 Small / Metric-Large | depth for photos with no exact map (soft labels) | 0.08-0.35B | Apache 2.0 | Hugging Face |

Not FLUX.2 klein 9B (non-commercial licence). The present readers (moondream, qwen3.5-abliterated:9b) stay until the
new reader has proven itself on the same reads.

## Pieces, in order (each: research note, test that fails on old code, archive, BUILD_LOG, design test of his words)

1. **The shelf** — `warp2/models/image_shelf.py`. One row per model: job, size, licence, where from. A model is
   downloaded the first time a step needs it, loaded in a child process (as the picture steps are), and gone when the
   child ends. Before a model loads, the Ollama model on the card is let go. Nothing on the shelf runs on its own.
2. **Can the Eye do this yet?** — read from the Eye's own record for that kind of ask (the reader's verdicts on its
   past pictures of that kind, its held-out scores). No fixed bar: the stand-in is used while the Eye's measured
   record for that kind is below the stand-in's; once the Eye's is as good, the Eye's picture is the answer
   ("the best ones that it had").
3. **Stand-in for asked pictures** — `make_asked_image`: when piece 2 says not yet, the stand-in makes the picture,
   the reader checks it matches, and the person gets it, marked "made by the stand-in, not the Eye". The Eye's own
   attempt is made too; the pair (asked words, stand-in picture, Eye picture, reader verdicts) goes to the Eye's
   training as a lesson (`teach_eye_what_was_made`).
4. **Synthetic pictures** — when the Eye needs pictures of a concept and search (and the hub) come up short, the
   generator makes them; the reader keeps only those that match; they join the Eye's training marked synthetic.
   Real pictures stay first: a synthetic one is weighted below a real one until the weighting model (his rule: the
   weighting is a trained model) has measured how much each helps.
5. **Depth soft labels** — Depth Anything 3 gives depth for real photos with no exact map; these are marked soft and
   weighted below the exact Hypersim maps, which stay the ground truth.

## What stays the same

- The Eye's training share and the "train everything, closest first" order.
- Every outside model runs in a child and is released, so the runner's memory does not grow.
- Readers still check the internet pictures; only what matches is used.

## Video — the same two jobs, and the Eye learns video too

His words, 2026-11-04 23:53: "we also need to do all of this for video and get to work on training the eye on video
as well".

Where it stands (looked 2026-11-05 00:00): the Eye has no video training at all. The capability step opened empty
projects for the video tasks (eye_video_classification, eye_text_to_video, eye_image_to_video, eye_video_to_video,
eye_video_text_to_text), and "make a video" asks exist in the chat, but nothing teaches the Eye from moving pictures.

Outside video models (same shelf, same rules — child process, one at a time, released after):

| Model | Job | Size | Licence |
|---|---|---|---|
| Wan 2.2 TI2V-5B (diffusers) | synthetic clips; stand-in clips when asked | ~8 GB card with offload, 34 GB on disk | Apache 2.0 |
| Qwen3-VL 4B (already on the shelf) | reads clips frame by frame to check them | ~3 GB | Apache 2.0 |

Not LTX-2.3 (its own licence, borderline on 8 GB).

The Eye on video, simplest first (his rule), real data first:

1. **Frames in order are already here** — the Hypersim frames are a camera moving through each room, with exact
   depth on every frame. First video lesson: the Eye sees frame t and draws frame t+1 (an action pair, the painter's
   way, as depth is), and depth at t+1. What moved is learned from real, exact data.
2. **Real clips with a named class** — UCF101 (sayakpaul/ucf101-subset is readable by the hub viewer): the Eye's part
   for video-classification learns which action a clip shows, from its frames in order. Its notes and project already
   exist (try_eye_on_tasks).
3. **Synthetic clips** — when real clips of a class are too few, Wan 2.2 makes them; the reader keeps only those that
   match; weighted below real ones.
4. **Stand-in clips** — when a person asks for a video the Eye cannot make yet, Wan 2.2 makes it, marked as the
   stand-in's; the Eye's own attempt and the pair go to its training, as for pictures.

Each piece gets its research note first, then a test that fails on the old code, then the build.

## Downloads (started 2026-11-04 23:52, go-ahead from Andrew 23:49)

- Qwen3-VL 4B — in (Ollama).
- Depth Anything 3 Small and Metric-Large, FLUX.2 klein 4B — downloading to the Hugging Face cache (outside OneDrive).
- Wan 2.2 TI2V-5B — queued after them.
- The Depth Anything 3 code package is not installed yet: its own requirements are checked first, so it cannot move
  torch or transformers under the warp.
- diffusers is 0.39.0, the newest that keeps huggingface_hub below 1.0 for transformers 4.57.6 (0.42.1 broke that
  for five minutes on 2026-11-04 23:53; put back, pip check clean, no step failed in that time).
