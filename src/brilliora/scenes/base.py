from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pygame


@dataclass(slots=True)
class SceneResult:
    next_scene: str | None = None
    payload: dict[str, Any] | None = None
    quit_requested: bool = False


class Scene:
    name = "scene"

    def __init__(self, app) -> None:
        self.app = app
        self.result = SceneResult()

    def on_enter(self, payload: dict[str, Any] | None = None) -> None:
        self.result = SceneResult()

    def handle_event(self, event: pygame.event.Event) -> SceneResult | None:
        return None

    def update(self, dt: float) -> SceneResult | None:
        return None

    def render(self, surface: pygame.Surface) -> None:
        raise NotImplementedError
