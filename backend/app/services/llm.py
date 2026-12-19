from collections.abc import Mapping, Sequence
from typing import Protocol

import httpx

from app.core.config import settings


class LLMProviderError(Exception):
    def __init__(self, message: str, *, status_code: int = 502) -> None:
        super().__init__(message)
        self.status_code = status_code


class LLMClient(Protocol):
    def complete(
        self,
        messages: Sequence[Mapping[str, str]],
        *,
        json_mode: bool = False,
    ) -> str: ...


class OpenAICompatibleClient:
    def complete(
        self,
        messages: Sequence[Mapping[str, str]],
        *,
        json_mode: bool = False,
    ) -> str:
        if not settings.llm_api_key and "api.openai.com" in settings.llm_base_url:
            raise LLMProviderError(
                "Configure LLM_API_KEY before using the research chat.",
                status_code=503,
            )

        headers = {"Content-Type": "application/json"}
        if settings.llm_api_key:
            headers["Authorization"] = f"Bearer {settings.llm_api_key}"
        payload: dict[str, object] = {
            "model": settings.llm_model,
            "messages": list(messages),
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        try:
            response = httpx.post(
                f"{settings.llm_base_url.rstrip('/')}/chat/completions",
                headers=headers,
                json=payload,
                timeout=settings.llm_timeout_seconds,
            )
        except httpx.RequestError as error:
            raise LLMProviderError("The configured LLM provider could not be reached.") from error

        if not response.is_success:
            raise LLMProviderError(
                f"The configured LLM provider returned HTTP {response.status_code}."
            )
        try:
            content = response.json()["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as error:
            raise LLMProviderError(
                "The configured LLM provider returned an invalid chat response."
            ) from error
        if not isinstance(content, str) or not content.strip():
            raise LLMProviderError(
                "The configured LLM provider returned an empty chat response."
            )
        return content.strip()
