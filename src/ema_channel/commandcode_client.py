"""Lightweight OpenAI-compatible client for the Command Code Provider API.

Supports https://api.commandcode.ai/provider/v1/chat/completions with the required
`CommandCode-Session-Id` header and defaults to `deepseek/deepseek-v4.1-flash`.
"""

from __future__ import annotations

import logging
import os
import time
import uuid

import requests

from ema_channel.config import (
    COMMANDCODE_API_BASE,
    COMMANDCODE_DEFAULT_MODEL,
    COMMANDCODE_TOKEN_ENV,
)

logger = logging.getLogger(__name__)


class CommandCodeError(RuntimeError):
    """Base error for Command Code Provider API requests."""


class CommandCodeAuthError(CommandCodeError):
    """Raised when the Command Code API key is missing, invalid, or expired."""


def resolve_commandcode_token(explicit_token: str | None = None) -> str:
    """Resolve Command Code bearer token from explicit arg or COMMANDCODE_API_KEY env var."""
    token = (explicit_token or os.getenv(COMMANDCODE_TOKEN_ENV) or "").strip()
    if not token:
        raise CommandCodeAuthError(
            f"Missing Command Code API key. Set the {COMMANDCODE_TOKEN_ENV} environment variable."
        )
    return token


class CommandCodeClient:
    """Client for Command Code Provider API (/provider/v1/chat/completions)."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str = COMMANDCODE_API_BASE,
        model: str = COMMANDCODE_DEFAULT_MODEL,
        session_id: str | None = None,
        timeout_s: float = 90.0,
        max_retries: int = 3,
        session: requests.Session | None = None,
    ) -> None:
        self.api_key = resolve_commandcode_token(api_key)
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.session_id = session_id or str(uuid.uuid4())
        self.timeout_s = timeout_s
        self.max_retries = max_retries
        self.session = session or requests.Session()

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "CommandCode-Session-Id": self.session_id,
        }

    def chat(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.2,
        max_tokens: int = 4096,
        json_mode: bool = False,
    ) -> str:
        """Send a single chat completion request and return the assistant message text."""
        url = f"{self.base_url}/chat/completions"
        payload: dict = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        last_err: Exception | None = None
        for attempt in range(self.max_retries):
            try:
                resp = self.session.post(
                    url,
                    headers=self._headers(),
                    json=payload,
                    timeout=self.timeout_s,
                )
            except requests.RequestException as exc:
                last_err = exc
                time.sleep(1.0 * (2**attempt))
                continue

            if resp.status_code == 401:
                raise CommandCodeAuthError(
                    f"Command Code rejected API key (HTTP 401). Check {COMMANDCODE_TOKEN_ENV}."
                )
            if resp.status_code in {429, 500, 502, 503, 504}:
                wait_s = 1.5 * (2**attempt)
                logger.warning(
                    "Command Code HTTP %d on attempt %d; retrying in %.1fs",
                    resp.status_code,
                    attempt + 1,
                    wait_s,
                )
                last_err = CommandCodeError(f"HTTP {resp.status_code}: {resp.text[:300]}")
                time.sleep(wait_s)
                continue
            if resp.status_code >= 400:
                raise CommandCodeError(f"Command Code HTTP {resp.status_code}: {resp.text[:400]}")

            data = resp.json()
            choices = data.get("choices") or []
            if not choices:
                raise CommandCodeError(f"Command Code returned no choices: {str(data)[:300]}")
            message = choices[0].get("message") or {}
            content = message.get("content")
            if isinstance(content, str):
                return content
            if isinstance(content, list):
                return "".join(
                    str(part.get("text", ""))
                    for part in content
                    if isinstance(part, dict)
                )
            return str(content or "")

        raise CommandCodeError(
            f"Command Code request failed after {self.max_retries} attempts: {last_err}"
        )
