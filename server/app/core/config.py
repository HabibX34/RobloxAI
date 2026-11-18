# -----------------============================-----------------
# File: config.py
# Description: Loads, validates, and resolves RobloxAI configuration
#              from settings.toml and models.toml.
# -----------------============================-----------------



from __future__ import annotations
# Allows certain type annotations to be evaluated lazily.
# This is especially useful for forward references in type hints.

import copy
# Provides deep copying so nested dictionaries can be copied independently.

import os
# Provides access to environment variables, such as OLLAMA_BASE_URL.

import tomllib
# Python's built-in TOML parser (available in Python 3.11+).

from pathlib import Path
# Provides an object-oriented way to work with filesystem paths.

from typing import Any
# Allows type hints to describe values of different types.


# ============================================================
# Project paths
# ============================================================

# Resolve the absolute path of this Python file, then move up
# three parent directories to determine the project root.
PROJECT_ROOT = Path(__file__).resolve().parents[3]

# Directory containing the application's configuration files.
CONFIG_DIRECTORY = PROJECT_ROOT / "config"

# Full paths to the settings and model profile files.
SETTINGS_FILE = CONFIG_DIRECTORY / "settings.toml"
MODELS_FILE = CONFIG_DIRECTORY / "models.toml"


# ============================================================
# Configuration error
# ============================================================

class ConfigurationError(Exception):
    """Raised when RobloxAI configuration is invalid."""

    # Custom exception used to report configuration-related failures.


# ============================================================
# TOML file reader
# ============================================================

def _read_toml(path: Path) -> dict[str, Any]:
    """Read a TOML file and return its contents."""

    # Reject missing files before attempting to open them.
    if not path.is_file():
        raise ConfigurationError(
            f"Configuration file not found: {path}"
        )

    try:
        # TOML files are opened in binary mode, as required by
        # tomllib.load().
        with path.open("rb") as file:
            return tomllib.load(file)

    # Convert TOML syntax errors into the application's own
    # configuration exception while preserving the original cause.
    except tomllib.TOMLDecodeError as exc:
        raise ConfigurationError(
            f"Invalid TOML in {path}: {exc}"
        ) from exc


# ============================================================
# Recursive dictionary merging
# * unused at the moment
# ============================================================

def _merge_dicts(
        base: dict[str, Any],
        overrides: dict[str, Any],
) -> dict[str, Any]:
    """Recursively merge overrides into a copy of the base."""

    # Deep-copy the base so nested objects are not shared with
    # the original dictionary.
    result = copy.deepcopy(base)

    # Process every key supplied by the override dictionary.
    for key, value in overrides.items():

        # If both values are dictionaries, merge them recursively.
        if (
                isinstance(value, dict)
                and isinstance(result.get(key), dict)
        ):
            result[key] = _merge_dicts(result[key], value)

        # Otherwise, replace the existing value with an
        # independent copy of the override value.
        else:
            result[key] = copy.deepcopy(value)

    # Return the merged dictionary without modifying the original
    # base or override dictionaries.
    return result


# ============================================================
# Main configuration loader
# ============================================================

def resolve_summary_profile(settings, profiles, main_generation, llm):
    """Resolve an optional local model with an explicitly selected fallback.

    Enabling this feature permits explicit requests only. Configuration
    loading never contacts a provider or starts background generation.
    """
    options = settings.get("summaries", {})
    if type(options) is not dict or type(options.get("enabled", False)) is not bool:
        raise ConfigurationError("summaries.enabled must be a boolean.")
    if not options.get("enabled", False):
        return {"enabled": False}
    selected = options.get("profile", "")
    if not isinstance(selected, str):
        raise ConfigurationError("summaries.profile must name a model profile.")
    if selected:
        if selected not in profiles:
            raise ConfigurationError(f"Unknown summary model profile '{selected}'.")
        generation = {**settings.get("generation", {}), **copy.deepcopy(profiles[selected])}
    elif options.get("fallback_to_main") is True:
        generation = copy.deepcopy(main_generation)
    else:
        raise ConfigurationError("Choose a summary profile or explicitly enable summaries.fallback_to_main.")
    if generation.get("provider", llm["provider"]) != "ollama" or not generation.get("model"):
        raise ConfigurationError("Conversation summaries require a configured local Ollama model.")
    for key in ("num_ctx", "num_predict"):
        if type(generation.get(key)) is not int or generation[key] < 1:
            raise ConfigurationError(f"Summary profile requires a positive {key}.")
    margin = settings.get("context", {}).get("safety_margin_tokens", 384)
    if type(margin) is not int or margin < 0 or generation["num_predict"] + margin >= generation["num_ctx"]:
        raise ConfigurationError("Summary output and safety margin leave no input capacity.")
    return {"enabled": True, "profile": selected or llm["active_profile"],
            "model": generation["model"], "generation": generation}


