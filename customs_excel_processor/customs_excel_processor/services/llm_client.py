from __future__ import annotations

import json
import logging
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel

from customs_excel_processor.config import Settings
from customs_excel_processor.utils.text_utils import json_block

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class LLMClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def chat_json(self, system_prompt: str, user_prompt: str, response_model: type[T]) -> T:
        if not self.settings.llm_api_key:
            raise RuntimeError("LLM_API_KEY is not configured.")

        last_error: Exception | None = None
        for attempt in range(self.settings.llm_max_retries + 1):
            try:
                payload = {
                    "model": self.settings.llm_model,
                    "temperature": self.settings.llm_temperature,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "response_format": {"type": "json_object"},
                }
                headers = {
                    "Authorization": f"Bearer {self.settings.llm_api_key}",
                    "Content-Type": "application/json",
                }
                with httpx.Client(timeout=self.settings.llm_timeout_seconds) as client:
                    response = client.post(self.settings.llm_base_url, headers=headers, json=payload)
                    response.raise_for_status()
                content = self._extract_content(response.json())
                parsed = json.loads(json_block(content))
                return response_model.model_validate(parsed)
            except Exception as exc:
                last_error = exc
                logger.warning("LLM request failed on attempt %s/%s: %s", attempt + 1, self.settings.llm_max_retries + 1, exc)
        raise RuntimeError(f"LLM request failed after retries: {last_error}") from last_error

    @staticmethod
    def _extract_content(payload: dict[str, Any]) -> str:
        choices = payload.get("choices") or []
        if not choices:
            raise ValueError("LLM response does not contain choices.")
        message = choices[0].get("message") or {}
        content = message.get("content")
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            return "".join(part.get("text", "") for part in content if isinstance(part, dict))
        raise ValueError("Unsupported LLM response content format.")
