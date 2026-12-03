# Owed, after the kept-back book's smaller pass — 2026-12-01

The pass ran as `python -m behemoth_eye.eye.held_small.smaller_pass
state\models\eye\pairs_small\book_kept_back\book weights no` (BUILD_LOG 2495), lane job
`kept_back_smaller_1796153769`. Three things it leaves behind.

## 1. A second pass, for the pages the live Eye had open

Every round skipped a few pages with "still held open (PermissionError)" — the live Eye had them open — and the
pass says "a later turn takes it". Those pages were moved to
`state\models\eye\pairs_small\book_kept_back\pages_retired` instead of being let go. **Run the same pass again**
once this one has finished; it takes what is left and loses nothing by having been stopped.

## 2. `pages_retired` wants clearing, and NOT by guesswork

A page lands there when it could not be shown to be held elsewhere in full at that moment. Its contents may
well be held elsewhere now. The check is `upkeep._unnamed_pages`'s own one: a page is safe when its name is in
the book's `let_go_page` table. **Do not delete anything from `pages_retired` on a size argument alone** — check
each page against that table first, or let a later upkeep turn do it. The pass ran with keeping-back OFF, so
nothing takes retired pages in by itself and they will sit there until something does.

## 3. `AppData\Local\Temp` grew to 24 GB while the pass worked

The worker processes build the forms side by side and spill there. Most of it should come back when they exit.
**Check it after the pass and clear what is left** — it is Windows temp, not the warp's.

## What the pass is worth, as it was running

Every byte-group came out at about 0.42–0.49 of what it was (696→322 MB, 677→269, 540→202, 482→234, 465→227,
394→61), so the book should land near 30 GB from 67.5 — about 37 GB back. The final number goes in BUILD_LOG
2495 when the pass reports `done:`.

## The thing this does NOT do

It uses the WeightsMaker's byte lanes (form 5). Measured the same day: byte lanes are not the best decomposition
for a float — 0.955 of raw, losing to zlib's 0.927 — while the three fields a float is made of (sign, exponent,
digits) came to 0.867, and with one reading shared across a book, 0.489 on real kept-back tensors against zlib's
0.519 (BUILD_LOG 2488, warp2/tags/structure/float_fields.py). So after this pass there is still a second, bigger
step available on whatever the lanes could not shrink. Measure it on the book AS IT IS AFTER THIS PASS, not on
the book as it was — the two forms are not additive and the easy bytes will already be gone.
