# projects/game_builder/online_games.py
"""Online Game Discovery and Recreation Engine: searches online for retro/arcade games and reconstructs them."""
from __future__ import annotations

import json
import random
import re
import urllib.parse
import urllib.request
from dataclasses import dataclass, field

USER_AGENT = "WARP2GameResearch/0.2 (local experimental game recreation engine)"


@dataclass
class OnlineGameInfo:
    """Metadata and gameplay mechanics extracted from online game descriptions."""
    title: str
    description: str
    year: str | None = None
    has_maze: bool = False
    has_collectibles: bool = False
    has_hazards: bool = False
    has_pushables: bool = False
    has_keys_doors: bool = False
    has_exit: bool = False
    archetype: str = "maze"
    page_url: str = ""
    keywords: list[str] = field(default_factory=list)


# Curated encyclopedia of classic retro games for immediate offline lookup and verification
CURATED_CLASSIC_GAMES: dict[str, OnlineGameInfo] = {
    "pac-man": OnlineGameInfo(
        title="Pac-Man",
        description="A classic 1980 arcade maze game where the player maneuvers through a maze, eating pellets while avoiding colored ghosts.",
        year="1980",
        has_maze=True,
        has_collectibles=True,
        has_hazards=True,
        has_pushables=False,
        has_keys_doors=False,
        has_exit=False,
        archetype="collector",
        page_url="https://en.wikipedia.org/wiki/Pac-Man",
        keywords=["maze", "pellets", "ghosts", "arcade"],
    ),
    "frogger": OnlineGameInfo(
        title="Frogger",
        description="A 1981 arcade action game where the player directs frogs to safely cross a busy road and hazardous river to reach safe homes.",
        year="1981",
        has_maze=False,
        has_collectibles=False,
        has_hazards=True,
        has_pushables=False,
        has_keys_doors=False,
        has_exit=True,
        archetype="dodger",
        page_url="https://en.wikipedia.org/wiki/Frogger",
        keywords=["traffic", "river", "hazards", "cross"],
    ),
    "sokoban": OnlineGameInfo(
        title="Sokoban",
        description="A 1982 transport puzzle game in which the player pushes boxes or crates around in a warehouse, trying to get them to storage locations.",
        year="1982",
        has_maze=True,
        has_collectibles=False,
        has_hazards=False,
        has_pushables=True,
        has_keys_doors=False,
        has_exit=False,
        archetype="sokoban",
        page_url="https://en.wikipedia.org/wiki/Sokoban",
        keywords=["warehouse", "push", "crates", "docks"],
    ),
    "boulder dash": OnlineGameInfo(
        title="Boulder Dash",
        description="A 1984 puzzle video game where Rockford must dig caves, collect gleaming gems, and manipulate heavy boulders while avoiding enemies.",
        year="1984",
        has_maze=True,
        has_collectibles=True,
        has_hazards=True,
        has_pushables=True,
        has_keys_doors=False,
        has_exit=True,
        archetype="collector",
        page_url="https://en.wikipedia.org/wiki/Boulder_Dash",
        keywords=["caves", "gems", "boulders", "push"],
    ),
    "gauntlet": OnlineGameInfo(
        title="Gauntlet",
        description="A 1985 fantasy hack and slash dungeon crawl where players explore labyrinths, find keys to open locked doors, and reach dungeon exits.",
        year="1985",
        has_maze=True,
        has_collectibles=True,
        has_hazards=True,
        has_pushables=False,
        has_keys_doors=True,
        has_exit=True,
        archetype="dungeon",
        page_url="https://en.wikipedia.org/wiki/Gauntlet_(1985_video_game)",
        keywords=["dungeon", "keys", "doors", "monsters"],
    ),
    "snake": OnlineGameInfo(
        title="Snake",
        description="A classic arcade genre where a growing snake navigates a bordered area, eating food dots while avoiding collisions with walls.",
        year="1976",
        has_maze=False,
        has_collectibles=True,
        has_hazards=False,
        has_pushables=False,
        has_keys_doors=False,
        has_exit=False,
        archetype="collector",
        page_url="https://en.wikipedia.org/wiki/Snake_(video_game_genre)",
        keywords=["food", "dots", "navigate", "grow"],
    ),
    "rogue": OnlineGameInfo(
        title="Rogue",
        description="A 1980 dungeon crawling video game where the player navigates multi-room dungeons, unlocks doors, and seeks the Amulet of Yendor.",
        year="1980",
        has_maze=True,
        has_collectibles=True,
        has_hazards=True,
        has_pushables=False,
        has_keys_doors=True,
        has_exit=True,
        archetype="dungeon",
        page_url="https://en.wikipedia.org/wiki/Rogue_(video_game)",
        keywords=["dungeon", "keys", "doors", "rooms"],
    ),
    "q*bert": OnlineGameInfo(
        title="Q*bert",
        description="A 1982 arcade action game where Q*bert hops around isometric pyramids changing cube colors while dodging coiled snakes and hazards.",
        year="1982",
        has_maze=True,
        has_collectibles=True,
        has_hazards=True,
        has_pushables=False,
        has_keys_doors=False,
        has_exit=False,
        archetype="collector",
        page_url="https://en.wikipedia.org/wiki/Q*bert",
        keywords=["pyramid", "cubes", "hop", "hazards"],
    ),
    "dig dug": OnlineGameInfo(
        title="Dig Dug",
        description="A 1982 maze arcade game where the player digs underground dirt tunnels, pops underground enemies, and drops rocks on monsters.",
        year="1982",
        has_maze=True,
        has_collectibles=True,
        has_hazards=True,
        has_pushables=True,
        has_keys_doors=False,
        has_exit=False,
        archetype="sokoban",
        page_url="https://en.wikipedia.org/wiki/Dig_Dug",
        keywords=["dig", "dirt", "tunnels", "rocks"],
    ),
    "centipede": OnlineGameInfo(
        title="Centipede",
        description="A 1981 vertically-scrolling shoot-em-up arcade game where the player defends against winding centipedes, spiders, and scorpions.",
        year="1981",
        has_maze=False,
        has_collectibles=False,
        has_hazards=True,
        has_pushables=False,
        has_keys_doors=False,
        has_exit=True,
        archetype="dodger",
        page_url="https://en.wikipedia.org/wiki/Centipede_(video_game)",
        keywords=["centipede", "spider", "dodge", "mushrooms"],
    ),
    "galaga": OnlineGameInfo(
        title="Galaga",
        description="A 1981 fixed shooter arcade game where the player controls a starfighter dodging incoming alien tractor beams and formations.",
        year="1981",
        has_maze=False,
        has_collectibles=False,
        has_hazards=True,
        has_pushables=False,
        has_keys_doors=False,
        has_exit=True,
        archetype="dodger",
        page_url="https://en.wikipedia.org/wiki/Galaga",
        keywords=["aliens", "tractor", "dodge", "formation"],
    ),
    "asteroids": OnlineGameInfo(
        title="Asteroids",
        description="A 1979 space combat arcade game where a spaceship navigates hazardous asteroid fields to reach safe space warp sectors.",
        year="1979",
        has_maze=False,
        has_collectibles=False,
        has_hazards=True,
        has_pushables=False,
        has_keys_doors=False,
        has_exit=True,
        archetype="dodger",
        page_url="https://en.wikipedia.org/wiki/Asteroids_(video_game)",
        keywords=["asteroids", "space", "dodge", "warp"],
    ),
    "lode runner": OnlineGameInfo(
        title="Lode Runner",
        description="A 1983 puzzle-platformer video game where the player collects gold chests while avoiding enemy guards and climbing ladders.",
        year="1983",
        has_maze=True,
        has_collectibles=True,
        has_hazards=True,
        has_pushables=False,
        has_keys_doors=False,
        has_exit=True,
        archetype="collector",
        page_url="https://en.wikipedia.org/wiki/Lode_Runner",
        keywords=["gold", "dig", "guards", "ladders"],
    ),
    "minesweeper": OnlineGameInfo(
        title="Minesweeper",
        description="A classic logic puzzle video game where the player clears a grid containing hidden mines or bombs without detonating any.",
        year="1989",
        has_maze=True,
        has_collectibles=True,
        has_hazards=True,
        has_pushables=False,
        has_keys_doors=False,
        has_exit=False,
        archetype="collector",
        page_url="https://en.wikipedia.org/wiki/Minesweeper_(video_game)",
        keywords=["mines", "clues", "grid", "clear"],
    ),
    "castle adventure": OnlineGameInfo(
        title="Castle Adventure",
        description="A 1984 MS-DOS adventure crawl where the player explores rooms, finds keys to unlock doors, and escapes the castle.",
        year="1984",
        has_maze=True,
        has_collectibles=True,
        has_hazards=True,
        has_pushables=False,
        has_keys_doors=True,
        has_exit=True,
        archetype="dungeon",
        page_url="https://en.wikipedia.org/wiki/Castle_Adventure",
        keywords=["castle", "keys", "doors", "rooms"],
    ),
}


