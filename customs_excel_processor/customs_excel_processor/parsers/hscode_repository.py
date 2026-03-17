from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from customs_excel_processor.parsers.excel_reader import InputExcelParser, find_column
from customs_excel_processor.utils.text_utils import digits_only, normalize_text

logger = logging.getLogger(__name__)


class HSCodeRepository:
    def __init__(self, parser: InputExcelParser) -> None:
        self.parser = parser
        self.records: list[dict[str, str]] = []

    def load(self, path: Path, preferred_sheet: str | None = None) -> None:
        frame = self.parser.parse_generic_table(path, preferred_sheet)
        self.records = self._to_records(frame)
        logger.info("Loaded %s HS code library rows from %s.", len(self.records), path)

    def filter_candidates(self, goods: str) -> list[dict[str, str]]:
        goods_lower = normalize_text(goods).lower()
        if not goods_lower:
            return self.records[:]
        filtered = [
            row
            for row in self.records
            if goods_lower in row["search_blob"].lower()
        ]
        return filtered if filtered else self.records[:]

    def _to_records(self, frame: pd.DataFrame) -> list[dict[str, str]]:
        code_col = find_column(frame, ["hscode", "hs code", "customs commodity code", "商品编码"])
        if not code_col:
            raise ValueError("HS code library is missing an hscode/customs commodity code column.")
        description_col = find_column(frame, ["description", "goods description", "商品名称"])
        goods_col = find_column(frame, ["goods", "category", "material", "品名"])
        records: list[dict[str, str]] = []
        for _, row in frame.iterrows():
            code = digits_only(row.get(code_col))
            if not code:
                continue
            description = normalize_text(row.get(description_col)) if description_col else ""
            goods = normalize_text(row.get(goods_col)) if goods_col else ""
            search_blob = " | ".join(filter(None, [code, description, goods]))
            records.append(
                {
                    "hscode": code,
                    "description": description,
                    "goods": goods,
                    "search_blob": search_blob,
                }
            )
        return records
