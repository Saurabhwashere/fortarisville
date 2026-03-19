"""
llm_client.py — The ONLY file in the project that imports openai.

Provides async helpers for OpenAI chat completions (non-streaming and streaming).
"""

import json
import logging
import os
import time
from typing import AsyncGenerator

from openai import AsyncOpenAI, APIError, RateLimitError

logger = logging.getLogger(__name__)

_client: AsyncOpenAI | None = None


def _get_client() -> AsyncOpenAI:
    global _client
    if _client is None:
        _client = AsyncOpenAI()
    return _client


class LLMError(Exception):
    """Raised for any LLM-related error: API errors, rate limits, or JSON parse failures."""


async def complete(
    system: str,
    user: str,
    model: str | None = None,
    json_mode: bool = False,
) -> str:
    """
    Request a single chat completion from OpenAI.

    Args:
        system: The system prompt.
        user: The user prompt.
        model: Model to use; falls back to the AGENT_MODEL environment variable.
        json_mode: If True, instructs the model to respond with valid JSON and
                   validates the response before returning.

    Returns:
        The assistant's response text (or a validated JSON string).

    Raises:
        LLMError: On API errors, rate limit errors, or JSON parse failures.
    """
    resolved_model = model or os.environ.get("AGENT_MODEL", "gpt-4o")
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]
    kwargs: dict = {}
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}

    start = time.monotonic()
    try:
        response = await _get_client().chat.completions.create(
            model=resolved_model,
            messages=messages,
            **kwargs,
        )
    except RateLimitError as exc:
        raise LLMError(f"Rate limit reached: {exc}") from exc
    except APIError as exc:
        raise LLMError(f"OpenAI API error: {exc}") from exc

    latency_ms = (time.monotonic() - start) * 1000
    content = response.choices[0].message.content or ""

    # Approximate token count from usage if available, else fall back to char estimate.
    usage = response.usage
    approx_tokens = (
        usage.total_tokens if usage else len(system + user + content) // 4
    )

    logger.debug(
        "complete: model=%s approx_tokens=%d latency_ms=%.1f",
        resolved_model,
        approx_tokens,
        latency_ms,
    )

    if json_mode:
        try:
            json.loads(content)
        except json.JSONDecodeError as exc:
            raise LLMError(f"Model returned invalid JSON: {exc}\nContent: {content!r}") from exc

    return content


async def stream(
    system: str,
    user: str,
    model: str | None = None,
) -> AsyncGenerator[str, None]:
    """
    Stream chat completion tokens from OpenAI.

    Args:
        system: The system prompt.
        user: The user prompt.
        model: Model to use; falls back to the REPORT_MODEL environment variable.

    Yields:
        Each text delta string as it arrives from the API.

    Raises:
        LLMError: On API errors or rate limit errors.
    """
    resolved_model = model or os.environ.get("REPORT_MODEL", "gpt-4o")
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]

    start = time.monotonic()
    try:
        response = await _get_client().chat.completions.create(
            model=resolved_model,
            messages=messages,
            stream=True,
        )
        async for chunk in response:
            for choice in chunk.choices:
                delta = choice.delta
                if delta and delta.content:
                    yield delta.content
    except RateLimitError as exc:
        raise LLMError(f"Rate limit reached: {exc}") from exc
    except APIError as exc:
        raise LLMError(f"OpenAI API error: {exc}") from exc

    latency_ms = (time.monotonic() - start) * 1000
    logger.debug(
        "stream: model=%s latency_ms=%.1f",
        resolved_model,
        latency_ms,
    )
