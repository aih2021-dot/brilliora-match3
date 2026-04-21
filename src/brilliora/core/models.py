from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


Position = tuple[int, int]


class SpecialType(str, Enum):
    ROW = "row"
    COLUMN = "column"
    BOMB = "bomb"
    COLOR = "color"
    CROSS = "cross"
    LIGHTNING = "lightning"


class ObjectiveType(str, Enum):
    SCORE = "score"
    CLEAR_BLOCKERS = "clear_blockers"
    COLLECT_ITEMS = "collect_items"


@dataclass(slots=True)
class ObjectiveDefinition:
    kind: ObjectiveType
    target: int


@dataclass(slots=True)
class Tile:
    tile_id: int
    color: int | None = None
    special: SpecialType | None = None
    collectible: str | None = None

    @property
    def is_matchable(self) -> bool:
        return self.collectible is None and self.color is not None

    @property
    def is_swappable(self) -> bool:
        return self.collectible is None


@dataclass(slots=True)
class TileSnapshot:
    tile_id: int
    color: int | None
    special: str | None
    collectible: str | None


@dataclass(slots=True)
class BoardSnapshot:
    tiles: list[list[TileSnapshot | None]]
    blockers: list[list[int]]


@dataclass(slots=True)
class CascadeStep:
    board: BoardSnapshot
    cleared: list[Position] = field(default_factory=list)
    spawned: list[Position] = field(default_factory=list)
    collected: list[Position] = field(default_factory=list)
    blocker_damage: list[Position] = field(default_factory=list)
    activated: list[dict[str, Any]] = field(default_factory=list)
    score_gain: int = 0
    combo_index: int = 1
    reshuffled: bool = False
    created_special: dict[str, Any] | None = None
    message_key: str | None = None


@dataclass(slots=True)
class TurnResolution:
    valid: bool
    swap: tuple[Position, Position] | None = None
    steps: list[CascadeStep] = field(default_factory=list)
    reason: str | None = None
    score: int = 0
    moves_left: int = 0
    complete: bool = False
    failed: bool = False
    stars: int = 0
    objective_progress: dict[str, int] = field(default_factory=dict)


@dataclass(slots=True)
class LevelDefinition:
    level_id: int
    title_key: str
    subtitle_key: str
    moves: int
    colors: int
    target_score: int
    star_thresholds: tuple[int, int, int]
    objectives: tuple[ObjectiveDefinition, ...]
    blockers_map: tuple[str, ...]
    items_to_spawn: int = 0
    item_columns: tuple[int, ...] = ()


@dataclass(slots=True)
class ThemeDefinition:
    key: str
    label_key: str
    description_key: str
    background: str
    tile_dir: str
    ui_texture: str
    accent: tuple[int, int, int]
    accent_soft: tuple[int, int, int]
    panel_fill: tuple[int, int, int]
    panel_edge: tuple[int, int, int]
    grid_glow: tuple[int, int, int]
    particle_colors: tuple[tuple[int, int, int], ...]


@dataclass(slots=True)
class GameSettings:
    language: str = "system"
    theme: str = "fantasy"
    sound_enabled: bool = True
    music_enabled: bool = True
    fullscreen: bool = False
    resolution: tuple[int, int] = (1600, 900)
    reduced_motion: bool = False


@dataclass(slots=True)
class LeaderboardEntry:
    player_name: str
    score: int
    level_id: int
    theme: str
    recorded_at: str


@dataclass(slots=True)
class ProfileData:
    unlocked_level: int = 1
    best_scores: dict[str, int] = field(default_factory=dict)
    best_stars: dict[str, int] = field(default_factory=dict)
    top_scores: list[LeaderboardEntry] = field(default_factory=list)

    def record_score(self, entry: LeaderboardEntry) -> bool:
        level_key = str(entry.level_id)
        is_new_record = entry.score > self.best_scores.get(level_key, 0)
        if is_new_record:
            self.best_scores[level_key] = entry.score
        self.top_scores.append(entry)
        self.top_scores.sort(key=lambda item: item.score, reverse=True)
        self.top_scores = self.top_scores[:20]
        self.unlocked_level = max(self.unlocked_level, entry.level_id + 1)
        return is_new_record
