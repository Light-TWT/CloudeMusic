"""网易云歌曲评论页面采集逻辑。"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from cloudemusic.constants import (
    ARTIST_SELECTOR_CANDIDATES,
    COMMENT_IFRAME_SELECTOR_CANDIDATES,
    COMMENT_ITEM_SELECTOR_CANDIDATES,
    DEFAULT_RANDOM_DELAY_RANGE,
    HOT_COMMENT_TYPE,
    HOT_SECTION_SELECTOR_CANDIDATES,
    LATEST_COMMENT_TYPE,
    LATEST_SECTION_SELECTOR_CANDIDATES,
    NEXT_PAGE_SELECTOR_CANDIDATES,
    SONG_TITLE_SELECTOR_CANDIDATES,
)
from cloudemusic.parser import build_comment_record

COMMENT_API_PAGE_SIZE = 20
COMMENT_API_PATH = "/api/comment/resource/comments/get"


def detect_manual_intervention_reason(page_text: str, has_comment_items: bool) -> str | None:
    """根据页面文本判断是否需要人工接管。"""

    normalized = page_text.strip()
    blocked_keywords = ("安全验证", "验证码", "人机验证", "异常行为", "访问过于频繁")
    login_keywords = ("登录后", "立即登录", "请登录")

    if any(keyword in normalized for keyword in blocked_keywords):
        return "检测到安全验证，请手动处理后继续。"
    if any(keyword in normalized for keyword in login_keywords):
        return "检测到登录状态异常，请手动登录后继续。"
    if not has_comment_items:
        return "评论区当前不可读，请检查是否登录失效或页面结构变更。"
    return None


def should_stop_latest_collection(current_page: int, requested_pages: int, has_items: bool) -> bool:
    """判断最新评论采集是否应该结束。"""

    return current_page >= requested_pages or not has_items


def build_comment_thread_id(song_id: str) -> str:
    """将歌曲 ID 转成网易云评论接口使用的线程 ID。"""

    return f"R_SO_4_{song_id}"


def build_comment_api_payload(
    *,
    thread_id: str,
    page_number: int,
    cursor: Any = -1,
) -> dict[str, Any]:
    """构造评论接口请求参数。"""

    return {
        "rid": thread_id,
        "threadId": thread_id,
        "pageNo": page_number,
        "pageSize": COMMENT_API_PAGE_SIZE,
        "cursor": cursor if cursor not in ("", None) else -1,
        "offset": 0,
        "orderType": 1,
    }


def build_raw_comment_from_api(comment: dict[str, Any]) -> dict[str, Any]:
    """将评论接口返回结构转成统一的原始评论字段。"""

    user = comment.get("user") or {}
    user_id = user.get("userId") or user.get("uid") or comment.get("userId") or ""
    return {
        "user_nickname": str(user.get("nickname", "")).strip(),
        "user_profile_url": f"/user/home?id={user_id}" if user_id else "",
        "time_text": str(comment.get("timeStr") or comment.get("time_text") or "").strip(),
        "liked_count": comment.get("likedCount", 0),
        "content": str(comment.get("content", "")).strip(),
    }


def extract_latest_comment_payload(payload: dict[str, Any]) -> tuple[list[dict[str, Any]], Any]:
    """从接口响应中提取当前页最新评论和下一页游标。"""

    return list(payload.get("comments") or []), payload.get("cursor", -1)


def extract_hot_comment_payload(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """从接口响应中提取热门评论，置顶评论排在前面。"""

    return _deduplicate_comments_by_id(
        [*(payload.get("topComments") or []), *(payload.get("hotComments") or [])]
    )


def _deduplicate_comments_by_id(comments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """按评论 ID 去重，避免置顶评论与热门评论重复。"""

    deduplicated_comments: list[dict[str, Any]] = []
    seen_keys: set[str] = set()
    for comment in comments:
        comment_id = comment.get("commentId")
        dedupe_key = str(comment_id) if comment_id is not None else str(comment)
        if dedupe_key in seen_keys:
            continue
        seen_keys.add(dedupe_key)
        deduplicated_comments.append(comment)
    return deduplicated_comments


@dataclass
class SongMeta:
    """歌曲页元信息。"""

    song_id: str
    song_url: str
    song_name: str
    artist: str


class ManualInterventionRequired(RuntimeError):
    """页面需要用户手动处理时抛出。"""


class SongCommentScraper:
    """采集歌曲页热门评论和最新评论。"""

    def __init__(self, delay_range: tuple[int, int] = DEFAULT_RANDOM_DELAY_RANGE) -> None:
        self.delay_range = delay_range

    async def open_song_page(self, context: Any, song_url: str) -> tuple[Any, Any]:
        """打开歌曲页，并尽量定位到实际承载评论的 frame。"""

        page = await context.new_page()
        await page.goto(song_url, wait_until="domcontentloaded")
        await page.wait_for_load_state("networkidle")
        frame = await self._resolve_content_frame(page)
        return page, frame

    async def extract_song_meta(self, frame: Any, *, song_id: str, song_url: str) -> SongMeta:
        """从页面标题区域读取歌曲名和歌手。"""

        song_name = await self._read_first_text(frame, SONG_TITLE_SELECTOR_CANDIDATES)
        artist = await self._read_first_text(frame, ARTIST_SELECTOR_CANDIDATES)
        return SongMeta(
            song_id=song_id,
            song_url=song_url,
            song_name=song_name or "未知歌曲",
            artist=artist or "未知歌手",
        )

    async def collect_hot_comments(self, frame: Any, song_meta: SongMeta) -> list[dict[str, Any]]:
        """采集第一页热门评论。"""

        payload = await self._fetch_comment_payload(
            frame=frame,
            thread_id=build_comment_thread_id(song_meta.song_id),
            page_number=1,
        )
        return self._build_comment_records(
            song_meta=song_meta,
            comment_type=HOT_COMMENT_TYPE,
            page_number=1,
            comments=extract_hot_comment_payload(payload),
        )

    async def prepare_latest_cursor(self, *, frame: Any, song_id: str, target_page: int) -> Any:
        """续跑前补齐前序分页游标，保证最新评论接口翻页稳定。"""

        cursor: Any = -1
        thread_id = build_comment_thread_id(song_id)
        for page_number in range(1, target_page):
            payload = await self._fetch_comment_payload(
                frame=frame,
                thread_id=thread_id,
                page_number=page_number,
                cursor=cursor,
            )
            comments, cursor = extract_latest_comment_payload(payload)
            if not comments:
                break
        return cursor

    async def collect_latest_comments(
        self,
        *,
        frame: Any,
        song_meta: SongMeta,
        page_number: int,
        cursor: Any = -1,
    ) -> tuple[list[dict[str, Any]], Any]:
        """采集当前页最新评论。"""

        payload = await self._fetch_comment_payload(
            frame=frame,
            thread_id=build_comment_thread_id(song_meta.song_id),
            page_number=page_number,
            cursor=cursor,
        )
        comments, next_cursor = extract_latest_comment_payload(payload)
        return (
            self._build_comment_records(
                song_meta=song_meta,
                comment_type=LATEST_COMMENT_TYPE,
                page_number=page_number,
                comments=comments,
            ),
            next_cursor,
        )

    async def click_next_page(self, frame: Any) -> bool:
        """点击下一页按钮，成功返回 True。"""

        for selector in NEXT_PAGE_SELECTOR_CANDIDATES:
            button = frame.locator(selector).first
            if await button.count() == 0:
                continue
            class_name = (await button.get_attribute("class")) or ""
            if "js-disabled" in class_name or "zbtn-dis" in class_name:
                return False
            await button.click()
            await frame.wait_for_load_state("domcontentloaded")
            return True
        return False

    async def wait_random_delay(self, page: Any) -> None:
        """在翻页之间添加低频随机等待。"""

        start, end = self.delay_range
        await page.wait_for_timeout(random.randint(start, end) * 1000)

    async def assert_comment_area_readable(self, frame: Any) -> None:
        """检查评论区域是否可读，不可读则抛出人工处理异常。"""

        page_text = await frame.locator("body").inner_text()
        has_items = await self._has_any_comment_item(frame)
        reason = detect_manual_intervention_reason(page_text=page_text, has_comment_items=has_items)
        if reason:
            raise ManualInterventionRequired(reason)

    async def _resolve_content_frame(self, page: Any) -> Any:
        for selector in COMMENT_IFRAME_SELECTOR_CANDIDATES:
            iframe = await page.query_selector(selector)
            if not iframe:
                continue
            frame = await iframe.content_frame()
            if frame:
                return frame
        return page.main_frame

    async def _read_first_text(self, frame: Any, selectors: list[str]) -> str:
        for selector in selectors:
            locator = frame.locator(selector).first
            if await locator.count() == 0:
                continue
            text = (await locator.inner_text()).strip()
            if text:
                return text
        return ""

    async def _fetch_comment_payload(
        self,
        *,
        frame: Any,
        thread_id: str,
        page_number: int,
        cursor: Any = -1,
    ) -> dict[str, Any]:
        payload = build_comment_api_payload(
            thread_id=thread_id,
            page_number=page_number,
            cursor=cursor,
        )
        return await frame.evaluate(
            """async ({ apiPath, payload }) => {
                const query = new URLSearchParams();
                Object.entries(payload).forEach(([key, value]) => {
                    query.set(key, String(value));
                });
                const response = await fetch(`${apiPath}?${query.toString()}`, {
                    credentials: 'include',
                    headers: {
                        Accept: 'application/json, text/plain, */*',
                    },
                });
                const result = await response.json();
                if (!response.ok || result.code !== 200) {
                    throw new Error(result.message || `评论接口请求失败：${response.status}`);
                }
                return result.data || {};
            }""",
            {"apiPath": COMMENT_API_PATH, "payload": payload},
        )

    def _build_comment_records(
        self,
        *,
        song_meta: SongMeta,
        comment_type: str,
        page_number: int,
        comments: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """将评论接口结果转换成统一导出记录。"""

        captured_at = datetime.now()
        records: list[dict[str, Any]] = []
        for index, comment in enumerate(comments, start=1):
            records.append(
                build_comment_record(
                    song_id=song_meta.song_id,
                    song_url=song_meta.song_url,
                    song_name=song_meta.song_name,
                    artist=song_meta.artist,
                    comment_type=comment_type,
                    page_number=page_number,
                    index_in_page=index,
                    raw_comment=build_raw_comment_from_api(comment),
                    captured_at=captured_at,
                )
            )
        return records

    async def _resolve_comment_section(self, frame: Any, selectors: list[str]) -> Any | None:
        for selector in selectors:
            locator = frame.locator(selector).first
            if await locator.count() > 0:
                return locator
        return None

    async def _resolve_comment_items(self, section: Any) -> list[Any]:
        for selector in COMMENT_ITEM_SELECTOR_CANDIDATES:
            locator = section.locator(selector)
            count = await locator.count()
            if count > 0:
                return [locator.nth(index) for index in range(count)]
        return []

    async def _has_any_comment_item(self, frame: Any) -> bool:
        section = await self._resolve_comment_section(frame, HOT_SECTION_SELECTOR_CANDIDATES)
        if section and await section.locator(COMMENT_ITEM_SELECTOR_CANDIDATES[0]).count() > 0:
            return True
        section = await self._resolve_comment_section(frame, LATEST_SECTION_SELECTOR_CANDIDATES)
        if not section:
            return False
        for selector in COMMENT_ITEM_SELECTOR_CANDIDATES:
            if await section.locator(selector).count() > 0:
                return True
        return False
