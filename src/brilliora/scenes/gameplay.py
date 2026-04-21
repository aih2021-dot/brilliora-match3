from __future__ import annotations

from dataclasses import dataclass

import pygame

from ..core.constants import BOARD_HEIGHT, BOARD_LEFT, BOARD_TOP, BOARD_WIDTH, CELL_SIZE
from ..core.helpers import clamp, lerp
from ..core.models import ObjectiveType, TileSnapshot
from ..engine.match3 import Match3Game
from ..render.effects import EffectManager
from ..scenes.base import Scene, SceneResult
from ..ui.components import Button, draw_panel, draw_progress_bar, draw_star


@dataclass(slots=True)
class TileSprite:
    snapshot: TileSnapshot
    grid_pos: tuple[int, int]
    position: pygame.Vector2
    target: pygame.Vector2


class GameplayScene(Scene):
    name = "gameplay"

    def __init__(self, app) -> None:
        super().__init__(app)
        self.level = None
        self.level_id = 1
        self.game: Match3Game | None = None
        self.selected: tuple[int, int] | None = None
        self.drag_origin: tuple[int, int] | None = None
        self.buttons: list[tuple[str, Button]] = []
        self.overlay = "none"
        self.state = "idle"
        self.effects = EffectManager()
        self.tile_sprites: dict[int, TileSprite] = {}
        self.pending_steps = []
        self.latest_resolution = None
        self.active_step = None
        self.step_time = 0.0
        self.step_duration = 0.18
        self.invalid_timer = 0.0
        self.invalid_pair: tuple[tuple[int, int], tuple[int, int]] | None = None
        self.hint_timer = 0.0
        self.show_hint = False
        self.result_recorded = False
        self.new_record = False
        self.unlocked_next = False
        self.board_rect = pygame.Rect(BOARD_LEFT, BOARD_TOP, BOARD_WIDTH * CELL_SIZE, BOARD_HEIGHT * CELL_SIZE)

    def on_enter(self, payload: dict | None = None) -> None:
        super().on_enter(payload)
        self.level_id = int(payload.get("level_id", 1)) if payload else 1
        self.level = self.app.levels[self.level_id - 1]
        self.game = Match3Game(self.level, seed=self.app.session_seed(self.level_id))
        self.selected = None
        self.drag_origin = None
        self.overlay = "none"
        self.state = "idle"
        self.effects = EffectManager()
        self.tile_sprites = {}
        self.pending_steps = []
        self.latest_resolution = None
        self.active_step = None
        self.step_time = 0.0
        self.invalid_timer = 0.0
        self.invalid_pair = None
        self.hint_timer = 0.0
        self.show_hint = False
        self.result_recorded = False
        self.new_record = False
        self.unlocked_next = False
        self._sync_snapshot(self.game.snapshot(), animate=False)
        self._build_buttons()

    def handle_event(self, event: pygame.event.Event) -> SceneResult | None:
        if self.game is None:
            return None
        mouse_pos = self.app.mouse_virtual
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                if self.overlay == "result":
                    return None
                self.overlay = "none" if self.overlay == "pause" else "pause"
                self._build_buttons()
                return None
            if event.key == pygame.K_F11:
                self.app.settings.fullscreen = not self.app.settings.fullscreen
                self.app.apply_settings()
                self.app.save_settings()
                return None
            if event.key == pygame.K_r and self.state == "idle" and self.overlay == "none":
                self._use_reshuffle()
                return None

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for key, button in self.buttons:
                if button.handle_event(event, mouse_pos):
                    self.app.audio.play("button", self.app.settings.sound_enabled)
                    return self._on_button(key)
            if self.overlay != "none" or self.state != "idle":
                return None
            cell = self._cell_from_pos(mouse_pos)
            if cell:
                self.drag_origin = cell
                self._handle_cell_press(cell)
                return None

        if event.type == pygame.MOUSEMOTION and event.buttons[0] and self.overlay == "none" and self.state == "idle":
            cell = self._cell_from_pos(mouse_pos)
            if self.drag_origin and cell and cell != self.drag_origin and self._are_adjacent(self.drag_origin, cell):
                self._attempt_swap(self.drag_origin, cell)
                self.drag_origin = None
                return None

        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.drag_origin = None
        return None

    def update(self, dt: float) -> SceneResult | None:
        if self.game is None:
            return None
        self.effects.update(dt, self.app.settings.reduced_motion)
        self._update_sprites(dt)
        if self.invalid_timer > 0:
            self.invalid_timer = max(0.0, self.invalid_timer - dt)
            if self.invalid_timer == 0:
                self.invalid_pair = None

        if self.state == "resolving":
            self.step_time += dt
            if self.step_time >= self.step_duration:
                if self.pending_steps:
                    self._begin_step(self.pending_steps.pop(0))
                else:
                    self.state = "idle"
                    self.active_step = None
                    self.hint_timer = 0.0
                    self.show_hint = False
                    if self.latest_resolution and (self.latest_resolution.complete or self.latest_resolution.failed):
                        self.overlay = "result"
                        if self.latest_resolution.failed:
                            self.app.audio.play("lose", self.app.settings.sound_enabled)
                        self._record_result_if_needed()
                        self._build_buttons()
        elif self.overlay == "none":
            self.hint_timer += dt
            if self.hint_timer > 5.5:
                self.show_hint = True

        self._build_buttons()
        for _, button in self.buttons:
            button.update(dt, self.app.mouse_virtual)
        return None

    def render(self, surface: pygame.Surface) -> None:
        if self.game is None:
            return
        assets = self.app.assets
        theme = assets.theme()
        localizer = self.app.localizer

        surface.blit(assets.background(surface.get_size()), (0, 0))
        tone = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        pygame.draw.rect(tone, (7, 10, 16, 96), tone.get_rect())
        surface.blit(tone, (0, 0))

        offset = self.effects.camera_offset()
        world = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        self._draw_hud(world)
        self._draw_board(world)
        world = world.copy()
        surface.blit(world, offset)
        self.effects.draw(surface, assets)

        if self.overlay == "pause":
            self._draw_pause_overlay(surface)
        elif self.overlay == "result":
            self._draw_result_overlay(surface)

        for key, button in self.buttons:
            if self.overlay == "none" and key in {"resume", "retry", "home", "next"}:
                continue
            if self.overlay != "none" and key in {"pause", "reshuffle"}:
                continue
            button.draw(surface, assets, theme)

        title = assets.font(30, "bold").render(localizer.tr(self.level.title_key), True, theme.panel_edge)
        surface.blit(title, (62, 32))

    def _on_button(self, key: str) -> SceneResult | None:
        if key == "pause":
            self.overlay = "pause"
            self._build_buttons()
            return None
        if key == "reshuffle":
            self._use_reshuffle()
            return None
        if key == "resume":
            self.overlay = "none"
            self._build_buttons()
            return None
        if key == "retry":
            return SceneResult(next_scene="gameplay", payload={"level_id": self.level_id})
        if key == "home":
            return SceneResult(next_scene="menu")
        if key == "next":
            next_level = min(len(self.app.levels), self.level_id + 1)
            return SceneResult(next_scene="gameplay", payload={"level_id": next_level})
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
        return None

    def _build_buttons(self) -> None:
        localizer = self.app.localizer
        self.buttons = [
            ("pause", Button(pygame.Rect(1332, 48, 164, 54), localizer.tr("menu.settings"), variant="ghost")),
            ("reshuffle", Button(pygame.Rect(86, 730, 244, 58), localizer.tr("menu.reshuffle"), variant="primary", enabled=self.game.reshuffle_charges > 0)),
        ]
        if self.overlay == "pause":
            base_x = 112
            self.buttons.extend(
                [
                    ("resume", Button(pygame.Rect(base_x, 742, 220, 58), localizer.tr("menu.resume"), variant="primary")),
                    ("retry", Button(pygame.Rect(base_x + 246, 742, 220, 58), localizer.tr("menu.retry"), variant="secondary")),
                    ("home", Button(pygame.Rect(base_x + 492, 742, 220, 58), localizer.tr("menu.home"), variant="ghost")),
                ]
            )
            theme_y = 318
            for index, theme_key in enumerate(self.app.themes):
                rect = pygame.Rect(828 + (index % 2) * 238, theme_y + (index // 2) * 74, 210, 56)
                self.buttons.append(
                    (
                        f"theme:{theme_key}",
                        Button(
                            rect,
                            localizer.tr(self.app.themes[theme_key].label_key),
                            variant="secondary",
                            selected=self.app.settings.theme == theme_key,
                        ),
                    )
                )
            language_options = [
                ("system", localizer.tr("menu.system_default")),
                ("en", localizer.tr("language.en")),
                ("ru", localizer.tr("language.ru")),
                ("tr", localizer.tr("language.tr")),
            ]
            for index, (value, label) in enumerate(language_options):
                rect = pygame.Rect(828 + (index % 2) * 238, 486 + (index // 2) * 74, 210, 56)
                self.buttons.append(
                    (
                        f"language:{value}",
                        Button(rect, label, variant="secondary", selected=self.app.settings.language == value),
                    )
                )
            self.buttons.extend(
                [
                    ("toggle_sound", Button(pygame.Rect(1172, 318, 220, 56), localizer.tr("menu.sound"), variant="secondary", selected=self.app.settings.sound_enabled)),
                    ("toggle_music", Button(pygame.Rect(1172, 392, 220, 56), localizer.tr("menu.music"), variant="secondary", selected=self.app.settings.music_enabled)),
                ]
            )
        elif self.overlay == "result":
            self.buttons.extend(
                [
                    ("retry", Button(pygame.Rect(548, 626, 210, 58), localizer.tr("menu.retry"), variant="secondary")),
                    ("home", Button(pygame.Rect(776, 626, 210, 58), localizer.tr("menu.home"), variant="ghost")),
                ]
            )
            if self.latest_resolution and self.latest_resolution.complete and self.level_id < len(self.app.levels):
                self.buttons.append(("next", Button(pygame.Rect(1004, 626, 210, 58), localizer.tr("menu.next_level"), variant="primary")))

    def _handle_cell_press(self, cell: tuple[int, int]) -> None:
        self.hint_timer = 0.0
        self.show_hint = False
        tile = self.game.tile_at(cell)
        if tile is None or not tile.is_swappable:
            self.selected = None
            return
        if self.selected is None:
            self.selected = cell
            return
        if cell == self.selected:
            self.selected = None
            return
        if self._are_adjacent(self.selected, cell):
            self._attempt_swap(self.selected, cell)
        else:
            self.selected = cell

    def _attempt_swap(self, first: tuple[int, int], second: tuple[int, int]) -> None:
        resolution = self.game.swap(first, second)
        self.selected = None
        self.drag_origin = None
        if not resolution.valid:
            self.invalid_pair = (first, second)
            self.invalid_timer = 0.18
            self.effects.shake(strength=6.0)
            return
        self.app.audio.play("swap", self.app.settings.sound_enabled)
        self.latest_resolution = resolution
        self.pending_steps = list(resolution.steps)
        if self.pending_steps:
            self._begin_step(self.pending_steps.pop(0))
        else:
            self.state = "idle"

    def _begin_step(self, step) -> None:
        self.active_step = step
        self.state = "resolving"
        self.step_time = 0.0
        self.step_duration = 0.16 if self.app.settings.reduced_motion else 0.3
        colors = list(self.app.assets.theme().particle_colors)
        if step.cleared:
            for position in step.cleared:
                self.effects.burst(self._cell_center(position), colors, count=10 if self.app.settings.reduced_motion else 18)
            self.app.audio.play("match", self.app.settings.sound_enabled)
        if step.activated:
            self.effects.flash(0.28)
            self.effects.shake(strength=8.0 if not self.app.settings.reduced_motion else 4.0)
            self.app.audio.play("explode", self.app.settings.sound_enabled)
        if step.score_gain:
            combo_label = self.app.localizer.tr("menu.combo", value=step.combo_index)
            self.effects.label(f"+{step.score_gain:,}", (1160, 168), self.app.assets.theme().accent, size=30)
            if step.combo_index > 1:
                self.effects.label(combo_label, (1110, 214), self.app.assets.theme().panel_edge, size=24)
                self.app.audio.play("combo", self.app.settings.sound_enabled)
        if step.message_key:
            self.effects.label(self.app.localizer.tr(step.message_key), (800, 132), self.app.assets.theme().panel_edge, size=26)
        if step.created_special:
            special_type = step.created_special["type"]
            key_map = {
                "lightning": "hud.lightning",
                "cross": "hud.cross",
                "color": "hud.color_bomb",
            }
            if special_type in key_map:
                self.effects.label(self.app.localizer.tr(key_map[special_type]), (800, 94), self.app.assets.theme().accent, size=28)
        self._sync_snapshot(step.board, animate=True)

    def _use_reshuffle(self) -> None:
        if self.state != "idle" or self.overlay != "none":
            return
        resolution = self.game.use_reshuffle()
        if not resolution.valid:
            return
        self.latest_resolution = resolution
        self.pending_steps = list(resolution.steps)
        if self.pending_steps:
            self._begin_step(self.pending_steps.pop(0))

    def _sync_snapshot(self, snapshot, animate: bool) -> None:
        current_ids: set[int] = set()
        for x in range(BOARD_WIDTH):
            for y in range(BOARD_HEIGHT):
                tile = snapshot.tiles[x][y]
                if tile is None:
                    continue
                current_ids.add(tile.tile_id)
                target = pygame.Vector2(self._tile_position((x, y)))
                if tile.tile_id in self.tile_sprites:
                    sprite = self.tile_sprites[tile.tile_id]
                    sprite.snapshot = tile
                    sprite.grid_pos = (x, y)
                    sprite.target = target
                else:
                    start = target if not animate else pygame.Vector2(target.x, BOARD_TOP - CELL_SIZE * 1.4 - y * 6)
                    self.tile_sprites[tile.tile_id] = TileSprite(tile, (x, y), start, target)

        for tile_id in list(self.tile_sprites):
            if tile_id not in current_ids:
                del self.tile_sprites[tile_id]

    def _update_sprites(self, dt: float) -> None:
        speed = 12.0 if self.app.settings.reduced_motion else 16.0
        for sprite in self.tile_sprites.values():
            sprite.position.x = lerp(sprite.position.x, sprite.target.x, clamp(dt * speed, 0.0, 1.0))
            sprite.position.y = lerp(sprite.position.y, sprite.target.y, clamp(dt * speed, 0.0, 1.0))

    def _draw_hud(self, surface: pygame.Surface) -> None:
        assets = self.app.assets
        theme = assets.theme()
        localizer = self.app.localizer
        score_panel = pygame.Rect(54, 120, 360, 590)
        side_panel = pygame.Rect(1228, 120, 316, 590)
        draw_panel(surface, score_panel, theme)
        draw_panel(surface, side_panel, theme)

        level_surface = assets.font(26, "bold").render(localizer.tr("hud.level", value=self.level_id), True, theme.panel_edge)
        score_surface = assets.font(54, "bold").render(f"{self.game.score:,}", True, (255, 255, 255))
        moves_surface = assets.font(44, "bold").render(str(self.game.remaining_moves), True, theme.accent)
        moves_label = assets.font(20, "semibold").render(localizer.tr("menu.moves"), True, theme.panel_edge)
        surface.blit(level_surface, (86, 148))
        surface.blit(score_surface, (86, 194))
        surface.blit(moves_label, (88, 270))
        surface.blit(moves_surface, (88, 298))

        for index, objective in enumerate(self.level.objectives):
            label_map = {
                ObjectiveType.SCORE: localizer.tr("hud.target_score"),
                ObjectiveType.CLEAR_BLOCKERS: localizer.tr("hud.clear_tiles"),
                ObjectiveType.COLLECT_ITEMS: localizer.tr("hud.collect_items"),
            }
            progress = self.game.objective_progress()[objective.kind.value]
            draw_progress_bar(
                surface,
                pygame.Rect(82, 390 + index * 84, 306, 22),
                min(1.0, progress / objective.target if objective.target else 0.0),
                theme,
                label_map[objective.kind],
                assets,
                value_text=f"{min(progress, objective.target)}/{objective.target}",
            )

        if self.game.reshuffle_charges > 0:
            ready = assets.font(20, "semibold").render(localizer.tr("hud.booster_ready"), True, theme.panel_edge)
            surface.blit(ready, (84, 684))

        best_score = self.app.profile.best_scores.get(str(self.level_id), 0)
        best_surface = assets.font(20, "semibold").render(f"{localizer.tr('menu.best_score')}: {best_score:,}", True, theme.panel_edge)
        surface.blit(best_surface, (1254, 158))
        theme_surface = assets.font(24, "bold").render(localizer.tr(self.app.assets.theme().label_key), True, theme.panel_edge)
        surface.blit(theme_surface, (1254, 212))
        for index in range(3):
            color = theme.accent if index < self.game.stars() else theme.panel_fill
            draw_star(surface, (1260 + index * 30, 278), 11, color)

    def _draw_board(self, surface: pygame.Surface) -> None:
        assets = self.app.assets
        theme = assets.theme()
        board_frame = self.board_rect.inflate(44, 44)
        draw_panel(surface, board_frame, theme)

        grid = pygame.Surface(self.board_rect.size, pygame.SRCALPHA)
        for x in range(BOARD_WIDTH):
            for y in range(BOARD_HEIGHT):
                rect = pygame.Rect(x * CELL_SIZE + 3, y * CELL_SIZE + 3, CELL_SIZE - 6, CELL_SIZE - 6)
                alpha = 46 + (x + y) % 2 * 10
                pygame.draw.rect(grid, (*theme.panel_fill, alpha), rect, border_radius=20)
                pygame.draw.rect(grid, (*theme.grid_glow, 42), rect, width=2, border_radius=20)
        surface.blit(grid, self.board_rect.topleft)

        for x in range(BOARD_WIDTH):
            for y in range(BOARD_HEIGHT):
                hp = self.game.blockers[x][y]
                if hp <= 0:
                    continue
                overlay = pygame.Surface((CELL_SIZE - 8, CELL_SIZE - 8), pygame.SRCALPHA)
                pygame.draw.rect(overlay, (240, 248, 255, 36 + hp * 28), overlay.get_rect(), border_radius=18)
                pygame.draw.rect(overlay, (255, 255, 255, 80 + hp * 30), overlay.get_rect(), width=2, border_radius=18)
                if hp >= 2:
                    pygame.draw.line(overlay, (255, 255, 255, 120), (12, 18), (CELL_SIZE - 20, CELL_SIZE - 22), 2)
                    pygame.draw.line(overlay, (255, 255, 255, 100), (CELL_SIZE - 18, 16), (20, CELL_SIZE - 18), 2)
                surface.blit(overlay, (BOARD_LEFT + x * CELL_SIZE + 4, BOARD_TOP + y * CELL_SIZE + 4))

        hint = self.game.hint() if self.show_hint else None
        for sprite in sorted(self.tile_sprites.values(), key=lambda item: item.position.y):
            tile_surface = assets.tile_surface(sprite.snapshot)
            if tile_surface is None:
                continue
            position = sprite.position
            tile_rect = tile_surface.get_rect(topleft=(position.x, position.y))
            selected = self.selected == sprite.grid_pos
            hinted = hint and sprite.grid_pos in hint
            if selected or hinted:
                glow = pygame.Surface((CELL_SIZE + 24, CELL_SIZE + 24), pygame.SRCALPHA)
                pulse = 0.62 + 0.38 * abs(pygame.math.Vector2(0, 1).rotate(pygame.time.get_ticks() * 0.18).x)
                pygame.draw.ellipse(glow, (*theme.accent, int(60 * pulse)), glow.get_rect())
                surface.blit(glow, (tile_rect.x - 12, tile_rect.y - 12))
            if self.invalid_pair and sprite.grid_pos in self.invalid_pair:
                jitter = int(4 * pygame.math.Vector2(1, 0).rotate(pygame.time.get_ticks() * 0.7).x)
                tile_rect.x += jitter
            surface.blit(tile_surface, tile_rect.topleft)

    def _draw_pause_overlay(self, surface: pygame.Surface) -> None:
        assets = self.app.assets
        theme = assets.theme()
        localizer = self.app.localizer
        veil = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        pygame.draw.rect(veil, (3, 4, 8, 170), veil.get_rect())
        surface.blit(veil, (0, 0))
        rect = pygame.Rect(82, 150, 1436, 670)
        draw_panel(surface, rect, theme, title=localizer.tr("pause.title"), assets=assets)
        subtitle = assets.font(22, "semibold").render(localizer.tr("pause.subtitle"), True, (245, 245, 255))
        surface.blit(subtitle, (112, 214))
        settings_title = assets.font(28, "bold").render(localizer.tr("settings.title"), True, theme.panel_edge)
        surface.blit(settings_title, (822, 256))

    def _draw_result_overlay(self, surface: pygame.Surface) -> None:
        assets = self.app.assets
        theme = assets.theme()
        localizer = self.app.localizer
        veil = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        pygame.draw.rect(veil, (4, 6, 12, 192), veil.get_rect())
        surface.blit(veil, (0, 0))
        rect = pygame.Rect(474, 170, 652, 546)
        draw_panel(surface, rect, theme)
        complete = self.latest_resolution.complete if self.latest_resolution else False
        title_key = "menu.victory" if complete else "menu.defeat"
        desc_key = "menu.level_complete_desc" if complete else "menu.level_failed_desc"
        title = assets.font(50, "bold").render(localizer.tr(title_key), True, theme.panel_edge)
        desc = assets.font(22, "semibold").render(localizer.tr(desc_key), True, (245, 245, 255))
        surface.blit(title, title.get_rect(center=(rect.centerx, rect.y + 72)))
        surface.blit(desc, desc.get_rect(center=(rect.centerx, rect.y + 126)))

        score = assets.font(54, "bold").render(f"{self.game.score:,}", True, (255, 255, 255))
        score_label = assets.font(22, "semibold").render(localizer.tr("menu.score"), True, theme.panel_edge)
        surface.blit(score_label, score_label.get_rect(center=(rect.centerx, rect.y + 192)))
        surface.blit(score, score.get_rect(center=(rect.centerx, rect.y + 244)))
        for index in range(3):
            color = theme.accent if index < self.game.stars() else theme.panel_fill
            draw_star(surface, (rect.centerx - 38 + index * 38, rect.y + 304), 16, color)

        if self.new_record:
            notice = assets.font(22, "bold").render(localizer.tr("result.new_record"), True, theme.accent)
            surface.blit(notice, notice.get_rect(center=(rect.centerx, rect.y + 354)))
        if self.unlocked_next:
            unlocked = assets.font(20, "semibold").render(localizer.tr("result.unlocked"), True, theme.panel_edge)
            surface.blit(unlocked, unlocked.get_rect(center=(rect.centerx, rect.y + 386)))

    def _record_result_if_needed(self) -> None:
        if self.result_recorded or not self.latest_resolution or not self.latest_resolution.complete:
            return
        entry = self.app.profile_repository.make_entry(self.game.score, self.level_id, self.app.settings.theme)
        self.new_record = self.app.profile.record_score(entry)
        key = str(self.level_id)
        previous_stars = self.app.profile.best_stars.get(key, 0)
        self.app.profile.best_stars[key] = max(previous_stars, self.game.stars())
        self.unlocked_next = self.level_id + 1 <= len(self.app.levels) and self.app.profile.unlocked_level > self.level_id
        self.app.save_profile()
        self.app.audio.play("win", self.app.settings.sound_enabled)
        self.result_recorded = True

    def _tile_position(self, grid_pos: tuple[int, int]) -> tuple[int, int]:
        return BOARD_LEFT + grid_pos[0] * CELL_SIZE, BOARD_TOP + grid_pos[1] * CELL_SIZE

    def _cell_center(self, grid_pos: tuple[int, int]) -> tuple[int, int]:
        x, y = self._tile_position(grid_pos)
        return x + CELL_SIZE // 2, y + CELL_SIZE // 2

    def _cell_from_pos(self, pos: tuple[int, int]) -> tuple[int, int] | None:
        if not self.board_rect.collidepoint(pos):
            return None
        gx = int((pos[0] - BOARD_LEFT) // CELL_SIZE)
        gy = int((pos[1] - BOARD_TOP) // CELL_SIZE)
        return (gx, gy) if 0 <= gx < BOARD_WIDTH and 0 <= gy < BOARD_HEIGHT else None

    def _are_adjacent(self, first: tuple[int, int], second: tuple[int, int]) -> bool:
        return abs(first[0] - second[0]) + abs(first[1] - second[1]) == 1
