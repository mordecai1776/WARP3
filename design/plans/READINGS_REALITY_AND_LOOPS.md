# Shared readings, reality detection, light, and loops — plan (2026-10-28)

Andrew, 2026-10-28 18:01-18:27 (words in design/ANDREW_DESIGN.md). In short: an edge concept learned through the
flower with a sub-equation, in the lower form; a GENERAL data system — readings that are run once and that any
network can use, and be trained to use where it helps, through an activation system; photogrammetry, light sources
and halos, trained; everything run in the best order, with re-runs and loops (check, run another, check again),
built into the concept network and the action pairs too, guarded by temperature (settle until quiet, and soft
cut-offs); and first of all reality: tell a real picture from anything else and send the rest to its own head, with
its own concepts, errors and functions.

## 1. Reality first (the gate)
- A concept pair "real" in the picture head's book: is this a photograph of the real world? Taught from sources whose
  answer is known: real — DIV2K, Flickr2K, Urban100, NYU; not real — Blender renders, Hypersim renders, the Eye's own
  drawings. Sources whose answer is not known are not taught from (they are read, and their answers kept).
- Not real goes to a second picture head ("not real"): its own book, kinds, pairs and activation layer, starting
  empty; its kinds are found from data, like hidden pairs. Readings that only mean something for real pictures
  (depth from photogrammetry, lens, temperature) are said unknown there.
- Unsure (the pair's halves disagree) runs both heads and keeps both answers.

## 2. The shared readings (the general data system)
- A Readings place: each reading is a named producer (edges, depth, temperature, lens numbers, light sources, halos,
  real-or-not ...) run once per picture and kept on the piece, with known/unknown for each value (BUILD_LOG 820).
- Any network can be given a reading as extra input. Which network uses which reading is chosen by a readings
  activation layer (the Eye's ActivationLayer), taught from whether giving that reading made the network's answer
  better (measured on its own lessons) — run where it helps, rest where it does not.
- The record (metadata side) carries every reading too, so the Eye's concept pairs, which read the record, see them
  without any change of width.

## 3. Order, re-runs and loops (in the head, the concept network and the action pairs)
- A run is a list of steps chosen by the activation layer; after each step it looks again, and a step may run again
  when something it reads has changed (check, run another, check again). It stops when the layer settles (the
  cycles' own rule) — guarded by temperature: each step's effect below a soft cut does not count as a change (as
  the tag-read CUT_WEIGHT), and the number of re-runs is paced by what they gained (as the loop-rate temperature).
- The order is learned: which step first is taught from which order reached the result in fewest steps.

## 4. Edges in the lower form, and the sub-equation
- An edge concept pair in the head: its flower reaches far along each edge and a few pixels across; taught how much
  the lens bent each edge (exact from the lessons). The sub-equation turns all the edges' bends into the lens's
  numbers (tested: exact edge turns give the lens back, -0.05 read as -0.056). Its reading goes into the shared
  readings, weighted by how sure it is.

## 5. Photogrammetry: light sources and halos
- Makers for light sources and halos (bright sources with bloom and glow of their real shape), each its own kind
  with its lessons; concept pairs that find light sources (where, how bright) and halos (where, how wide), read into
  the shared readings. Real pictures only.

## Order to build
1 (reality gate and the not-real head), 2 (shared readings and their activation), 3 (loops with temperature),
4 (edges), 5 (light). Each: archive, tests that fail on the old code, CHECK_FIXES, BUILD_LOG, a restart between
turns.
