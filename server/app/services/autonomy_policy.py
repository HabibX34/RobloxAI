# -----------------============================-----------------
# ROBLOXAI | AUTONOMY AND RISK POLICY
# File: server/app/services/autonomy_policy.py
# Version: 0.1.0
# Description: Decides whether routine work may continue unattended,
#              whether a significant decision needs human review,
#              or whether an operation must be blocked outright.
# IMPORTANT: POLICY RESULTS ARE NOT TOOL PERMISSIONS OR EXECUTION TOKENS.
#              This module never invokes tools, reads Studio, edits files,
#              calls Ollama, or changes the conversation database.
# -----------------============================-----------------

from __future__ import annotations
# Evaluate forward-referenced type annotations without runtime imports.

import hashlib
# Fingerprints the exact validated policy for future stale-decision checks.

import json
# Serializes a canonical snapshot before calculating its SHA-256 digest.

import re
# Rejects unsafe characters in Roblox Instance path segments.

from dataclasses import dataclass
# Creates immutable configuration and decision records.

from datetime import datetime, timezone
# Checks expiration of trusted, previously approved work scopes.

from threading import RLock
# Prevents concurrent budget-accounting and cancellation races.

from time import monotonic
# Measures elapsed execution-budget time without wall-clock adjustments.

from typing import Callable, Mapping
# Describes trusted configuration mappings and injectable test clocks.

from app.tools.studio_contract import ALLOWED_ROOTS, READ_OPERATIONS
# Reuses the SAME read-only operation names and Studio roots as Step 11.


# ============================================================
# Supported operations and immutable safety classifications
# ============================================================

# These identifiers are hardcoded application policy, NOT risk labels
# supplied by the model. Unrecognized operations always fail closed.
ROUTINE_OPERATIONS = frozenset({
    "workflow.plan",
    "workflow.run_static_checks",  # A future fixed, allowlisted test runner ONLY.
    *READ_OPERATIONS,
})

# Editing a script is potentially consequential, even though an edit
# could be a small, routine task within an already reviewed work scope.
BOUNDED_WRITE_OPERATIONS = frozenset({"studio.replace_script_source"})

# Ordinary game code in a fixed owned disposable worker is consequential
# execution, not a static check. It requires its own explicit opt-in and the
# same current project/target/scope review rules as bounded source work.
BOUNDED_TEST_OPERATIONS = frozenset({"workflow.run_native_module_tests"})

# Significant choices may be made autonomously only when approval is
# disabled and a trusted configuration has enabled that decision type.
MAJOR_DECISION_OPERATIONS = frozenset({
    "decision.architecture",
    "decision.gameplay_major",
    "decision.release",
})

# These operations remain blocked regardless of require_approval.
# A future policy revision would require an explicit design and tests.
HARD_BLOCKED_OPERATIONS = frozenset({
    "studio.delete_instance",
    "studio.run_arbitrary_luau",
    "filesystem.delete_project",
    "network.upload_project",
})

SUPPORTED_OPERATIONS = (
    ROUTINE_OPERATIONS | BOUNDED_WRITE_OPERATIONS | BOUNDED_TEST_OPERATIONS
    | MAJOR_DECISION_OPERATIONS | HARD_BLOCKED_OPERATIONS
)

# Safe starting policy: inspect, plan, and use a future fixed static
# checker without prompting. Major *decisions* may be reviewed by default;
# script writes are NOT permitted until separately enabled by the owner.
DEFAULT_ENABLED_OPERATIONS = ROUTINE_OPERATIONS | MAJOR_DECISION_OPERATIONS

_BAD_PATH = re.compile(r"[\x00-\x1f\x7f/\\]")


# ============================================================
# Error and immutable public policy records
# ============================================================

class AutonomyPolicyError(ValueError):
    """Configuration or an operation request cannot be accepted safely."""


class AutonomyBudgetError(RuntimeError):
    """An automation run has been cancelled or exceeded a hard budget."""


class ModelOutputBudgetError(AutonomyBudgetError):
    """The next model request would exceed its output allocation."""


@dataclass(frozen=True)
class PolicySettings:
    """Validated, trusted settings read from settings.toml by the host."""

    require_approval: bool
    # True: request human input for unscoped major decisions or writes.

    enabled_operations: frozenset[str]
    # Explicit, exact operation allowlist. Never read from model output.

    writable_projects: frozenset[str]
    # Projects for which write proposals may be considered at all.

    max_actions_per_response: int
    # Existing [assistant] key; applies even to unattended batches.

    max_actions_per_run: int
    # Hard upper bound on total reserved actions for an autonomy run.

    max_retries_per_step: int
    # Prevent repeated failed steps from generating an infinite loop.

    max_run_seconds: int
    # Wall-clock-independent, monotonic runtime budget.


