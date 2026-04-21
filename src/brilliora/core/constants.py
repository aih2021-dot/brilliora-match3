from __future__ import annotations

import sys
from pathlib import Path

APP_NAME = "Brilliora"
APP_NAME_RU = "Бриллиора"
APP_VERSION = "1.0.0"

VIRTUAL_WIDTH = 1600
VIRTUAL_HEIGHT = 900
FPS = 60

BOARD_WIDTH = 8
BOARD_HEIGHT = 8
CELL_SIZE = 88
GRID_PADDING = 6
BOARD_LEFT = 490
BOARD_TOP = 144

DEFAULT_RESOLUTION = (1600, 900)
SUPPORTED_LANGUAGES = ("en", "ru", "tr")
THEME_KEYS = ("fantasy", "candy", "gems", "modern")

def _discover_root() -> Path:
    if getattr(sys, "frozen", False):
        executable_dir = Path(sys.executable).resolve().parent
        if (executable_dir / "Assets").exists() or (executable_dir / "Config").exists():
            return executable_dir
        if hasattr(sys, "_MEIPASS"):
            return Path(sys._MEIPASS)
    return Path(__file__).resolve().parents[3]


ROOT_DIR = _discover_root()
ASSETS_DIR = ROOT_DIR / "Assets"
CONFIG_DIR = ROOT_DIR / "Config"
BUILD_DIR = ROOT_DIR / "Build"

SAVE_NAMESPACE = "Brilliora"
SETTINGS_FILE = "settings.json"
PROFILE_FILE = "profile.json"

TILE_COLORS = (
    (255, 118, 167),
    (104, 211, 255),
    (255, 227, 107),
    (141, 255, 186),
    (191, 151, 255),
    (255, 154, 92),
    (225, 240, 255),
)
