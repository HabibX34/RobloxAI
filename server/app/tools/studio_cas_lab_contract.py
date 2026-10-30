# ============================================================================
# ROBLOXAI | ISOLATED STUDIO CAS LAB CONTRACT
# File: server/app/tools/studio_cas_lab_contract.py
# Version: 0.1.0 (Step 18.1)
# Purpose: Deterministic FIXTURE hashes and offline outcome classification
#          for an optional, human-operated Studio editor CAS experiment.
# Security: INERT DATA ONLY. No networking, file access, Studio permissions,
#           source replacement API, generation, or write authorization.
# ============================================================================

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Literal

# Only this pre-created, disposable ModuleScript in a throwaway place may be
# touched by the companion, opt-in Luau laboratory plugin. These strings are
# deliberately not model-generated and do not contain user script source.
SANDBOX_TARGET = ("ServerStorage", "RobloxAI_CAS_Sandbox")
ORIGINAL_SOURCE = "-- ROBLOXAI CAS LAB TEST ONLY\nreturn { value = 1 }"
PROPOSED_SOURCE = "-- ROBLOXAI CAS LAB TEST ONLY\nreturn { value = 2 }"
MAX_SOURCE_BYTES = 65536
APPLY_CONFIRMATION = "APPLY SANDBOX"
RESTORE_CONFIRMATION = "RESTORE SANDBOX"


def sha256(text: str) -> str:
    """Digest exact UTF-8 bytes, rejecting surrogate and non-string input."""
    if type(text) is not str:
        raise TypeError("Luau source must be a Python string")
    raw = text.encode("utf-8")
    if len(raw) > MAX_SOURCE_BYTES:
        raise ValueError("Luau source exceeds the fixed lab byte cap")
    return hashlib.sha256(raw).hexdigest()


ORIGINAL_SHA256 = sha256(ORIGINAL_SOURCE)
PROPOSED_SHA256 = sha256(PROPOSED_SOURCE)


@dataclass(frozen=True)
class SandboxObservation:
    """Describes source content, never proves that Studio was edited."""

    state: Literal["original", "proposed", "unrecognized"]
    digest: str
    target: tuple[str, str] = SANDBOX_TARGET
    independently_attested: bool = False

    @property
    def can_execute_studio(self) -> bool:
        return False


def classify_source(text: str) -> SandboxObservation:
    """Only the two fixed fixtures are eligible for manual lab actions."""
    digest = sha256(text)
    state: Literal["original", "proposed", "unrecognized"]
    if text == ORIGINAL_SOURCE and digest == ORIGINAL_SHA256:
        state = "original"
    elif text == PROPOSED_SOURCE and digest == PROPOSED_SHA256:
        state = "proposed"
    else:
        state = "unrecognized"
    return SandboxObservation(state, digest)


def lab_callback_result(action: str, exact_editor_old_source: str) -> str | None:
    """Offline model of the NO-YIELD Luau source compare callback.

    In Studio, the plugin uses ScriptEditorService:UpdateSourceAsync() and
    performs this comparison inside the callback, on the CURRENT EDITOR TEXT.
    Returning None here corresponds to Luau `return nil` cancellation.
    This Python function itself never contacts Studio or mutates anything.
    """
    if type(action) is not str or action not in ("apply", "restore"):
        raise ValueError("Only fixed laboratory apply/restore are supported")
    old = classify_source(exact_editor_old_source)
    if action == "apply" and old.state == "original":
        return PROPOSED_SOURCE
    if action == "restore" and old.state == "proposed":
        return ORIGINAL_SOURCE
    return None


@dataclass(frozen=True)
class PostUpdateObservation:
    """Read-after-write state; does not claim independent Studio identity."""

    outcome: Literal["matching_desired", "still_expected", "unknown"]
    observed_sha256: str
    should_automatically_retry: bool = False
    can_execute_studio: bool = False


def classify_after(action: str, current_editor_source: str) -> PostUpdateObservation:
    """Never auto-retry an uncertain result of a yielding Studio API call."""
    if action not in ("apply", "restore") or type(action) is not str:
        raise ValueError("Unsupported laboratory operation")
    observed = classify_source(current_editor_source)
    expected = "original" if action == "apply" else "proposed"
    desired = "proposed" if action == "apply" else "original"
    if observed.state == desired:
        outcome = "matching_desired"
    elif observed.state == expected:
        outcome = "still_expected"
    else:
        outcome = "unknown"
    return PostUpdateObservation(outcome, observed.digest)
