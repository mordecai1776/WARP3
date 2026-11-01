# projects/game_player/interactive.py
"""Interactive Playable Game Session with Dynamic Control Legend and Real-Time Controls."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from projects.game_builder.generator import GameState
from projects.game_builder.rules import GameAction, RuleOutcome, UP, DOWN, LEFT, RIGHT, WAIT
from projects.game_builder.reference_game import parse_ascii_layout, REFERENCE_GAMES_CATALOG, GameReferenceLibrary
from projects.game_player.eye_observer import EyeVisualObserver
from projects.game_player.policy import PlayPolicy


ACTION_KEY_MAP: dict[str, GameAction] = {
    # Arrow keys
    "up": UP,
    "<up>": UP,
    "arrowup": UP,
    "down": DOWN,
    "<down>": DOWN,
    "arrowdown": DOWN,
    "left": LEFT,
    "<left>": LEFT,
    "arrowleft": LEFT,
    "right": RIGHT,
    "<right>": RIGHT,
    "arrowright": RIGHT,

    # WASD
    "w": UP,
    "W": UP,
    "s": DOWN,
    "S": DOWN,
    "a": LEFT,
    "A": LEFT,
    "d": RIGHT,
    "D": RIGHT,

    # Wait / Action
    "wait": WAIT,
    "space": WAIT,
    "<space>": WAIT,
    " ": WAIT,
    "return": WAIT,
    "<return>": WAIT,
    ".": WAIT,
}

SYMBOL_DEFINITIONS: dict[str, str] = {
    "@": "Player / Character",
    "#": "Solid Wall / Boundary",
    "$": "Collectible Coin / Pellet",
    "^": "Hazard / Trap (Avoid!)",
    "!": "Hazard / Trap (Avoid!)",
    "G": "Goal / Exit Portal",
    "X": "Goal / Exit Portal",
    "B": "Pushable Box (Sokoban)",
    "*": "Pushable Box (Sokoban)",
    ".": "Target Dock (Sokoban)",
    "K": "Security Key",
    "D": "Locked Door",
}


@dataclass
class MoveRecord:
    step: int
    action: str
    message: str
    reward: float
    total_score: float
    won: bool
    terminated: bool


class PlayableSession:
    """Manages an active interactive game session for human or Eye play."""

    def __init__(
        self,
        state: GameState,
        game_name: str = "Game",
        mode: str = "made",
        initial_layout: str | None = None,
    ) -> None:
        self.game_name = game_name
        self.mode = mode
        self.initial_layout = initial_layout or state.render_ascii()
        self.state = state
        self.history: list[MoveRecord] = []
        self.last_message: str = "Game ready. Use Arrow keys or WASD to move!"
        self._observer: EyeVisualObserver | None = None
        self._policy: PlayPolicy | None = None

    @classmethod
    def from_name_or_canonical(cls, game_name: str, mode: str = "made", state_dir: str = "") -> PlayableSession:
        """Construct a playable session from game name (either Eye-crafted made game or canonical original).

        Intention: `state_dir` must be said; the old default "state" was the
        caller's current folder, and tests wrote into the live state with it.
        """
        if not state_dir:
            raise ValueError("from_name_or_canonical needs a state_dir")
        clean = game_name.strip().lower()
        if mode == "original":
            ref = REFERENCE_GAMES_CATALOG.get(clean) or GameReferenceLibrary().get_reference(game_name)
            state = parse_ascii_layout(ref.canonical_layout)
            return cls(state, game_name=ref.name, mode="original", initial_layout=ref.canonical_layout)

        # Made game mode: the last snapshot kept of it, or its reference layout
        from pathlib import Path
        from projects.game_builder.reference_game import GameStorage
        v_dir = Path(state_dir) / "games" / "created"
        if v_dir.is_dir():
            slug = clean.replace(" ", "-")
            candidates = sorted(v_dir.glob(f"*{slug}*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
            if candidates:
                try:
                    loaded_state = GameStorage.load_created_game(candidates[0])
                    return cls(loaded_state, game_name=game_name, mode="made", initial_layout=loaded_state.render_ascii())
                except Exception:
                    pass

        # Intention: no snapshot is the reference layout. The template builder
        # that made one up here was archived 2026-09-18 (archive/
        # 2026-09-18_template_games/); coded games are played through
        # projects/game_player/coded_session.py.
        ref = GameReferenceLibrary().get_reference(game_name)
        fallback_state = parse_ascii_layout(ref.canonical_layout)
        return cls(fallback_state, game_name=ref.name, mode="made", initial_layout=ref.canonical_layout)

    @property
    def won(self) -> bool:
        return self.state.won

    @property
    def terminated(self) -> bool:
        return self.state.terminated

    @property
    def score(self) -> float:
        return self.state.total_score

    @property
    def steps(self) -> int:
        return self.state.step_count

    def apply_action(self, action_or_key: GameAction | str) -> RuleOutcome:
        """Apply an input move to the game state and return outcome."""
        if isinstance(action_or_key, GameAction):
            act = action_or_key
        else:
            clean_k = str(action_or_key).strip().lower()
            if clean_k in ACTION_KEY_MAP:
                act = ACTION_KEY_MAP[clean_k]
            elif clean_k.upper() in ("UP", "DOWN", "LEFT", "RIGHT", "WAIT"):
                import projects.game_builder.rules as r_mod
                act = getattr(r_mod, clean_k.upper())
            else:
                act = WAIT

        outcome = self.state.step(act)
        self.last_message = outcome.message
        self.history.append(
            MoveRecord(
                step=self.state.step_count,
                action=act.name,
                message=outcome.message,
                reward=outcome.reward,
                total_score=self.state.total_score,
                won=self.state.won,
                terminated=self.state.terminated,
            )
        )
        return outcome

    def reset(self) -> GameState:
        """Reset the game back to its initial layout."""
        self.state = parse_ascii_layout(self.initial_layout)
        self.history.clear()
        self.last_message = "Level restarted. Ready to play!"
        return self.state

    def eye_step(self) -> RuleOutcome:
        """Have the Eye observer and policy compute and apply the next optimal action."""
        if self._observer is None:
            self._observer = EyeVisualObserver()
        if self._policy is None:
            self._policy = PlayPolicy(exploration_rate=0.0)

        obs = self._observer.observe(self.state)
        action = self._policy.select_action(obs)
        outcome = self.apply_action(action)
        self.last_message = f"Eye Action [{action.name}]: {outcome.message}"
        return outcome

    def get_legend(self) -> dict[str, Any]:
        """Return structured control legend information and entity symbol meanings."""
        current_render = self.state.render_ascii()
        present_symbols = {c: SYMBOL_DEFINITIONS[c] for c in current_render if c in SYMBOL_DEFINITIONS}

        return {
            "title": "🎮 ACTIVE PLAY MODE — CONTROL LEGEND",
            "controls": [
                ("▲ / W", "Move Up"),
                ("▼ / S", "Move Down"),
                ("◀ / A", "Move Left"),
                ("▶ / D", "Move Right"),
                ("Space", "Wait / Action"),
                ("R", "Restart Level"),
                ("P", "Eye Auto-Step"),
                ("Esc / Q", "Exit Play Mode"),
            ],
            "symbols": present_symbols,
            "summary": (
                "🎮 CONTROLS: [▲/W] Up | [▼/S] Down | [◀/A] Left | [▶/D] Right | "
                "[Space] Wait | [R] Reset | [Esc] Exit"
            ),
        }

    def format_legend_text(self) -> str:
        """Format an ASCII banner displaying the control legend and active symbols."""
        border = "+" + "-" * 56 + "+"
        lines = [
            border,
            "| ACTIVE PLAY MODE -- CONTROL LEGEND                     |",
            border,
            "| Controls: [^ / W] Up     [v / S] Down                  |",
            "|           [< / A] Left   [> / D] Right                 |",
            "|           [Space] Wait   [R] Restart   [Esc] Exit Play |",
            border,
            "| Symbols in this Level:                                 |",
        ]
        legend = self.get_legend()
        for sym, desc in sorted(legend["symbols"].items()):
            lines.append(f"|   {sym}  : {desc:<46} |")
        lines.append(border)
        nl = "\n"
        return nl.join(lines)

    def render_full_display(self) -> str:
        """Render board with legend, status, score, and step counter."""
        st_tag = "WON" if self.won else ("OVER" if self.terminated else "Active")
        status_line = (
            f"Game: {self.game_name} ({self.mode.upper()}) | "
            f"Score: {self.score:.1f} | Steps: {self.steps} | "
            f"State: {st_tag}"
        )
        msg_line = f"Message: {self.last_message}"
        divider = "-" * 58
        nl = "\n"
        return f"{self.format_legend_text()}{nl}{nl}{status_line}{nl}{msg_line}{nl}{divider}{nl}{self.state.render_ascii()}"

    get_control_legend = get_legend
    apply_action_key = apply_action

