from pathlib import Path

from openpyxl import load_workbook

from cloudemusic.exporter import ExcelExporter
from cloudemusic.storage import CommentStore, TaskWorkspaceManager


def test_excel_exporter_creates_two_sheets_with_fixed_columns(tmp_path: Path):
    manager = TaskWorkspaceManager(tmp_path)
    paths = manager.create_task_paths(song_id="186016")
    store = CommentStore(paths)

    hot_record = {
        "歌曲ID": "186016",
        "歌曲链接": "https://music.163.com/song?id=186016",
        "歌曲名": "恋人",
        "歌手": "李荣浩",
        "评论类型": "热门",
        "页码": 1,
        "页内序号": 1,
        "用户昵称": "热门用户",
        "用户主页链接": "",
        "评论时间文本": "2026-04-01",
        "点赞数": 66,
        "评论内容": "热门评论",
        "采集时间": "2026-04-01 12:00:00",
    }
    latest_record = {
        "歌曲ID": "186016",
        "歌曲链接": "https://music.163.com/song?id=186016",
        "歌曲名": "恋人",
        "歌手": "李荣浩",
        "评论类型": "最新",
        "页码": 2,
        "页内序号": 3,
        "用户昵称": "最新评论用户",
        "用户主页链接": "",
        "评论时间文本": "2026-04-02",
        "点赞数": 8,
        "评论内容": "最新评论",
        "采集时间": "2026-04-02 09:30:00",
    }
    store.append_hot([hot_record])
    store.append_latest([latest_record])

    exporter = ExcelExporter()
    output_file = tmp_path / "comments.xlsx"

    exported_path = exporter.export(paths=paths, output_file=output_file)

    workbook = load_workbook(exported_path)
    assert workbook.sheetnames == ["热门评论", "最新评论"]
    assert workbook["热门评论"]["A1"].value == "歌曲ID"
    assert workbook["热门评论"]["A2"].value == "186016"
    assert workbook["热门评论"]["I1"].value == "评论时间文本"
    assert workbook["最新评论"]["K2"].value == "最新评论"
