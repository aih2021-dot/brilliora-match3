from __future__ import annotations

import json
import locale
from pathlib import Path

from ..core.constants import CONFIG_DIR, SUPPORTED_LANGUAGES


def detect_system_language() -> str:
    default_locale = locale.getlocale()[0] or locale.getdefaultlocale()[0]
    if not default_locale:
        return "en"
    language = default_locale.split("_")[0].lower()
    return language if language in SUPPORTED_LANGUAGES else "en"


class Localizer:
    def __init__(self, language: str = "system", config_dir: Path | None = None) -> None:
        self.config_dir = config_dir or CONFIG_DIR
        self.tables: dict[str, dict[str, str]] = {}
        self.current_language = "en"
        self._load_tables()
        self.set_language(language)

    def _load_tables(self) -> None:
        base_dir = self.config_dir / "localization"
        for path in base_dir.glob("*.json"):
            self.tables[path.stem] = json.loads(path.read_text(encoding="utf-8"))

    def set_language(self, language: str) -> None:
        if language == "system":
            language = detect_system_language()
        self.current_language = language if language in self.tables else "en"

    def tr(self, key: str, **kwargs: object) -> str:
        table = self.tables.get(self.current_language, {})
        fallback = self.tables.get("en", {})
        template = table.get(key, fallback.get(key, key))
        if kwargs:
            return template.format(**kwargs)
        return template
