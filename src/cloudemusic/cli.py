"""交互式命令行入口。"""

from __future__ import annotations

import argparse
from pathlib import Path

from cloudemusic.app import CrawlerApplication

from cloudemusic.constants import APP_NAME
from cloudemusic.parser import parse_song_id_from_url


def validate_latest_pages(raw_value: str) -> int:
    """校验最新评论页数输入。"""

    try:
        pages = int(raw_value.strip())
    except ValueError as error:
        raise ValueError("页数必须是正整数。") from error

    if pages <= 0:
        raise ValueError("页数必须是正整数。")
    return pages


def main() -> None:
    """程序入口。"""

    parser = argparse.ArgumentParser(description=APP_NAME)
    subparsers = parser.add_subparsers(dest="command")
    subparsers.add_parser("init", help="初始化/更新浏览器登录态")
    subparsers.add_parser("list", help="列出可用的任务")
    (
        subparsers.add_parser("start", help="新建采集任务")
        .add_argument("url", type=str, help="目标 url")
    )
    (
        subparsers.add_parser("resume", help="从断点继续采集")
        .add_argument("task_id", type=str, help="目标 task id")
    )
    (
        subparsers.add_parser("export", help="将已有原始数据导出为 Excel")
        .add_argument("task_id", type=str, help="目标 task id")
    )
    (
        subparsers.add_parser("clean", help="清理中间文件")
        .add_argument("task_id", type=str, help="目标 task id")
    )
    args = parser.parse_args()
    
    application = CrawlerApplication(project_root=Path(__file__).resolve().parents[2])

    if args.command == "init":
        try:
            application.initialize_login()
        except Exception as error:  # pragma: no cover - 面向真实交互的兜底
            print(f"初始化登录态失败：{error}")

    elif args.command == "list":
        print("当前任务：", ", ".join(application.list_available_tasks()) or "无")

    elif args.command == "start":
        song_url = args.url.strip()
        try:
            latest_pages = validate_latest_pages(input("请输入要采集的最新评论页数："))
            exported = application.run_new_task(song_url=song_url, latest_pages=latest_pages)
            if exported:
                print(f"采集完成，已导出到：{exported}")
        except Exception as error:  # pragma: no cover - 面向真实交互的兜底
            print(f"采集失败：{error}")

    elif args.command == "resume":
        task_id = args.task_id.strip()
        try:
            exported = application.resume_task(song_id=task_id)
            if exported:
                print(f"续跑完成，已导出到：{exported}")
        except Exception as error:  # pragma: no cover - 面向真实交互的兜底
            print(f"续跑失败：{error}")

    elif args.command == "export":
        task_id = args.task_id.strip()
        try:
            if task_id.startswith("http"):
                task_id = parse_song_id_from_url(task_id)
            exported = application.export_task(song_id=task_id)
            print(f"导出完成：{exported}")
        except Exception as error:  # pragma: no cover - 面向真实交互的兜底
            print(f"导出失败：{error}")

    elif args.command == "clean":
        task_id = args.task_id.strip()
        try:
            removed_count = application.cleanup_task(song_id=task_id)
            print(f"已删除 {removed_count} 个中间文件。")
        except Exception as error:  # pragma: no cover - 面向真实交互的兜底
            print(f"清理失败：{error}")

    else:
        parser.print_help()


if __name__ == "__main__":
    main()