
# -----------------============================-----------------
# File: test_ollama_provider.py
# Description: Tests OllamaProvider generation, request payloads,
#              prompt validation, and error handling.
# -----------------============================-----------------

# Mock creates fake objects and functions so tests can control
# their behavior without communicating with a real Ollama server.
from unittest.mock import Mock

# Pytest provides fixtures, exception assertions, and test discovery.
import pytest

# Provides exception classes such as ConnectionError and Timeout
# that the provider may encounter when making HTTP requests.
import requests

# Import the provider being tested and its custom exception.
from app.llm.ollama_provider import (
    OllamaProvider,
    OllamaProviderError,
    OllamaFailureCode,
)


# Create a fresh OllamaProvider instance for each test that requests
# this fixture. The fixture configures the endpoint, model, timeout,
# and generation options used throughout the tests.
@pytest.fixture
def provider():
    return OllamaProvider(
        base_url="http://localhost:11434",
        model="gpt-oss:20b",
        timeout_seconds=30,
        generation={
            "num_ctx": 4096,       # Context window configuration.
            "num_predict": 1800,   # Maximum generated-token setting.
            "temperature": 0.2,    # Lower randomness.
            "top_p": 0.9,          # Nucleus-sampling configuration.
            "seed": -1,            # Model/provider-specific seed setting.
        },
    )


# Build a fake HTTP response that behaves like the response object
# returned by requests.Session.post().
def mock_response(data):
    response = Mock()

    # Simulate a successful HTTP status check.
    response.raise_for_status.return_value = None

    # Make response.json() return the supplied test data.
    response.json.return_value = data

    return response


# Test that generate() returns the generated text from Ollama.
def test_generate_returns_response(provider, monkeypatch):
    expected = "A robot factory simulator game."

    # Simulate an HTTP response containing generated text.
    mock_post = Mock(
        return_value=mock_response({
            "response": expected,
            "done_reason": "stop",
        })
    )

    # Replace the provider's real HTTP post method with our fake.
    monkeypatch.setattr(provider.session, "post", mock_post)

    # Call the real provider method; its network operation is mocked.
    result = provider.generate("Design a Roblox game.")

    # The provider should return only the generated text.
    assert result == expected

    # Ensure the provider attempted exactly one HTTP request.
    mock_post.assert_called_once()


# Test that generate() sends the correct model, prompt,
# streaming setting, and generation options to Ollama.
@pytest.mark.parametrize("json_mode", [False, True])
def test_generate_sends_model_and_options(provider, monkeypatch, json_mode):
    provider.json_mode = json_mode
    mock_post = Mock(
        return_value=mock_response({
            "response": "Hello",
            "done_reason": "stop",
        })
    )
    monkeypatch.setattr(provider.session, "post", mock_post)

    provider.generate("Hello")

    # Inspect the keyword arguments passed to the mocked HTTP call.
    # The "json" keyword contains the request payload.
    payload = mock_post.call_args.kwargs["json"]

    assert payload["model"] == "gpt-oss:20b"
    assert payload["prompt"] == "Hello"
    assert payload["stream"] is False
    assert payload.get("format") == ("json" if json_mode else None)
    assert payload["options"]["num_ctx"] == 4096
    assert payload["options"]["num_predict"] == 1800
    assert payload["options"]["temperature"] == 0.2


# Test that an optional system prompt is included in the request.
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

    # Verify that the system instruction reaches Ollama.
    assert payload["system"] == "You are RobloxAI."


# Test that a prompt containing only whitespace is rejected
# before any HTTP request is attempted.
def test_empty_prompt_is_rejected(provider, monkeypatch):
    mock_post = Mock()
    monkeypatch.setattr(provider.session, "post", mock_post)

    # A ValueError is expected, with a matching error message.
    with pytest.raises(ValueError, match="Prompt cannot be empty"):
        provider.generate("   ")

    # Invalid input should not reach the network layer.
    mock_post.assert_not_called()


