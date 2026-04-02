"""应用级运行编排。"""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from cloudemusic.browser import (
    BrowserPathNotFoundError,
    default_browser_candidate_paths,
    launch_persistent_browser,
    resolve_browser_executable,
)
from cloudemusic.config import AppConfigRepository
from cloudemusic.exporter import ExcelExporter
from cloudemusic.models import AppConfig, TaskPaths, TaskState
from cloudemusic.parser import parse_song_id_from_url
from cloudemusic.scraper import ManualInterventionRequired, SongCommentScraper
from cloudemusic.storage import CommentStore, TaskWorkspaceManager


def create_new_task_state(song_id: str, song_url: str, latest_pages: int) -> TaskState:
    """创建一个全新的采集任务状态。"""

    return TaskState(
        song_id=song_id,
        song_url=song_url,
        requested_latest_pages=latest_pages,
        completed_latest_pages=0,
        phase="initialized",
    )


def get_next_latest_page(state: TaskState) -> int:
    """根据断点状态计算下一页应采集的最新评论页码。"""

    return state.completed_latest_pages + 1


def cleanup_intermediate_files(paths: TaskPaths) -> int:
    """删除任务目录下的中间文件，但保留最终导出的 Excel。"""

    removed_count = 0
    for file_path in (paths.state_file, paths.hot_comments_file, paths.latest_comments_file):
        if file_path.exists():
            file_path.unlink()
            removed_count += 1
    return removed_count


def build_export_file_path(output_dir: Path, song_id: str, exported_at: datetime) -> Path:
    """生成最终 Excel 文件路径。"""

    return output_dir / f"comments_{song_id}_{exported_at.strftime('%Y%m%d_%H%M%S')}.xlsx"


