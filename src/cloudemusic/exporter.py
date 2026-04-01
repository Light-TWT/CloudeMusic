"""将 JSONL 原始评论导出为 Excel。"""

from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font

from cloudemusic.constants import COMMENT_COLUMNS
from cloudemusic.models import TaskPaths
from cloudemusic.storage import CommentStore


class ExcelExporter:
    """生成包含热门评论和最新评论两个工作表的 Excel 文件。"""

    def export(self, *, paths: TaskPaths, output_file: Path) -> Path:
        store = CommentStore(paths)
        workbook = Workbook()

        hot_sheet = workbook.active
        hot_sheet.title = "热门评论"
        latest_sheet = workbook.create_sheet("最新评论")

        self._write_sheet(hot_sheet, store.read_hot())
        self._write_sheet(latest_sheet, store.read_latest())

        output_file.parent.mkdir(parents=True, exist_ok=True)
        workbook.save(output_file)
        return output_file

    def _write_sheet(self, sheet, records: list[dict]) -> None:
        header_font = Font(name="Arial", bold=True)
        body_font = Font(name="Arial")

        for column_index, column_name in enumerate(COMMENT_COLUMNS, start=1):
            cell = sheet.cell(row=1, column=column_index, value=column_name)
            cell.font = header_font

        for row_index, record in enumerate(records, start=2):
            for column_index, column_name in enumerate(COMMENT_COLUMNS, start=1):
                cell = sheet.cell(row=row_index, column=column_index, value=record.get(column_name, ""))
                cell.font = body_font
