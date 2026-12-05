"""One place for every file location, so nothing depends on where a script is run from."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"          # runtime records + eval results
DIST_DIR = ROOT / "frontend" / "dist"
DATA_DIR.mkdir(exist_ok=True)
