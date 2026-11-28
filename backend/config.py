"""代码目录和部署数据目录。"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"
STORAGE_DIR = Path(os.environ.get("LUX_STORAGE_DIR") or BASE_DIR / "storage")
DATA_FILE = str(STORAGE_DIR / "data.json")
UPLOAD_DIR = Path(os.environ.get("LUX_UPLOAD_DIR") or STORAGE_DIR / "uploads")
STORAGE_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
