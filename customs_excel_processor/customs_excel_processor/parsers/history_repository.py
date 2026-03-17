from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

import pandas as pd
from rapidfuzz import fuzz

from customs_excel_processor.models.schemas import HistoryRecord
from customs_excel_processor.parsers.excel_reader import InputExcelParser, find_column
from customs_excel_processor.utils.text_utils import normalize_text, parse_datetime

logger = logging.getLogger(__name__)


class HistoryRepository:
    def __init__(self, parser: InputExcelParser, fuzzy_match_threshold: int = 85) -> None:
        self.parser = parser
        self.fuzzy_match_threshold = fuzzy_match_threshold
        self.records: list[HistoryRecord] = []

    def load(self, path: Path, preferred_sheet: str | None = None) -> None:
        frame = self.parser.parse_generic_table(path, preferred_sheet)
        self.records = self._to_records(frame)
        logger.info("Loaded %s history records from %s.", len(self.records), path)

    def find_exact_goods_description(self, goods: str, description: str) -> Optional[HistoryRecord]:
        candidates = [
            record
            for record in self.records
            if normalize_text(record.goods).lower() == normalize_text(goods).lower()
            and normalize_text(record.description).lower() == normalize_text(description).lower()
        ]
        return self._latest(candidates)

    def find_exact_description(self, description: str) -> Optional[HistoryRecord]:
        candidates = [
            record
            for record in self.records
            if normalize_text(record.description).lower() == normalize_text(description).lower()
        ]
        return self._latest(candidates)

    def find_fuzzy_description(self, description: str) -> Optional[HistoryRecord]:
        matches: list[tuple[int, HistoryRecord]] = []
        for record in self.records:
            score = fuzz.ratio(normalize_text(description).lower(), normalize_text(record.description).lower())
            if score >= self.fuzzy_match_threshold:
                matches.append((score, record))
        if not matches:
            return None
        matches.sort(key=lambda item: (item[0], self._sort_datetime(item[1])), reverse=True)
        return matches[0][1]

    def _latest(self, records: list[HistoryRecord]) -> Optional[HistoryRecord]:
        if not records:
            return None
        return sorted(records, key=self._sort_datetime, reverse=True)[0]

    @staticmethod
    def _sort_datetime(record: HistoryRecord):
        return record.updated_at or record.created_at or parse_datetime("1900-01-01")

    def _to_records(self, frame: pd.DataFrame) -> list[HistoryRecord]:
        column_map = {
            "description": find_column(frame, ["description", "desc"]),
            "goods": find_column(frame, ["goods", "material", "category"]),
            "hscode": find_column(frame, ["hscode", "hs code", "customs commodity code"]),
            "declaration_elements": find_column(frame, ["declaration elements", "申报要素"]),
            "dual_use_flag": find_column(frame, ["dual-use flag", "dual use", "两用物项"]),
            "source": find_column(frame, ["source"]),
            "yellow": find_column(frame, ["yellow-highlight-required", "yellow highlight required"]),
            "matching_strategy": find_column(frame, ["matching_strategy", "matching strategy"]),
            "updated_at": find_column(frame, ["updated_at", "updated at"]),
            "created_at": find_column(frame, ["created_at", "created at"]),
        }
        records: list[HistoryRecord] = []
        for _, row in frame.iterrows():
            description = normalize_text(row.get(column_map["description"])) if column_map["description"] else ""
            if not description:
                continue
            yellow_value = normalize_text(row.get(column_map["yellow"])) if column_map["yellow"] else ""
            records.append(
                HistoryRecord(
                    description=description,
                    goods=normalize_text(row.get(column_map["goods"])) if column_map["goods"] else "",
                    hscode=normalize_text(row.get(column_map["hscode"])) if column_map["hscode"] else "",
                    declaration_elements=normalize_text(row.get(column_map["declaration_elements"]))
                    if column_map["declaration_elements"]
                    else "",
                    dual_use_flag=normalize_text(row.get(column_map["dual_use_flag"])) if column_map["dual_use_flag"] else "",
                    source=normalize_text(row.get(column_map["source"])) if column_map["source"] else "",
                    yellow_highlight_required=yellow_value.lower() in {"1", "true", "yes", "y"},
                    matching_strategy=normalize_text(row.get(column_map["matching_strategy"]))
                    if column_map["matching_strategy"]
                    else "",
                    updated_at=parse_datetime(row.get(column_map["updated_at"])) if column_map["updated_at"] else None,
                    created_at=parse_datetime(row.get(column_map["created_at"])) if column_map["created_at"] else None,
                )
            )
        return records
