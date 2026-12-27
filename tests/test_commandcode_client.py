"""Unit tests for the Command Code Provider API client."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from ema_channel.commandcode_client import (
    CommandCodeAuthError,
    CommandCodeClient,
)
from ema_channel.config import COMMANDCODE_DEFAULT_MODEL


def _mock_resp(status_code: int, json_data: dict | None = None, text: str = "") -> MagicMock:
    r = MagicMock()
    r.status_code = status_code
    r.text = text
    r.json.return_value = json_data or {}
    return r


def test_missing_api_key_raises_auth_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("COMMANDCODE_API_KEY", raising=False)
    with pytest.raises(CommandCodeAuthError):
        CommandCodeClient()


def test_sends_session_id_header_and_default_model() -> None:
    session = MagicMock()
    session.post.return_value = _mock_resp(
        200,
        {"choices": [{"message": {"content": '{"ok": true}'}}]},
    )
    client = CommandCodeClient(api_key="user_test", session_id="sess-123", session=session)
    out = client.chat(system_prompt="sys", user_prompt="hi", json_mode=True)
    assert out == '{"ok": true}'

    call_kwargs = session.post.call_args.kwargs
    assert call_kwargs["headers"]["Authorization"] == "Bearer user_test"
    assert call_kwargs["headers"]["CommandCode-Session-Id"] == "sess-123"
    assert call_kwargs["json"]["model"] == COMMANDCODE_DEFAULT_MODEL
    assert call_kwargs["json"]["response_format"] == {"type": "json_object"}


def test_http_401_raises_auth_error() -> None:
    session = MagicMock()
    session.post.return_value = _mock_resp(401, text="Unauthorized")
    client = CommandCodeClient(api_key="bad", session=session)
    with pytest.raises(CommandCodeAuthError):
        client.chat(system_prompt="sys", user_prompt="hi")


def test_http_503_retries_and_succeeds() -> None:
    session = MagicMock()
    session.post.side_effect = [
        _mock_resp(503, text="busy"),
        _mock_resp(200, {"choices": [{"message": {"content": "done"}}]}),
    ]
    client = CommandCodeClient(api_key="ok", session=session)
    with patch("ema_channel.commandcode_client.time.sleep"):
        assert client.chat(system_prompt="sys", user_prompt="hi") == "done"
    assert session.post.call_count == 2
