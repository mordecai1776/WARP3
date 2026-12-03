# Rules for every worker on WARP2 (Claude, Codex, Antigravity, Grok, Muse, Remy, Gemini, Copilot, the warp's own repair)

Written 2026-11-07 after a sweep of 827 files found the same five faults everywhere
(design/plans/AUDIT_2026-11-07.md). Andrew (2026-11-06 15:34): "How is such a devastatingly terrible thing in
when it's so easy to not have it be so?" (2026-11-07 04:01): "set the automation ... to look for errors like
these ... make sure that all of the automations follow that."

Every change, by anyone, follows these. design/tests/test_no_new_faults.py checks them on every CHECK_FIXES run
and in the start gate: the warp does not start on code that added one.

1. Fix at the cause, never at the crash site. A live error names where something was wrong, not where to put a
   try/except. Find why the wrong thing arrived and stop it arriving. A test that makes the code ACCEPT the bad
   input is not a fix (two were removed on 2026-11-07).

2. Nothing measured is never a number. A missing score, loss, count or shape is None or an error that says so -
   never 0, 0.0, 0.5, 1.0, {} or [] used as if it had been measured. `x if isinstance(x, dict) else {}` and
   `.get("loss", 0.0)` are the two shapes of this fault.

3. An error is said where it happens. `except: return <default>` with nothing said is a fault. Catch only what
   you can answer for (ImportError for an optional dependency, OSError around one file) and say what happened -
   in the journal, the note, or by raising. A loop over many items may log and go on, but the count it says must
   then be right.

4. No set numbers, no caps. A loop stops when its change settles or the turn ends; a list is bounded by measured
   memory or the turn, not by 8, 50, 256 or 1000. A number that has to exist (a sample page, a unit) is written
   once, with the measurement it stands for, and is a setting, not a constant in the code path.

5. Only a missing file is a fresh start. A kept file is read and written through warp2/record/kept_file.py:
   an existing file that cannot be read stops the step with the reason and is left as it is; writes go whole
   under a temporary name. Several processes write the Eye's files: a save merges with what is on disk (as
   prerequisites.json does), it does not replace it.

6. Clean is nothing left behind. A child's paced save that never writes, a link that lives only in memory, a
   row cut from a list, a file written by the last process to exit - each loses what was learned. If it was
   measured or learned, it is on disk before the process ends.

7. Every change: archive the file first; a test that fails on the old code and passes on the new; a plain-words
   BUILD_LOG entry; the test added to CHECK_FIXES.bat; the design tests pass - change the code, never the test.

8. A line that is one of these faults on purpose says why on the line: `# fault: ok <why>`. The reason is for
   the next reader; "to be safe" is not a reason.

9. A change is committed with its BUILD_LOG entry. The repository is the only form of this tree anyone outside
   can read; on 2026-12-02 it was 970 entries behind and nobody had been told (BUILD_LOG 2552). Commit on the
   branch `work`, subject starting `Build <number>`, on the PC (never from a mounted copy: git must delete its
   own lock files). After a change to a header or a side step, run `python bench/code_map.py` and
   `python bench/clarity_maps.py` first so the maps are current. `python bench/repo_behind.py` says how far
   behind the repository is. Never push by hand: the warp sends `work` itself, after its checks
   (warp2/work/side/publish_source.py, BUILD_LOG 2557). Never write a private address, key or password into
   any file or commit - the send is held back for everyone until it is taken out.

## Paste into every hourly worker's prompt

> Before any change, run `python -m warp2.builders.faults` and read design/RULES_FOR_EVERY_WORKER.md. Fix at the
> cause, never at the crash site; never replace a missing measurement with a number; never swallow an error and
> use a default; no set numbers or caps; kept files only through warp2/record/kept_file.py. Your change must leave
> `design/tests/test_no_new_faults.py` and `design/tests/test_andrews_design.py` passing, come with a test that
> fails on the old code, a BUILD_LOG entry in plain words, and its test in CHECK_FIXES.bat. If a live error
> tempts you to add a try/except or an `else <default>`, stop and find where the wrong thing came from.
