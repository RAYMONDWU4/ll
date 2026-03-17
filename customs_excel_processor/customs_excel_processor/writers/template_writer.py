from __future__ import annotations

import logging
import shutil
from math import ceil
from pathlib import Path
from typing import Iterable

import xlwings as xw

from customs_excel_processor.models.schemas import ClassifiedItem
from customs_excel_processor.utils.text_utils import decimal_to_output

logger = logging.getLogger(__name__)

YELLOW_RGB = (255, 245, 157)


class TemplateWriter:
    def write(self, template_path: Path, output_path: Path, items: list[ClassifiedItem]) -> int:
        shutil.copy2(template_path, output_path)
        app = xw.App(visible=False, add_book=False)
        app.display_alerts = False
        app.screen_updating = False
        declaration_sheet_count = 1
        try:
            workbook = app.books.open(str(output_path))
            self._fill_invoice(workbook.sheets["发票"], items)
            self._fill_packing_list(workbook.sheets["装箱单"], items)
            declaration_sheet_count = self._fill_customs_declaration(workbook, items)
            self._fill_declaration_elements(workbook.sheets["申报要素"], items)
            workbook.save()
            workbook.close()
            return declaration_sheet_count
        except Exception:
            logger.exception("Failed while writing template workbook.")
            raise
        finally:
            app.quit()

    def _fill_invoice(self, sheet: xw.Sheet, items: list[ClassifiedItem]) -> None:
        self._prepare_rows(sheet, start_row=14, item_count=len(items), copy_until_col=8)
        for offset, item in enumerate(items):
            row = 14 + offset
            values = {
                "A": item.record.part_number,
                "C": item.goods_result.goods,
                "D": item.record.description,
                "F": decimal_to_output(item.record.qty),
                "G": decimal_to_output(item.record.unit_price),
                "H": decimal_to_output(item.record.amount),
            }
            self._write_row(sheet, row, values)

    def _fill_packing_list(self, sheet: xw.Sheet, items: list[ClassifiedItem]) -> None:
        self._prepare_rows(sheet, start_row=16, item_count=len(items), copy_until_col=8)
        for offset, item in enumerate(items):
            row = 16 + offset
            values = {
                "A": item.record.part_number,
                "C": item.goods_result.goods,
                "D": item.record.description,
                "E": decimal_to_output(item.record.qty),
                "F": decimal_to_output(item.record.g_w),
                "G": decimal_to_output(item.record.n_w),
                "H": decimal_to_output(item.record.meas),
            }
            self._write_row(sheet, row, values)

    def _fill_customs_declaration(self, workbook: xw.Book, items: list[ClassifiedItem]) -> int:
        page_size = 45
        pages = ceil(len(items) / page_size) if items else 1
        base_sheet = workbook.sheets["报关单"]
        if pages > 1:
            base_sheet.name = "报关单1"
        for page_index in range(1, pages):
            copied = base_sheet.copy(after=workbook.sheets[-1], name=f"报关单{page_index + 1}")
            self._clear_data_rows(copied, 10, 54, "B:H")
        target_sheets = [workbook.sheets["报关单"]] if pages == 1 else [workbook.sheets[f"报关单{i}"] for i in range(1, pages + 1)]
        for page_index, sheet in enumerate(target_sheets):
            chunk = items[page_index * page_size : (page_index + 1) * page_size]
            self._clear_data_rows(sheet, 10, 54, "B:H")
            for offset, item in enumerate(chunk):
                row = 10 + offset
                values = {
                    "B": item.record.part_number,
                    "C": item.goods_result.goods,
                    "D": item.record.description,
                    "E": decimal_to_output(item.record.qty),
                    "G": decimal_to_output(item.record.unit_price),
                    "H": decimal_to_output(item.record.amount),
                }
                self._write_row(sheet, row, values)
        return pages

    def _fill_declaration_elements(self, sheet: xw.Sheet, items: list[ClassifiedItem]) -> None:
        self._prepare_rows(sheet, start_row=3, item_count=len(items), copy_until_col=5)
        for offset, item in enumerate(items):
            row = 3 + offset
            values = {
                "B": item.hscode,
                "C": item.goods_result.goods,
                "D": item.declaration_elements,
                "E": item.dual_use_flag,
            }
            self._write_row(sheet, row, values)
            hscode_cell = sheet.range(f"B{row}")
            hscode_cell.color = YELLOW_RGB if item.yellow_highlight_required else None

    def _prepare_rows(self, sheet: xw.Sheet, start_row: int, item_count: int, copy_until_col: int) -> None:
        if item_count <= 1:
            self._remove_yellow_fill_from_range(sheet, start_row, start_row + 1, copy_until_col)
            return
        for index in range(1, item_count):
            target_row = start_row + index
            sheet.range(f"{target_row}:{target_row}").insert(shift="down")
            source_range = sheet.range((start_row, 1), (start_row, copy_until_col))
            source_range.copy(sheet.range((target_row, 1)))
            if sheet.range((start_row, 1), (start_row, 1)).row_height:
                sheet.range(f"{target_row}:{target_row}").row_height = sheet.range(f"{start_row}:{start_row}").row_height
            self._remove_yellow_fill_from_range(sheet, target_row, target_row, copy_until_col)
        self._remove_yellow_fill_from_range(sheet, start_row, start_row, copy_until_col)

    def _remove_yellow_fill_from_range(self, sheet: xw.Sheet, start_row: int, end_row: int, end_col: int) -> None:
        for row in range(start_row, end_row + 1):
            for col in range(1, end_col + 1):
                cell = sheet.range((row, col))
                color = cell.color
                if color and tuple(int(v) for v in color) == YELLOW_RGB:
                    cell.color = None

    def _write_row(self, sheet: xw.Sheet, row: int, values: dict[str, object]) -> None:
        for column, value in values.items():
            sheet.range(f"{column}{row}").value = value

    def _clear_data_rows(self, sheet: xw.Sheet, start_row: int, end_row: int, cell_range: str) -> None:
        start_col, end_col = cell_range.split(":")
        for row in range(start_row, end_row + 1):
            for column in self._columns_between(start_col, end_col):
                sheet.range(f"{column}{row}").value = None

    @staticmethod
    def _columns_between(start: str, end: str) -> Iterable[str]:
        for index in range(ord(start), ord(end) + 1):
            yield chr(index)
