
# -----------------============================-----------------
# File: ollama_provider.py
# version: 0.2v
# Description: Communicates with Ollama's local HTTP API to check
#              availability and generate model responses.
# -----------------============================-----------------

from __future__ import annotations
# Postpones evaluation of type annotations.
# This supports annotations such as str | None and forward references.

from enum import Enum
from typing import Any
# Used for dictionaries whose values can have different data types.

import requests
# Third-party HTTP library used to send requests to the Ollama server.


# ============================================================
# Custom provider error
# ============================================================

class OllamaFailureCode(str, Enum):
    TIMEOUT = "ollama_timeout"
    TRANSPORT = "ollama_transport_error"
    HTTP = "ollama_http_error"
    INVALID_RESPONSE = "ollama_invalid_response"
    API_ERROR = "ollama_api_error"
    EMPTY_OUTPUT = "ollama_empty_output"
    OUTPUT_LIMIT = "ollama_output_limit"


class OllamaProviderError(RuntimeError):
    """Carry a stable category separately from the provider's error text."""

    def __init__(self, message: str, *, code: OllamaFailureCode | None = None) -> None:
        super().__init__(message)
        self.code = code


# ============================================================
# Ollama HTTP provider
# ============================================================

class OllamaProvider:
    """HTTP client for locally running Ollama models."""

    # This class encapsulates communication with Ollama.
    # It stores the connection settings, sends prompts, processes
    # responses, and provides a method to close the HTTP session.

    def __init__(
        self,
        base_url: str,
        model: str,
        timeout_seconds: int = 300,
        generation: dict[str, Any] | None = None,
        *, json_mode: bool = False,
    ) -> None:

        # Store the Ollama server URL without trailing slashes.
        # This prevents URLs such as http://localhost:11434//api/tags.
        self.base_url = base_url.rstrip("/")

        # Store the Ollama model identifier, such as "gpt-oss:20b".
        self.model = model

        # Maximum time allowed for an individual HTTP request.
        self.timeout_seconds = timeout_seconds

        # Store generation settings or use an empty dictionary
        # when no settings were supplied.
        self.generation = generation or {}
        self.json_mode = json_mode

        # Create a reusable HTTP session.
        # Reusing the session allows requests to share connections.
        self.session = requests.Session()

    # ========================================================
    # Health check
    # ========================================================

    def health_check(self) -> bool:
        """Return True if Ollama is reachable."""

        try:
            # Request Ollama's endpoint that lists available models.
            response = self.session.get(
                f"{self.base_url}/api/tags",
                timeout=10,
            )

            # Raise an HTTP error for unsuccessful status codes.
            # Examples include HTTP 404 and HTTP 500.
            response.raise_for_status()

            # A successful HTTP response indicates that the
            # endpoint is reachable and returned a successful status.
            return True

        except requests.RequestException:
            # Return False for connection errors, timeouts,
            # and HTTP errors raised by raise_for_status().
            return False

    # ========================================================
    # Text generation
    # ========================================================

    def generate(
        self,
        prompt: str,
        system: str | None = None,
    ) -> str:
        """Generate a response from the selected model."""

        # Reject prompts containing only whitespace or no text.
        if not prompt.strip():
            raise ValueError("Prompt cannot be empty.")

        # Ollama accepts generation parameters through an option's
        # dictionary in the request payload.
        options: dict[str, Any] = {}

        # Whitelist the generation options this provider supports.
        # Only these keys will be forwarded from self.generation.
        option_names = (
            "num_ctx",
            "num_predict",
            "temperature",
            "top_p",
            "seed",
            "num_thread",
        )

        # Copy supported options from the stored configuration.
        for name in option_names:
            if name in self.generation:
                options[name] = self.generation[name]

        # Construct the request body for Ollama's generation API.
        payload: dict[str, Any] = {
            "model": self.model,  # Model identifier to run.
            "prompt": prompt,     # Main input text.
            "stream": False,      # Return one complete response instead
                                  # of streaming partial response chunks.
            "options": options,   # Model generation parameters.
        }

        if self.json_mode:
            payload["format"] = "json"

        # Include the system instructions only when a non-empty
        # system string was supplied.
        if system:
            payload["system"] = system

        try:
            # Send the generation request to Ollama.
            response = self.session.post(
                f"{self.base_url}/api/generate",
                json=payload,  # Serialize the payload as JSON.
                timeout=self.timeout_seconds,
            )

            # Raise an exception for unsuccessful HTTP status codes.
            response.raise_for_status()

        except requests.Timeout as exc:
            raise OllamaProviderError(
                f"Ollama timed out after {self.timeout_seconds} seconds.",
                code=OllamaFailureCode.TIMEOUT,
            ) from exc
        except requests.HTTPError as exc:
            raise OllamaProviderError(
                f"Could not communicate with Ollama: {exc}", code=OllamaFailureCode.HTTP,
            ) from exc
        except requests.RequestException as exc:
            raise OllamaProviderError(
                f"Could not communicate with Ollama: {exc}", code=OllamaFailureCode.TRANSPORT,
            ) from exc

        # requests also classifies its JSON decoder error as a transport
        # exception. Keep envelope parsing outside the transport handler.
        try:
            data = response.json()
        except ValueError as exc:
            raise OllamaProviderError(
                "Ollama returned invalid JSON.", code=OllamaFailureCode.INVALID_RESPONSE,
            ) from exc

        if not isinstance(data, dict):
            raise OllamaProviderError(
                "Ollama returned an unexpected response format.", code=OllamaFailureCode.INVALID_RESPONSE,
            )
        if "error" in data:
            raise OllamaProviderError(str(data["error"]), code=OllamaFailureCode.API_ERROR)

        # A model can exhaust the cap before producing visible text. Check
        # the stop reason before interpreting a blank response.
        if data.get("done_reason") == "length":
            raise OllamaProviderError(
                "The response reached the generation-token limit "
                "and may be incomplete. Try a larger num_predict "
                "value or a shorter request.",
                code=OllamaFailureCode.OUTPUT_LIMIT,
            )
        result = data.get("response")
        if not isinstance(result, str) or not result.strip():
            raise OllamaProviderError(
                "Ollama returned an empty or invalid response.", code=OllamaFailureCode.EMPTY_OUTPUT,
            )

        # Return the generated text to the calling application.
        return result

    # ========================================================
    # Resource cleanup
    # ========================================================

    def close(self) -> None:
        """Release the HTTP session."""

        # Close the reusable HTTP session and release its resources.
        self.session.close()
