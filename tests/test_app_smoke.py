from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from brilliora.app import BrillioraApp


class AppSmokeTests(unittest.TestCase):
    def test_menu_and_gameplay_render(self) -> None:
        app = BrillioraApp()
        app.current_scene.update(0.016)
        app.current_scene.render(app.virtual_surface)
        for resolution in ((1280, 720), (1920, 1080)):
            app.settings.fullscreen = False
            app.settings.resolution = resolution
            app.apply_settings()
            app.current_scene.update(0.016)
            app.current_scene.render(app.virtual_surface)
        app.settings.fullscreen = True
        app.apply_settings()
        app.current_scene = app.scenes["level_select"]
        app.current_scene.on_enter()
        app.current_scene.update(0.016)
        app.current_scene.render(app.virtual_surface)
        app.current_scene = app.scenes["gameplay"]
        app.current_scene.on_enter({"level_id": 1})
        app.current_scene.update(0.016)
        app.current_scene.render(app.virtual_surface)
        self.assertEqual(app.current_scene.level_id, 1)


if __name__ == "__main__":
    unittest.main()
