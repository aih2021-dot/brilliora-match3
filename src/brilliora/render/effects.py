from __future__ import annotations

import math
import random
from dataclasses import dataclass

import pygame

from ..core.helpers import clamp, ease_out_cubic, lerp


@dataclass(slots=True)
class Particle:
    position: pygame.Vector2
    velocity: pygame.Vector2
    life: float
    color: tuple[int, int, int]
    radius: float


@dataclass(slots=True)
class FloatingLabel:
    text: str
    position: pygame.Vector2
    life: float
    color: tuple[int, int, int]
    size: int


class EffectManager:
    def __init__(self) -> None:
        self.particles: list[Particle] = []
        self.labels: list[FloatingLabel] = []
        self.flash_alpha = 0.0
        self.shake_time = 0.0
        self.shake_strength = 0.0
        self.rng = random.Random(42)

    def burst(self, center: tuple[float, float], colors: list[tuple[int, int, int]], count: int = 16) -> None:
        origin = pygame.Vector2(center)
        for _ in range(count):
            angle = self.rng.uniform(0, math.tau)
            speed = self.rng.uniform(60, 220)
            velocity = pygame.Vector2(math.cos(angle), math.sin(angle)) * speed
            color = colors[self.rng.randrange(len(colors))]
            self.particles.append(
                Particle(
                    position=origin.copy(),
                    velocity=velocity,
                    life=self.rng.uniform(0.35, 0.65),
                    color=color,
                    radius=self.rng.uniform(3, 6),
                )
            )

    def label(self, text: str, position: tuple[float, float], color: tuple[int, int, int], size: int = 34) -> None:
        self.labels.append(FloatingLabel(text=text, position=pygame.Vector2(position), life=1.05, color=color, size=size))

    def flash(self, amount: float = 0.35) -> None:
        self.flash_alpha = max(self.flash_alpha, amount)

    def shake(self, duration: float = 0.18, strength: float = 10.0) -> None:
        self.shake_time = max(self.shake_time, duration)
        self.shake_strength = max(self.shake_strength, strength)

    def update(self, dt: float, reduced_motion: bool = False) -> None:
        if self.flash_alpha > 0:
            self.flash_alpha = max(0.0, self.flash_alpha - dt * 1.6)
        if self.shake_time > 0:
            self.shake_time = max(0.0, self.shake_time - dt)
        if reduced_motion:
            self.shake_time = 0.0
            self.shake_strength = 0.0

        survivors: list[Particle] = []
        for particle in self.particles:
            particle.life -= dt
            if particle.life <= 0:
                continue
            particle.position += particle.velocity * dt
            particle.velocity *= 0.92
            particle.velocity.y += 120 * dt
            survivors.append(particle)
        self.particles = survivors

        labels: list[FloatingLabel] = []
        for label in self.labels:
            label.life -= dt
            if label.life <= 0:
                continue
            label.position.y -= 26 * dt
            labels.append(label)
        self.labels = labels

    def camera_offset(self) -> tuple[int, int]:
        if self.shake_time <= 0 or self.shake_strength <= 0:
            return 0, 0
        phase = pygame.time.get_ticks() * 0.045
        strength = self.shake_strength * clamp(self.shake_time / 0.18, 0.0, 1.0)
        return int(math.sin(phase * 2.3) * strength), int(math.cos(phase * 1.7) * strength * 0.6)

    def draw(self, surface: pygame.Surface, assets) -> None:
        for particle in self.particles:
            alpha = int(255 * clamp(particle.life / 0.65, 0.0, 1.0))
            radius = max(1, int(particle.radius * clamp(particle.life * 2, 0.25, 1.0)))
            temp = pygame.Surface((radius * 4, radius * 4), pygame.SRCALPHA)
            pygame.draw.circle(temp, (*particle.color, alpha), (radius * 2, radius * 2), radius)
            surface.blit(temp, (particle.position.x - radius * 2, particle.position.y - radius * 2))

        for label in self.labels:
            alpha = int(255 * clamp(label.life / 1.05, 0.0, 1.0))
            font = assets.font(label.size, "bold")
            text_surface = font.render(label.text, True, label.color)
            text_surface.set_alpha(alpha)
            shadow = font.render(label.text, True, (8, 12, 22))
            shadow.set_alpha(int(alpha * 0.55))
            rect = text_surface.get_rect(center=(label.position.x, label.position.y))
            surface.blit(shadow, shadow.get_rect(center=(rect.centerx + 2, rect.centery + 4)))
            surface.blit(text_surface, rect)

        if self.flash_alpha > 0:
            flash = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
            eased = ease_out_cubic(self.flash_alpha)
            pygame.draw.rect(flash, (255, 255, 255, int(70 * eased)), flash.get_rect())
            surface.blit(flash, (0, 0))
