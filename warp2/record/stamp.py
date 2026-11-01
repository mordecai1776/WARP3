# WARP2/warp2/record/stamp.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/record/stamp.py
#  Used by   : warp2/record/pathway.py (stamps every entry), and any comparison
#              of two records taken at different times.
#  Uses      : warp2/record/quiet.py (no console window, 2026-10-08),
#               warp2/util.py (sha256_hex); stdlib os, platform, subprocess.
#  Description:
#    What was in force when something was recorded — code revision, model,
#    prompt, the set of gate clauses, the policy, the host and process. And the
#    one function that says whether two records may be compared at all.
#  User intention (Andrew):
#    Measured from WARP: the acceptance clauses changed WHILE runs were
#    happening, and nothing in the record says which clause set judged an
#    attempt. So a refusal from Monday and a refusal from Thursday were filed as
#    the same kind of evidence when they were not. The durable-execution
#    literature calls this version drift and treats it as the main reason replay
#    silently diverges. A stamp is cheap; the confusion it prevents is not.
# ============================================================================
from __future__ import annotations

import os
import platform
import subprocess
from pathlib import Path

from warp2.util import sha256_hex
from warp2.record.quiet import quiet

# The fields that decide comparability. Everything else on a stamp is context.
COMPARABLE_FIELDS = ("code", "model", "prompt", "clauses", "policy")


# Intention: identify the code that ran. git is asked first because a revision
# is what a person can actually go and look at; when there is no git, a digest
# over the source tree still changes whenever the code does, which is the
# property that matters. Never raises — an unidentifiable revision is recorded
# as "unknown", not as a crash in the recorder.
def code_revision(root: Path) -> str:
    try:
        out = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--short=12", "HEAD"],
            capture_output=True, text=True, timeout=5, check=False,
            **quiet(),  # no flashing console from the window (2026-10-08)
        )
        revision = out.stdout.strip()
        if revision:
            return revision
    except (OSError, subprocess.SubprocessError):
        pass
    return "tree:" + tree_digest(root)


# Intention: a cheap stand-in for a revision — the shape of the tree, not its
# contents. Sizes and paths only, so this stays fast on a big tree; it changes
# on every edit that changes a file's length, which is enough to tell two runs
# apart when there is no version control.
def tree_digest(root: Path, pattern: str = "**/*.py") -> str:
    parts = []
    for path in sorted(Path(root).glob(pattern)):
        if "__pycache__" in path.parts:
            continue
        try:
            parts.append(f"{path.relative_to(root)}:{path.stat().st_size}")
        except OSError:
            continue
    return sha256_hex("\n".join(parts).encode("utf-8"))[:16]


class Stamps:
    """The versions in force, resolved once per run and carried on every entry.

    Intention: resolved ONCE because asking git on every action would put a
    subprocess in the hot path of recording — the same mistake as hashing the
    graph per entry, which measured 2242x. The stamp is a fact about the run,
    so it is computed when the run starts.
    """

    def __init__(self, root: Path, run_id: str, **versions: str) -> None:
        """Intention: fix the versions this run works under (code, model, prompt, clauses, policy, host, pid, run)."""
        self.root = Path(root)
        self.run_id = run_id
        self._fixed = {
            "code": versions.pop("code", None) or code_revision(self.root),
            "model": versions.pop("model", "") or "",
            "prompt": versions.pop("prompt", "") or "",
            "clauses": versions.pop("clauses", "") or "",
            "policy": versions.pop("policy", "") or "",
            "host": platform.node(),
            "pid": os.getpid(),
            "run": run_id,
        }
        self._fixed.update({key: str(value) for key, value in versions.items()})

    # Intention: the stamp for one entry. Overrides exist because the model or
    # the clause set can legitimately differ per action within a run, and the
    # entry must say which one it actually used rather than which one the run
    # started with.
    def of(self, **overrides: str) -> dict:
        stamp = dict(self._fixed)
        stamp.update({key: value for key, value in overrides.items() if value not in (None, "")})
        return stamp

    def __getitem__(self, key: str) -> object:
        """Intention: read one fixed version by name."""
        return self._fixed[key]


# Intention: the question a comparison must ask before it draws a conclusion.
# Returns the fields that differ — empty means the two records were taken under
# the same conditions and may be compared. A boolean would hide WHICH thing
# moved, which is the only useful part of the answer.
def differences(a: dict, b: dict) -> list[str]:
    return [f for f in COMPARABLE_FIELDS if (a or {}).get(f) != (b or {}).get(f)]


def comparable(a: dict, b: dict) -> bool:
    """Intention: two stamps are comparable when nothing differs between them."""
    return not differences(a, b)
