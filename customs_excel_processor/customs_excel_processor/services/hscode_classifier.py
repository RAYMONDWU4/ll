from __future__ import annotations

import logging

from customs_excel_processor.models.schemas import HSCodeSelectionResult, HistoryRecord, Record
from customs_excel_processor.parsers.history_repository import HistoryRepository
from customs_excel_processor.parsers.hscode_repository import HSCodeRepository
from customs_excel_processor.prompts.templates import HSCODE_SELECTION_PROMPT
from customs_excel_processor.services.llm_client import LLMClient

logger = logging.getLogger(__name__)


class HSCodeClassifier:
    def __init__(
        self,
        history_repository: HistoryRepository,
        hscode_repository: HSCodeRepository,
        llm_client: LLMClient,
    ) -> None:
        self.history_repository = history_repository
        self.hscode_repository = hscode_repository
        self.llm_client = llm_client

    def classify(self, record: Record, goods: str) -> tuple[str, str, str, bool, HistoryRecord | None]:
        history_hit = self.history_repository.find_exact_goods_description(goods, record.description)
        if history_hit and history_hit.hscode:
            return (
                history_hit.hscode,
                "history",
                "history_exact_goods_description",
                bool(history_hit.yellow_highlight_required),
                history_hit,
            )

        history_hit = self.history_repository.find_exact_description(record.description)
        if history_hit and history_hit.hscode:
            return (
                history_hit.hscode,
                "history",
                "history_exact_description",
                bool(history_hit.yellow_highlight_required),
                history_hit,
            )

        history_hit = self.history_repository.find_fuzzy_description(record.description)
        if history_hit and history_hit.hscode:
            return (
                history_hit.hscode,
                "history",
                "history_fuzzy_description",
                bool(history_hit.yellow_highlight_required),
                history_hit,
            )

        candidates = self.hscode_repository.filter_candidates(goods)
        if not candidates:
            return "", "pending", "no_candidates", False, None

        selected = self._select_with_llm(record.description, goods, candidates)
        if not selected.selected_hscode:
            return "", "pending", "llm_failed_to_select", False, None

        yellow = len(candidates) > 1
        return (
            selected.selected_hscode,
            "hs-code-candidate-selection",
            "hscode_library_goods_filter_llm_selection",
            yellow,
            None,
        )

    def _select_with_llm(
        self,
        description: str,
        goods: str,
        candidates: list[dict[str, str]],
    ) -> HSCodeSelectionResult:
        candidate_lines = [
            f"- {item['hscode']} | goods={item['goods']} | description={item['description']}"
            for item in candidates[:100]
        ]
        prompt = "\n".join(
            [
                f"description: {description}",
                f"goods: {goods}",
                "candidates:",
                *candidate_lines,
            ]
        )
        return self.llm_client.chat_json(
            system_prompt=HSCODE_SELECTION_PROMPT,
            user_prompt=prompt,
            response_model=HSCodeSelectionResult,
        )