def analyze_mechanics_from_text(title: str, text: str) -> OnlineGameInfo:
    """Extract game mechanics and identify game archetype from text descriptions."""
    lower = (title + " " + text).lower()

    # Extract year if present
    year_match = re.search(r"\b(19\d\d|20\d\d)\b", text)
    year = year_match.group(1) if year_match else None

    # Detect mechanics using word boundaries to prevent substring collisions (e.g. 'gate' in 'navigates')
    def has_any(words: list[str]) -> bool:
        return any(re.search(rf"\b{re.escape(w)}s?\b", lower) for w in words)

    has_maze = has_any(["maze", "labyrinth", "corridor", "grid", "wall", "path"])
    has_collectibles = has_any(["pellet", "dot", "coin", "gem", "fruit", "food", "item", "treasure", "collect", "eat"])
    has_hazards = has_any(["ghost", "enemy", "hazard", "monster", "trap", "avoid", "dodge", "traffic", "car", "danger"])
    has_pushables = has_any(["push", "box", "crate", "block", "boulder", "rock", "slide"])
    has_keys_doors = has_any(["key", "door", "lock", "gate", "dungeon", "chamber"])
    has_exit = has_any(["exit", "goal", "finish", "safe", "reach", "destination", "escape"])

    # Determine best matching archetype
    if has_pushables:
        archetype = "sokoban"
    elif has_keys_doors:
        archetype = "dungeon"
    elif has_collectibles:
        archetype = "collector"
    elif has_hazards and not has_collectibles:
        archetype = "dodger"
    else:
        archetype = "maze"

    keywords = [w for w in ["maze", "push", "coin", "key", "door", "hazard", "exit"] if w in lower]

    return OnlineGameInfo(
        title=title,
        description=text[:400],
        year=year,
        has_maze=has_maze,
        has_collectibles=has_collectibles,
        has_hazards=has_hazards,
        has_pushables=has_pushables,
        has_keys_doors=has_keys_doors,
        has_exit=has_exit,
        archetype=archetype,
        keywords=keywords,
    )


