"""任务目录、状态文件与原始评论数据的存储层。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from cloudemusic.models import TaskPaths, TaskState


class TaskWorkspaceManager:
    """负责创建和读取单个歌曲任务的目录结构。"""

    def __init__(self, base_output_dir: Path) -> None:
        self.base_output_dir = base_output_dir

    def create_task_paths(self, song_id: str) -> TaskPaths:
        task_dir = self.base_output_dir / song_id
        task_dir.mkdir(parents=True, exist_ok=True)
        return TaskPaths(
            task_dir=task_dir,
            state_file=task_dir / "state.json",
            hot_comments_file=task_dir / "hot_comments.jsonl",
            latest_comments_file=task_dir / "latest_comments.jsonl",
        )

    def get_existing_task_paths(self, song_id: str) -> TaskPaths:
        task_dir = self.base_output_dir / song_id
        if not task_dir.exists():
            raise FileNotFoundError(f"未找到歌曲 ID 为 {song_id} 的任务目录。")
        return TaskPaths(
            task_dir=task_dir,
            state_file=task_dir / "state.json",
            hot_comments_file=task_dir / "hot_comments.jsonl",
            latest_comments_file=task_dir / "latest_comments.jsonl",
        )

    def save_state(self, paths: TaskPaths, state: TaskState) -> None:
        paths.state_file.write_text(
            json.dumps(state.to_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def load_state(self, paths: TaskPaths) -> TaskState:
        return TaskState.from_dict(json.loads(paths.state_file.read_text(encoding="utf-8")))


class CommentStore:
    """负责追加 JSONL 原始评论，并对最新评论执行去重。"""

    def __init__(self, paths: TaskPaths) -> None:
        self.paths = paths

    def append_hot(self, records: list[dict[str, Any]]) -> int:
        return self._append_records(self.paths.hot_comments_file, records, deduplicate=False)

    def append_latest(self, records: list[dict[str, Any]]) -> int:
        hot_comment_keys = {
            build_comment_dedupe_key(record) for record in self._read_jsonl(self.paths.hot_comments_file)
        }
        filtered_records = [
            record for record in records if build_comment_dedupe_key(record) not in hot_comment_keys
        ]
        return self._append_records(self.paths.latest_comments_file, filtered_records, deduplicate=True)

    def read_hot(self) -> list[dict[str, Any]]:
        return self._read_jsonl(self.paths.hot_comments_file)

    def read_latest(self) -> list[dict[str, Any]]:
        latest_records = self._read_jsonl(self.paths.latest_comments_file)
        hot_comment_keys = {
            build_comment_dedupe_key(record) for record in self._read_jsonl(self.paths.hot_comments_file)
        }
        return [
            record for record in latest_records if build_comment_dedupe_key(record) not in hot_comment_keys
        ]

    def _append_records(
        self,
        file_path: Path,
        records: list[dict[str, Any]],
        *,
        deduplicate: bool,
    ) -> int:
        existing_keys = set()
        if deduplicate:
            existing_keys = {build_comment_dedupe_key(record) for record in self._read_jsonl(file_path)}

        written_count = 0
        file_path.parent.mkdir(parents=True, exist_ok=True)
        with file_path.open("a", encoding="utf-8") as file:
            for record in records:
                if deduplicate:
                    key = build_comment_dedupe_key(record)
                    if key in existing_keys:
                        continue
                    existing_keys.add(key)
                file.write(json.dumps(record, ensure_ascii=False) + "\n")
                written_count += 1
        return written_count

    def _read_jsonl(self, file_path: Path) -> list[dict[str, Any]]:
        if not file_path.exists():
            return []
        with file_path.open("r", encoding="utf-8") as file:
            return [json.loads(line) for line in file if line.strip()]


def build_comment_dedupe_key(record: dict[str, Any]) -> str:
    """根据计划约定构建最新评论去重键。"""

    return "||".join(
        [
            str(record.get("歌曲ID", "")),
            str(record.get("用户昵称", "")),
            str(record.get("评论时间文本", "")),
            str(record.get("评论内容", "")),
        ]
    )
