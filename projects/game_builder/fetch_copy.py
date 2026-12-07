# WARP3/projects/game_builder/fetch_copy.py
#
# ============================================================================
#  Pathway   : WARP3/projects/game_builder/fetch_copy.py
#  Used by   : warp2/work/side/games.py (GamesStep._commission, one card a
#              turn), projects/game_builder/tests/test_a_copy_is_fetched_with_its_licence.py.
#  Uses      : projects/game_builder/cards.py (CardShelf, GameCard, slug_of,
#              COPY_SUFFIXES), warp2/record/kept_file.py (the source notes);
#              stdlib json, re, time, urllib.
#  Description:
#    FILES OF THE GAMES IT WANTS TO MAKE. For a game on a card that has no
#    copy yet, an open copy of that game is looked for on GitHub: public
#    repositories that name the game, written in Python, with a licence that
#    lets it be used (MIT, BSD, Apache, GPL and the like - "no licence" is
#    never taken). From the first such repository, the Python file that is
#    most the game (it names the game, then the longest) is put in
#    projects/game_builder/found/<game>.py, where the card shelf turns it
#    into a card made from a copy, and the game is coded again from it. Beside
#    it, found/sources/<game>.json keeps where it came from: the repository,
#    its licence, its author, the file's address and when it was fetched. A
#    game tried and not found is noted too, so it is not asked for every turn;
#    it is asked again once every other card has had its turn.
#  User intention (Andrew, 2026-11-08 20:44): games "should be able to look
#    for new games that it wants to make, look for files they can find of
#    those games, and try to make those games either as good as it is seen
#    or better." (BUILD_LOG 1463; plan design/plans/GAMES_CODE_PRACTICE.md,
#    piece 3.)
# ============================================================================
"""An open, licensed copy of a game, fetched with where it came from."""
from __future__ import annotations

import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

from projects.game_builder.cards import CardShelf, slug_of
from warp2.record.kept_file import read_kept, write_kept

API = "https://api.github.com"

# Intention: licences that let a copy be read and rewritten here (SPDX names, as GitHub gives them). A repository with
# no licence, or one GitHub cannot name (NOASSERTION), is never taken.
OPEN_LICENCES = frozenset({
    "MIT", "MIT-0", "BSD-2-Clause", "BSD-3-Clause", "0BSD", "ISC", "Apache-2.0", "Zlib", "Unlicense", "CC0-1.0",
    "MPL-2.0", "GPL-2.0", "GPL-3.0", "LGPL-2.1", "LGPL-3.0", "AGPL-3.0",
})


class Asker:
    """GitHub's public API, asked and read as JSON or text.

    Intention: one place that talks to the network, so a test hands in its own and nothing leaves the machine.
    """

    def __init__(self, opener=None) -> None:
        """Intention: urllib's opener unless one is given."""
        self.opener = opener or urllib.request.urlopen

    def json(self, url: str):
        """Intention: the answer at `url`, read as JSON."""
        return json.loads(self.text(url))

    def text(self, url: str) -> str:
        """Intention: the answer at `url`, as text."""
        ask = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json",
                                                   "User-Agent": "WARP3-game-builder"})
        with self.opener(ask) as answer:
            return answer.read().decode("utf-8", errors="replace")


class Licence:
    """Whether a repository's licence lets its code be used here."""

    @staticmethod
    def of(repo: dict) -> str:
        """Intention: the repository's SPDX licence name; "" when it has none."""
        return str((repo.get("license") or {}).get("spdx_id") or "")

    @staticmethod
    def open(repo: dict) -> bool:
        """Intention: only a named licence that allows use; no licence is never open."""
        return Licence.of(repo) in OPEN_LICENCES


# Intention: libraries a playable game is written with; a file that uses one is a game, not a training script.
GAME_LIBRARIES = ("pygame", "curses", "tkinter", "arcade", "pyglet")


class GameFile:
    """The one Python file of a repository that is most the game."""

    @staticmethod
    def order(listing: list, name: str) -> list:
        """Intention: the .py files most likely the game first: named for it, then by size, largest first."""
        files = [f for f in listing if f.get("type") == "file" and str(f.get("name", "")).endswith(".py")
                 and f.get("download_url")]
        squash = re.sub(r"[^a-z0-9]+", "", name.lower())
        return sorted(files, key=lambda f: (not (squash and squash in re.sub(r"[^a-z0-9]+", "", str(f["name"]).lower())),
                                            -int(f.get("size") or 0)))

    @staticmethod
    def plays(text: str) -> bool:
        """Intention: the file draws or reads keys with a game library - it is a game one can play."""
        return any(re.search(rf"\bimport\s+{lib}\b|\bfrom\s+{lib}\b", text) for lib in GAME_LIBRARIES)

    @staticmethod
    def pick(listing: list, name: str) -> dict | None:
        """The listed .py file whose name holds the game's name (letters and digits only), else the largest .py file; None.

        Intention: a repository of a game usually has the game in one file named for it or in its biggest file.
        """
        files = [f for f in listing if f.get("type") == "file" and str(f.get("name", "")).endswith(".py")
                 and f.get("download_url")]
        if not files:
            return None
        squash = re.sub(r"[^a-z0-9]+", "", name.lower())
        named = [f for f in files if squash and squash in re.sub(r"[^a-z0-9]+", "", str(f["name"]).lower())]
        return max(named or files, key=lambda f: int(f.get("size") or 0))


