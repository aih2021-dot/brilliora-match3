from __future__ import annotations

import math
from dataclasses import dataclass

import pygame

from ..core.constants import VIRTUAL_HEIGHT, VIRTUAL_WIDTH
from ..scenes.base import Scene, SceneResult
from ..ui.components import Button, draw_badge, draw_panel, draw_progress_bar, draw_star


@dataclass(slots=True)
class NamedButton:
    key: str
    button: Button


class MenuScene(Scene):
    name = "menu"

    def __init__(self, app) -> None:
        super().__init__(app)
        self.panel = "home"
        self.buttons: list[NamedButton] = []
        self.time = 0.0

    def on_enter(self, payload: dict | None = None) -> None:
        super().on_enter(payload)
        self.panel = payload.get("panel", "home") if payload else "home"
        self.buttons = []

    def handle_event(self, event: pygame.event.Event) -> SceneResult | None:
        mouse_pos = self.app.mouse_virtual
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE and self.panel != "home":
            self.panel = "home"
            self.app.audio.play("button", self.app.settings.sound_enabled)
            return None
        if event.type not in (pygame.MOUSEBUTTONDOWN, pygame.KEYDOWN):
            return None
        for item in self.buttons:
            if item.button.handle_event(event, mouse_pos):
                self.app.audio.play("button", self.app.settings.sound_enabled)
                return self._on_button(item.key)
        return None

    def update(self, dt: float) -> SceneResult | None:
        self.time += dt
        self._build_buttons()
        for item in self.buttons:
            item.button.update(dt, self.app.mouse_virtual)
        return None

    def render(self, surface: pygame.Surface) -> None:
        assets = self.app.assets
        localizer = self.app.localizer
        theme = assets.theme()

        surface.blit(assets.background((VIRTUAL_WIDTH, VIRTUAL_HEIGHT)), (0, 0))
        overlay = pygame.Surface((VIRTUAL_WIDTH, VIRTUAL_HEIGHT), pygame.SRCALPHA)
        pygame.draw.rect(overlay, (6, 8, 14, 120), overlay.get_rect())
        surface.blit(overlay, (0, 0))

        self._draw_hero(surface)
        if self.panel == "home":
            self._draw_home(surface)
        elif self.panel == "settings":
            self._draw_settings(surface)
        elif self.panel == "leaderboard":
            self._draw_leaderboard(surface)

        for item in self.buttons:
            item.button.draw(surface, assets, theme)

        footer = localizer.tr("app.subtitle")
        footer_surface = assets.font(22, "semibold").render(footer, True, theme.panel_edge)
        surface.blit(footer_surface, (60, VIRTUAL_HEIGHT - 54))

    def _on_button(self, key: str) -> SceneResult | None:
        if key == "play":
            return SceneResult(next_scene="level_select")
        if key == "settings":
            self.panel = "settings"
            return None
        if key == "leaderboard":
            self.panel = "leaderboard"
            return None
        if key == "quit":
            return SceneResult(quit_requested=True)
        if key == "back":
            self.panel = "home"
            return None
        if key.startswith("theme:"):
            self.app.settings.theme = key.split(":", 1)[1]
            self.app.apply_settings()
            self.app.save_settings()
            return None
        if key.startswith("language:"):
            self.app.settings.language = key.split(":", 1)[1]
            self.app.apply_settings()
            self.app.save_settings()
            return None
        if key == "toggle_sound":
            self.app.settings.sound_enabled = not self.app.settings.sound_enabled
            self.app.apply_settings()
            self.app.save_settings()
            return None
        if key == "toggle_music":
            self.app.settings.music_enabled = not self.app.settings.music_enabled
            self.app.apply_settings()
            self.app.save_settings()
            return None
        if key == "toggle_fullscreen":
            self.app.settings.fullscreen = not self.app.settings.fullscreen
            self.app.apply_settings()
            self.app.save_settings()
            return None
        if key == "toggle_motion":
            self.app.settings.reduced_motion = not self.app.settings.reduced_motion
            self.app.save_settings()
            return None
        return None

    def _build_buttons(self) -> None:
        localizer = self.app.localizer
        self.buttons = []
        if self.panel == "home":
            labels = [
                ("play", localizer.tr("menu.play"), "primary"),
                ("settings", localizer.tr("menu.settings"), "secondary"),
                ("leaderboard", localizer.tr("menu.leaderboard"), "secondary"),
                ("quit", localizer.tr("menu.quit"), "ghost"),
            ]
            for index, (key, label, variant) in enumerate(labels):
                rect = pygame.Rect(86, 332 + index * 86, 300, 64)
                self.buttons.append(NamedButton(key, Button(rect, label, variant=variant)))
        elif self.panel == "settings":
            self.buttons.append(NamedButton("back", Button(pygame.Rect(86, 780, 220, 58), localizer.tr("menu.back"), variant="ghost")))
            theme_y = 248
            for index, theme_key in enumerate(self.app.themes):
                rect = pygame.Rect(650 + (index % 2) * 260, theme_y + (index // 2) * 76, 220, 58)
                button = Button(rect, localizer.tr(self.app.themes[theme_key].label_key), variant="secondary", selected=self.app.settings.theme == theme_key)
                self.buttons.append(NamedButton(f"theme:{theme_key}", button))
            language_options = [
                ("system", localizer.tr("menu.system_default")),
                ("en", localizer.tr("language.en")),
                ("ru", localizer.tr("language.ru")),
                ("tr", localizer.tr("language.tr")),
            ]
            for index, (value, label) in enumerate(language_options):
                rect = pygame.Rect(650 + (index % 2) * 260, 480 + (index // 2) * 76, 220, 58)
                button = Button(rect, label, variant="secondary", selected=self.app.settings.language == value)
                self.buttons.append(NamedButton(f"language:{value}", button))
            toggles = [
                ("toggle_sound", localizer.tr("menu.sound"), self.app.settings.sound_enabled),
                ("toggle_music", localizer.tr("menu.music"), self.app.settings.music_enabled),
                ("toggle_fullscreen", localizer.tr("menu.fullscreen"), self.app.settings.fullscreen),
                ("toggle_motion", localizer.tr("settings.motion"), self.app.settings.reduced_motion),
            ]
            for index, (key, label, selected) in enumerate(toggles):
                rect = pygame.Rect(1140, 248 + index * 88, 270, 58)
                button = Button(rect, label, variant="secondary", selected=selected)
                self.buttons.append(NamedButton(key, button))
        elif self.panel == "leaderboard":
            self.buttons.append(NamedButton("back", Button(pygame.Rect(86, 780, 220, 58), localizer.tr("menu.back"), variant="ghost")))

    def _draw_hero(self, surface: pygame.Surface) -> None:
        assets = self.app.assets
        localizer = self.app.localizer
        theme = assets.theme()
        title = localizer.tr("app.title")
        title_font = assets.font(76, "bold")
        subtitle_font = assets.font(24, "semibold")
        title_surface = title_font.render(title, True, theme.panel_edge)
        subtitle_surface = subtitle_font.render(localizer.tr("app.subtitle"), True, (245, 245, 255))
        surface.blit(title_surface, (74, 78))
        surface.blit(subtitle_surface, (80, 166))

        badge_row = [
            localizer.tr("badge.offline"),
            localizer.tr("badge.no_ads"),
            localizer.tr("badge.premium"),
        ]
        for index, badge in enumerate(badge_row):
            draw_badge(surface, pygame.Rect(80 + index * 146, 204, 126, 36), badge, theme.accent, assets)

        preview_rect = pygame.Rect(930, 76, 580, 222)
        draw_panel(surface, preview_rect, theme, title=localizer.tr("menu.theme_spotlight"), assets=assets)
        label = assets.font(34, "bold").render(localizer.tr(theme.label_key), True, theme.panel_edge)
        desc = assets.font(22, "semibold").render(localizer.tr(theme.description_key), True, (240, 245, 255))
        surface.blit(label, (preview_rect.x + 28, preview_rect.y + 64))
        surface.blit(desc, (preview_rect.x + 28, preview_rect.y + 110))
        for index in range(4):
            snapshot = self.app.make_tile_preview(index)
            tile_surface = assets.tile_surface(snapshot)
            if tile_surface:
                float_y = 16 * math.sin(self.time * 1.8 + index * 0.7)
                x = preview_rect.x + 330 + index * 58
                y = preview_rect.y + 92 + float_y
                surface.blit(tile_surface, (x, y))

    def _draw_home(self, surface: pygame.Surface) -> None:
        assets = self.app.assets
        localizer = self.app.localizer
        theme = assets.theme()
        left_panel = pygame.Rect(56, 290, 360, 460)
        right_panel = pygame.Rect(452, 320, 1088, 430)
        draw_panel(surface, left_panel, theme)
        draw_panel(surface, right_panel, theme)

        profile = self.app.profile
        unlocked = profile.unlocked_level
        best_score = max(profile.best_scores.values(), default=0)
        stars = sum(profile.best_stars.values())
        stats = [
            (localizer.tr("menu.levels"), f"{min(unlocked, len(self.app.levels))}/{len(self.app.levels)}"),
            (localizer.tr("menu.best_score"), f"{best_score:,}"),
            (localizer.tr("menu.stars"), f"{stars}"),
        ]
        for index, (label, value) in enumerate(stats):
            card = pygame.Rect(right_panel.x + 34 + index * 330, right_panel.y + 26, 290, 122)
            draw_panel(surface, card, theme, alpha=185)
            surface.blit(assets.font(24, "semibold").render(label, True, theme.panel_edge), (card.x + 22, card.y + 18))
            surface.blit(assets.font(42, "bold").render(value, True, (255, 255, 255)), (card.x + 22, card.y + 52))

        teaser = pygame.Rect(right_panel.x + 32, right_panel.y + 178, right_panel.width - 64, 216)
        draw_panel(surface, teaser, theme, alpha=170)
        headline = assets.font(34, "bold").render(localizer.tr("menu.profile"), True, theme.panel_edge)
        surface.blit(headline, (teaser.x + 24, teaser.y + 20))

        progress = min(1.0, max(0.02, unlocked / len(self.app.levels)))
        draw_progress_bar(
            surface,
            pygame.Rect(teaser.x + 26, teaser.y + 92, teaser.width - 52, 26),
            progress,
            theme,
            localizer.tr("menu.levels"),
            assets,
            value_text=f"{min(unlocked, len(self.app.levels))}/{len(self.app.levels)}",
        )

        best_stars = profile.best_stars
        for index in range(5):
            color = theme.accent if index < min(5, sum(best_stars.values()) // 4 + 1) else theme.panel_edge
            draw_star(surface, (teaser.x + 60 + index * 42, teaser.y + 168), 16, color)
        blurb = assets.font(22, "semibold").render(localizer.tr("menu.level_complete_desc"), True, (240, 244, 255))
        surface.blit(blurb, (teaser.x + 280, teaser.y + 154))

    def _draw_settings(self, surface: pygame.Surface) -> None:
        assets = self.app.assets
        localizer = self.app.localizer
        theme = assets.theme()
        draw_panel(surface, pygame.Rect(56, 310, 448, 430), theme, title=localizer.tr("settings.title"), assets=assets)
        draw_panel(surface, pygame.Rect(612, 198, 510, 560), theme, title=localizer.tr("menu.theme"), assets=assets)
        draw_panel(surface, pygame.Rect(1130, 198, 320, 420), theme, title=localizer.tr("settings.general"), assets=assets)

        title = assets.font(26, "semibold").render(localizer.tr("settings.theme_desc"), True, (243, 246, 255))
        lang = assets.font(26, "semibold").render(localizer.tr("settings.lang_desc"), True, (243, 246, 255))
        surface.blit(title, (88, 398))
        surface.blit(lang, (88, 490))
        current_mode = localizer.tr("menu.fullscreen") if self.app.settings.fullscreen else localizer.tr("menu.windowed")
        mode_surface = assets.font(28, "bold").render(f"{localizer.tr('menu.window_mode')}: {current_mode}", True, theme.panel_edge)
        surface.blit(mode_surface, (88, 590))

    def _draw_leaderboard(self, surface: pygame.Surface) -> None:
        assets = self.app.assets
        localizer = self.app.localizer
        theme = assets.theme()
        draw_panel(surface, pygame.Rect(56, 280, 1488, 490), theme, title=localizer.tr("leaderboard.title"), assets=assets)
        entries = self.app.profile.top_scores
        if not entries:
            empty = assets.font(26, "semibold").render(localizer.tr("leaderboard.empty"), True, theme.panel_edge)
            surface.blit(empty, (88, 360))
            return
        row_height = 62
        for index, entry in enumerate(entries[:8]):
            row = pygame.Rect(88, 344 + index * row_height, 1424, 50)
            fill = tuple(int(component * (0.7 if index % 2 else 0.5)) for component in theme.panel_fill)
            pygame.draw.rect(surface, fill, row, border_radius=18)
            if index < 3:
                draw_star(surface, (row.x + 28, row.centery), 14, theme.accent)
            name_surface = assets.font(24, "bold").render(entry.player_name, True, (255, 255, 255))
            meta_surface = assets.font(21, "semibold").render(localizer.tr("leaderboard.level", value=entry.level_id), True, theme.panel_edge)
            score_surface = assets.font(24, "bold").render(localizer.tr("leaderboard.score", value=f"{entry.score:,}"), True, theme.accent)
            theme_surface = assets.font(20, "semibold").render(localizer.tr(self.app.themes[entry.theme].label_key), True, (240, 245, 255))
            surface.blit(name_surface, (row.x + 56, row.y + 12))
            surface.blit(meta_surface, (row.x + 300, row.y + 14))
            surface.blit(theme_surface, (row.x + 530, row.y + 16))
            surface.blit(score_surface, score_surface.get_rect(midright=(row.right - 20, row.centery)))
