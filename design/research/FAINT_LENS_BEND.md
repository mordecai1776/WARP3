# Why the faint lens steps stall — research and our own numbers (2026-10-28)

Andrew, 2026-10-28 17:29: "we need to do some research on the subject and get a better read".

## Our own numbers (the -0.05 step, 951 lessons)
- The step has not reached full size: its lessons are at 1/8 to 1/2 of each picture (DIV2K and Flickr2K 2040 x 1360
  made 255 x 170 at 1/8; Hypersim 1024 x 768 made 128 x 96; Blender 192 x 192 made 64 x 64 and kept there).
- How far a bend moves the corner pixels is the bend times the half-diagonal in pixels; the middle moves far less.
- How often the correction helped, by how far the corners moved (each lesson's size from its source's own size and
  its rung; corrected 2026-10-28 — a first count read the measuring grid's size, which is smaller for big pictures):
  | corners moved | lessons | helped |
  |---|---|---|
  | under 2 px | 80 | 10% |
  | 2-4 px | 575 | 29% |
  | 4-8 px | 288 | 56% |
- So what decides it is how many pixels the bend moves, not the bend's number: the size ladder shrinks the picture,
  and a faint bend on a small picture moves almost nothing.

## What the field has found
- The best single-picture method today, GeoCalib (2024), gets the main bend (k1) to a median error of 0.06 on real
  photos, at 320 px; only 40% of its pictures are within 1 px of the true distortion. A -0.05 bend is inside that
  error: from one small picture it can hardly be known, by anyone. (arxiv.org/abs/2409.06704)
- The cue is straight lines: a bend turns a straight edge's pixels to many slightly different angles; undone right,
  they line up again (plumb-line, Hough entropy; arxiv.org/abs/0810.4426). With few straight edges or plain areas,
  methods are unsure or fail (GeoCalib learns low confidence there; line-based ones failed on 58% of MegaDepth).
- Putting together the edges of several pictures from the same lens helped (two pictures: 2.21 px against 2.38
  for one). A lens is the same in every picture it takes.
- Learned cues plus a geometric search (fit the bend that makes the cues agree) beat either alone.

## What this says for the Eye
1. **Count the bend in pixels, not in the picture's own share.** A faint step should start at the size where its
   bend moves the corners a few pixels (about 4 or more), not at 1/8; at -0.05 that means pictures of about 160 px
   half-diagonal or more. Below that, the honest answer is "unknown", not a lesson failed.
2. **Give the reading pair the straight-line cue.** The whole-picture numbers it reads now (rings, quarters, levels)
   have nothing on how straight edges are. A plumb-line reading — how much edge angles spread, and which bend makes
   them line up — is the cue the field uses; it is a measurement, not a guess, and can feed the reading pair.
3. **Pool pictures from the same lens.** Through the metadata (lens and camera names, BUILD_LOG 816), pictures from
   one lens can share one reading; each adds evidence.
4. **Expect a floor.** Below what the pixels can show, the head should say unknown (BUILD_LOG 820) rather than fix.

## The edge concept and its sub-equation (Andrew, 2026-10-28 18:01-18:02: a concept network for this part, learned
## through the flower, with a sub-equation and an average over the surface; edges brought into the lower form)
Tested off to the side (archive/2026-10-28_faint_bend/edge_concept_tests/):
- **The sub-equation works.** A lens turns each edge by an amount that is a fixed function of where the edge is, which
  way it runs and the lens's numbers (main bend, second bend, tilt) — linear in them for a faint lens. Given each
  edge's true turn, fitting the four numbers over a picture's edges gives them back: on a bent grid, -0.05 read as
  -0.056, +0.05 as +0.042, -0.2 as -0.224 (second bend -0.148 as -0.163, tilt -0.028 as -0.029); with the exact turns
  on 300 real photos at +-0.05, the sign was right 100% of the time.
- **What a place can see is the bend of an edge, not its turn.** A straight edge turned a little looks like any other
  straight edge; only the bend along it shows. And at these sizes the lens bends an edge very little over a short
  span: at 256 x 170 and 0.35, an edge's curve rises about 0.05 px over the flower's 9 px reach, but about 6 px over
  100 px. Taught from the flower as it is (reaching 13 px), a network did not learn the turn or the bend of each edge
  (test correlation 0.05-0.1, even at 0.35); turned to each edge's own direction, no better; reaching 60 px along the
  edge, a little (0.12; the read sign 59% at 0.35, against 89% from the whole-picture numbers).
- So the edge concept needs a flower that reaches far along each edge — across the picture, as Andrew put it, "it
  practically covers the entire surface" — and its sub-equation reads the lens from all the edges together.
