# Plan: lens types, metadata, new types from data, and the pre-concept models feeding each other

Andrew (2026-10-27): "We should have an option to read metadata for all of this and we need to set up concept pairs for each lens type and have it be able to create its own when needed from data. In a similar way we get hidden networks. and these pre concept models that correct images should also be able to feed into each other like the others do for when there are more than one thing that has been changed."

Why now (BUILD_LOG 801): since the real lens, every lesson's lens differs. The origin pair reads only where a pixel is, so it learned an average lens: 15% better than doing nothing, where knowing each picture's lens would give 74%. Each picture's lens must be read from the picture (and from its metadata, when it has some).

Andrew (2026-10-27, 18:01): "it should be able to have it be able to tell the lense the camera the compression and any error and trace that back to reality and have that fed into the concept pairs."

## 0. What it is for
- **Tell:** the readings name what happened to a picture: which lens type and its numbers, which camera (its usual chain), which compression, and every other error, each with how much. Metadata says so too, when there is any.
- **Trace back to reality:** each pair undoes its share, in order, until the activation layer settles. What is left is the true picture.
- **Fed into the concept pairs:** the true picture, and the record of how it was made (every reading), both go on to the concept pairs. So a concept is learned from reality, and it also knows what lens, camera and compression the picture came through.

## 1. A reading for each error (first, it fixes the plateau)
- Each kind of error gets a **reading** pair (an Eye pop pair). It looks over the whole picture and estimates that error's numbers. For lens bending those are the main bend, the second term, the middle's offset and the tilt; for the other kinds, at least their strength.
- It is taught from each lesson's exact numbers, always known because we make them.
- Its input is a set of picture-wide numbers worked out from the picture at any size (detail, edge strength and edge direction, ring by ring and quarter by quarter), plus **room kept for metadata** (empty, flagged "none", until the metadata reader fills it).
- The origin pair reads where the pixel is plus the reading. It is taught with the exact numbers and used with the estimate.
- The current colour pair is kept and goes on learning; the old origin pair is kept beside.

## 2. Metadata, as an option for everything
- When a file has metadata, it is read: camera make and model, lens model, focal length, aperture, ISO, exposure, software, JPEG quality tables, colour profile. It goes into the reading's metadata room.
- It is "metadata, not camera data": the file's own notes, used when present, never needed.
- Lessons carry made-up metadata now and then, true to the lesson, sometimes missing and sometimes wrong. That way the pairs learn to use it when it is there and to check it against the picture, not to trust it blindly.

## 3. A concept pair for each lens type
- Lens bending is split into lens types, each its own pairs (reading, origin, colour), each made exactly: barrel, pincushion, moustache (second term against the first), fisheye (its own projections: equidistant, equisolid, stereographic), decentred (off-centre middle and tilt), anamorphic (different across and down).
- Each joins the error activation layer, which learns which lens type a picture has.

## 4. New types from data, like hidden networks
- The same way the Eye finds hidden concepts (eye/hidden_finder.py): what the known lens types leave unexplained, after their steps have passed, is grouped by its signature (eye/errors/unexplained.py, SplittingSuspects).
- A group that keeps coming back, alike within and apart from the rest, becomes a hidden lens type: its own pair, taught what the known pairs left (eye/errors/new_errors.py, SuspectConcept), joined to the activation layer and named later by a person or a model.
- Real photos feed it too (RealityCheck). The pieces built and kept out in BUILD_LOG 728 are switched in for this.

## 5. The pre-concept models feeding into each other
- Like the Eye's pairs (activation cascade, node tags), the error pairs feed each other when a picture has more than one change.
- The error activation layer runs a pair; that pair's correction, its reading and its loudest nodes are put where the next pairs read; it looks again until it settles.
- Taught with stacked lessons (chains): each pair takes its own share of the change, and every positive gives the same truth.

## Order
1, then 3 and 2, then 5, then 4. Each step is tested off to the side first, then live.
