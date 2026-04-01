"""评论数据解析与规范化。"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from urllib.parse import parse_qs, urlparse


def parse_song_id_from_url(song_url: str) -> str:
    """从网易云歌曲链接中解析 song_id。"""

    if not song_url.strip():
        raise ValueError("歌曲链接不能为空。")

    parsed_url = urlparse(song_url)
    query = parse_qs(parsed_url.query)
    if "id" in query and query["id"]:
        return query["id"][0]

    fragment = parsed_url.fragment
    if "?" in fragment:
        fragment_query = parse_qs(fragment.split("?", 1)[1])
        if "id" in fragment_query and fragment_query["id"]:
            return fragment_query["id"][0]

    raise ValueError("无法从歌曲链接中解析歌曲 ID。")


def build_comment_record(
    *,
    song_id: str,
    song_url: str,
    song_name: str,
    artist: str,
    comment_type: str,
    page_number: int,
    index_in_page: int,
    raw_comment: dict[str, Any],
    captured_at: datetime,
) -> dict[str, Any]:
    """将页面抓取到的原始评论结构转换成稳定输出字段。"""

    return {
        "歌曲ID": song_id,
        "歌曲链接": song_url,
        "歌曲名": song_name,
        "歌手": artist,
        "评论类型": comment_type,
        "页码": page_number,
        "页内序号": index_in_page,
        "用户昵称": str(raw_comment.get("user_nickname", "")).strip(),
        "用户主页链接": to_absolute_netease_url(str(raw_comment.get("user_profile_url", "")).strip()),
        "评论时间文本": str(raw_comment.get("time_text", "")).strip(),
        "点赞数": normalize_like_count(raw_comment.get("liked_count", 0)),
        "评论内容": str(raw_comment.get("content", "")).strip(),
        "采集时间": captured_at.strftime("%Y-%m-%d %H:%M:%S"),
    }


def normalize_like_count(raw_value: Any) -> int:
    """将页面中的点赞文案转成整数。"""

    if isinstance(raw_value, int):
        return raw_value

    text = str(raw_value or "").strip().replace(",", "")
    if not text:
        return 0

    multiplier = 1
    if text.endswith("万"):
        multiplier = 10_000
        text = text[:-1]
    elif text.endswith("亿"):
        multiplier = 100_000_000
        text = text[:-1]

    try:
        return int(float(text) * multiplier)
    except ValueError:
        return 0


def to_absolute_netease_url(path_or_url: str) -> str:
    """将相对链接标准化为网易云绝对链接。"""

    if not path_or_url:
        return ""
    if path_or_url.startswith("http://") or path_or_url.startswith("https://"):
        return path_or_url
    if path_or_url.startswith("/"):
        return f"https://music.163.com{path_or_url}"
    return path_or_url
