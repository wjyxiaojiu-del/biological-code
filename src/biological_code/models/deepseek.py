"""DeepSeek API client with V4-Pro / V4-Flash support."""

from typing import Any

from openai import AsyncOpenAI, OpenAI

from biological_code.config import get_settings
from biological_code.exceptions import LLMError

# Valid reasoning_effort values for V4-Pro thinking mode
_VALID_REASONING_EFFORTS = {"low", "medium", "high", "max", "xhigh", "none"}

# Module-level singleton instance
_deepseek_client_instance: "DeepSeekClient | None" = None


def get_deepseek_client() -> "DeepSeekClient":
    """Return the singleton DeepSeekClient instance."""
    global _deepseek_client_instance
    if _deepseek_client_instance is None:
        _deepseek_client_instance = DeepSeekClient()
    return _deepseek_client_instance


class DeepSeekClient:
    """Unified client for DeepSeek V4 series models.

    Supports both synchronous and asynchronous calls.
    Automatically routes between Pro and Flash based on task complexity.
    """

    def __init__(self) -> None:
        self._settings = get_settings()
        self._client: OpenAI | None = None
        self._async_client: AsyncOpenAI | None = None
        self.pro_model = self._settings.deepseek_default_model
        self.flash_model = self._settings.deepseek_flash_model

    @property
    def is_available(self) -> bool:
        """Check if the API key is configured."""
        return bool(self._settings.deepseek_api_key)

    def _get_client(self) -> OpenAI:
        """Lazy-init sync client."""
        if self._client is None:
            if not self._settings.deepseek_api_key:
                raise LLMError(
                    "DeepSeek API key is not set.\n"
                    "  Fix: create a .env file with:\n"
                    "    DEEPSEEK_API_KEY=sk-your-key-here\n"
                    "  Or set the environment variable:\n"
                    "    set DEEPSEEK_API_KEY=sk-your-key-here  (Windows)\n"
                    "    export DEEPSEEK_API_KEY=sk-your-key-here  (Linux/Mac)"
                )
            self._client = OpenAI(
                api_key=self._settings.deepseek_api_key,
                base_url=self._settings.deepseek_base_url,
            )
        return self._client

    def _get_async_client(self) -> AsyncOpenAI:
        """Lazy-init async client."""
        if self._async_client is None:
            if not self._settings.deepseek_api_key:
                raise LLMError(
                    "DeepSeek API key is not set. "
                    "Please set DEEPSEEK_API_KEY in your .env file."
                )
            self._async_client = AsyncOpenAI(
                api_key=self._settings.deepseek_api_key,
                base_url=self._settings.deepseek_base_url,
            )
        return self._async_client

    def chat(
        self,
        messages: list[dict[str, Any]],
        model: str | None = None,
        temperature: float = 0.3,
        max_tokens: int = 4096,
        tools: list[dict[str, Any]] | None = None,
        reasoning_effort: str | None = None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Send a chat completion request.

        Args:
            messages: List of message dicts with 'role' and 'content'.
                May also contain 'tool_calls' or 'reasoning_content'.
            model: Model name override. Defaults to Pro model.
            temperature: Sampling temperature (0-2).
            max_tokens: Maximum tokens to generate.
            tools: Optional list of tool definitions for function calling.
            reasoning_effort: 'none', 'high', or 'max' (V4-Pro thinking mode).
            **kwargs: Additional OpenAI-compatible parameters.

        Returns:
            The API response dict.

        Raises:
            LLMError: If the API call fails.
        """
        model = model or self.pro_model

        # Build request payload
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"

        # V4-Pro thinking mode
        if reasoning_effort and model == self.pro_model:
            if reasoning_effort not in _VALID_REASONING_EFFORTS:
                raise LLMError(
                    f"Invalid reasoning_effort: '{reasoning_effort}'. "
                    f"Valid values: {', '.join(sorted(_VALID_REASONING_EFFORTS))}"
                )
            payload["reasoning_effort"] = reasoning_effort

        payload.update(kwargs)

        try:
            response = self._get_client().chat.completions.create(**payload)
            return response.model_dump()  # type: ignore[no-any-return]
        except Exception as e:
            raise LLMError(f"DeepSeek API call failed: {e}") from e

    def quick_chat(
        self,
        messages: list[dict[str, Any]],
        max_tokens: int = 1024,
    ) -> str:
        """Fast chat using V4-Flash for simple queries.

        Returns:
            The generated text content.
        """
        response = self.chat(
            messages=messages,
            model=self.flash_model,
            max_tokens=max_tokens,
        )
        content = response.get("choices", [{}])[0].get("message", {}).get("content")
        if not content:
            raise LLMError("DeepSeek returned empty response")
        return content  # type: ignore[no-any-return]

    async def achat(
        self,
        messages: list[dict[str, Any]],
        model: str | None = None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Async version of chat."""
        model = model or self.pro_model
        payload = {
            "model": model,
            "messages": messages,
            "temperature": kwargs.get("temperature", 0.3),
            "max_tokens": kwargs.get("max_tokens", 4096),
        }
        if "tools" in kwargs:
            payload["tools"] = kwargs["tools"]
            payload["tool_choice"] = "auto"

        try:
            response = await self._get_async_client().chat.completions.create(**payload)
            return response.model_dump()  # type: ignore[no-any-return]
        except Exception as e:
            raise LLMError(f"Async DeepSeek API call failed: {e}") from e
