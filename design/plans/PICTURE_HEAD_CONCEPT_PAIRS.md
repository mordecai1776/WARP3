# The picture head made of the Eye's own concept pairs — plan (BUILD_LOG 808 onward)

Andrew, 2026-10-27 19:25: "This is off and does not fit the system it should all use concept pairs for all of these and
these should act as the picture head." He chose: lens, camera, compression and each error become the Eye's own concept
pairs (defined, found hidden from data, activated like the rest), and together they ARE the picture head — every
picture goes through them first, they say what was done, fix it, and pass the true picture on to the Eye.

## What is wrong now
- The error pairs (803) are PopPairs off to the side in `eye/errors/`, kept in their own files, taught by their own
  lessons. The Eye does not know them: they are not in its ConceptBook, not saved with it, not in its activation
  layer, not found hidden by its hidden finder, not in its relations.
- 805 bolted them onto the head from outside (taken out in 808).

## What it will be
1. **A new kind of pair in the Eye's ConceptBook: "picture head".** One per alteration: "lens bending", later
   "camera …", "compression …", every error. Each is a ConceptPair like the rest: a name, a definition, a kind, kept
   and loaded with the Eye (keeping.py), with the Eye's own pair rules (born at one node, grows by its own growth).
2. **Its pairs, all PopPairs as every Eye pair is:**
   - the **is / is-not pair** — the same as every concept: "this picture has had this done to it" — read from the
     Eye's own looks of the picture (data side and metadata side), so it fires like any concept and the Eye's
     activation layer learns when it fires;
   - the **reading pair** — what was done, in numbers (for the lens: main bend, second bend, middle, tilt), traced
     back to how it was made;
   - the **true-picture pair** — Andrew's: positive the true picture, negative the point of origin (what 803 has now,
     moved in, nothing learned lost).
3. **The head runs first.** `Eye.see` and `Eye.lesson` take a picture through the head before the adapters: the head's
   pairs that fire (by the Eye's activation layer for the head, the same layer as the concepts) each read and correct,
   one after another, each fed what the one before made, until nothing more fires. The true picture goes on to the
   adapters and the rest of the Eye. The picture as it came is kept (never destroyed); what fired and what was read
   go in the piece's record, which the Eye reads as its metadata side.
4. **Metadata:** the head's pairs read the metadata side like every concept does (EXIF lens/camera fields, compression
   tables — added to the record by the picture reader as an option).
5. **New kinds from data:** what the head's pairs leave unexplained on pictures that were changed goes to the Eye's
   own hidden finder; a hidden picture-head pair is made the way hidden concepts are, and a person can name it.
6. **Teaching:** the true-image lessons teach the Eye's head pairs through the Eye (`eye.teach` for is / is-not,
   and the head's own teach for the reading and true-picture pairs), not files of their own.

## Order
1. The kind, its three pairs, kept with the Eye; the 803 lens concept moved in (its trained pairs carried over).
2. The true-image lessons teach it through the Eye.
3. The head runs first in `see` / `lesson` (pictures only), with the activation layer choosing; record written.
4. Metadata read in.
5. Hidden picture-head pairs from what is left unexplained.
6. Camera and compression kinds (EVERY_IMAGE_ALTERATION.md).

Each step: archive first, a test that fails on the old code, CHECK_FIXES, BUILD_LOG, restart.

## Open for Andrew
- Step 3 changes what every Eye concept sees (the true picture, not the shown one). It waits until the head's pairs
  have passed their lessons, so an untrained head never changes what the Eye sees — the same rule as the error edges.
