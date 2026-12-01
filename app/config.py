import os
import pathlib

APP_DIR = pathlib.Path(
    os.environ.get("LOCUTOR_HOME")
    or (pathlib.Path(os.environ.get("LOCALAPPDATA", pathlib.Path.home())) / "locutor")
)
DB_PATH = APP_DIR / "locutor.db"
MODEL_DIR = APP_DIR / "models"
TMP_DIR = APP_DIR / "tmp"
DEFAULT_OUTPUT_DIR = APP_DIR / "exports"

DEFAULTS = {
    "model": "auto",
    "threads": str(max(1, (os.cpu_count() or 2) - 1)),
    "language": "auto",
    "output_dir": str(DEFAULT_OUTPUT_DIR),
    "delete_audio": "0",
    "refine": "0",
}


def ensure_dirs() -> None:
    for path in (APP_DIR, MODEL_DIR, TMP_DIR, DEFAULT_OUTPUT_DIR):
        path.mkdir(parents=True, exist_ok=True)