class CrawlerApplication:
    """交互式评论采集应用。"""

    def __init__(self, project_root: Path) -> None:
        self.project_root = project_root
        self.runtime_dir = project_root / "runtime"
        self.default_output_dir = project_root / "output"
        self.config_repository = AppConfigRepository(self.runtime_dir / "config.json")
        self.exporter = ExcelExporter()
        self.scraper = SongCommentScraper()

    def list_available_tasks(self) -> list[str]:
        output_dir = Path(self.load_config().output_dir)
        if not output_dir.exists():
            return []
        return sorted(directory.name for directory in output_dir.iterdir() if directory.is_dir())

    def load_config(self) -> AppConfig:
        config = self.config_repository.load()
        updated_config = replace(
            config,
            user_data_dir=config.user_data_dir or str(self.runtime_dir / "browser_profile"),
            output_dir=config.output_dir or str(self.default_output_dir),
        )
        if updated_config != config:
            self.config_repository.save(updated_config)
        return updated_config

    def ensure_browser_config(self) -> AppConfig:
        config = self.load_config()
        candidate_paths = default_browser_candidate_paths()
        try:
            browser_path = resolve_browser_executable(
                configured_path=config.browser_path,
                candidate_paths=candidate_paths,
            )
        except BrowserPathNotFoundError:
            manual_path = input("未自动找到 Chrome 路径，请输入浏览器可执行文件路径：").strip()
            browser_path = resolve_browser_executable(configured_path=manual_path, candidate_paths=[])

        updated_config = replace(config, browser_path=str(browser_path))
        self.config_repository.save(updated_config)
        return updated_config

    def create_task_paths(self, song_id: str) -> TaskPaths:
        config = self.load_config()
        manager = TaskWorkspaceManager(Path(config.output_dir))
        return manager.create_task_paths(song_id=song_id)

    def get_existing_task_paths(self, song_id: str) -> TaskPaths:
        config = self.load_config()
        manager = TaskWorkspaceManager(Path(config.output_dir))
        return manager.get_existing_task_paths(song_id=song_id)

    def initialize_login(self) -> None:
        config = self.ensure_browser_config()
        asyncio.run(self._initialize_login_async(config))

    def run_new_task(self, song_url: str, latest_pages: int) -> Path | None:
        song_id = parse_song_id_from_url(song_url)
        paths = self.create_task_paths(song_id)
        state = create_new_task_state(song_id=song_id, song_url=song_url, latest_pages=latest_pages)
        manager = TaskWorkspaceManager(Path(self.load_config().output_dir))
        manager.save_state(paths, state)
        return asyncio.run(self._collect_comments(paths=paths, state=state))

    def resume_task(self, song_id: str) -> Path | None:
        paths = self.get_existing_task_paths(song_id)
        manager = TaskWorkspaceManager(Path(self.load_config().output_dir))
        state = manager.load_state(paths)
        return asyncio.run(self._collect_comments(paths=paths, state=state))

    def export_task(self, song_id: str) -> Path:
        paths = self.get_existing_task_paths(song_id)
        export_path = build_export_file_path(paths.task_dir, song_id, datetime.now())
        return self.exporter.export(paths=paths, output_file=export_path)

    def cleanup_task(self, song_id: str) -> int:
        paths = self.get_existing_task_paths(song_id)
        return cleanup_intermediate_files(paths)

    async def _initialize_login_async(self, config: AppConfig) -> None:
        session = await launch_persistent_browser(
            executable_path=Path(config.browser_path),
            user_data_dir=Path(config.user_data_dir),
            headless=False,
        )
        page = await session.context.new_page()
        await page.goto("https://music.163.com", wait_until="domcontentloaded")
        print("浏览器已打开，请在弹出的窗口中登录网易云音乐。完成后回到终端按回车继续。")
        input()
        await session.close()

    async def _collect_comments(self, *, paths: TaskPaths, state: TaskState) -> Path | None:
        config = self.ensure_browser_config()
        manager = TaskWorkspaceManager(Path(config.output_dir))
        store = CommentStore(paths)
        session = await launch_persistent_browser(
            executable_path=Path(config.browser_path),
            user_data_dir=Path(config.user_data_dir),
            headless=False,
        )
        try:
            page, frame = await self.scraper.open_song_page(session.context, state.song_url)
            await self._wait_for_manual_resolution(frame=frame, state=state, paths=paths, manager=manager)

            song_meta = await self.scraper.extract_song_meta(
                frame,
                song_id=state.song_id,
                song_url=state.song_url,
            )
            state = replace(state, song_name=song_meta.song_name, artist=song_meta.artist, phase="collecting_hot")
            manager.save_state(paths, state)

            if not store.read_hot():
                hot_comments = await self.scraper.collect_hot_comments(frame, song_meta)
                store.append_hot(hot_comments)

            start_page = get_next_latest_page(state)
            latest_cursor = -1
            if start_page > 1:
                latest_cursor = await self.scraper.prepare_latest_cursor(
                    frame=frame,
                    song_id=state.song_id,
                    target_page=start_page,
                )

            for current_page in range(start_page, state.requested_latest_pages + 1):
                await self._wait_for_manual_resolution(frame=frame, state=state, paths=paths, manager=manager)
                latest_comments, latest_cursor = await self.scraper.collect_latest_comments(
                    frame=frame,
                    song_meta=song_meta,
                    page_number=current_page,
                    cursor=latest_cursor,
                )
                if not latest_comments:
                    break

                store.append_latest(latest_comments)
                state = replace(
                    state,
                    completed_latest_pages=current_page,
                    phase="collecting_latest",
                    needs_manual_intervention=False,
                    last_error="",
                    song_name=song_meta.song_name,
                    artist=song_meta.artist,
                )
                manager.save_state(paths, state)

                if current_page >= state.requested_latest_pages:
                    break

                await self.scraper.wait_random_delay(page)

            state = replace(state, phase="completed", needs_manual_intervention=False, last_error="")
            manager.save_state(paths, state)
            export_path = build_export_file_path(paths.task_dir, state.song_id, datetime.now())
            return self.exporter.export(paths=paths, output_file=export_path)
        except ManualInterventionRequired:
            print("已保存断点。你处理完风控或登录问题后，可在菜单中选择“从断点继续采集”。")
            return None
        finally:
            await session.close()

    async def _wait_for_manual_resolution(
        self,
        *,
        frame,
        state: TaskState,
        paths: TaskPaths,
        manager: TaskWorkspaceManager,
    ) -> None:
        while True:
            try:
                await self.scraper.assert_comment_area_readable(frame)
                if state.needs_manual_intervention or state.last_error:
                    state = replace(state, needs_manual_intervention=False, last_error="")
                    manager.save_state(paths, state)
                return
            except ManualInterventionRequired as error:
                state = replace(state, needs_manual_intervention=True, last_error=str(error), phase="paused")
                manager.save_state(paths, state)
                print(f"\n{error}")
                choice = input("处理完后按回车继续，输入 q 则保存断点退出：").strip().lower()
                if choice == "q":
                    raise

    async def _jump_to_latest_page(self, frame, target_page: int) -> None:
        """续跑时从第一页重新点击到目标页。"""

        for _ in range(1, target_page):
            has_next = await self.scraper.click_next_page(frame)
            if not has_next:
                return
            await frame.wait_for_timeout(1200)
