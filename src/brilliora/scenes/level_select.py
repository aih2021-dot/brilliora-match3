from __future__ import annotations

import pygame

from ..core.models import ObjectiveType
from ..scenes.base import Scene, SceneResult
from ..ui.components import Button, draw_panel, draw_progress_bar, draw_star


class LevelSelectScene(Scene):
    name = "level_select"

    def __init__(self, app) -> None:
        super().__init__(app)
        self.selected_level_id = 1
        self.buttons: list[tuple[str, Button]] = []

    def on_enter(self, payload: dict | None = None) -> None:
        super().on_enter(payload)
        target = payload.get("level_id") if payload else None
        unlocked = min(self.app.profile.unlocked_level, len(self.app.levels))
        self.selected_level_id = target if target else min(unlocked, max(1, self.selected_level_id))
        self._build_buttons()

    def handle_event(self, event: pygame.event.Event) -> SceneResult | None:
        mouse_pos = self.app.mouse_virtual
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            return SceneResult(next_scene="menu")
        if event.type != pygame.MOUSEBUTTONDOWN:
            return None
        for key, button in self.buttons:
            if button.handle_event(event, mouse_pos):
                self.app.audio.play("button", self.app.settings.sound_enabled)
                if key == "back":
                    return SceneResult(next_scene="menu")
                if key == "start":
                    return SceneResult(next_scene="gameplay", payload={"level_id": self.selected_level_id})
                if key.startswith("level:"):
                    level_id = int(key.split(":", 1)[1])
                    if level_id <= self.app.profile.unlocked_level:
                        self.selected_level_id = level_id
                        self._build_buttons()
                return None
        return None

    def update(self, dt: float) -> SceneResult | None:
        self._build_buttons()
        for _, button in self.buttons:
            button.update(dt, self.app.mouse_virtual)
        return None

    def render(self, surface: pygame.Surface) -> None:
        assets = self.app.assets
        theme = assets.theme()
        localizer = self.app.localizer
        surface.blit(assets.background(surface.get_size()), (0, 0))
        veil = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        pygame.draw.rect(veil, (8, 10, 16, 138), veil.get_rect())
        surface.blit(veil, (0, 0))

        header = assets.font(56, "bold").render(localizer.tr("menu.levels"), True, theme.panel_edge)
        surface.blit(header, (64, 52))
        subtitle = assets.font(22, "semibold").render(localizer.tr("app.subtitle"), True, (240, 245, 255))
        surface.blit(subtitle, (68, 118))

        grid_rect = pygame.Rect(56, 170, 950, 650)
        info_rect = pygame.Rect(1040, 170, 504, 650)
        draw_panel(surface, grid_rect, theme)
        draw_panel(surface, info_rect, theme)

        self._draw_level_grid(surface, grid_rect)
        self._draw_level_info(surface, info_rect)
        for key, button in self.buttons:
            if key.startswith("level:"):
                continue
            button.draw(surface, assets, theme)

    def _build_buttons(self) -> None:
        localizer = self.app.localizer
        self.buttons = [
            ("back", Button(pygame.Rect(66, 752, 220, 58), localizer.tr("menu.back"), variant="ghost")),
            ("start", Button(pygame.Rect(1280, 748, 220, 58), localizer.tr("menu.start_level"), variant="primary")),
        ]
        for index, level in enumerate(self.app.levels):
            row = index // 4
            col = index % 4
            rect = pygame.Rect(90 + col * 220, 218 + row * 168, 190, 138)
            selected = level.level_id == self.selected_level_id
            enabled = level.level_id <= self.app.profile.unlocked_level
            label = str(level.level_id)
            button = Button(rect, label, variant="secondary", enabled=enabled, selected=selected)
            self.buttons.append((f"level:{level.level_id}", button))

    def _draw_level_grid(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        assets = self.app.assets
        theme = assets.theme()
        localizer = self.app.localizer
        unlocked = self.app.profile.unlocked_level
        for key, button in self.buttons:
            if not key.startswith("level:"):
                continue
            button.draw(surface, assets, theme)
            level_id = int(key.split(":", 1)[1])
            level = self.app.levels[level_id - 1]
            title = assets.font(22, "bold").render(str(level_id), True, theme.panel_edge if button.enabled else (180, 180, 180))
            subtitle = assets.font(18, "semibold").render(localizer.tr(level.title_key), True, (255, 255, 255) if button.enabled else (165, 165, 165))
            surface.blit(title, (button.rect.x + 18, button.rect.y + 14))
            surface.blit(subtitle, (button.rect.x + 18, button.rect.y + 52))
            score = self.app.profile.best_scores.get(str(level_id), 0)
            score_surface = assets.font(16, "semibold").render(f"{score:,}", True, theme.panel_edge if button.enabled else (150, 150, 150))
            surface.blit(score_surface, (button.rect.x + 18, button.rect.bottom - 26))
            stars = self.app.profile.best_stars.get(str(level_id), 0)
            for star_index in range(3):
                color = theme.accent if star_index < stars else theme.panel_fill
                draw_star(surface, (button.rect.right - 62 + star_index * 18, button.rect.bottom - 22), 8, color)
            if level_id > unlocked:
                locked_surface = assets.font(16, "semibold").render(localizer.tr("menu.locked"), True, theme.panel_edge)
                surface.blit(locked_surface, locked_surface.get_rect(center=(button.rect.centerx, button.rect.centery + 10)))

    def _draw_level_info(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        assets = self.app.assets
        theme = assets.theme()
        localizer = self.app.localizer
        level = self.app.levels[self.selected_level_id - 1]
        title = assets.font(38, "bold").render(localizer.tr(level.title_key), True, theme.panel_edge)
        subtitle = assets.font(20, "semibold").render(localizer.tr(level.subtitle_key), True, (245, 245, 255))
        surface.blit(title, (rect.x + 26, rect.y + 28))
        surface.blit(subtitle, (rect.x + 28, rect.y + 84))

        for index in range(3):
            color = theme.accent if index < self.app.profile.best_stars.get(str(level.level_id), 0) else theme.panel_fill
            draw_star(surface, (rect.x + 50 + index * 30, rect.y + 138), 12, color)

        best_score = self.app.profile.best_scores.get(str(level.level_id), 0)
        info = assets.font(22, "bold").render(f"{localizer.tr('menu.best_score')}: {best_score:,}", True, (255, 255, 255))
        surface.blit(info, (rect.x + 28, rect.y + 172))

        moves = assets.font(24, "bold").render(f"{localizer.tr('menu.moves')}: {level.moves}", True, theme.panel_edge)
        target = assets.font(24, "bold").render(f"{localizer.tr('hud.target_score')}: {level.target_score:,}", True, theme.panel_edge)
        surface.blit(moves, (rect.x + 28, rect.y + 216))
        surface.blit(target, (rect.x + 28, rect.y + 252))

        panel = pygame.Rect(rect.x + 24, rect.y + 310, rect.width - 48, 260)
        draw_panel(surface, panel, theme, alpha=170, title=localizer.tr("menu.objectives"), assets=assets)
        progress_origin_y = panel.y + 78
        current_progress = self._level_progress(level.level_id)
        for index, objective in enumerate(level.objectives):
            label = {
                ObjectiveType.SCORE: localizer.tr("hud.target_score"),
                ObjectiveType.CLEAR_BLOCKERS: localizer.tr("hud.clear_tiles"),
                ObjectiveType.COLLECT_ITEMS: localizer.tr("hud.collect_items"),
            }[objective.kind]
            value = current_progress.get(objective.kind.value, 0)
            draw_progress_bar(
                surface,
                pygame.Rect(panel.x + 18, progress_origin_y + index * 70, panel.width - 36, 22),
                min(1.0, value / objective.target if objective.target else 0.0),
                theme,
                label,
                assets,
                value_text=f"{min(value, objective.target)}/{objective.target}",
            )

    def _level_progress(self, level_id: int) -> dict[str, int]:
        score = self.app.profile.best_scores.get(str(level_id), 0)
        level = self.app.levels[level_id - 1]
        blockers = max((objective.target for objective in level.objectives if objective.kind == ObjectiveType.CLEAR_BLOCKERS), default=0)
        items = max((objective.target for objective in level.objectives if objective.kind == ObjectiveType.COLLECT_ITEMS), default=0)
        return {
            ObjectiveType.SCORE.value: score,
            ObjectiveType.CLEAR_BLOCKERS.value: blockers if level_id < self.app.profile.unlocked_level else 0,
            ObjectiveType.COLLECT_ITEMS.value: items if level_id < self.app.profile.unlocked_level else 0,
        }
