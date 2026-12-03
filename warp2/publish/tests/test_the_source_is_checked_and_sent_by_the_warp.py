# WARP3/warp2/publish/tests/test_the_source_is_checked_and_sent_by_the_warp.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/publish/tests/test_the_source_is_checked_and_sent_by_the_warp.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/publish/{source_place,source_publisher}.py, warp2/work/side/{publish_source,turns}.py,
#              warp2/record/kept_file.py; git, with a bare folder on this machine standing in for the
#              repository (nothing leaves the machine).
#  Description:
#    The warp sends its own source the way it sends the seed. A change in the tree is recorded under the build
#    the tree is at and reaches the repository; a second turn has nothing new. A file holding something that
#    could help someone into a machine, or one of the owner's private words, holds the whole turn back: nothing
#    is recorded, nothing is sent, and the word itself is never said. A private address as the folder's own, or
#    on a record not yet sent, holds it back. Only the one branch is sent - another branch and a backup ref in
#    the same folder never reach the repository. On another branch, or with nowhere to send, nothing is done.
#    The step is in the warp's turns, after the seed's own publishing.
#  User intention (Andrew, 2026-12-03 02:35): "WHY DID YOU NOT REDACT MY EMAIL". 03:14: "And does this update
#    the same as the seed" - 03:15: "Do so".
# ============================================================================
from __future__ import annotations

import subprocess
from pathlib import Path

from warp2.publish.source_place import BRANCH, SourcePlace, says_nothing
from warp2.publish.source_publisher import PRIVATE_ADDRESS, PRIVATE_WORD, SourcePublisher, tree_is_at
from warp2.record.kept_file import write_kept

QUIET = "someone@users.noreply.github.com"
# Built here from pieces, so this file itself holds nothing the check would stop.
TOKEN = "gh" + "p_" + "a" * 36
MAILBOX = "some.owner" + "@" + "example.org"