class OnlineGameSearcher:
    """Searches online for retro, arcade, and puzzle video games and extracts their design."""

    def __init__(self, timeout: int = 6) -> None:
        self.timeout = timeout

    def search_online_games(self, query: str, limit: int = 3) -> list[OnlineGameInfo]:
        """Search Wikipedia API for games matching the query and extract mechanics."""
        # Check curated cache first if query matches a known classic title
        normalized_q = query.lower().strip()
        for key, game in CURATED_CLASSIC_GAMES.items():
            if key in normalized_q or normalized_q in key:
                return [game]

        params = {
            "action": "query",
            "format": "json",
            "generator": "search",
            "gsrsearch": f"{query} video game",
            "gsrlimit": max(limit * 2, 6),
            "prop": "extracts|info",
            "inprop": "url",
            "exintro": "1",
            "explaintext": "1",
            "exsentences": "3",
        }
        url = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})

        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.load(resp)
        except Exception:
            return self._fallback_search(query, limit)

        pages = data.get("query", {}).get("pages", {})
        results: list[OnlineGameInfo] = []

        for page in sorted(pages.values(), key=lambda p: p.get("index", 0)):
            title = page.get("title", "")
            extract = page.get("extract", "").strip()
            # Exclude disambiguation or list of games
            if not title or "disambiguation" in extract.lower() or title.startswith("List of"):
                continue
            if len(extract) < 30:
                continue

            info = analyze_mechanics_from_text(title, extract)
            info.page_url = page.get("fullurl") or f"https://en.wikipedia.org/wiki/{urllib.parse.quote(title)}"
            results.append(info)
            if len(results) >= limit:
                break

        if not results:
            return self._fallback_search(query, limit)
        return results

    def _fallback_search(self, query: str, limit: int) -> list[OnlineGameInfo]:
        """Offline fallback using curated classic video games."""
        q = query.lower()
        matches = [g for name, g in CURATED_CLASSIC_GAMES.items() if q in name or q in g.description.lower()]
        if not matches:
            matches = list(CURATED_CLASSIC_GAMES.values())
        return matches[:limit]

    def search_retro_game(self, query: str) -> OnlineGameInfo | None:
        """Search online for a single retro game and return its extracted mechanics."""
        games = self.search_online_games(query, limit=1)
        return games[0] if games else None