# Test that a connection failure is converted into the provider's
# application-specific exception.
def test_connection_error_is_handled(provider, monkeypatch):
    mock_post = Mock(
        side_effect=requests.ConnectionError("Connection refused")
    )
    monkeypatch.setattr(provider.session, "post", mock_post)

    # Calling the mock raises ConnectionError instead of returning
    # a response. The provider should handle and translate it.
    with pytest.raises(
        OllamaProviderError,
        match="Could not communicate with Ollama",
    ) as error:
        provider.generate("Hello")
    assert error.value.code is OllamaFailureCode.TRANSPORT


# Test that a request timeout is handled and reported clearly.
def test_timeout_is_handled(provider, monkeypatch):
    mock_post = Mock(
        side_effect=requests.Timeout("Request timed out")
    )
    monkeypatch.setattr(provider.session, "post", mock_post)

    with pytest.raises(
        OllamaProviderError,
        match="timed out after 30 seconds",
    ) as error:
        provider.generate("Hello")
    assert error.value.code is OllamaFailureCode.TIMEOUT


# Test handling of a response whose JSON cannot be decoded.
def test_invalid_json_is_handled(provider, monkeypatch):
    response = mock_response({})

    # Make response.json() raise an exception when called.
    response.json.side_effect = requests.exceptions.JSONDecodeError("Invalid JSON", "<html>", 0)

    mock_post = Mock(return_value=response)
    monkeypatch.setattr(provider.session, "post", mock_post)

    with pytest.raises(
        OllamaProviderError,
        match="Ollama returned invalid JSON",
    ) as error:
        provider.generate("Hello")
    assert error.value.code is OllamaFailureCode.INVALID_RESPONSE


# Test rejection of a response with the wrong overall data type.
def test_unexpected_response_format_is_rejected(
    provider,
    monkeypatch,
):
    mock_post = Mock(
        return_value=mock_response(["unexpected", "data"])
    )
    monkeypatch.setattr(provider.session, "post", mock_post)

    # Ollama's expected response is a JSON object, not a list.
    with pytest.raises(
        OllamaProviderError,
        match="unexpected response format",
    ) as error:
        provider.generate("Hello")
    assert error.value.code is OllamaFailureCode.INVALID_RESPONSE


# Test that a blank generated response is not accepted as a valid
# answer, even when the response field exists.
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
    ) as error:
        provider.generate("Hello")
    assert error.value.code is OllamaFailureCode.EMPTY_OUTPUT


# Test that generation stopped because of the token limit is treated
# as a potentially truncated response.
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
    ) as error:
        provider.generate("Hello")
    assert error.value.code is OllamaFailureCode.OUTPUT_LIMIT


# Test handling of an Ollama API error returned inside valid JSON.
def test_ollama_api_error_is_handled(provider, monkeypatch):
    mock_post = Mock(
        return_value=mock_response({
            "error": "Model not found",
        })
    )
    monkeypatch.setattr(provider.session, "post", mock_post)

    # HTTP success does not necessarily mean model generation succeeded.
    with pytest.raises(
        OllamaProviderError,
        match="Model not found",
    ) as error:
        provider.generate("Hello")
    assert error.value.code is OllamaFailureCode.API_ERROR



def test_output_limit_takes_priority_over_empty_text(provider, monkeypatch):
    response = mock_response({"response": "", "done_reason": "length"})
    monkeypatch.setattr(provider.session, "post", Mock(return_value=response))
    with pytest.raises(OllamaProviderError) as error:
        provider.generate("Hello")
    assert error.value.code is OllamaFailureCode.OUTPUT_LIMIT


def test_http_rejection_has_distinct_failure_code(provider, monkeypatch):
    response = mock_response({})
    response.raise_for_status.side_effect = requests.HTTPError("private endpoint error")
    monkeypatch.setattr(provider.session, "post", Mock(return_value=response))
    with pytest.raises(OllamaProviderError) as error:
        provider.generate("Hello")
    assert error.value.code is OllamaFailureCode.HTTP
    response.json.assert_not_called()
