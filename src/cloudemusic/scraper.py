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
    HOT_SECTION_SELECTOR_CANDIDATES,
    LATEST_SECTION_SELECTOR_CANDIDATES,
    NEXT_PAGE_SELECTOR_CANDIDATES,
    SONG_TITLE_SELECTOR_CANDIDATES,
)
from cloudemusic.parser import build_comment_record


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

        return await self._collect_comments(
            frame=frame,
            song_meta=song_meta,
            comment_type="热门",
            page_number=1,
            section_candidates=HOT_SECTION_SELECTOR_CANDIDATES,
        )

    async def collect_latest_comments(
        self,
        *,
        frame: Any,
        song_meta: SongMeta,
        page_number: int,
    ) -> list[dict[str, Any]]:
        """采集当前页最新评论。"""

        return await self._collect_comments(
            frame=frame,
            song_meta=song_meta,
            comment_type="最新",
            page_number=page_number,
            section_candidates=LATEST_SECTION_SELECTOR_CANDIDATES,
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

    async def _collect_comments(
        self,
        *,
        frame: Any,
        song_meta: SongMeta,
        comment_type: str,
        page_number: int,
        section_candidates: list[str],
    ) -> list[dict[str, Any]]:
        section = await self._resolve_comment_section(frame, section_candidates)
        if section is None:
            return []

        items = await self._resolve_comment_items(section)
        captured_at = datetime.now()
        records: list[dict[str, Any]] = []
        for index, item in enumerate(items, start=1):
            raw_comment = await item.evaluate(
                """(node) => {
                    const userLink = node.querySelector('.info a[href*="/user/home"], .cntwrap .info a[href*="/user/home"]');
                    const contentNode = node.querySelector('.cntwrap .cnt, .cnt');
                    const timeNode = node.querySelector('.time, .opt .time');
                    const likeNode = node.querySelector('.like, .rp .like');
                    return {
                        user_nickname: userLink ? userLink.textContent.replace(':', '').trim() : '',
                        user_profile_url: userLink ? userLink.getAttribute('href') || '' : '',
                        time_text: timeNode ? timeNode.textContent.trim() : '',
                        liked_count: likeNode ? likeNode.textContent.trim() : '0',
                        content: contentNode ? contentNode.textContent.replace(/^\\s*[^:：]+[:：]\\s*/, '').trim() : '',
                    };
                }"""
            )
            records.append(
                build_comment_record(
                    song_id=song_meta.song_id,
                    song_url=song_meta.song_url,
                    song_name=song_meta.song_name,
                    artist=song_meta.artist,
                    comment_type=comment_type,
                    page_number=page_number,
                    index_in_page=index,
                    raw_comment=raw_comment,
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
