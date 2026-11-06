import sys
from pathlib import Path

VIEWER_DIR = Path(__file__).resolve().parents[1]
if str(VIEWER_DIR) not in sys.path:
    sys.path.insert(0, str(VIEWER_DIR))
