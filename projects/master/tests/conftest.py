import sys
from pathlib import Path

MASTER_DIR = Path(__file__).resolve().parent.parent
if str(MASTER_DIR) not in sys.path:
    sys.path.insert(0, str(MASTER_DIR))
