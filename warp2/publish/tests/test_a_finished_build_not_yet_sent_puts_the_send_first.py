# WARP3/warp2/publish/tests/test_a_finished_build_not_yet_sent_puts_the_send_first.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/publish/tests/test_a_finished_build_not_yet_sent_puts_the_send_first.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/publish/source_publisher.py (newest_build, build_is_ahead),
#              warp2/work/side/publish_source.py (PublishSourceStep.behind).
#  Description:
#    The source send says it is behind when the build log holds a build newer than the last record sent, and
#    not otherwise; a folder that is not connected, or not on the one branch, is never behind.
#  User intention (Andrew, 2026-12-04 22:17): "Make sure there is a pipeline to get any new changes to all github
#    things". BUILD_LOG 2660.
# ============================================================================
"""A finished build that has not been sent makes the source send behind."""
from __future__ import annotations

import types

from warp2.publish.source_publisher import build_is_ahead, newest_build
from warp2.work.side.publish_source import PublishSourceStep


class Place:
    """Intention: a stand-in for the tree's git folder that says what it is told to."""

    def __init__(self, title: str, connected: bool = True, branch: str = "work") -> None:
        """Intention: the last sent record's title, and whether there is somewhere to send from this branch."""
        self.title, self.is_connected, self.on = title, connected, branch

    def connected(self) -> bool:
        """Intention: whether there is somewhere to send to."""
        return self.is_connected

    def branch(self) -> str:
        """Intention: the branch the tree is said to be on."""
        return self.on

    def sent_title(self) -> str:
        """Intention: the title of the last record sent."""
        return self.title


def _tree(tmp_path, *numbers):
    """Intention: a tree whose build log holds these entries."""
    docs = tmp_path / "docs"
    docs.mkdir(parents=True, exist_ok=True)
    text = "# The log\n" + "".join(f"\n## {number}. Entry {number} - a day\n\nWords.\n" for number in numbers)
    (docs / "BUILD_LOG.md").write_text(text, encoding="utf-8")
    return tmp_path


def test_the_newest_build_is_read_from_the_end_of_the_log(tmp_path):
    assert newest_build(_tree(tmp_path, 7, 9, 8)) == 9
    assert newest_build(tmp_path / "no_such_tree") == 0


def test_a_build_newer_than_the_last_sent_is_ahead(tmp_path):
    tree = _tree(tmp_path, 41, 42)
    assert build_is_ahead(tree, Place("Build 41: Entry 41 - a day"))
    assert not build_is_ahead(tree, Place("Build 42: Entry 42 - a day"))
    assert build_is_ahead(tree, Place("a record with no build in its title"))
    assert build_is_ahead(tree, Place(""))


def test_a_folder_that_cannot_send_is_never_behind(tmp_path):
    tree = _tree(tmp_path, 41, 42)
    assert not build_is_ahead(tree, Place("Build 41: x", connected=False))
    assert not build_is_ahead(tree, Place("Build 41: x", branch="main"))


def test_the_step_says_it_is_behind_from_the_same_reading(tmp_path, monkeypatch):
    from warp2.publish import source_publisher
    seen = []
    monkeypatch.setattr(source_publisher, "build_is_ahead", lambda root: seen.append(root) or True)
    step = PublishSourceStep(types.SimpleNamespace(root=tmp_path, state=tmp_path / "state"))
    assert step.behind() is True and seen == [tmp_path]
