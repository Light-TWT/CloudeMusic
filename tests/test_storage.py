from pathlib import Path

from cloudemusic.config import AppConfigRepository
from cloudemusic.models import AppConfig, TaskPaths, TaskState
from cloudemusic.storage import CommentStore, TaskWorkspaceManager


def test_app_config_repository_round_trip(tmp_path: Path):
    config_path = tmp_path / "runtime" / "config.json"
    repository = AppConfigRepository(config_path)
    config = AppConfig(
        browser_path="D:/chrome/chrome.exe",
        user_data_dir="D:/profiles/cloudemusic",
        output_dir="D:/exports",
    )

    repository.save(config)
    loaded = repository.load()

    assert loaded == config


def test_task_workspace_manager_creates_expected_paths(tmp_path: Path):
    manager = TaskWorkspaceManager(tmp_path)

    paths = manager.create_task_paths(song_id="186016")

    assert isinstance(paths, TaskPaths)
    assert paths.task_dir.exists()
    assert paths.state_file.name == "state.json"
    assert paths.hot_comments_file.name == "hot_comments.jsonl"
    assert paths.latest_comments_file.name == "latest_comments.jsonl"


def test_comment_store_deduplicates_latest_comments(tmp_path: Path):
    manager = TaskWorkspaceManager(tmp_path)
    paths = manager.create_task_paths(song_id="186016")
    store = CommentStore(paths)

    latest_record = {
        "歌曲ID": "186016",
        "歌曲链接": "https://music.163.com/song?id=186016",
        "歌曲名": "恋人",
        "歌手": "李荣浩",
        "评论类型": "最新",
        "页码": 1,
        "页内序号": 1,
        "用户昵称": "测试用户",
        "用户主页链接": "",
        "评论时间文本": "2026-04-01",
        "点赞数": 8,
        "评论内容": "很好听",
        "采集时间": "2026-04-01 12:00:00",
    }

    written_count = store.append_latest([latest_record, latest_record])

    assert written_count == 1
    assert len(store.read_latest()) == 1


def test_comment_store_skips_latest_comments_that_already_exist_in_hot_comments(tmp_path: Path):
    manager = TaskWorkspaceManager(tmp_path)
    paths = manager.create_task_paths(song_id="186016")
    store = CommentStore(paths)

    duplicated_record = {
        "歌曲ID": "186016",
        "歌曲链接": "https://music.163.com/song?id=186016",
        "歌曲名": "恋人",
        "歌手": "李荣浩",
        "评论类型": "热门",
        "页码": 1,
        "页内序号": 1,
        "用户昵称": "测试用户",
        "用户主页链接": "",
        "评论时间文本": "2026-04-01",
        "点赞数": 8,
        "评论内容": "很好听",
        "采集时间": "2026-04-01 12:00:00",
    }

    store.append_hot([duplicated_record])
    written_count = store.append_latest([{**duplicated_record, "评论类型": "最新"}])

    assert written_count == 0
    assert store.read_latest() == []


def test_comment_store_read_latest_filters_hot_comments_from_existing_file(tmp_path: Path):
    manager = TaskWorkspaceManager(tmp_path)
    paths = manager.create_task_paths(song_id="186016")
    store = CommentStore(paths)

    duplicated_record = {
        "歌曲ID": "186016",
        "歌曲链接": "https://music.163.com/song?id=186016",
        "歌曲名": "恋人",
        "歌手": "李荣浩",
        "评论类型": "热门",
        "页码": 1,
        "页内序号": 1,
        "用户昵称": "测试用户",
        "用户主页链接": "",
        "评论时间文本": "2026-04-01",
        "点赞数": 8,
        "评论内容": "很好听",
        "采集时间": "2026-04-01 12:00:00",
    }

    store.append_hot([duplicated_record])
    paths.latest_comments_file.write_text(
        (
            '{"歌曲ID":"186016","歌曲链接":"https://music.163.com/song?id=186016","歌曲名":"恋人",'
            '"歌手":"李荣浩","评论类型":"最新","页码":1,"页内序号":1,"用户昵称":"测试用户",'
            '"用户主页链接":"","评论时间文本":"2026-04-01","点赞数":8,"评论内容":"很好听",'
            '"采集时间":"2026-04-01 12:00:00"}\n'
        ),
        encoding="utf-8",
    )

    assert store.read_latest() == []


def test_task_workspace_manager_saves_and_loads_state(tmp_path: Path):
    manager = TaskWorkspaceManager(tmp_path)
    paths = manager.create_task_paths(song_id="186016")
    state = TaskState(
        song_id="186016",
        song_url="https://music.163.com/song?id=186016",
        requested_latest_pages=5,
        completed_latest_pages=2,
        phase="collecting_latest",
        needs_manual_intervention=True,
        last_error="检测到安全验证，请手动处理后继续。",
    )

    manager.save_state(paths, state)
    loaded = manager.load_state(paths)

    assert loaded == state


def test_task_workspace_manager_rejects_missing_existing_task(tmp_path: Path):
    manager = TaskWorkspaceManager(tmp_path)

    try:
        manager.get_existing_task_paths("not-found")
    except FileNotFoundError as error:
        assert "not-found" in str(error)
    else:
        raise AssertionError("预期缺失任务时应抛出 FileNotFoundError。")