class CopyFinder:
    """An open copy of a named game, found on GitHub."""

    def __init__(self, asker: Asker) -> None:
        """Intention: how the network is asked."""
        self.asker = asker

    def find(self, name: str) -> dict | None:
        """{"text", "repo", "licence", "author", "url", "file"} for the first open repository with a playable file.

        Intention: the repositories are taken in GitHub's own order of stars (the most used copies first); one with
        no open licence is passed over and never read. In each, the files most likely the game are read in turn and
        the first that plays (uses a game library) is the copy; a repository with none is passed over. None when no
        repository has one.
        """
        query = urllib.parse.quote(f"{name} game language:Python")
        found = self.asker.json(f"{API}/search/repositories?q={query}&sort=stars")
        for repo in found.get("items") or []:
            if not Licence.open(repo):
                continue
            listing = self.asker.json(f"{API}/repos/{repo['full_name']}/contents")
            for chosen in GameFile.order(listing if isinstance(listing, list) else [], name):
                text = self.asker.text(chosen["download_url"])
                if not GameFile.plays(text):
                    continue
                return {"text": text, "repo": repo.get("html_url", ""), "licence": Licence.of(repo),
                        "author": (repo.get("owner") or {}).get("login", ""), "url": chosen["download_url"],
                        "file": chosen["name"]}
        return None


class FoundFolder:
    """projects/game_builder/found/: the copies, and beside them where each came from."""

    def __init__(self, found: Path) -> None:
        """Intention: the folder the card shelf reads copies from."""
        self.home = Path(found)
        self.sources = self.home / "sources"

    def note_of(self, slug: str) -> dict:
        """Intention: what is known of this game's copy; {} when it was never looked for."""
        return read_kept(self.sources / f"{slug}.json", {})

    def keep(self, slug: str, found: dict) -> Path:
        """Intention: the copy written as found/<slug>.py and its source noted, licence and all."""
        self.home.mkdir(parents=True, exist_ok=True)
        path = self.home / f"{slug}.py"
        path.write_text(self.headed(slug, found) + found["text"], encoding="utf-8")
        write_kept(self.sources / f"{slug}.json",
                   {k: found[k] for k in ("repo", "licence", "author", "url", "file")} | {"fetched": time.time(),
                                                                                          "outcome": "found"},
                   indent=1)
        return path

    @staticmethod
    def headed(slug: str, found: dict) -> str:
        """Intention (BUILD_LOG 2758; Andrew 2026-12-04 22:32: "every part on GitHub has a not for reason"): the
        copy's header in his form - where it came from, its author and licence, and why the warp keeps it - put
        above the copy's own text, which follows unchanged."""
        where = f"WARP3/projects/game_builder/found/{slug}.py"
        return "\n".join([
            f"# {where}", "#",
            f"#  Pathway   : {where}",
            "#  Used by   : projects/game_builder/cards.py (cards_from_copies: the card made from this copy).",
            "#  Uses      : nothing of the warp - another author's game, kept as it was found.",
            f"#  Description: an open copy of the game, fetched from {found.get('repo', '')} (file "
            f"{found.get('file', '')}, author {found.get('author', '')}, licence {found.get('licence', '')}); where it "
            f"came from is kept in found/sources/{slug}.json. The copy's own text follows unchanged.",
            "#  User intention (Andrew, 2026-11-08 20:44): games \"should be able to look for new games that it wants",
            "#    to make, look for files they can find of those games, and try to make those games either as good as",
            "#    it is seen or better.\"", "#", ""])

    def missed(self, slug: str, why: str) -> None:
        """Intention: a game looked for and not found, noted with why and when."""
        write_kept(self.sources / f"{slug}.json", {"outcome": "not found", "why": why, "fetched": time.time()},
                   indent=1)


class FetchCopies:
    """One card a turn: the card that has gone longest without a look gets one."""

    def __init__(self, state, found: Path, asker: Asker | None = None) -> None:
        """Intention: the card shelf, the found folder, and how the network is asked."""
        self.shelf = CardShelf(state)
        self.folder = FoundFolder(found)
        self.finder = CopyFinder(asker or Asker())

    def next_card(self):
        """The card with no copy whose last look is oldest (never looked counts oldest); None when every card has one.

        Intention: every card comes round before any is asked again.
        """
        waiting = [c for c in self.shelf.all() if c.found_from != "copy"]
        if not waiting:
            return None
        return min(waiting, key=lambda c: float(self.folder.note_of(c.slug).get("fetched") or 0.0))

    def one(self) -> dict:
        """Intention: one card looked for; what happened, said plainly."""
        card = self.next_card()
        if card is None:
            return {"looked": "", "said": "every card has a copy"}
        try:
            found = self.finder.find(card.name)
        except (OSError, ValueError) as exc:
            self.folder.missed(card.slug, f"the search could not be read: {type(exc).__name__}: {exc}")
            return {"looked": card.name, "said": f"the search could not be read: {type(exc).__name__}"}
        if found is None:
            self.folder.missed(card.slug, "no Python copy with an open licence")
            return {"looked": card.name, "said": "no open copy found"}
        path = self.folder.keep(slug_of(card.name), found)
        return {"looked": card.name, "said": f"found {found['file']} ({found['licence']}, {found['author']})",
                "kept": str(path), "repo": found["repo"]}
