from __future__ import annotations

import getpass
import json
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from ..core.constants import PROFILE_FILE, SAVE_NAMESPACE, SETTINGS_FILE
from ..core.helpers import user_data_dir
from ..core.models import GameSettings, LeaderboardEntry, ProfileData


class SettingsRepository:
    def __init__(self, base_dir: Path | None = None) -> None:
        self.base_dir = base_dir or user_data_dir(SAVE_NAMESPACE)
        self.path = self.base_dir / SETTINGS_FILE

    def load(self, defaults: GameSettings) -> GameSettings:
        if not self.path.exists():
            self.save(defaults)
            return defaults
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        return GameSettings(
            language=raw.get("language", defaults.language),
            theme=raw.get("theme", defaults.theme),
            sound_enabled=raw.get("sound_enabled", defaults.sound_enabled),
            music_enabled=raw.get("music_enabled", defaults.music_enabled),
            fullscreen=raw.get("fullscreen", defaults.fullscreen),
            resolution=tuple(raw.get("resolution", defaults.resolution)),
            reduced_motion=raw.get("reduced_motion", defaults.reduced_motion),
        )

    def save(self, settings: GameSettings) -> None:
        payload = asdict(settings)
        payload["resolution"] = list(settings.resolution)
        self.path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


class ProfileRepository:
    def __init__(self, base_dir: Path | None = None) -> None:
        self.base_dir = base_dir or user_data_dir(SAVE_NAMESPACE)
        self.path = self.base_dir / PROFILE_FILE

    def load(self) -> ProfileData:
        if not self.path.exists():
            profile = ProfileData()
            self.save(profile)
            return profile
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        top_scores = [
            LeaderboardEntry(
                player_name=item["player_name"],
                score=item["score"],
                level_id=item["level_id"],
                theme=item["theme"],
                recorded_at=item["recorded_at"],
            )
            for item in raw.get("top_scores", [])
        ]
        return ProfileData(
            unlocked_level=raw.get("unlocked_level", 1),
            best_scores=raw.get("best_scores", {}),
            best_stars=raw.get("best_stars", {}),
            top_scores=top_scores,
        )

    def save(self, profile: ProfileData) -> None:
        payload = {
            "unlocked_level": profile.unlocked_level,
            "best_scores": profile.best_scores,
            "best_stars": profile.best_stars,
            "top_scores": [asdict(entry) for entry in profile.top_scores],
        }
        self.path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    def make_entry(self, score: int, level_id: int, theme: str) -> LeaderboardEntry:
        player_name = getpass.getuser() or "Player"
        return LeaderboardEntry(
            player_name=player_name,
            score=score,
            level_id=level_id,
            theme=theme,
            recorded_at=datetime.now().isoformat(timespec="seconds"),
        )