@dataclass(frozen=True)
class TrustedWorkScope:
    """A trusted controller's earlier work-scope review, NOT LLM text.

    In v0.1 these records must be injected by trusted Python code. They
    are not parsed from action JSON or a model-generated prompt. The
    later executor must independently verify their origin, current
    project/target, expiry, action fingerprint, and capability grants.
    """

    scope_id: str
    project_name: str
    operation: str
    target_prefix: tuple[str, ...]
    expires_at: datetime


@dataclass(frozen=True)
class PolicyRequest:
    """One proposed operation to classify; NEVER an execution request."""

    operation: str
    project_name: str | None = None
    target: tuple[str, ...] | None = None
    actions_in_batch: int = 1
    scope_id: str | None = None


@dataclass(frozen=True)
class PolicyDecision:
    """A read-only classification that grants NO executable capability."""

    outcome: str
    # unattended | review_required | blocked

    risk: str
    # routine | bounded_write | major_decision | prohibited | unknown

    operation: str
    reasons: tuple[str, ...]
    policy_fingerprint: str

    @property
    def needs_human_review(self) -> bool:
        """Whether the trusted UI should ask the person before proceeding."""
        return self.outcome == "review_required"

    @property
    def may_continue_without_prompt(self) -> bool:
        """A UX decision only; not a Studio execution authorization."""
        return self.outcome == "unattended"

    @property
    def can_execute(self) -> bool:
        """This release NEVER has a transport or trusted tool executor."""
        return False


@dataclass(frozen=True)
class BudgetSnapshot:
    """Read-only counters for an autonomous run's local safety budget."""

    actions_reserved: int
    actions_remaining: int
    retries: tuple[tuple[str, int], ...]
    cancelled: bool
    elapsed_seconds: float


# ============================================================
# Strict validation of settings.toml and trusted scopes
# ============================================================

def _bounded_int(value: object, label: str, *, low: int, high: int) -> int:
    """Use exact int types; bool must not masquerade as a numeric limit."""

    if type(value) is not int or not low <= value <= high:
        raise AutonomyPolicyError(f"{label} must be an integer from {low} to {high}")
    return value


def _string_names(value: object, label: str, *, choices: frozenset[str] | None = None) -> frozenset[str]:
    """Accept unique, bounded TOML lists rather than arbitrary JSON data."""

    if not isinstance(value, list) or len(value) > 40:
        raise AutonomyPolicyError(f"{label} must be a TOML list with at most 40 values")
    seen: set[str] = set()
    for entry in value:
        if (
            type(entry) is not str or not 1 <= len(entry) <= 120
            or entry != entry.strip() or not entry
            or (choices is not None and entry not in choices)
            or entry in seen
        ):
            raise AutonomyPolicyError(f"{label} contains a duplicate or invalid value")
        seen.add(entry)
    return frozenset(seen)


