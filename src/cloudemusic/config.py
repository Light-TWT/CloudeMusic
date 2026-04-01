"""本地配置读写。"""

from __future__ import annotations

import json
from pathlib import Path

from cloudemusic.models import AppConfig


class AppConfigRepository:
    """负责持久化工具的本地配置。"""

    def __init__(self, config_path: Path) -> None:
        self.config_path = config_path

    def load(self) -> AppConfig:
        if not self.config_path.exists():
            return AppConfig()
        return AppConfig.from_dict(json.loads(self.config_path.read_text(encoding="utf-8")))

    def save(self, config: AppConfig) -> None:
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        self.config_path.write_text(
            json.dumps(config.to_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
