from __future__ import annotations

import json
from pathlib import Path

from ..core.constants import CONFIG_DIR
from ..core.helpers import hex_to_rgb
from ..core.models import (
    LevelDefinition,
    ObjectiveDefinition,
    ObjectiveType,
    ThemeDefinition,
)


def load_levels(config_dir: Path | None = None) -> list[LevelDefinition]:
    config_dir = config_dir or CONFIG_DIR
    raw = json.loads((config_dir / "levels.json").read_text(encoding="utf-8"))
    levels: list[LevelDefinition] = []
    for level in raw["levels"]:
        levels.append(
            LevelDefinition(
                level_id=level["id"],
                title_key=level["title_key"],
                subtitle_key=level["subtitle_key"],
                moves=level["moves"],
                colors=level["colors"],
                target_score=level["target_score"],
                star_thresholds=tuple(level["star_thresholds"]),
                objectives=tuple(
                    ObjectiveDefinition(
                        kind=ObjectiveType(item["type"]),
                        target=item["target"],
                    )
                    for item in level["objectives"]
                ),
                blockers_map=tuple(level["blockers_map"]),
                items_to_spawn=level.get("items_to_spawn", 0),
                item_columns=tuple(level.get("item_columns", [])),
            )
        )
    return levels


def load_themes(config_dir: Path | None = None) -> dict[str, ThemeDefinition]:
    config_dir = config_dir or CONFIG_DIR
    raw = json.loads((config_dir / "themes.json").read_text(encoding="utf-8"))
    themes: dict[str, ThemeDefinition] = {}
    for key, item in raw.items():
        themes[key] = ThemeDefinition(
            key=key,
            label_key=item["label_key"],
            description_key=item["description_key"],
            background=item["background"],
            tile_dir=item["tile_dir"],
            ui_texture=item["ui_texture"],
            accent=hex_to_rgb(item["accent"]),
            accent_soft=hex_to_rgb(item["accent_soft"]),
            panel_fill=hex_to_rgb(item["panel_fill"]),
            panel_edge=hex_to_rgb(item["panel_edge"]),
            grid_glow=hex_to_rgb(item["grid_glow"]),
            particle_colors=tuple(hex_to_rgb(value) for value in item["particle_colors"]),
        )
    return themes
