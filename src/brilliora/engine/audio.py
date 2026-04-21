from __future__ import annotations

from pathlib import Path

import pygame

from ..core.constants import ASSETS_DIR


class AudioManager:
    def __init__(self) -> None:
        self.available = False
        self.sounds: dict[str, pygame.mixer.Sound] = {}
        self.music_path = ASSETS_DIR / "audio" / "music_loop.wav"
        try:
            pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
            self.available = True
        except pygame.error:
            self.available = False

        if self.available:
            self._load_sound("button", ASSETS_DIR / "audio" / "button.wav", 0.55)
            self._load_sound("swap", ASSETS_DIR / "audio" / "swap.wav", 0.45)
            self._load_sound("match", ASSETS_DIR / "audio" / "match.wav", 0.55)
            self._load_sound("explode", ASSETS_DIR / "audio" / "explode.wav", 0.58)
            self._load_sound("combo", ASSETS_DIR / "audio" / "combo.wav", 0.58)
            self._load_sound("win", ASSETS_DIR / "audio" / "win.wav", 0.62)
            self._load_sound("lose", ASSETS_DIR / "audio" / "lose.wav", 0.52)

    def _load_sound(self, key: str, path: Path, volume: float) -> None:
        if not path.exists():
            return
        sound = pygame.mixer.Sound(str(path))
        sound.set_volume(volume)
        self.sounds[key] = sound

    def play(self, key: str, enabled: bool = True) -> None:
        if not self.available or not enabled:
            return
        sound = self.sounds.get(key)
        if sound:
            sound.play()

    def update_music(self, enabled: bool) -> None:
        if not self.available or not self.music_path.exists():
            return
        if enabled:
            if not pygame.mixer.music.get_busy():
                pygame.mixer.music.load(str(self.music_path))
                pygame.mixer.music.set_volume(0.25)
                pygame.mixer.music.play(-1, fade_ms=600)
        else:
            pygame.mixer.music.fadeout(400)