def _git(folder: Path, *args) -> str:
    """Intention: one git command in a folder of the test's own; what it said."""
    done = subprocess.run(["git", *args], cwd=str(folder), capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


def _tree(tmp_path: Path, address: str = QUIET) -> tuple:
    """Intention: a small tree on the branch that is sent, connected to a bare repository, sent once."""
    far, root = tmp_path / "far.git", tmp_path / "tree"
    far.mkdir(), root.mkdir()
    _git(far, "init", "--bare", "-q")
    _git(root, "init", "-q")
    _git(root, "checkout", "-q", "-b", BRANCH)
    _git(root, "config", "user.name", "A Maker")
    _git(root, "config", "user.email", address)
    _git(root, "remote", "add", "origin", str(far))
    (root / "docs").mkdir()
    (root / "docs" / "BUILD_LOG.md").write_text("## 7. the first thing - then\n\nwords\n", encoding="utf-8")
    (root / "a.py").write_text("x = 1\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "Build 7: the first thing")
    _git(root, "push", "-q", "origin", BRANCH)
    return root, far, tmp_path / "state"


def _far_has(far: Path, name: str) -> str:
    """Intention: a file's text as the repository holds it on the sent branch."""
    return _git(far, "show", f"{BRANCH}:{name}")


def test_an_address_that_names_no_mailbox_and_the_name_of_a_record():
    assert says_nothing("x@users.noreply.github.com") and says_nothing("noreply@anthropic.com")
    assert says_nothing("remy@localhost") and not says_nothing(MAILBOX)
    assert tree_is_at("## 7. one - a\n\n## 12. the window goes first - b (c)\n## 9. old\n") == \
        "Build 12: the window goes first - b (c)"
    assert tree_is_at("no entries") == "The tree as it stands"


def test_a_change_is_recorded_under_its_build_and_sent_and_then_there_is_nothing_new(tmp_path):
    root, far, state = _tree(tmp_path)
    assert SourcePublisher(root, state).turn() == {"did": "nothing new"}
    (root / "a.py").write_text("x = 2\n", encoding="utf-8")
    (root / "new one.py").write_text("y = 1\n", encoding="utf-8")
    (root / "docs" / "BUILD_LOG.md").write_text("## 7. the first thing - then\n\n## 8. x is two - now\n", "utf-8")
    said = SourcePublisher(root, state).turn()
    assert said == {"did": "sent", "files": 3, "looked": 3}
    assert _far_has(far, "a.py") == "x = 2" and _far_has(far, "new one.py") == "y = 1"
    assert _git(far, "log", "-1", "--format=%s", BRANCH) == "Build 8: x is two - now"
    assert SourcePublisher(root, state).turn() == {"did": "nothing new"}


def test_what_was_recorded_by_someone_else_and_not_sent_is_sent(tmp_path):
    root, far, state = _tree(tmp_path)
    (root / "a.py").write_text("x = 3\n", encoding="utf-8")
    _git(root, "commit", "-q", "-am", "Build 8: by a session")
    assert SourcePublisher(root, state).turn() == {"did": "sent", "files": 1, "looked": 1}
    assert _far_has(far, "a.py") == "x = 3"


def test_something_compromising_holds_the_whole_turn_back(tmp_path):
    root, far, state = _tree(tmp_path)
    before = _git(root, "rev-parse", "HEAD")
    (root / "a.py").write_text("x = 4\n", encoding="utf-8")
    (root / "keys.py").write_text(f"k = '{TOKEN}'\n", encoding="utf-8")
    said = SourcePublisher(root, state).turn()
    assert said["did"] == "held back" and said["found"] == [{"in": "keys.py", "what": "an access token"}]
    assert _git(root, "rev-parse", "HEAD") == before, "nothing was recorded"
    assert _far_has(far, "a.py") == "x = 1", "nothing was sent"


def test_a_private_word_holds_it_back_and_is_never_said(tmp_path):
    root, far, state = _tree(tmp_path)
    write_kept(state / "publish" / "private_words.json", [MAILBOX.upper(), "  "])
    (root / "notes.md").write_text(f"owned by ({MAILBOX})\n", encoding="utf-8")
    said = SourcePublisher(root, state).turn()
    assert said["did"] == "held back" and said["found"] == [{"in": "notes.md", "what": PRIVATE_WORD}]
    assert MAILBOX not in str(said).lower()
    (root / "notes.md").write_text("owned by (the owner)\n", encoding="utf-8")
    assert SourcePublisher(root, state).turn()["did"] == "sent"
    assert _far_has(far, "notes.md") == "owned by (the owner)"


def test_a_private_address_on_the_folder_or_on_an_unsent_record_holds_it_back(tmp_path):
    root, far, state = _tree(tmp_path)
    _git(root, "config", "user.email", MAILBOX)
    (root / "a.py").write_text("x = 5\n", encoding="utf-8")
    said = SourcePublisher(root, state).turn()
    assert said["did"] == "held back"
    assert said["found"] == [{"in": "this folder's git address", "what": PRIVATE_ADDRESS}]
    _git(root, "commit", "-q", "-am", "Build 8: signed with a mailbox")
    _git(root, "config", "user.email", QUIET)
    said = SourcePublisher(root, state).turn()
    assert said["did"] == "held back"
    assert said["found"] == [{"in": "a record not yet sent", "what": PRIVATE_ADDRESS}]
    assert _far_has(far, "a.py") == "x = 1"


def test_only_the_one_branch_is_ever_sent(tmp_path):
    root, far, state = _tree(tmp_path)
    _git(root, "branch", "kept_by_hand")
    _git(root, "update-ref", "refs/backup/never-leaves", "HEAD")
    (root / "a.py").write_text("x = 6\n", encoding="utf-8")
    assert SourcePublisher(root, state).turn()["did"] == "sent"
    assert _git(far, "for-each-ref", "--format=%(refname)") == f"refs/heads/{BRANCH}"


def test_on_another_branch_or_with_nowhere_to_send_nothing_is_done(tmp_path):
    root, far, state = _tree(tmp_path)
    _git(root, "checkout", "-q", "-b", "elsewhere")
    (root / "a.py").write_text("x = 7\n", encoding="utf-8")
    said = SourcePublisher(root, state).turn()
    assert said["did"] == "not sent" and "elsewhere" in said["why"]
    assert _far_has(far, "a.py") == "x = 1"
    alone = tmp_path / "alone"
    alone.mkdir()
    assert SourcePublisher(alone, state).turn()["did"] == "no source place"
    assert not SourcePlace(alone).connected()


def test_the_step_is_in_the_warps_turns_after_the_seeds_own_publishing():
    from warp2.work.side import turns
    from warp2.work.side.publish import PublishStep
    from warp2.work.side.publish_source import PublishSourceStep
    assert PublishSourceStep.verb == "publish_the_source" and not PublishSourceStep.learning
    order = list(turns.ORDER)
    assert order.index(PublishSourceStep) == order.index(PublishStep) + 1
