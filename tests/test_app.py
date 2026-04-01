from datetime import datetime
from pathlib import Path

from cloudemusic.app import (
    build_export_file_path,
    cleanup_intermediate_files,
    create_new_task_state,
    get_next_latest_page,
)
from cloudemusic.models import TaskPaths, TaskState


def test_create_new_task_state_uses_requested_pages():
    state = create_new_task_state(
        song_id="186016",
        song_url="https://music.163.com/song?id=186016",
        latest_pages=8,
    )

    assert state.song_id == "186016"
    assert state.requested_latest_pages == 8
    assert state.completed_latest_pages == 0
    assert state.phase == "initialized"


def test_get_next_latest_page_advances_from_completed_pages():
    state = TaskState(
        song_id="186016",
        song_url="https://music.163.com/song?id=186016",
        requested_latest_pages=8,
        completed_latest_pages=3,
    )

    assert get_next_latest_page(state) == 4


def test_cleanup_intermediate_files_only_removes_runtime_files(tmp_path: Path):
    task_dir = tmp_path / "186016"
    task_dir.mkdir()
    state_file = task_dir / "state.json"
    hot_file = task_dir / "hot_comments.jsonl"
    latest_file = task_dir / "latest_comments.jsonl"
    excel_file = task_dir / "comments_186016_20260401_120000.xlsx"
    for file_path in (state_file, hot_file, latest_file, excel_file):
        file_path.write_text("{}", encoding="utf-8")

    removed_count = cleanup_intermediate_files(
        TaskPaths(
            task_dir=task_dir,
            state_file=state_file,
            hot_comments_file=hot_file,
            latest_comments_file=latest_file,
        )
    )

    assert removed_count == 3
    assert not state_file.exists()
    assert not hot_file.exists()
    assert not latest_file.exists()
    assert excel_file.exists()


def test_build_export_file_path_uses_required_name_pattern(tmp_path: Path):
    exported_path = build_export_file_path(
        output_dir=tmp_path,
        song_id="186016",
        exported_at=datetime(2026, 4, 1, 12, 34, 56),
    )

    assert exported_path.name == "comments_186016_20260401_123456.xlsx"
