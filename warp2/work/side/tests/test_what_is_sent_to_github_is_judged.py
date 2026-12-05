# WARP3/warp2/work/side/tests/test_what_is_sent_to_github_is_judged.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_what_is_sent_to_github_is_judged.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/publish/sent_builds.py (builds_in, line_for, SentBuilds), warp2/work/side/turn_judge.py
#              (JudgeTurnsStep, SENT_VERB), warp2/train/outputs.py (Outputs).
#  Description:
#    Every build a record sent to GitHub carried is a line for the judge of everything new. The builds are read
#    from the entries the record added to the build log; the first look takes only the newest record; a record is
#    read whole; the verdict goes on the builder's own record; a failed build is said in the thread; and a tree
#    that cannot say what was sent changes nothing.
#  User intention (Andrew, 2026-12-04 22:56): "The judge should do the things sent to GitHub as well."
#    BUILD_LOG 2663.
# ============================================================================
"""What is sent to GitHub is judged, build by build, on its builder's record."""
from __future__ import annotations

import json

from warp2.publish.sent_builds import SentBuilds, builds_in, line_for
from warp2.train.outputs import Outputs
from warp2.work.side.turn_judge import SENT_VERB, JudgeTurnsStep

ADDED = """
## 41. The door opens once - 2026-12-04 (Claude, chat session)

**Andrew's words:** "fix it".

**What changed.** The door is opened once and kept.

**Tests.** 3 new tests; 40 passed.

## 42. A second thing (Codex)

**What changed.** Nothing a test proves.
"""


class _Place:
    """Intention: a stand-in for the tree's git folder - records by name, each with what it added to the log."""

    def __init__(self, records: dict, order: list) -> None:
        """Intention: {record: text it added to the build log}, and the records oldest first."""
        self.records, self.order = records, order

    def connected(self) -> bool:
        """Intention: there is somewhere this was sent to while there is any record."""
        return bool(self.order)

    def _lines(self, *args):
        """Intention: what git would list for the few questions the reader asks."""
        if args[0] == "rev-parse":
            return [self.order[-1]]
        if args[0] == "log" and "--reverse" in args:
            last = args[-1].split("..")[0]
            return self.order[self.order.index(last) + 1:] if last in self.order else None
        if args[0] == "log":
            return [f"title of {args[-1]}"]
        if args[0] == "diff" and "--name-only" in args:
            return ["a.py", "b.py"]
        return ["+++ b/docs/BUILD_LOG.md"] + ["+" + line for line in self.records[args[3]].splitlines()]


class _Shared:
    """Intention: what the step reads of the runner - the state folder, the tree and where a told line goes."""

    def __init__(self, state) -> None:
        """Intention: a state folder inside a made-up tree; nothing told yet."""
        self.state, self.root, self.loop, self.told = state, state.parent, None, []

    def tell(self, said: str, **more) -> None:
        """Intention: what the step said in the thread, kept to be read."""
        self.told.append(said)


class _Judge(JudgeTurnsStep):
    """Intention: one stand-in judge over a stand-in git folder; what it writes is handed in."""

    def __init__(self, shared, says: str, place) -> None:
        """Intention: the judge's answer, and the folder the sent records are read from."""
        super().__init__(shared)
        self.says, self.asked, self.git = says, [], place

    def names(self) -> list:
        """Intention: one model takes the seat."""
        return ["small"]

    def room(self, judge: str) -> int:
        """Intention: a stand-in model's prompt room, in characters."""
        return 40000   # fault: ok a stand-in model's prompt room, in characters

    def ask(self, judge: str, prompt: str) -> str:
        """Intention: the prompt kept to be read, and the answer handed in."""
        self.asked.append(prompt)
        return self.says

    def sent(self):
        """Intention: the reader over the stand-in folder."""
        return SentBuilds(self.shared.root, self.git)


def test_the_builds_a_record_added_are_read_with_their_builder_and_what_they_say():
    """Intention: number, title without its day, the builder from the brackets, and what changed and the tests."""
    first, second = builds_in(ADDED)
    assert (first["build"], first["title"], first["by"]) == (41, "The door opens once", "Claude, chat session")
    assert first["said"] == "what changed: The door is opened once and kept. tests: 3 new tests; 40 passed."
    assert (second["build"], second["title"], second["by"]) == (42, "A second thing", "Codex")
    assert line_for(first, 10 ** 6).startswith("SENT TO GITHUB: build 41 by Claude, chat session: The door opens once - ")
    assert len(line_for(first, 30)) == 30


def test_the_first_look_takes_only_the_newest_record_and_later_looks_everything_since():
    """Intention: not the history behind it; then every record sent after the one it stood at, each read whole."""
    place = _Place({"r1": "## 1. Old (Codex)\n", "r2": ADDED, "r3": "## 43. Third (Claude, hourly run)\n"}, ["r1", "r2"])
    reader = SentBuilds(".", place)
    builds, at = reader.since("", 1)
    assert at == "r2" and [build["build"] for build in builds] == [41, 42], "one record, read whole though one build was asked"
    assert reader.since("r2", 5) == ([], "r2")
    place.order.append("r3")
    builds, at = reader.since("r2", 5)
    assert at == "r3" and [(build["build"], build["by"], build["files"]) for build in builds] == [(43, "Claude, hourly run", 2)]
    assert reader.since("a record this folder no longer knows", 5)[1] == "r3"


def test_a_record_that_added_no_entry_is_still_one_line():
    """Intention: nothing sent goes unjudged - a record with no build in it is named by its own title."""
    builds, _at = SentBuilds(".", _Place({"r9": "words with no heading\n"}, ["r9"])).since("", 5)
    assert [(build["build"], build["title"]) for build in builds] == [(0, "title of r9")]


def test_each_build_sent_is_judged_and_goes_on_its_builders_record(tmp_path):
    """Intention: two builds in the newest record - two lines, two verdicts, each on its builder's own record;
    the failed one is said in the thread; the place moves so they are not read again."""
    state = tmp_path / "state"
    shared = _Shared(state)
    step = _Judge(shared, "1. IMPROVED - proved by tests\n2. FAILED - nothing proves it", _Place({"r2": ADDED}, ["r2"]))
    assert step.behind()
    said = step.body()
    assert said["judged"] == 2 and said["improved"] == 1 and said["failed"] == 1
    assert step.asked[0].count("SENT TO GITHUB: build") == 2
    graded = {row["target"]: row for row in Outputs.for_state(state).rows("graded")}
    assert graded["build:41"]["passed"] is True and graded["build:42"]["passed"] is False
    kept = json.dumps(Outputs.for_state(state).rows("kept") if hasattr(Outputs, "rows") else [])
    assert "Claude, chat session" in kept and "Codex" in kept
    assert any("FAILED something sent to GitHub - build:42 by Codex" in line for line in shared.told)
    assert step.kept()["sent_at"] == "r2" and not step.sent_waiting(step.kept())
    again = step.body()
    assert again["judged"] == 0 and len(step.asked) == 1, "nothing new was sent, so nothing is asked again"


def test_a_tree_that_cannot_say_what_was_sent_changes_nothing(tmp_path):
    """Intention: no git folder, or one never sent from - no line, no error, and the step is not behind for it."""
    state = tmp_path / "state"
    step = _Judge(_Shared(state), "", _Place({}, []))
    assert step.sent_to_github({}, 5, 80) == ([], "") and not step.sent_waiting({})
    assert step.body()["judged"] == 0
