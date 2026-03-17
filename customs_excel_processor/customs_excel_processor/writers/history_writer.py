from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from customs_excel_processor.models.schemas import HistoryUpdateRecord

YELLOW_FILL = PatternFill(fill_type="solid", fgColor="FFF59D")


class HistoryUpdateWriter:
    def write(self, records: list[HistoryUpdateRecord], path: Path) -> Path:
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "history_updates"
        headers = [
            "description",
            "goods",
            "hscode",
            "declaration_elements",
            "dual_use_flag",
            "source",
            "yellow_highlight_required",
            "matching_strategy",
            "previous_record_date",
            "current_run_date",
            "action_type",
        ]
        sheet.append(headers)
        for cell in sheet[1]:
            cell.font = Font(bold=True)

        for row_index, record in enumerate(records, start=2):
            sheet.append(
                [
                    record.description,
                    record.goods,
                    record.hscode,
                    record.declaration_elements,
                    record.dual_use_flag,
                    record.source,
                    record.yellow_highlight_required,
                    record.matching_strategy,
                    record.previous_record_date.isoformat() if record.previous_record_date else "",
                    record.current_run_date.isoformat(),
                    record.action_type,
                ]
            )
            if record.yellow_highlight_required:
                sheet.cell(row=row_index, column=3).fill = YELLOW_FILL
        workbook.save(path)
        return path
