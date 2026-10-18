
from __future__ import annotations

import copy
import os
import tomllib
from pathlib import Path
from typing import Any


# Project paths
PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIRECTORY = PROJECT_ROOT / "config"

SETTINGS_FILE = CONFIG_DIRECTORY / "settings.toml"
MODELS_FILE = CONFIG_DIRECTORY / "models.toml"


class ConfigurationError(Exception):
    """Raised when RobloxAI configuration is invalid."""


def _read_toml(path: Path) -> dict[str, Any]:
    """Read a TOML file and return its contents."""

    if not path.is_file():
        raise ConfigurationError(
            f"Configuration file not found: {path}"
        )

    try:
        with path.open("rb") as file:
            return tomllib.load(file)
    except tomllib.TOMLDecodeError as exc:
        raise ConfigurationError(
            f"Invalid TOML in {path}: {exc}"
        ) from exc


def _merge_dicts(
        base: dict[str, Any],
        overrides: dict[str, Any],
) -> dict[str, Any]:
    """Recursively merge overrides into a copy of the base."""

    result = copy.deepcopy(base)

    for key, value in overrides.items():
        if (
                isinstance(value, dict)
                and isinstance(result.get(key), dict)
        ):
            result[key] = _merge_dicts(result[key], value)
        else:
            result[key] = copy.deepcopy(value)

    return result


def load_config() -> dict[str, Any]:
    """Load settings and resolve the active model profile."""

    settings = _read_toml(SETTINGS_FILE)
    models_config = _read_toml(MODELS_FILE)

    profiles = models_config.get("profiles", {})
    # print(profiles)

    if not profiles:
        raise ConfigurationError(
            "No model profiles found in models.toml."
        )


    llm_settings = settings.setdefault("llm", {})
    active_profile = llm_settings.get("active_profile")

    if not active_profile:
        raise ConfigurationError(
            "Set llm.active_profile in settings.toml."
        )

    if active_profile not in profiles:
        available = ", ".join(sorted(profiles))
        raise ConfigurationError(
            f"Unknown model profile '{active_profile}'. "
            f"Available profiles: {available}"
        )

    profile = copy.deepcopy(profiles[active_profile])
    # print(profile)

    if not profile.get("model"):
        raise ConfigurationError(
            f"Profile '{active_profile}' has no model name."
        )

    # General generation settings provide defaults.
    generation_defaults = settings.get("generation", {})
    generation_overrides = {
        key: value
        for key, value in generation_defaults.items()
        if key not in profile
    }
    #print("DATA")
    #print(generation_defaults)
    #print(generation_overrides)

    resolved_generation = {
        **generation_overrides,
        **profile,
    }
    #print("\n", resolved_generation)

    # The model profile overrides the general provider if specified.
    provider = profile.get(
        "provider",
        llm_settings.get("provider", "ollama"),
    )

    if provider == "ollama":
        base_url = llm_settings.get(
            "base_url",
            os.getenv(
                "OLLAMA_BASE_URL",
                "http://127.0.0.1:11434",
            ),
        )
    else:
        base_url = llm_settings.get("base_url")
    #print(base_url)

    return {
        "app": settings.get("app", {}),
        "llm": {
            **llm_settings,
            "provider": provider,
            "base_url": base_url,
            "active_profile": active_profile,
            "profile": profile,
            "model": profile["model"],
            "timeout_seconds": llm_settings.get(
                "timeout_seconds", 300
            ),
        },
        "assistant": settings.get("assistant", {}),
        "context": settings.get("context", {}),
        "generation": resolved_generation,
        "hardware": settings.get("hardware", {}),
        "storage": settings.get("storage", {}),
    }


def get_config_value(
        config: dict[str, Any],
        section: str,
        key: str,
        default: Any = None,
) -> Any:
    """Safely retrieve a configuration value."""

    return config.get(section, {}).get(key, default)


print(load_config())
print(get_config_value)