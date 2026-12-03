# DONE — the whole record's size in the fields form, measured 2026-12-01

All 188 segments went over. The result is in BUILD_LOG 2486, and the projection is gone from it:

| the whole record                  | bytes       |
|-----------------------------------|-------------|
| the record spends, written plainly| 178,687,089 |
| the fields form                   |  74,049,831 |
| of plain                          | 0.4144      |
| OF WHAT IS ON DISK TODAY (corpus) | **0.6508**  |

Best segment 0.256, worst 0.632, middle 0.407. The eight-segment reading of 0.410 of plain held exactly.
39.7 MB off what the corpus actually holds.

The byte-for-byte proof stands on eight segments spread across the record (tags-0001, 0024, 0048, 0071, 0095,
0118, 0142, 0165) — every one rebuilt the record's own bytes exactly. The 188-segment run was sizes only.

Nothing is owed here any more. The next build is putting the form in the record's own write path, and the
measurement it was waiting on is done.


---

What this note said while it was owed:

# Owed: the whole record's size in the fields form — left running 2026-12-01

## What is running
`bench/fields_written_bench.py state 188 sizes` through the command lane, job
`fields_whole_record_1796129672`. Output accumulates, one segment at a time, at
`state/control/commands/out/fields_whole_record_1796129672.txt`.
About 50 seconds a segment, 188 segments — roughly two and a half hours from 2026-12-01 12:54.

## What to do with it when it finishes
The last two lines say the whole record's total and the share. Put them in BUILD_LOG 2486, replacing the
projection, which currently reads:

    if that share held over the whole record: 178,687,089 -> 73,206,181 bytes. IT IS NOT MEASURED

The honest comparison is NOT against 178,687,089 (what the segments would take written plainly) but against
**113,791,314 bytes**, which is what the corpus actually has them in today (`corpus/part-*.bin`, 7 files). So the
figure that means something is `(the fields form total) / 113,791,314`. On eight segments spread across the
record that came to 0.643.

## What it is not
`sizes` means it writes but does not read back. The byte-for-byte proof is already done on eight segments spread
across the record (tags-0001, 0024, 0048, 0071, 0095, 0118, 0142, 0165) — every one rebuilt the record's own
bytes exactly. Do not report the whole-record run as a proof; it is a measurement.

## Why it is owed and not done
The next build after it is putting the fields form in the record's own write path. That must not start until the
whole record is measured: the store is the only copy of 16,133,180 entries, and a write path built on eight
segments' worth of evidence is not something to put near it.

See BUILD_LOG 2486 (the form, written and proven) and 2487 (the small KG's packs are already at their floor —
0.929 at best, so they are not the prize they looked like).
