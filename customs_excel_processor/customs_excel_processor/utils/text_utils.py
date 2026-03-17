from __future__ import annotations

import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Iterable, Optional


def normalize_text(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    text = re.sub(r"\s+", " ", text)
    return text


def normalize_key(value: Any) -> str:
    text = normalize_text(value).lower()
    text = text.replace("_", "").replace(" ", "")
    return text


def parse_decimal(value: Any) -> Optional[Decimal]:
    if value is None:
        return None
    text = normalize_text(value)
    if not text or text.lower() in {"nan", "none", "null"}:
        return None
    text = text.replace(",", "")
    try:
        return Decimal(text)
    except InvalidOperation:
        return None


def decimal_to_output(value: Optional[Decimal]) -> Any:
    if value is None:
        return ""
    if value == value.to_integral():
        return int(value)
    return float(value)


def comparable_value(value: Any) -> str:
    decimal_value = parse_decimal(value)
    if decimal_value is not None:
        return format(decimal_value.normalize(), "f")
    return normalize_text(value)


def first_non_empty(values: Iterable[Any]) -> str:
    for value in values:
        normalized = normalize_text(value)
        if normalized:
            return normalized
    return ""


def parse_datetime(value: Any) -> Optional[datetime]:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    text = normalize_text(value)
    if not text:
        return None
    for fmt in (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d",
        "%Y/%m/%d %H:%M:%S",
        "%Y/%m/%d",
        "%d/%m/%Y",
    ):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


def digits_only(value: Any) -> str:
    return re.sub(r"\D", "", normalize_text(value))


def json_block(text: str) -> str:
    match = re.search(r"\{.*\}", text, re.S)
    return match.group(0) if match else text
