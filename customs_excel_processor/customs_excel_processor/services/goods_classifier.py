from __future__ import annotations

from customs_excel_processor.models.schemas import GoodsInferenceResult
from customs_excel_processor.prompts.templates import GOODS_INFERENCE_PROMPT
from customs_excel_processor.services.llm_client import LLMClient


class GoodsClassifier:
    def __init__(self, llm_client: LLMClient) -> None:
        self.llm_client = llm_client

    def infer_goods(self, description: str) -> GoodsInferenceResult:
        prompt = f"description: {description}"
        return self.llm_client.chat_json(
            system_prompt=GOODS_INFERENCE_PROMPT,
            user_prompt=prompt,
            response_model=GoodsInferenceResult,
        )
