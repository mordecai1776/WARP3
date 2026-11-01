import sys
from pathlib import Path

SPOT_DIR = Path(__file__).resolve().parent.parent
if str(SPOT_DIR) not in sys.path:
    sys.path.insert(0, str(SPOT_DIR))
