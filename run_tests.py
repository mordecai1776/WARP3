# WARP2/run_tests.py
#
# ============================================================================
#  Pathway   : WARP2/run_tests.py
#  Used by   : RUN_TESTS.bat — run by hand, by Andrew.
#  Uses      : pytest (run as a child process, which loads this file as a
#              plugin to say which test is running); stdlib only otherwise.
#  Description:
#    Runs every WARP2 test — warp2/ and then each project folder that has
#    tests, each as its own pytest one after another (fix 7.4) — and shows it
#    in the window as it happens: each
#    test's name, PASSED or FAILED in colour, a running count, and a notice
#    when one test has been going a long time. The same lines, without the
#    colour, go to state/diagnostics/tests.out.txt so they can be read after.
#  User intention (Andrew):
#    2026-09-24: "who builds tests with no visual cues — how do you expect
#    anyone to see when anything goes wrong." A test run must show what it is
#    doing, what failed, and where it is stuck, in the window, while it runs.
# ============================================================================
from __future__ import annotations

import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

# Intention: where the plain copy of everything the window shows is kept.
OUT = Path("state") / "diagnostics" / "tests.out.txt"

# Intention: how long one test may go quiet before the window says so. Only a
# notice — nothing is stopped; pytest's own faulthandler dumps the stack.
QUIET_SECONDS = float(os.environ.get("WARP2_TEST_QUIET_SECONDS", "60"))

# Intention (BUILD_LOG 661): in the start-up tests only, how long one test may
# go quiet before it is cut off and counted as failed. A hung start-up test
# used to hold the warp's start for ever; now the gate ends, says which test
# hung, and the watcher can try again. The whole run is not cut, only a test
# that has said nothing for this long.
TEST_LIMIT_SECONDS = float(os.environ.get("WARP2_PREFLIGHT_TEST_LIMIT_SECONDS", "600"))

# Intention: the test running right now, written by pytest itself through the
# hook below, so the window can name a test that never finishes.
NOW = Path("state") / "diagnostics" / "test_now.txt"

# Intention: pytest's colour codes are for the window, not for the file.
ANSI = re.compile(r"\x1b\[[0-9;]*m")

RED, GREEN, YELLOW, CYAN, RESET = "\x1b[31;1m", "\x1b[32m", "\x1b[33;1m", "\x1b[36m", "\x1b[0m"

PREFLIGHT_TESTS = (
    # Intention (Andrew, 2026-10-25; BUILD_LOG 601): his design, in his exact
    # words (design/ANDREW_DESIGN.md), checked first — the warp does not start
    # on code that has drifted from it.
    "design/tests/test_andrews_design.py",
    "warp2/app/tests/test_waiting_is_not_progress.py",
    "warp2/control/tests/test_restart.py",
    "warp2/ask/tests/test_picture_judge.py",
    "warp2/chat_learning/tests/test_chat_learning.py::test_scenario_split_is_permanent_across_restart_and_corrupt_state_is_quarantined",
    "warp2/chat_learning/tests/test_chat_learning.py::test_the_eye_learns_to_speak_answers_beside_the_models_and_speaks_when_it_conveys_best",
    "projects/behemoth_eye/eye/tests/test_painter_training.py",
    "projects/behemoth_eye/eye/tests/test_tensegrity_and_warp_eye.py::test_warp_eye_route_traces_and_enforces_the_governed_action_boundary",
    "projects/behemoth_eye/eye/tests/test_tensegrity_and_warp_eye.py::test_a_picture_asked_for_at_a_size_is_drawn_and_measured_at_it",
)


# Intention: folders whose tests are not run: old code kept in an archive.
SKIPPED_PARTS = ("archive", "__pycache__")


def roots(root) -> list:
    """Every folder whose tests run: warp2 first, then each project folder holding a test, in name order.

    Intention (2026-10-09, fix 7.4, check H3): THE PROJECT TESTS RUN TOO.
    Only warp2/ ran; about 130 test files under projects/ never did,
    including the tests of fixes the warp depends on every day. A project
    folder counts when it holds a test_*.py outside an archive.
    """
    root = Path(root)
    found = ["warp2"] if (root / "warp2").is_dir() else []
    projects = root / "projects"
    for folder in sorted(p for p in projects.iterdir() if p.is_dir()) if projects.is_dir() else []:
        tests = (t for t in folder.rglob("test_*.py")
                 if not any(part in SKIPPED_PARTS or part.startswith("_retired")
                            for part in t.relative_to(folder).parts))
        if next(tests, None) is not None:
            found.append(folder.relative_to(root).as_posix())
    return found


