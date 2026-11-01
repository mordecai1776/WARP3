import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent.parent.parent
if str(root) not in sys.path:
    sys.path.insert(0, str(root))

gb = root / "projects" / "game_builder"
if str(gb) not in sys.path:
    sys.path.insert(0, str(gb))
