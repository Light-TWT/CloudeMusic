from datetime import datetime

from cloudemusic.constants import HOT_COMMENT_TYPE
from cloudemusic.parser import build_comment_record, parse_song_id_from_url


def test_parse_song_id_from_song_url():
    song_id = parse_song_id_from_url("https://music.163.com/#/song?id=186016")

    assert song_id == "186016"


def test_build_comment_record_fills_required_columns():
    captured_at = datetime(2026, 4, 1, 12, 0, 0)
    raw_comment = {
        "user_nickname": "测试用户",
        "user_profile_url": "/user/home?id=42",
        "time_text": "2026年4月1日",
        "liked_count": "128",
        "content": "很好听",
    }

    record = build_comment_record(
        song_id="186016",
        song_url="https://music.163.com/song?id=186016",
        song_name="恋人",
        artist="李荣浩",
        comment_type=HOT_COMMENT_TYPE,
        page_number=1,
        index_in_page=3,
        raw_comment=raw_comment,
        captured_at=captured_at,
    )

    assert record["歌曲ID"] == "186016"
    assert record["评论类型"] == HOT_COMMENT_TYPE
    assert record["页码"] == 1
    assert record["页内序号"] == 3
    assert record["用户主页链接"] == "https://music.163.com/user/home?id=42"
    assert record["点赞数"] == 128
    assert record["采集时间"] == "2026-04-01 12:00:00"
