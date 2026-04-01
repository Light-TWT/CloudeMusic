"""交互式命令行入口。"""

from __future__ import annotations

from pathlib import Path

from cloudemusic.app import CrawlerApplication
from enum import Enum

from cloudemusic.constants import APP_NAME
from cloudemusic.parser import parse_song_id_from_url


class MenuAction(Enum):
    """交互菜单项。"""

    INITIALIZE_LOGIN = "1"
    START_NEW_TASK = "2"
    RESUME_TASK = "3"
    EXPORT_XLSX = "4"
    CLEANUP_INTERMEDIATE_FILES = "5"
    EXIT = "0"


def parse_menu_action(raw_value: str) -> MenuAction:
    """将用户输入转换为菜单动作。"""

    normalized = raw_value.strip()
    for action in MenuAction:
        if action.value == normalized:
            return action
    raise ValueError("无效的菜单选项。")


def validate_latest_pages(raw_value: str) -> int:
    """校验最新评论页数输入。"""

    try:
        pages = int(raw_value.strip())
    except ValueError as error:
        raise ValueError("页数必须是正整数。") from error

    if pages <= 0:
        raise ValueError("页数必须是正整数。")
    return pages


def print_menu() -> None:
    """打印主菜单。"""

    print(f"\n{APP_NAME}")
    print("1. 初始化/更新浏览器登录态")
    print("2. 新建采集任务")
    print("3. 从断点继续采集")
    print("4. 将已有原始数据导出为 Excel")
    print("5. 清理中间文件")
    print("0. 退出")


def main() -> None:
    """程序入口。"""

    application = CrawlerApplication(project_root=Path(__file__).resolve().parents[2])

    while True:
        print_menu()
        try:
            action = parse_menu_action(input("请选择操作："))
        except ValueError as error:
            print(error)
            continue

        if action is MenuAction.EXIT:
            print("已退出。")
            return

        if action is MenuAction.INITIALIZE_LOGIN:
            try:
                application.initialize_login()
            except Exception as error:  # pragma: no cover - 面向真实交互的兜底
                print(f"初始化登录态失败：{error}")
            continue

        if action is MenuAction.START_NEW_TASK:
            song_url = input("请输入网易云歌曲链接：").strip()
            try:
                latest_pages = validate_latest_pages(input("请输入要采集的最新评论页数："))
                exported = application.run_new_task(song_url=song_url, latest_pages=latest_pages)
                if exported:
                    print(f"采集完成，已导出到：{exported}")
            except Exception as error:  # pragma: no cover - 面向真实交互的兜底
                print(f"采集失败：{error}")
            continue

        if action is MenuAction.RESUME_TASK:
            task_id = input("请输入要续跑的歌曲 ID（直接回车则列出任务）：").strip()
            if not task_id:
                print("当前任务：", ", ".join(application.list_available_tasks()) or "无")
                task_id = input("请输入歌曲 ID：").strip()
            try:
                exported = application.resume_task(song_id=task_id)
                if exported:
                    print(f"续跑完成，已导出到：{exported}")
            except Exception as error:  # pragma: no cover - 面向真实交互的兜底
                print(f"续跑失败：{error}")
            continue

        if action is MenuAction.EXPORT_XLSX:
            task_id = input("请输入要导出的歌曲 ID 或歌曲链接：").strip()
            try:
                if task_id.startswith("http"):
                    task_id = parse_song_id_from_url(task_id)
                exported = application.export_task(song_id=task_id)
                print(f"导出完成：{exported}")
            except Exception as error:  # pragma: no cover - 面向真实交互的兜底
                print(f"导出失败：{error}")
            continue

        if action is MenuAction.CLEANUP_INTERMEDIATE_FILES:
            task_id = input("请输入要清理的歌曲 ID：").strip()
            try:
                removed_count = application.cleanup_task(song_id=task_id)
                print(f"已删除 {removed_count} 个中间文件。")
            except Exception as error:  # pragma: no cover - 面向真实交互的兜底
                print(f"清理失败：{error}")