def policy_from_config(config: Mapping[str, object]) -> PolicySettings:
    """Construct policy from the existing load_config() result.

    Only the trusted application host must call this function. It accepts
    the existing `assistant.require_approval` and `max_actions_per_response`
    settings, plus OPTIONAL [assistant.autonomy] configuration.
    It never reads model suggestions, project-memory text, or Luau source.
    """

    if not isinstance(config, Mapping):
        raise AutonomyPolicyError("config must be a trusted application mapping")
    assistant = config.get("assistant", {})
    if not isinstance(assistant, Mapping):
        raise AutonomyPolicyError("assistant configuration must be a table")
    require_approval = assistant.get("require_approval", True)
    if type(require_approval) is not bool:
        raise AutonomyPolicyError("assistant.require_approval must be a TOML boolean")
    per_response = _bounded_int(
        assistant.get("max_actions_per_response", 10),
        "assistant.max_actions_per_response", low=1, high=100,
    )
    autonomy = assistant.get("autonomy", {})
    if not isinstance(autonomy, Mapping):
        raise AutonomyPolicyError("assistant.autonomy must be a TOML table")

    # Reject misspelled/undocumented keys instead of silently ignoring an
    # intended security option, e.g. `enable_writes` versus `enabled_operations`.
    expected = {
        "enabled_operations", "writable_projects", "max_actions_per_run",
        "max_retries_per_step", "max_run_seconds",
    }
    if set(autonomy) - expected:
        raise AutonomyPolicyError(
            "Unknown assistant.autonomy setting(s): " + ", ".join(sorted(set(autonomy) - expected))
        )
    enabled = _string_names(
        autonomy.get("enabled_operations", sorted(DEFAULT_ENABLED_OPERATIONS)),
        "assistant.autonomy.enabled_operations", choices=SUPPORTED_OPERATIONS,
    )
    # Dangerous built-in operation identifiers cannot be enabled through
    # configuration, even if require_approval is set to false.
    if enabled & HARD_BLOCKED_OPERATIONS:
        raise AutonomyPolicyError("Hard-blocked operations cannot be enabled")

    return PolicySettings(
        require_approval=require_approval,
        enabled_operations=enabled,
        writable_projects=_string_names(
            autonomy.get("writable_projects", []), "assistant.autonomy.writable_projects",
        ),
        max_actions_per_response=per_response,
        max_actions_per_run=_bounded_int(
            autonomy.get("max_actions_per_run", 40), "assistant.autonomy.max_actions_per_run",
            low=1, high=500,
        ),
        max_retries_per_step=_bounded_int(
            autonomy.get("max_retries_per_step", 2), "assistant.autonomy.max_retries_per_step",
            low=0, high=20,
        ),
        max_run_seconds=_bounded_int(
            autonomy.get("max_run_seconds", 900), "assistant.autonomy.max_run_seconds",
            low=1, high=86400,
        ),
    )


def _target_path(value: tuple[str, ...] | None) -> bool:
    """Validate Studio path segments without asking whether they exist."""

    if type(value) is not tuple or not 1 <= len(value) <= 12:
        return False
    # Validate the root TYPE before set membership: an untrusted tuple
    # containing a list/dict must be rejected, not crash on hashing.
    if type(value[0]) is not str or value[0] not in ALLOWED_ROOTS:
        return False
    if value[0] == "game" and len(value) != 1:
        return False
    for part in value:
        if (
            type(part) is not str or not 1 <= len(part) <= 100
            or part in {".", ".."} or part != part.strip()
            or not part or _BAD_PATH.search(part)
        ):
            return False
    return True


def _validate_scope(scope: TrustedWorkScope) -> None:
    """Validate registered scopes, including timezone and specificity."""

    if not isinstance(scope, TrustedWorkScope):
        raise AutonomyPolicyError("Trusted scopes must be TrustedWorkScope objects")
    if type(scope.scope_id) is not str or not 1 <= len(scope.scope_id) <= 128:
        raise AutonomyPolicyError("Invalid work-scope identifier")
    if type(scope.project_name) is not str or not 1 <= len(scope.project_name) <= 120:
        raise AutonomyPolicyError("Invalid work-scope project")
    if type(scope.operation) is not str or scope.operation not in BOUNDED_WRITE_OPERATIONS | BOUNDED_TEST_OPERATIONS:
        raise AutonomyPolicyError("A work scope may only cover a supported bounded write")
    if not _target_path(scope.target_prefix) or len(scope.target_prefix) < 2:
        raise AutonomyPolicyError("A work scope requires a specific Studio target prefix")
    if not isinstance(scope.expires_at, datetime) or scope.expires_at.tzinfo is None or scope.expires_at.utcoffset() is None:
        raise AutonomyPolicyError("A work scope requires an aware expiration time")


# ============================================================
# Strict, non-executing risk and autonomy classification
# ============================================================

