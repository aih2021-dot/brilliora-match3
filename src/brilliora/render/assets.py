from __future__ import annotations

from pathlib import Path

import pygame

from ..core.constants import ASSETS_DIR, CELL_SIZE, TILE_COLORS
from ..core.helpers import clamp, resource_root
from ..core.models import SpecialType, ThemeDefinition, TileSnapshot


class AssetManager:
    def __init__(self, themes: dict[str, ThemeDefinition]) -> None:
        self.themes = themes
        self.current_theme = next(iter(themes))
        self.root = resource_root()
        self._images: dict[str, pygame.Surface] = {}
        self._backgrounds: dict[tuple[str, tuple[int, int]], pygame.Surface] = {}
        self._fonts: dict[tuple[str, int], pygame.font.Font] = {}
        self._tile_cache: dict[tuple[str, int, str | None], pygame.Surface] = {}

    def set_theme(self, theme_key: str) -> None:
        if theme_key in self.themes:
            self.current_theme = theme_key

    def theme(self) -> ThemeDefinition:
        return self.themes[self.current_theme]

    def font(self, size: int, weight: str = "regular") -> pygame.font.Font:
        key = (weight, size)
        if key in self._fonts:
            return self._fonts[key]
        path = self._font_path(weight)
        font = pygame.font.Font(str(path), size) if path else pygame.font.SysFont("Segoe UI", size, bold=weight == "bold")
        self._fonts[key] = font
        return font

    def background(self, size: tuple[int, int]) -> pygame.Surface:
        cache_key = (self.current_theme, size)
        if cache_key in self._backgrounds:
            return self._backgrounds[cache_key]
        theme = self.theme()
        path = self.root / theme.background
        if path.exists():
            image = pygame.image.load(str(path)).convert()
            image = pygame.transform.smoothscale(image, size)
        else:
            image = self._make_fallback_background(theme, size)
        self._backgrounds[cache_key] = image
        return image

    def ui_texture(self) -> pygame.Surface | None:
        theme = self.theme()
        path = self.root / theme.ui_texture
        if not path.exists():
            return None
        key = f"ui:{self.current_theme}"
        if key not in self._images:
            self._images[key] = pygame.image.load(str(path)).convert_alpha()
        return self._images[key]

    def tile_surface(self, tile: TileSnapshot | None) -> pygame.Surface | None:
        if tile is None:
            return None
        if tile.collectible:
            return self.collectible_surface()
        special_key = tile.special
        cache_key = (self.current_theme, tile.color or 0, special_key)
        if cache_key in self._tile_cache:
            return self._tile_cache[cache_key]

        base = self._load_theme_tile(tile.color or 0).copy()
        if special_key:
            self._decorate_special(base, SpecialType(special_key))
        self._tile_cache[cache_key] = base
        return base

    def collectible_surface(self) -> pygame.Surface:
        theme = self.theme()
        path = self.root / theme.tile_dir / "collectible.png"
        key = f"collectible:{self.current_theme}"
        if key in self._images:
            return self._images[key]
        if path.exists():
            image = pygame.image.load(str(path)).convert_alpha()
            image = pygame.transform.smoothscale(image, (CELL_SIZE, CELL_SIZE))
        else:
            image = self._make_collectible_fallback(theme)
        self._images[key] = image
        return image

    def _font_path(self, weight: str) -> Path | None:
        name_map = {
            "regular": "Exo2-Regular.ttf",
            "bold": "Exo2-Bold.ttf",
            "semibold": "Exo2-SemiBold.ttf",
        }
        path = ASSETS_DIR / "fonts" / name_map.get(weight, "Exo2-Regular.ttf")
        return path if path.exists() else None

    def _load_theme_tile(self, color_index: int) -> pygame.Surface:
        key = f"tile:{self.current_theme}:{color_index}"
        if key in self._images:
            return self._images[key]
        theme = self.theme()
        path = self.root / theme.tile_dir / f"tile_{color_index}.png"
        if path.exists():
            image = pygame.image.load(str(path)).convert_alpha()
            image = pygame.transform.smoothscale(image, (CELL_SIZE, CELL_SIZE))
        else:
            image = self._make_tile_fallback(color_index, theme)
        self._images[key] = image
        return image

    def _make_tile_fallback(self, color_index: int, theme: ThemeDefinition) -> pygame.Surface:
        color = TILE_COLORS[color_index % len(TILE_COLORS)]
        surface = pygame.Surface((CELL_SIZE, CELL_SIZE), pygame.SRCALPHA)
        center = CELL_SIZE // 2
        radius = CELL_SIZE // 2 - 6
        for step in range(radius, 0, -2):
            alpha = int(80 + (step / radius) * 175)
            tint = tuple(int(component * clamp(step / radius, 0.55, 1.0)) for component in color)
            pygame.draw.circle(surface, (*tint, alpha), (center, center), step)
        pygame.draw.circle(surface, (*theme.panel_edge, 220), (center, center), radius, 4)
        pygame.draw.circle(surface, (255, 255, 255, 56), (center - 14, center - 14), radius // 2)
        return surface

    def _make_collectible_fallback(self, theme: ThemeDefinition) -> pygame.Surface:
        surface = pygame.Surface((CELL_SIZE, CELL_SIZE), pygame.SRCALPHA)
        polygon = [
            (CELL_SIZE // 2, 6),
            (CELL_SIZE - 10, CELL_SIZE // 3),
            (CELL_SIZE - 18, CELL_SIZE - 12),
            (18, CELL_SIZE - 12),
            (10, CELL_SIZE // 3),
        ]
        pygame.draw.polygon(surface, (*theme.accent, 240), polygon)
        pygame.draw.polygon(surface, (*theme.panel_edge, 255), polygon, 4)
        pygame.draw.circle(surface, (255, 255, 255, 90), (CELL_SIZE // 2, CELL_SIZE // 3), 10)
        return surface

    def _make_fallback_background(self, theme: ThemeDefinition, size: tuple[int, int]) -> pygame.Surface:
        width, height = size
        surface = pygame.Surface(size)
        for y in range(height):
            t = y / max(1, height - 1)
            top = theme.panel_fill
            bottom = theme.accent_soft
            line_color = tuple(int(top[index] + (bottom[index] - top[index]) * t) for index in range(3))
            pygame.draw.line(surface, line_color, (0, y), (width, y))
        for index, color in enumerate(theme.particle_colors):
            radius = 180 - index * 28
            center = (int(width * (0.2 + index * 0.2)), int(height * (0.24 + (index % 2) * 0.18)))
            glow = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
            pygame.draw.circle(glow, (*color, 32), (radius, radius), radius)
            pygame.draw.circle(glow, (*color, 18), (radius, radius), max(18, radius - 42))
            surface.blit(glow, (center[0] - radius, center[1] - radius), special_flags=pygame.BLEND_ALPHA_SDL2)
        return surface

    def _decorate_special(self, surface: pygame.Surface, special: SpecialType) -> None:
        badge = pygame.Surface((CELL_SIZE, CELL_SIZE), pygame.SRCALPHA)
        center = CELL_SIZE // 2
        accent = (255, 255, 255, 210)
        shadow = (8, 14, 22, 150)
        pygame.draw.circle(badge, shadow, (center, center), 20)
        pygame.draw.circle(badge, accent, (center, center), 18, 3)
        if special == SpecialType.ROW:
            pygame.draw.line(badge, accent, (18, center), (CELL_SIZE - 18, center), 6)
        elif special == SpecialType.COLUMN:
            pygame.draw.line(badge, accent, (center, 18), (center, CELL_SIZE - 18), 6)
        elif special == SpecialType.BOMB:
            pygame.draw.circle(badge, accent, (center, center), 10)
            pygame.draw.line(badge, accent, (center + 6, center - 12), (center + 16, center - 24), 4)
        elif special == SpecialType.COLOR:
            pygame.draw.circle(badge, accent, (center, center), 11)
            for angle in range(0, 360, 60):
                vector = pygame.Vector2(0, -20).rotate(angle)
                pygame.draw.line(badge, accent, (center, center), (center + vector.x, center + vector.y), 3)
        elif special == SpecialType.CROSS:
            pygame.draw.line(badge, accent, (18, center), (CELL_SIZE - 18, center), 6)
            pygame.draw.line(badge, accent, (center, 18), (center, CELL_SIZE - 18), 6)
        elif special == SpecialType.LIGHTNING:
            points = [(center - 8, 16), (center + 4, 16), (center - 2, center - 2), (center + 14, center - 2), (center - 6, CELL_SIZE - 16), (center + 2, center + 6)]
            pygame.draw.lines(badge, accent, False, points, 5)
        surface.blit(badge, (0, 0))
