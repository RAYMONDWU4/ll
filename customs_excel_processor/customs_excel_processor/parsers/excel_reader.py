from __future__ import annotations

import logging
from pathlib import Path
from typing import Iterable

import pandas as pd

from customs_excel_processor.models.schemas import Record
from customs_excel_processor.utils.text_utils import normalize_key, normalize_text, parse_decimal

logger = logging.getLogger(__name__)

HEADER_ALIASES: dict[str, str] = {
    "partnumber": "part_number",
    "partno": "part_number",
    "pn": "part_number",
    "description": "description",
    "desc": "description",
    "goodsdescription": "description",
    "qty": "qty",
    "quantity": "qty",
    "数量": "qty",
    "amount/кол-во(pcs/шт)": "qty",
    "unitprice": "unit_price",
    "price": "unit_price",
    "单价": "unit_price",
    "amount": "amount",
    "金额": "amount",
    "g.w": "g_w",
    "gw": "g_w",
    "grossweight": "g_w",
    "n.w": "n_w",
    "nw": "n_w",
    "netweight": "n_w",
    "volume": "meas",
    "meas": "meas",
    "cbm": "meas",
}

REQUIRED_FIELDS = {"description", "part_number", "qty", "unit_price", "amount", "g_w", "n_w", "meas"}


class InputExcelParser:
    def __init__(self, header_aliases: dict[str, str] | None = None) -> None:
        self.header_aliases = header_aliases or HEADER_ALIASES

    def parse_input_workbook(self, path: Path) -> tuple[list[Record], list[Record]]:
        sheets = pd.read_excel(path, sheet_name=None, dtype=object)
        if len(sheets) != 2:
            raise ValueError(f"Expected exactly 2 sheets in {path}, found {len(sheets)}.")
        sheet_names = list(sheets.keys())
        logger.info("Loaded input workbook '%s' with sheets: %s", path, sheet_names)
        return (
            self._parse_sheet(sheets[sheet_names[0]], sheet_names[0]),
            self._parse_sheet(sheets[sheet_names[1]], sheet_names[1]),
        )

    def parse_generic_table(self, path: Path, preferred_sheet: str | None = None) -> pd.DataFrame:
        sheets = pd.read_excel(path, sheet_name=None, dtype=object)
        if preferred_sheet and preferred_sheet in sheets:
            return sheets[preferred_sheet]
        return next(iter(sheets.values()))

    def _parse_sheet(self, frame: pd.DataFrame, sheet_name: str) -> list[Record]:
        normalized = frame.rename(columns=self._normalize_headers)
        missing = {"description"} - set(normalized.columns)
        if missing:
            raise ValueError(f"Sheet '{sheet_name}' is missing required columns: {sorted(missing)}")

        records: list[Record] = []
        for idx, row in normalized.iterrows():
            description = normalize_text(row.get("description"))
            if not description:
                continue
            record = Record(
                part_number=normalize_text(row.get("part_number")),
                description=description,
                qty=parse_decimal(row.get("qty")),
                unit_price=parse_decimal(row.get("unit_price")),
                amount=parse_decimal(row.get("amount")),
                g_w=parse_decimal(row.get("g_w")),
                n_w=parse_decimal(row.get("n_w")),
                meas=parse_decimal(row.get("meas")),
            )
            records.append(record)
        logger.info("Parsed %s usable rows from sheet '%s'.", len(records), sheet_name)
        return records

    def _normalize_headers(self, header: object) -> str:
        normalized = normalize_key(header)
        return self.header_aliases.get(normalized, normalize_text(header))


def find_column(frame: pd.DataFrame, aliases: Iterable[str]) -> str | None:
    normalized_map = {normalize_key(column): str(column) for column in frame.columns}
    for alias in aliases:
        hit = normalized_map.get(normalize_key(alias))
        if hit:
            return hit
    return None
