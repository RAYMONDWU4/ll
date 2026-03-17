from __future__ import annotations

import logging
import re
from pathlib import Path

import pdfplumber

from customs_excel_processor.utils.text_utils import digits_only

logger = logging.getLogger(__name__)


class DualUsePDFRepository:
    def __init__(self) -> None:
        self.codes: set[str] = set()
        self.loaded = False
        self.failed = False

    def load(self, path: Path) -> None:
        try:
            extracted_codes: set[str] = set()
            with pdfplumber.open(path) as pdf:
                for page in pdf.pages:
                    text = page.extract_text() or ""
                    for match in re.findall(r"\b\d{8,10}\b", text):
                        extracted_codes.add(match)
            self.codes = extracted_codes
            self.loaded = True
            logger.info("Loaded %s dual-use customs codes from %s.", len(self.codes), path)
        except Exception as exc:
            self.failed = True
            logger.exception("Failed to parse dual-use PDF %s: %s", path, exc)

    def lookup(self, hscode: str) -> str:
        if not self.loaded:
            return ""
        code = digits_only(hscode)
        if not code:
            return ""
        if code in self.codes:
            return "yes"
        if any(code.startswith(candidate) or candidate.startswith(code) for candidate in self.codes):
            return "yes"
        return "no"
