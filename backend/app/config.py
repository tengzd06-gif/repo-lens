from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BACKEND_DIR / "data"
DB_PATH = DATA_DIR / "repolens.db"
TMP_CLONE_DIR = DATA_DIR / "clones"

MAX_CORE_SOURCE_FILES = 200
