# projects/game_player/play.py
"""Standalone CLI Terminal Runner for Interactive Playable Retro Games with Control Legend."""
from __future__ import annotations

import argparse
import sys
import os
from projects.game_player.interactive import PlayableSession, ACTION_KEY_MAP
from projects.game_builder.reference_game import REFERENCE_GAMES_CATALOG


def clear_screen() -> None:
    """Clear terminal screen cross-platform."""
    if os.name == "nt":
        os.system("cls")
    else:
        sys.stdout.write("\033[2J\033[H")
        sys.stdout.flush()


def run_terminal_game(game_name: str = "pac-man", mode: str = "made", moves: list[str] | None = None,
                      state_dir: str = "") -> PlayableSession:
    """Run interactive terminal play session for a game with full control legend display."""
    # Intention: a person playing at the terminal keeps their game in WARP2's
    # own state folder, named in full rather than found from wherever the
    # terminal happens to be.
    from pathlib import Path
    state = state_dir or str(Path(__file__).resolve().parents[2] / "state")
    session = PlayableSession.from_name_or_canonical(game_name, mode=mode, state_dir=state)
    
    # If pre-specified moves are provided (e.g. for testing or automation)
    if moves is not None:
        for m in moves:
            if m.lower() in ("r", "reset"):
                session.reset()
            elif m.lower() in ("p", "eye"):
                session.eye_step()
            else:
                session.apply_action(m)
        return session

    is_interactive = sys.stdin.isatty()

    while True:
        try:
            if is_interactive:
                clear_screen()
            print(session.render_full_display())

            if session.won:
                print("\n[SUCCESS] Level Complete! You won!")
                break
            if session.terminated:
                print("\n[GAME OVER] The game has terminated. Press 'r' to restart or 'q' to quit.")

            prompt_str = "\nEnter move [W/A/S/D, Space=wait, R=restart, P=eye, Q=quit] > "
            try:
                cmd = input(prompt_str).strip()
            except (EOFError, KeyboardInterrupt):
                print("\nExiting play mode.")
                break

            if not cmd:
                continue

            clean_cmd = cmd.lower()
            if clean_cmd in ("q", "quit", "exit", "esc"):
                print("Exited play mode.")
                break
            elif clean_cmd in ("r", "restart", "reset"):
                session.reset()
            elif clean_cmd in ("p", "eye", "auto"):
                session.eye_step()
            else:
                # Handle single key or multiple keys chained
                for char in clean_cmd:
                    session.apply_action(char)
                    if session.won or session.terminated:
                        break

        except Exception as exc:
            print(f"Error during gameplay: {exc}")
            break

    return session


def main() -> None:
    parser = argparse.ArgumentParser(description="Play retro games interactively in the terminal with control legend.")
    parser.add_argument("game", nargs="?", default="pac-man", help="Name of game (e.g. pac-man, frogger, sokoban)")
    parser.add_argument("--mode", choices=["made", "original"], default="original", help="Play made game or canonical original")
    parser.add_argument("--moves", nargs="*", help="List of moves to execute sequentially without interactive prompt")
    args = parser.parse_args()

    # Reconfigure stdout for safe unicode output on Windows if needed
    if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf8"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass

    run_terminal_game(game_name=args.game, mode=args.mode, moves=args.moves)


if __name__ == "__main__":
    main()
