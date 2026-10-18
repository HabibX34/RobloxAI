
from __future__ import annotations

from typing import Any

import requests


class OllamaProviderError(RuntimeError):
    """Raised when communication with Ollama fails."""


class OllamaProvider:
    """HTTP client for locally running Ollama models."""

    def __init__(
        self,
        base_url: str,
        model: str,
        timeout_seconds: int = 300,
        generation: dict[str, Any] | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.generation = generation or {}

        self.session = requests.Session()

    def health_check(self) -> bool:
        """Return True if Ollama is reachable."""

        try:
            response = self.session.get(
                f"{self.base_url}/api/tags",
                timeout=10,
            )
            response.raise_for_status()
            return True
        except requests.RequestException:
            return False

    def generate(
        self,
        prompt: str,
        system: str | None = None,
    ) -> str:
        """Generate a response from the selected model."""

        if not prompt.strip():
            raise ValueError("Prompt cannot be empty.")

        options: dict[str, Any] = {}

        option_names = (
            "num_ctx",
            "num_predict",
            "temperature",
            "top_p",
            "seed",
            "num_thread",
        )

        for name in option_names:
            if name in self.generation:
                options[name] = self.generation[name]

        payload: dict[str, Any] = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": options,
        }

        if system:
            payload["system"] = system

        try:
            response = self.session.post(
                f"{self.base_url}/api/generate",
                json=payload,
                timeout=self.timeout_seconds,
            )
            response.raise_for_status()
            data = response.json()

        except requests.Timeout as exc:
            raise OllamaProviderError(
                f"Ollama timed out after "
                f"{self.timeout_seconds} seconds."
            ) from exc

        except requests.RequestException as exc:
            raise OllamaProviderError(
                f"Could not communicate with Ollama: {exc}"
            ) from exc

        except ValueError as exc:
            raise OllamaProviderError(
                "Ollama returned invalid JSON."
            ) from exc

        if not isinstance(data, dict):
            raise OllamaProviderError(
                "Ollama returned an unexpected response format."
            )

        if "error" in data:
            raise OllamaProviderError(str(data["error"]))

        result = data.get("response")

        if not isinstance(result, str) or not result.strip():
            raise OllamaProviderError(
                "Ollama returned an empty or invalid response."
            )

        done_reason = data.get("done_reason")

        if done_reason == "length":
            raise OllamaProviderError(
                "The response reached the generation-token limit "
                "and may be incomplete. Try a larger num_predict "
                "value or a shorter request."
            )

        return result

    def close(self) -> None:
        """Release the HTTP session."""

        self.session.close()