from __future__ import annotations

import logging

from customs_excel_processor.models.schemas import DeclarationElementsResult, HistoryRecord
from customs_excel_processor.parsers.history_repository import HistoryRepository
from customs_excel_processor.prompts.templates import DECLARATION_ELEMENTS_PROMPT
from customs_excel_processor.services.llm_client import LLMClient
from customs_excel_processor.utils.text_utils import normalize_text

logger = logging.getLogger(__name__)


class DeclarationElementsService:
    def __init__(self, history_repository: HistoryRepository, llm_client: LLMClient) -> None:
        self.history_repository = history_repository
        self.llm_client = llm_client

    def resolve(self, goods: str, description: str, hscode: str, history_hint: HistoryRecord | None) -> tuple[str, str]:
        if history_hint and history_hint.declaration_elements:
            return history_hint.declaration_elements, "history"

        exact_description = self.history_repository.find_exact_description(description)
        if exact_description and exact_description.hscode == hscode and exact_description.declaration_elements:
            return exact_description.declaration_elements, "history"

        exact_goods = self.history_repository.find_exact_goods_description(goods, description)
        if exact_goods and exact_goods.hscode == hscode and exact_goods.declaration_elements:
            return exact_goods.declaration_elements, "history"

        try:
            result = self._generate(goods, hscode)
            return normalize_text(result.declaration_elements), "LLM"
        except Exception as exc:
            logger.exception(
                "Failed to generate declaration elements for description=%s hscode=%s: %s",
                description,
                hscode,
                exc,
            )
            return "", "pending"

    def _generate(self, goods: str, hscode: str) -> DeclarationElementsResult:
        prompt = f"hscode: {hscode}\ngoods: {goods}"
        return self.llm_client.chat_json(
            system_prompt=DECLARATION_ELEMENTS_PROMPT,
            user_prompt=prompt,
            response_model=DeclarationElementsResult,
        )