def src_paths(root) -> list:
    """Every project's src/ folder, relative to the root, in name order.

    Intention (2026-10-15, fix 7.4): a project that keeps its package in src/
    (uhe, miniapex, adaptive layers, holographic input) is importable in the
    run, and so is a sibling it uses — what each project's own launcher does
    (projects/uhe/run.py puts its src/ and the adaptive layers' src/ first).
    """
    projects = Path(root) / "projects"
    if not projects.is_dir():
        return []
    return [p.relative_to(root).as_posix() for p in sorted(projects.glob("*/src")) if p.is_dir()]


def command_for(*targets, paths=()) -> list:
    """One pytest child for these targets, shown line by line, with this file loaded to name the running test.

    Intention: `paths` are added after the root (pyproject's pythonpath "."),
    so a project's own packages import as its launcher makes them.
    """
    extra = ["-o", "pythonpath=" + " ".join([".", *paths])] if paths else []
    return [sys.executable, "-u", "-B", "-m", "pytest", "-v", "--color=yes",
            "-p", "no:cacheprovider", "-p", "run_tests", "-o", "faulthandler_timeout=600", *extra, *targets]


def pytest_runtest_logstart(nodeid, location):
    """Intention: pytest calls this as each test starts (loaded with -p run_tests)."""
    try:
        NOW.write_text(nodeid, encoding="utf-8")
    except OSError:
        pass


class Counts:
    """How many passed, failed and were skipped so far.

    Intention: the window's running score, read from pytest's own words.
    """

    def __init__(self) -> None:
        self.passed = 0
        self.failed = 0
        self.skipped = 0
        self.failures: list[str] = []

    def read(self, plain: str) -> None:
        """Intention: count one -v result line; remember the name of a failure."""
        if " PASSED" in plain:
            self.passed += 1
        elif " FAILED" in plain or " ERROR" in plain:
            self.failed += 1
            self.failures.append(plain.split(" ")[0])
        elif " SKIPPED" in plain or " XFAIL" in plain:
            self.skipped += 1

    def line(self, started: float) -> str:
        """Intention: the score as one short line, with the time gone."""
        minutes = (time.monotonic() - started) / 60.0
        bad = f"{RED}{self.failed} failed{RESET}" if self.failed else f"{GREEN}0 failed{RESET}"
        return f"{CYAN}[{minutes:5.1f} min]{RESET} {GREEN}{self.passed} passed{RESET}, {bad}, {self.skipped} skipped"


