"""项目中共享的数据模型。"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class AppConfig:
    """本地运行配置。"""

    browser_path: str = ""
    user_data_dir: str = ""
    output_dir: str = "output"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AppConfig":
        return cls(
            browser_path=str(data.get("browser_path", "")),
            user_data_dir=str(data.get("user_data_dir", "")),
            output_dir=str(data.get("output_dir", "output")),
        )


@dataclass(frozen=True)
class TaskPaths:
    """单个歌曲任务对应的文件路径集合。"""

    task_dir: Path
    state_file: Path
    hot_comments_file: Path
    latest_comments_file: Path


@dataclass(frozen=True)
class TaskState:
    """单个采集任务的可恢复运行状态。"""

    song_id: str
    song_url: str
    requested_latest_pages: int
    completed_latest_pages: int = 0
    phase: str = "initialized"
    needs_manual_intervention: bool = False
    last_error: str = ""
    song_name: str = ""
    artist: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TaskState":
        return cls(
            song_id=str(data["song_id"]),
            song_url=str(data["song_url"]),
            requested_latest_pages=int(data["requested_latest_pages"]),
            completed_latest_pages=int(data.get("completed_latest_pages", 0)),
            phase=str(data.get("phase", "initialized")),
            needs_manual_intervention=bool(data.get("needs_manual_intervention", False)),
            last_error=str(data.get("last_error", "")),
            song_name=str(data.get("song_name", "")),
            artist=str(data.get("artist", "")),
        )