def load_config() -> dict[str, Any]:
    """Load settings and resolve the active model profile."""

    # Read both TOML files into Python dictionaries.
    settings = _read_toml(SETTINGS_FILE)
    models_config = _read_toml(MODELS_FILE)

    retrieval = settings.get("retrieval", {})
    if type(retrieval) is not dict or type(retrieval.get("enabled", False)) is not bool:
        raise ConfigurationError("retrieval.enabled must be a boolean.")
    if retrieval.get("enabled", False):
        for key, default, low, high in (("max_hits", 4, 1, 8), ("max_context_chars", 6000, 512, 12000),
                                        ("max_messages", 32, 1, 64), ("max_files", 24, 1, 32)):
            value = retrieval.get(key, default)
            if type(value) is not int or not low <= value <= high:
                raise ConfigurationError(f"retrieval.{key} must be between {low} and {high}.")

    # Retrieve the model profiles or use an empty dictionary
    # if the "profiles" section does not exist.
    profiles = models_config.get("profiles", {})

    # At least one model profile must be defined.
    if not profiles:
        raise ConfigurationError(
            "No model profiles found in models.toml."
        )

    # Retrieve the LLM settings section.
    # If it is missing, create an empty dictionary in settings.
    llm_settings = settings.setdefault("llm", {})

    # Read the profile name selected by the application.
    active_profile = llm_settings.get("active_profile")

    # A profile must be explicitly selected.
    if not active_profile:
        raise ConfigurationError(
            "Set llm.active_profile in settings.toml."
        )

    # Verify that the selected profile exists in models.toml.
    if active_profile not in profiles:

        # Build a sorted list of available profile names
        # to make the resulting error more informative.
        available = ", ".join(sorted(profiles))

        raise ConfigurationError(
            f"Unknown model profile '{active_profile}'. "
            f"Available profiles: {available}"
        )

    # Copy the selected profile so subsequent operations do not
    # modify the original model configuration.
    profile = copy.deepcopy(profiles[active_profile])

    # Every selected profile must specify a model identifier.
    if not profile.get("model"):
        raise ConfigurationError(
            f"Profile '{active_profile}' has no model name."
        )

    # --------------------------------------------------------
    # Resolve generation settings
    # --------------------------------------------------------

    # General generation settings act as defaults.
    generation_defaults = settings.get("generation", {})

    # Keep only default settings whose keys are absent from
    # the selected model profile.
    generation_overrides = {
        key: value
        for key, value in generation_defaults.items()
        if key not in profile
    }

    # Combine the general defaults with the profile.
    # Values in the profile take precedence when keys overlap.
    resolved_generation = {
        **generation_overrides,
        **profile,
    }

    # --------------------------------------------------------
    # Resolve the model provider and server URL
    # --------------------------------------------------------

    # Use the profile's provider when specified.
    # Otherwise, use the general LLM provider, defaulting to Ollama.
    provider = profile.get(
        "provider",
        llm_settings.get("provider", "ollama"),
    )

    # Configure the URL used to communicate with Ollama.
    if provider == "ollama":
        base_url = llm_settings.get(
            "base_url",
            os.getenv(
                "OLLAMA_BASE_URL",
                "http://127.0.0.1:11434",
            ),
        )

    # For other providers, use a configured base URL if present.
    else:
        base_url = llm_settings.get("base_url")

    # --------------------------------------------------------
    # Return the resolved application configuration
    # --------------------------------------------------------

    # Organize the configuration into sections for other modules.
    return {
        # General application information and server settings.
        "app": settings.get("app", {}),

        # LLM configuration, including both general settings
        # and the selected model's resolved information.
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

        # Assistant operating mode and action approval settings.
        "assistant": settings.get("assistant", {}),

        # Project context limits and inclusion settings.
        "context": settings.get("context", {}),

        # Resolved generation settings.
        "generation": resolved_generation,

        # Hardware execution preferences.
        "hardware": settings.get("hardware", {}),

        # Project, knowledge, and log directory settings.
        "storage": settings.get("storage", {}),

        # Resolve separately from chat; invalid profiles never silently fall back.
        "summaries": resolve_summary_profile(settings, profiles, resolved_generation,
                                              {**llm_settings, "provider": provider}),
        "retrieval": copy.deepcopy(retrieval),
    }


# ============================================================
# Configuration value helper
# ============================================================

def get_config_value(
        config: dict[str, Any],
        section: str,
        key: str,
        default: Any = None,
) -> Any:
    """Safely retrieve a configuration value."""

    # Retrieve a value from a section without raising KeyError
    # if the section or key is missing.
    # Return the supplied default when the value is unavailable.
    return config.get(section, {}).get(key, default)
