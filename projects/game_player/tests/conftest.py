import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent.parent.parent
if str(root) not in sys.path:
    sys.path.insert(0, str(root))

gp = root / "projects" / "game_player"
if str(gp) not in sys.path:
    sys.path.insert(0, str(gp))

gb = root / "projects" / "game_builder"
if str(gb) not in sys.path:
    sys.path.insert(0, str(gb))
