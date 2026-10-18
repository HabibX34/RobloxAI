from unittest.mock import Mock

import pytest
import requests

from app.llm.ollama_provider import (
    OllamaProvider,
    OllamaProviderError,
)


@pytest.fixture
def provider():
    return OllamaProvider(
        base_url="http://localhost:11434",
        model="gpt-oss:20b",
        timeout_seconds=30,
        generation={
            "num_ctx": 4096,
            "num_predict": 1800,
            "temperature": 0.2,
            "top_p": 0.9,
            "seed": -1,
        },
    )


def mock_response(data):
    response = Mock()
    response.raise_for_status.return_value = None
    response.json.return_value = data
    return response


def test_generate_returns_response(provider, monkeypatch):
    expected = "A robot factory simulator game."

    mock_post = Mock(
        return_value=mock_response({
            "response": expected,
            "done_reason": "stop",
        })
    )
    monkeypatch.setattr(provider.session, "post", mock_post)

    result = provider.generate("Design a Roblox game.")

    assert result == expected
    mock_post.assert_called_once()


def test_generate_sends_model_and_options(provider, monkeypatch):
    mock_post = Mock(
        return_value=mock_response({
            "response": "Hello",
            "done_reason": "stop",
        })
    )
    monkeypatch.setattr(provider.session, "post", mock_post)

    provider.generate("Hello")

    payload = mock_post.call_args.kwargs["json"]

    assert payload["model"] == "gpt-oss:20b"
    assert payload["prompt"] == "Hello"
    assert payload["stream"] is False
    assert payload["options"]["num_ctx"] == 4096
    assert payload["options"]["num_predict"] == 1800
    assert payload["options"]["temperature"] == 0.2


def test_generate_includes_system_prompt(provider, monkeypatch):
    mock_post = Mock(
        return_value=mock_response({
            "response": "Hello",
            "done_reason": "stop",
        })
    )
    monkeypatch.setattr(provider.session, "post", mock_post)

    provider.generate(
        prompt="Hello",
        system="You are RobloxAI.",
    )

    payload = mock_post.call_args.kwargs["json"]

    assert payload["system"] == "You are RobloxAI."


def test_empty_prompt_is_rejected(provider, monkeypatch):
    mock_post = Mock()
    monkeypatch.setattr(provider.session, "post", mock_post)

    with pytest.raises(ValueError, match="Prompt cannot be empty"):
        provider.generate("   ")

    mock_post.assert_not_called()


def test_connection_error_is_handled(provider, monkeypatch):
    mock_post = Mock(
        side_effect=requests.ConnectionError("Connection refused")
    )
    monkeypatch.setattr(provider.session, "post", mock_post)

    with pytest.raises(
        OllamaProviderError,
        match="Could not communicate with Ollama",
    ):
        provider.generate("Hello")


def test_timeout_is_handled(provider, monkeypatch):
    mock_post = Mock(
        side_effect=requests.Timeout("Request timed out")
    )
    monkeypatch.setattr(provider.session, "post", mock_post)

    with pytest.raises(
        OllamaProviderError,
        match="timed out after 30 seconds",
    ):
        provider.generate("Hello")


def test_invalid_json_is_handled(provider, monkeypatch):
    response = mock_response({})
    response.json.side_effect = ValueError("Invalid JSON")

    mock_post = Mock(return_value=response)
    monkeypatch.setattr(provider.session, "post", mock_post)

    with pytest.raises(
        OllamaProviderError,
        match="Ollama returned invalid JSON",
    ):
        provider.generate("Hello")


def test_unexpected_response_format_is_rejected(
    provider,
    monkeypatch,
):
    mock_post = Mock(
        return_value=mock_response(["unexpected", "data"])
    )
    monkeypatch.setattr(provider.session, "post", mock_post)

    with pytest.raises(
        OllamaProviderError,
        match="unexpected response format",
    ):
        provider.generate("Hello")


def test_empty_response_is_rejected(provider, monkeypatch):
    mock_post = Mock(
        return_value=mock_response({
            "response": "   ",
            "done_reason": "stop",
        })
    )
    monkeypatch.setattr(provider.session, "post", mock_post)

    with pytest.raises(
        OllamaProviderError,
        match="empty or invalid response",
    ):
        provider.generate("Hello")


def test_truncated_response_is_rejected(provider, monkeypatch):
    mock_post = Mock(
        return_value=mock_response({
            "response": "This answer is incomplete...",
            "done_reason": "length",
        })
    )
    monkeypatch.setattr(provider.session, "post", mock_post)

    with pytest.raises(
        OllamaProviderError,
        match="generation-token limit",
    ):
        provider.generate("Hello")


def test_ollama_api_error_is_handled(provider, monkeypatch):
    mock_post = Mock(
        return_value=mock_response({
            "error": "Model not found",
        })
    )
    monkeypatch.setattr(provider.session, "post", mock_post)

    with pytest.raises(
        OllamaProviderError,
        match="Model not found",
    ):
        provider.generate("Hello")
