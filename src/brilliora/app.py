from __future__ import annotations

import json
import random
from pathlib import Path

import pygame

from .core.constants import APP_NAME, CONFIG_DIR, DEFAULT_RESOLUTION, FPS, VIRTUAL_HEIGHT, VIRTUAL_WIDTH
from .core.helpers import clamp, resource_root
from .core.models import GameSettings, TileSnapshot
from .engine.audio import AudioManager
from .engine.content import load_levels, load_themes
from .engine.localization import Localizer
from .engine.persistence import ProfileRepository, SettingsRepository
from .render.assets import AssetManager
from .scenes.base import SceneResult
from .scenes.gameplay import GameplayScene
from .scenes.level_select import LevelSelectScene
from .scenes.menu import MenuScene


class BrillioraApp:
    def __init__(self) -> None:
        pygame.init()
        pygame.font.init()
        self.root = resource_root()
        self.random = random.Random()
        self.default_settings = self._load_default_settings()
        self.settings_repository = SettingsRepository()
        self.profile_repository = ProfileRepository()
        self.settings = self.settings_repository.load(self.default_settings)
        self.profile = self.profile_repository.load()
        self.themes = load_themes()
        self.levels = load_levels()
        self.localizer = Localizer(self.settings.language)
        self.assets = AssetManager(self.themes)
        self.audio = AudioManager()
        self.screen: pygame.Surface | None = None
        self.virtual_surface = pygame.Surface((VIRTUAL_WIDTH, VIRTUAL_HEIGHT))
        self.viewport = pygame.Rect(0, 0, VIRTUAL_WIDTH, VIRTUAL_HEIGHT)
        self.mouse_virtual = (0, 0)
        self.clock = pygame.time.Clock()
        self.running = True
        self.scene_name = "menu"
        self.pending_scene: tuple[str, dict | None] | None = None
        self.transition_alpha = 0.0
        self.transition_state = "idle"
        self.scene_seed_base = self.random.randrange(1, 999_999)

        pygame.display.set_caption(APP_NAME)
        self._set_icon()
        self.apply_settings()

        self.scenes = {
            "menu": MenuScene(self),
            "level_select": LevelSelectScene(self),
            "gameplay": GameplayScene(self),
        }
        self.current_scene = self.scenes["menu"]
        self.current_scene.on_enter()

    def _load_default_settings(self) -> GameSettings:
        raw = json.loads((CONFIG_DIR / "settings.default.json").read_text(encoding="utf-8"))
        return GameSettings(
            language=raw.get("language", "system"),
            theme=raw.get("theme", "fantasy"),
            sound_enabled=raw.get("sound_enabled", True),
            music_enabled=raw.get("music_enabled", True),
            fullscreen=raw.get("fullscreen", False),
            resolution=tuple(raw.get("resolution", DEFAULT_RESOLUTION)),
            reduced_motion=raw.get("reduced_motion", False),
        )

    def apply_settings(self) -> None:
        self.localizer.set_language(self.settings.language)
        self.assets.set_theme(self.settings.theme)
        flags = pygame.RESIZABLE | pygame.DOUBLEBUF
        if self.settings.fullscreen:
            flags |= pygame.FULLSCREEN
            self.screen = pygame.display.set_mode((0, 0), flags)
        else:
            self.screen = pygame.display.set_mode(self.settings.resolution, flags)
        self.audio.update_music(self.settings.music_enabled)
        self._update_viewport()

    def save_settings(self) -> None:
        self.settings_repository.save(self.settings)

    def save_profile(self) -> None:
        self.profile_repository.save(self.profile)

    def request_scene(self, name: str, payload: dict | None = None) -> None:
        self.pending_scene = (name, payload)
        self.transition_state = "out"

    def make_tile_preview(self, index: int) -> TileSnapshot:
        specials = [None, "cross", "lightning", "color"]
        return TileSnapshot(tile_id=10_000 + index, color=index % 6, special=specials[index % len(specials)], collectible=None)

    def session_seed(self, level_id: int) -> int:
        return self.scene_seed_base + level_id * 101

    def _set_icon(self) -> None:
        icon_paths = [
            self.root / "Assets" / "generated" / "icons" / "brilliora_icon.png",
            self.root / "Assets" / "generated" / "icons" / "brilliora_icon_256.png",
        ]
        for path in icon_paths:
            if path.exists():
                try:
                    pygame.display.set_icon(pygame.image.load(str(path)).convert_alpha())
                    return
                except pygame.error:
                    continue

    def run(self) -> None:
        while self.running:
            dt = self.clock.tick(FPS) / 1000.0
            self.mouse_virtual = self._to_virtual(pygame.mouse.get_pos())
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                elif event.type == pygame.WINDOWRESIZED:
                    self._update_viewport()
                else:
                    if self.transition_state == "idle":
                        result = self.current_scene.handle_event(event)
                        self._consume_scene_result(result)

            if self.transition_state == "idle":
                result = self.current_scene.update(dt)
                self._consume_scene_result(result)
            else:
                self._update_transition(dt)

            self.current_scene.render(self.virtual_surface)
            self._render_to_window()

        pygame.quit()

    def _consume_scene_result(self, result: SceneResult | None) -> None:
        if result is None:
            return
        if result.quit_requested:
            self.running = False
            return
        if result.next_scene:
            self.request_scene(result.next_scene, result.payload)

    def _update_transition(self, dt: float) -> None:
        speed = 820.0
        if self.transition_state == "out":
            self.transition_alpha += speed * dt
            if self.transition_alpha >= 255:
                self.transition_alpha = 255
                scene_name, payload = self.pending_scene or (self.scene_name, None)
                self.scene_name = scene_name
                self.current_scene = self.scenes[scene_name]
                self.current_scene.on_enter(payload)
                self.pending_scene = None
                self.transition_state = "in"
        elif self.transition_state == "in":
            self.transition_alpha -= speed * dt
            if self.transition_alpha <= 0:
                self.transition_alpha = 0
                self.transition_state = "idle"

    def _render_to_window(self) -> None:
        self.virtual_surface = self.virtual_surface.copy()
        if self.transition_alpha > 0:
            veil = pygame.Surface((VIRTUAL_WIDTH, VIRTUAL_HEIGHT), pygame.SRCALPHA)
            pygame.draw.rect(veil, (0, 0, 0, int(self.transition_alpha)), veil.get_rect())
            self.virtual_surface.blit(veil, (0, 0))

        if self.screen is None:
            return
        self.screen.fill((0, 0, 0))
        scaled = pygame.transform.smoothscale(self.virtual_surface, self.viewport.size)
        self.screen.blit(scaled, self.viewport.topleft)
        pygame.display.flip()

    def _update_viewport(self) -> None:
        if self.screen is None:
            return
        width, height = self.screen.get_size()
        scale = min(width / VIRTUAL_WIDTH, height / VIRTUAL_HEIGHT)
        viewport_width = int(VIRTUAL_WIDTH * scale)
        viewport_height = int(VIRTUAL_HEIGHT * scale)
        self.viewport = pygame.Rect(
            (width - viewport_width) // 2,
            (height - viewport_height) // 2,
            viewport_width,
            viewport_height,
        )

    def _to_virtual(self, position: tuple[int, int]) -> tuple[int, int]:
        if self.viewport.width == 0 or self.viewport.height == 0:
            return 0, 0
        px = clamp((position[0] - self.viewport.x) / self.viewport.width, 0.0, 1.0)
        py = clamp((position[1] - self.viewport.y) / self.viewport.height, 0.0, 1.0)
        return int(px * VIRTUAL_WIDTH), int(py * VIRTUAL_HEIGHT)


def run() -> None:
    BrillioraApp().run()
