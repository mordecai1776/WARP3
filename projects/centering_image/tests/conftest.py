import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

# Intention: the folder of projects, so the pairs that make pictures since
# 2026-09-19 (projects/behemoth_eye/pairs) are found by the tests too.
PROJECTS_DIR = PROJECT_DIR.parent
if str(PROJECTS_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECTS_DIR))
