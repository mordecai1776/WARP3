# WARP3/warp2/vault/recover.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/vault/recover.py
#  Used by   : warp2/run.py (`vault recover`), which brings a packed project
#              back into the tree so the loop can see it.
#  Uses      : warp2/vault/reader.py (the only way into the packs, read only),
#              warp2/store/projects.py (where a project lives).
#  Description:
#    Takes the SOURCE of a captured project back out of the vault and writes it
#    into projects/, leaving the weights, images and caches where they are.
#  User intention (Andrew, 2026-09-07):
#    "We need to get all of that in the new warp and we need the new warp to be
#    able to work with and in those programs."
#    WHY THEY WERE EMPTY: four projects — UHE, MiniAPEX, Holographic Input and
#    Adaptive layers by attention — are names in the store with no code. Their
#    folders were captured into the vault on 2026-07-17 and then deleted, and
#    nobody took them back out. Every one of them ran: UHE has a tori sweep with
#    epoch records, Holographic Input has seven runs with reports.
#  Principles: Clean — the bytes that come back are the bytes that went in, and
#    nothing else comes with them. Smooth — a file at a time, bounded and
#    resumable, because one of these trees is 43,003 files.
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.store.projects import PROJECTS

# What "the source" means. Intention: this is a VOCABULARY, not a limit — the
# things a person wrote and a machine can read, as against the things a run
# produced. Measured on the four packed trees: 20 GB of files, of which the
# source is about 7 MB. Bringing the rest back would put a checked-in .venv and
# 1,225 PNGs into a tree that indexes every .py it can see.
# `.jsonl` is deliberately NOT here. It is a stream format: a line per event,
# written by a run, never by a person. Measured on these four trees — with it,
# 744 files and 34.7 MB, most of that a single project's run logs; without it,
# 593 files and 3.1 MB, and nothing a person wrote is missing.
SOURCE = (".py", ".md", ".toml", ".cfg", ".ini", ".txt", ".json",
          ".yaml", ".yml", ".bat", ".sh", ".sql", ".rst")

# Where nothing worth having lives. Intention: named by what they ARE — an
# installed dependency, a build cache, an editor's own settings — so a new one
# is recognised by adding it here and not by a rule that guesses.
NOT_OURS = (".venv/", "site-packages/", "__pycache__/", "node_modules/",
            ".pytest_cache/", ".git/", ".vscode/", ".claude/", "/old/",
            ".mypy_cache/", ".ruff_cache/")

# The largest single file worth calling source. Intention: a 1.7 MB
# `trials.json` is a run's output wearing a source file's extension, and these
# trees are full of them. Measured: the biggest thing a person actually wrote
# across the four is an 80 KB GUI, so this leaves room to spare and still
# catches the outputs.
LARGEST = 256 << 10


# Intention: one question, asked the same way for every file, so what comes
# back is decided by a rule a person can read rather than by four judgements
# made in a loop.
def worth_taking(path: str, size: int) -> bool:
    """Is this a file somebody wrote, small enough to be one?"""
    lowered = str(path).replace("\\", "/").lower()
    if any(part in lowered for part in NOT_OURS):
        return False
    if not lowered.endswith(SOURCE):
        return False
    return 0 <= int(size) <= LARGEST


class Recovery:
    """Brings a captured project's source back into the tree.

    Intention: the vault reader can already hand back any one file. What was
    missing was the question "give me this project" — and without it, four
    projects that were built, run and packed have sat in the store as names
    with nothing behind them.
    """

    def __init__(self, vault, root) -> None:
        """Intention: keep the vault to read from and the root folder files are recovered into."""
        self.vault = vault
        self.root = Path(root)

    # Intention: WHAT WOULD COME BACK, BEFORE ANYTHING IS WRITTEN. The same
    # shape as `projects propose` and for the same reason: a person should see
    # the list before a tree gains six hundred files.
    def look(self, captured: str, inside: str) -> dict:
        """The source files of one captured project, and what they weigh."""
        taking, leaving, bytes_taken = [], 0, 0
        for row in self.vault.find(captured, inside, limit=200000):
            if str(row.get("kind") or "file") != "file":
                continue
            if worth_taking(row["path"], row.get("size") or 0):
                taking.append(row)
                bytes_taken += int(row.get("size") or 0)
            else:
                leaving += 1
        return {"take": taking, "leaving": leaving, "bytes": bytes_taken,
                "count": len(taking)}

    # Intention: A FILE AT A TIME, AND IT SAYS WHERE IT PUT THINGS. One of
    # these trees is 43,003 entries; a recovery that is one action nobody can
    # interrupt is a recovery that gets cancelled halfway and leaves a tree
    # nobody can tell the state of. A file already on disk is left alone, so
    # running it twice is safe and running it again after a stop finishes it.
    def take(self, captured: str, inside: str, project: str,
             limit: int = 0) -> dict:
        """Write a captured project's source into projects/<project>/."""
        home = self.root / PROJECTS / project
        report = {"project": project, "home": str(home), "wrote": 0,
                  "already": 0, "failed": [], "left": 0}
        found = self.look(captured, inside)
        report["left"] = found["leaving"]
        room = int(limit) if limit else len(found["take"])
        for row in found["take"]:
            if report["wrote"] >= room:
                break
            where = home / _inside(row["path"], inside)
            if where.exists():
                report["already"] += 1
                continue
            try:
                self.vault.restore(captured, row["path"], where)
            except Exception as exc:          # a pack that will not give it up
                report["failed"].append({"path": row["path"], "why": repr(exc)[:120]})
                continue
            report["wrote"] += 1
        report["more"] = max(0, len(found["take"]) - report["wrote"] - report["already"])
        return report


# Intention: keep the shape of the project and drop the path it used to live
# under. `prototype_systems/UHE/src/uhe/run.py` comes back as `src/uhe/run.py`,
# because where it sat on a machine that no longer has it is not part of what
# it is.
def _inside(path: str, prefix: str) -> str:
    clean = str(path).replace("\\", "/")
    at = clean.find(prefix)
    if at < 0:
        return clean.lstrip("/")
    return clean[at + len(prefix):].lstrip("/") or Path(clean).name