class AutonomyPolicy:
    """Classify trusted application requests without executing anything.

    `require_approval` affects discretionary HUMAN-REVIEW prompts only.
    It cannot introduce unsupported operations or disable capability,
    project, target, time, token, or action-count checks.
    """

    def __init__(
        self,
        settings: PolicySettings,
        *,
        trusted_scopes: tuple[TrustedWorkScope, ...] = (),
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        if not isinstance(settings, PolicySettings):
            raise TypeError("settings must come from trusted policy configuration")
        if type(trusted_scopes) is not tuple or len(trusted_scopes) > 100:
            raise AutonomyPolicyError("trusted_scopes must be a bounded tuple")
        if clock is not None and not callable(clock):
            raise AutonomyPolicyError("clock must be callable")
        seen: set[str] = set()
        for scope in trusted_scopes:
            _validate_scope(scope)
            if scope.scope_id in seen:
                raise AutonomyPolicyError("Work-scope identifiers must be unique")
            seen.add(scope.scope_id)
        self.settings = settings
        self._trusted_scopes = {scope.scope_id: scope for scope in trusted_scopes}
        self._clock = clock or (lambda: datetime.now(timezone.utc))

        # Hash the full, immutable policy and registered scopes. A changed
        # settings.toml configuration yields a DIFFERENT fingerprint; a
        # future executor must re-check the latest policy before acting.
        payload = {
            "require_approval": settings.require_approval,
            "enabled_operations": sorted(settings.enabled_operations),
            "writable_projects": sorted(settings.writable_projects),
            "max_actions_per_response": settings.max_actions_per_response,
            "max_actions_per_run": settings.max_actions_per_run,
            "max_retries_per_step": settings.max_retries_per_step,
            "max_run_seconds": settings.max_run_seconds,
            "trusted_scopes": [
                {
                    "scope_id": scope.scope_id,
                    "project_name": scope.project_name,
                    "operation": scope.operation,
                    "target_prefix": list(scope.target_prefix),
                    "expires_at": scope.expires_at.isoformat(),
                }
                for scope in sorted(trusted_scopes, key=lambda row: row.scope_id)
            ],
        }
        digest = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        self.policy_fingerprint = hashlib.sha256(digest.encode("utf-8")).hexdigest()

    def _scope_matches(self, request: PolicyRequest) -> bool:
        """Find a registered, current, non-model-created scope by exact ID."""

        scope = self._trusted_scopes.get(request.scope_id) if isinstance(request.scope_id, str) else None
        if scope is None:
            return False
        now = self._clock()
        if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
            raise AutonomyPolicyError("clock must return a timezone-aware datetime")
        if now >= scope.expires_at:
            return False
        return (
            scope.project_name == request.project_name
            and scope.operation == request.operation
            and request.target is not None
            and request.target[:len(scope.target_prefix)] == scope.target_prefix
        )

    def evaluate(self, request: PolicyRequest) -> PolicyDecision:
        """Choose unattended, review_required or blocked; ALWAYS non-executing."""

        if not isinstance(request, PolicyRequest):
            raise TypeError("request must be a PolicyRequest")
        if type(request.operation) is not str or not request.operation:
            raise AutonomyPolicyError("operation must be a nonempty string")
        risk = (
            "routine" if request.operation in ROUTINE_OPERATIONS
            else "bounded_write" if request.operation in BOUNDED_WRITE_OPERATIONS
            else "bounded_test" if request.operation in BOUNDED_TEST_OPERATIONS
            else "major_decision" if request.operation in MAJOR_DECISION_OPERATIONS
            else "prohibited" if request.operation in HARD_BLOCKED_OPERATIONS
            else "unknown"
        )

        def result(outcome: str, explanation: str) -> PolicyDecision:
            return PolicyDecision(
                outcome=outcome, risk=risk, operation=request.operation,
                reasons=(explanation,), policy_fingerprint=self.policy_fingerprint,
            )

        # Hard denial takes priority over every other input, including
        # settings.toml and any untrusted request that claims to be safe.
        if risk in {"prohibited", "unknown"}:
            return result("blocked", "Operation is unsupported or permanently blocked")
        if request.operation not in self.settings.enabled_operations:
            return result("blocked", "Operation is not enabled in trusted configuration")
        if type(request.actions_in_batch) is not int or not 1 <= request.actions_in_batch <= self.settings.max_actions_per_response:
            return result("blocked", "Action count violates max_actions_per_response")
        if request.project_name is not None and (
            type(request.project_name) is not str
            or not 1 <= len(request.project_name) <= 120
            or request.project_name != request.project_name.strip()
        ):
            return result("blocked", "Invalid project name")
        if request.scope_id is not None and (type(request.scope_id) is not str or not 1 <= len(request.scope_id) <= 128):
            return result("blocked", "Invalid scope identifier")

        studio_action = request.operation.startswith("studio.") or request.operation in BOUNDED_TEST_OPERATIONS
        if studio_action:
            if not request.project_name:
                return result("blocked", "Studio actions require a selected project")
            if not _target_path(request.target):
                return result("blocked", "Studio action has an invalid target path")
            if request.operation != "studio.inspect_hierarchy" and len(request.target) < 2:
                return result("blocked", "Script operation requires a specific target")
        elif request.target is not None:
            return result("blocked", "This operation does not accept a Studio target")

        if risk == "major_decision" and not request.project_name:
            return result("blocked", "A major project decision requires a selected project")

        if risk == "routine":
            # No per-request confirmation is necessary for explicitly
            # allowed low-risk operations. This is NOT permission to run
            # arbitrary shell tests or untrusted Studio plugin requests.
            return result("unattended", "Routine allowlisted operation needs no human prompt")

        if risk in {"bounded_write", "bounded_test"}:
            if request.project_name not in self.settings.writable_projects:
                return result("blocked", "Project is not enabled for proposed Studio writes")
            if self.settings.require_approval:
                if self._scope_matches(request):
                    return result("unattended", "Operation is within a trusted reviewed work scope")
                return result("review_required", "Write is outside any trusted approved work scope")
            return result("unattended", "Human prompt disabled for explicitly permitted write scope")

        # Significant decisions are not executable tools. The policy can
        # nevertheless require the assistant to escalate before proceeding.
        if self.settings.require_approval:
            return result("review_required", "Major decision requires user review")
        return result("unattended", "Human review disabled for this enabled decision type")

    def evaluate_studio_read_request(self, request: object, *, project_name: str) -> PolicyDecision:
        """Adapt Step 11's validated read-only protocol request to policy.

        A valid protocol object is STILL NOT authenticated Studio data.
        The future bridge must independently check the source identity.
        """

        from app.tools.studio_contract import StudioToolRequest
        # Local import keeps the policy's public API small and explicit.

        if not isinstance(request, StudioToolRequest):
            raise AutonomyPolicyError("Expected a Step 11 StudioToolRequest")
        return self.evaluate(PolicyRequest(
            operation=request.operation,
            project_name=project_name,
            target=request.target,
        ))


# ============================================================
# Future-run resource budgeting (NO executor, no background work)
# ============================================================

class AutonomyRunBudget:
    """Reserve bounded work units without actually dispatching any tools."""

    def __init__(
        self,
        settings: PolicySettings,
        *,
        clock: Callable[[], float] = monotonic,
    ) -> None:
        if not isinstance(settings, PolicySettings):
            raise TypeError("settings must be PolicySettings")
        if not callable(clock):
            raise AutonomyPolicyError("clock must be callable")
        self.settings = settings
        self._clock = clock
        self._started_at = clock()
        self._used = 0
        self._retries: dict[str, int] = {}
        self._cancelled = False
        self._lock = RLock()

    def _check_live(self) -> float:
        """Fail closed after cancellation or the elapsed-time deadline."""

        elapsed = self._clock() - self._started_at
        if self._cancelled:
            raise AutonomyBudgetError("Run was cancelled")
        if elapsed < 0 or elapsed >= self.settings.max_run_seconds:
            raise AutonomyBudgetError("Run has exceeded its time budget")
        return elapsed

    def remaining_seconds(self) -> float:
        """Return the available time for a new bounded transport operation."""
        with self._lock:
            return self.settings.max_run_seconds - self._check_live()

    def reserve_actions(self, count: int = 1) -> BudgetSnapshot:
        """Atomically reserve operation slots, without running anything."""

        with self._lock:
            self._check_live()
            if type(count) is not int or not 1 <= count <= self.settings.max_actions_per_response:
                raise AutonomyBudgetError("Invalid action reservation count")
            if self._used + count > self.settings.max_actions_per_run:
                raise AutonomyBudgetError("Run action limit exceeded")
            self._used += count
            return self.snapshot()

    def record_retry(self, step_id: str) -> BudgetSnapshot:
        """Count one attempted retry, rejecting unbounded repeated failure."""

        with self._lock:
            self._check_live()
            if type(step_id) is not str or not re.fullmatch(r"S[1-9][0-9]*", step_id):
                raise AutonomyBudgetError("Invalid step ID")
            existing = self._retries.get(step_id, 0)
            if existing >= self.settings.max_retries_per_step:
                raise AutonomyBudgetError("Retry limit exceeded for step")
            self._retries[step_id] = existing + 1
            return self.snapshot()

    def cancel(self) -> None:
        """Permanently stop future reservations for this run."""

        with self._lock:
            self._cancelled = True

    def snapshot(self) -> BudgetSnapshot:
        """Report accounting; acquiring RLock again is safe and reentrant."""

        with self._lock:
            elapsed = max(0.0, self._clock() - self._started_at)
            return BudgetSnapshot(
                actions_reserved=self._used,
                actions_remaining=self.settings.max_actions_per_run - self._used,
                retries=tuple(sorted(self._retries.items())),
                cancelled=self._cancelled,
                elapsed_seconds=elapsed,
            )