class Watch:
    """Says in the window when one test has been running a long time.

    Intention: a stuck test is the thing a silent run hides. This names it.
    """

    def __init__(self, show, limit: float = 0.0) -> None:
        self.show = show
        self.last = time.monotonic()
        self.done = threading.Event()
        # Intention (BUILD_LOG 661): the start-up tests' quiet limit (0 = none),
        # the pytest child it may end, and the test it ended, if any.
        self.limit = limit
        self.child = None
        self.cut = ""

    def heard(self, plain: str) -> None:
        """Intention: every line is a sign of life."""
        self.last = time.monotonic()

    def running(self) -> str:
        """Intention: the test pytest last said it started."""
        try:
            return NOW.read_text(encoding="utf-8").strip()
        except OSError:
            return ""

    def run(self) -> None:
        """Intention: look every few seconds; speak once per quiet minute."""
        told = 0
        while not self.done.wait(5.0):
            quiet = time.monotonic() - self.last
            times = int(quiet // QUIET_SECONDS)
            if self.limit and quiet > self.limit and self.child is not None and not self.cut:
                self.cut_off(quiet)
            if times > told:
                told = times
                self.show(f"{YELLOW}... still running after {quiet / 60.0:.1f} min: "
                          f"{self.running() or 'starting up'}{RESET}")
            elif times == 0:
                told = 0


    def cut_off(self, quiet: float) -> None:
        """Intention (BUILD_LOG 661): end a start-up test that has hung past its limit, and name it."""
        self.cut = self.running() or "starting up"
        self.show(f"{RED}CUT OFF after {quiet / 60.0:.1f} min quiet: {self.cut}{RESET}")
        try:
            self.child.kill()
        except OSError:
            pass


def lines_of(pipe, watch):
    """Every whole line pytest writes, as it writes it.

    Intention: read in pieces as they come, so any output at all counts as
    a sign of life, even part of a line.
    """
    import codecs
    # Intention: a letter split across two reads is still one letter.
    decode = codecs.getincrementaldecoder("utf-8")("replace").decode
    rest = ""
    while True:
        piece = os.read(pipe.fileno(), 4096)
        if not piece:
            break
        rest += decode(piece).replace("\r\n", "\n")
        *whole, rest = rest.split("\n")
        for line in whole:
            yield line
        watch.heard(rest)
    if rest:
        yield rest


def colour(line: str) -> str:
    """Intention: PASSED green, FAILED red, so a failure stands out at a glance."""
    if " FAILED" in line or " ERROR" in line or line.startswith("FAILED") or line.startswith("E "):
        return RED + ANSI.sub("", line) + RESET
    return line


def verdict(counts: Counts, code: int) -> str:
    """The last word of a run: passed only when every pytest ended well.

    Intention (BUILD_LOG 607): a pytest that crashed (Windows exit
    3221225477), was cut off, or ran no test at all has no FAILED line, so
    the old run said ALL TESTS PASSED over it. A run passes only when no
    test failed, at least one ran, and every pytest ended with code 0;
    otherwise it says INCOMPLETE and the exit code, so nobody reads a crash
    as a pass.
    """
    if counts.failures:
        return f"{counts.failed} FAILED"
    ran = counts.passed + counts.failed + counts.skipped
    if code != 0:
        return f"TESTS INCOMPLETE: pytest ended with code {code} after {ran} tests"
    if ran == 0:
        return "TESTS INCOMPLETE: no test ran"
    return "ALL TESTS PASSED"


def main(preflight: bool = False) -> int:
    """Run pytest, show every line in colour, keep a plain copy, print the score."""
    os.system("")  # Intention: turns on colour in the Windows console.
    OUT.parent.mkdir(parents=True, exist_ok=True)
    counts = Counts()
    started = time.monotonic()
    lock = threading.Lock()
    with open(OUT, "w", encoding="utf-8") as saved:

        def show(line: str) -> None:
            with lock:
                print(line, flush=True)
                saved.write(ANSI.sub("", line) + "\n")
                saved.flush()

        watch = Watch(show, TEST_LIMIT_SECONDS if preflight else 0.0)
        threading.Thread(target=watch.run, daemon=True).start()
        # Intention (fix 7.4): the preflight is one run; the whole check is one
        # run per root (`roots`), each named in the window as it starts.
        runs = [list(PREFLIGHT_TESTS)] if preflight else [[r] for r in roots(Path.cwd())]
        code = 0
        for targets in runs:
            if not preflight:
                show(f"{CYAN}=== {targets[0]} ==={RESET}")
            paths = src_paths(Path.cwd()) if targets[0].startswith("projects/") else ()
            child = subprocess.Popen(command_for(*targets, paths=paths),
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            watch.child = child
            for line in lines_of(child.stdout, watch):
                plain = ANSI.sub("", line)
                watch.heard(plain)
                counts.read(plain)
                show(colour(line))
                # Intention: the score after every failure and every 50 tests —
                # often enough to see how it is going, not so often it buries names.
                ran = counts.passed + counts.failed + counts.skipped
                if "::" in plain and (" FAILED" in plain or (ran and ran % 50 == 0)):
                    show(counts.line(started))
            code = max(code, child.wait())
        watch.done.set()
        if watch.cut:
            # Intention (BUILD_LOG 661): a test cut off for hanging is a failure, by name.
            counts.failed += 1
            counts.failures.append(f"{watch.cut} (cut off: quiet past {TEST_LIMIT_SECONDS:.0f} s)")
        NOW.unlink(missing_ok=True)  # Intention: leave nothing behind.
        show("")
        show("=" * 60)
        show(counts.line(started))
        if counts.failures:
            show(f"{RED}FAILED TESTS:{RESET}")
            for name in counts.failures:
                show(f"{RED}  {name}{RESET}")
        verdict_line = verdict(counts, code)
        show(f"{GREEN}{verdict_line}{RESET}" if verdict_line == "ALL TESTS PASSED" else f"{RED}{verdict_line}{RESET}")
        show(f"Saved to {OUT}")
    # Intention (BUILD_LOG 661): the exit code agrees with the verdict. A child
    # killed on POSIX ends with a negative code, which max() hid as 0.
    return 0 if verdict_line == "ALL TESTS PASSED" else (code if code > 0 else 1)


if __name__ == "__main__":
    sys.exit(main("--preflight" in sys.argv[1:]))
