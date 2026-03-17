from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font

from customs_excel_processor.models.schemas import ConflictItem


class ConflictExcelWriter:
    def write(self, conflicts: list[ConflictItem], path: Path) -> Path:
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Conflicts"
        headers = ["description", "conflict_type", "sheet1_value", "sheet2_value", "explanation"]
        sheet.append(headers)
        for cell in sheet[1]:
            cell.font = Font(bold=True)
        for item in conflicts:
            sheet.append(
                [
                    item.description,
                    item.conflict_type,
                    item.sheet1_value,
                    item.sheet2_value,
                    item.explanation,
                ]
            )
        workbook.save(path)
        return path
