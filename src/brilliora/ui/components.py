from __future__ import annotations

from dataclasses import dataclass

import pygame

from ..core.helpers import clamp, ease_in_out_sine, lerp, rgb_to_rgba


@dataclass(slots=True)
class Button:
    rect: pygame.Rect
    text: str
    variant: str = "primary"
    enabled: bool = True
    hovered: bool = False
    selected: bool = False
    pulse: float = 0.0

    def update(self, dt: float, mouse_pos: tuple[int, int]) -> None:
        self.hovered = self.enabled and self.rect.collidepoint(mouse_pos)
        target = 1.0 if self.hovered or self.selected else 0.0
        self.pulse = lerp(self.pulse, target, clamp(dt * 10.0, 0.0, 1.0))

    def handle_event(self, event: pygame.event.Event, mouse_pos: tuple[int, int]) -> bool:
        if not self.enabled:
            return False
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and self.rect.collidepoint(mouse_pos):
            return True
        return False

    def draw(self, surface: pygame.Surface, assets, theme, mouse_time: float = 0.0) -> None:
        base_fill = theme.accent if self.variant == "primary" else theme.panel_fill
        edge = theme.panel_edge if self.variant == "primary" else theme.accent
        if self.variant == "ghost":
            base_fill = tuple(int(component * 0.42) for component in theme.panel_fill)
        if not self.enabled:
            base_fill = tuple(int(component * 0.45) for component in base_fill)
            edge = tuple(int(component * 0.4) for component in edge)
        fill = tuple(
            int(lerp(base_fill[index], min(255, base_fill[index] + 34), self.pulse))
            for index in range(3)
        )
        shadow_rect = self.rect.move(0, 7)
        pygame.draw.rect(surface, rgb_to_rgba((0, 0, 0), 85), shadow_rect, border_radius=26)
        pygame.draw.rect(surface, fill, self.rect, border_radius=26)
        pygame.draw.rect(surface, edge, self.rect, width=2, border_radius=26)
        shimmer = pygame.Surface(self.rect.size, pygame.SRCALPHA)
        pygame.draw.ellipse(shimmer, (255, 255, 255, int(34 + 28 * self.pulse)), shimmer.get_rect().inflate(-14, -self.rect.height // 2))
        surface.blit(shimmer, self.rect.topleft)
        font = assets.font(28, "bold")
        text_surface = font.render(self.text, True, (255, 255, 255) if self.variant == "primary" else theme.panel_edge)
        text_rect = text_surface.get_rect(center=self.rect.center)
        surface.blit(text_surface, text_rect)


def draw_panel(surface: pygame.Surface, rect: pygame.Rect, theme, alpha: int = 220, title: str | None = None, assets=None) -> None:
    panel = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(panel, (*theme.panel_fill, alpha), panel.get_rect(), border_radius=30)
    pygame.draw.rect(panel, (*theme.panel_edge, min(255, alpha + 18)), panel.get_rect(), width=2, border_radius=30)
    pygame.draw.rect(panel, (*theme.accent_soft, 36), panel.get_rect().inflate(-10, -10), border_radius=24)
    if assets:
        texture = assets.ui_texture()
        if texture is not None:
            scaled = pygame.transform.smoothscale(texture, rect.size)
            scaled.set_alpha(min(190, alpha))
            panel.blit(scaled, (0, 0), special_flags=pygame.BLEND_ALPHA_SDL2)
    surface.blit(panel, rect.topleft)
    if title and assets:
        title_surface = assets.font(30, "bold").render(title, True, theme.panel_edge)
        surface.blit(title_surface, (rect.x + 24, rect.y + 18))


def draw_badge(surface: pygame.Surface, rect: pygame.Rect, text: str, color: tuple[int, int, int], assets) -> None:
    badge = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(badge, (*color, 222), badge.get_rect(), border_radius=18)
    pygame.draw.rect(badge, (255, 255, 255, 70), badge.get_rect(), width=2, border_radius=18)
    surface.blit(badge, rect.topleft)
    text_surface = assets.font(20, "bold").render(text, True, (18, 20, 30))
    surface.blit(text_surface, text_surface.get_rect(center=rect.center))


def draw_progress_bar(
    surface: pygame.Surface,
    rect: pygame.Rect,
    progress: float,
    theme,
    label: str,
    assets,
    value_text: str | None = None,
) -> None:
    progress = clamp(progress, 0.0, 1.0)
    pygame.draw.rect(surface, (*theme.panel_fill, 255), rect, border_radius=20)
    pygame.draw.rect(surface, (*theme.panel_edge, 220), rect, width=2, border_radius=20)
    inner_rect = rect.inflate(-6, -6)
    fill_rect = pygame.Rect(inner_rect.x, inner_rect.y, max(8, int(inner_rect.width * progress)), inner_rect.height)
    pygame.draw.rect(surface, theme.accent, fill_rect, border_radius=18)
    label_surface = assets.font(20, "semibold").render(label, True, theme.panel_edge)
    surface.blit(label_surface, (rect.x + 14, rect.y - 28))
    if value_text:
        value_surface = assets.font(18, "bold").render(value_text, True, theme.panel_edge)
        surface.blit(value_surface, value_surface.get_rect(midright=(rect.right - 8, rect.y - 16)))


def draw_star(surface: pygame.Surface, center: tuple[int, int], radius: int, color: tuple[int, int, int]) -> None:
    cx, cy = center
    points: list[tuple[float, float]] = []
    for index in range(10):
        angle = -90 + index * 36
        length = radius if index % 2 == 0 else radius * 0.45
        vector = pygame.Vector2(0, -length).rotate(angle)
        points.append((cx + vector.x, cy + vector.y))
    pygame.draw.polygon(surface, color, points)
    pygame.draw.polygon(surface, (255, 255, 255), points, 2)
