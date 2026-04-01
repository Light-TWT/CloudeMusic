"""浏览器路径解析与 Playwright 会话管理。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


class BrowserPathNotFoundError(FileNotFoundError):
    """未找到浏览器可执行文件时抛出。"""


def resolve_browser_executable(
    *,
    configured_path: str,
    candidate_paths: Iterable[str],
) -> Path:
    """优先使用用户配置，其次从候选列表中选择第一个存在的浏览器。"""

    configured = Path(configured_path).expanduser() if configured_path else None
    if configured and configured.exists():
        return configured

    for raw_path in candidate_paths:
        candidate = Path(raw_path).expanduser()
        if candidate.exists():
            return candidate

    raise BrowserPathNotFoundError("未找到可用的 Chrome 浏览器路径。")


def default_browser_candidate_paths() -> list[str]:
    """返回 Windows 环境下常见的浏览器安装路径。"""

    return [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ]


@dataclass
class BrowserSession:
    """持久化浏览器上下文，便于复用登录态。"""

    playwright: object
    context: object

    async def close(self) -> None:
        """关闭浏览器上下文，并释放 Playwright 资源。"""

        await self.context.close()
        await self.playwright.stop()


async def launch_persistent_browser(
    *,
    executable_path: Path,
    user_data_dir: Path,
    headless: bool = False,
) -> BrowserSession:
    """启动带持久化用户目录的可见浏览器。"""

    from playwright.async_api import async_playwright

    playwright = await async_playwright().start()
    context = await playwright.chromium.launch_persistent_context(
        user_data_dir=str(user_data_dir),
        executable_path=str(executable_path),
        headless=headless,
        viewport={"width": 1440, "height": 960},
    )
    return BrowserSession(playwright=playwright, context=context)
