# -----------------============================-----------------
# File: action_service.py
# Description: Validates and tracks proposed Roblox Studio actions.
#              Binds inert action descriptions to real, unchanged plans.
#              NEVER runs tools, executes Luau, or modifies Studio.
# Version: 0.1.0
# -----------------============================-----------------

from __future__ import annotations
# Defers type-annotation evaluation for compatibility and type clarity.

import hashlib
# Calculates stable fingerprints for immutable action descriptions.

import json
# Parses one complete JSON action proposal without running its contents.

import re
# Validates step/action identifiers and expected source hashes.

from dataclasses import dataclass
# Provides immutable records for action drafts, batches, and reviews.

from datetime import datetime, timezone
# Records proposal creation time using an explicit UTC offset.

from threading import RLock
# Keeps the session's action-batch registry consistent across callers.

from uuid import uuid4
# Assigns unpredictable identifiers to session-local action batches.

from app.assistant.orchestrator import Orchestrator, ProposalNotFoundError
# Resolves trusted, already-validated plans rather than model-provided ones.

from app.services.approval_service import proposal_fingerprint
# Reuses the exact-plan hash used by the existing human review system.


# ============================================================
# Errors and immutable public records
# ============================================================

class ActionValidationError(ValueError):
    """Raised when a model-proposed action does not match the strict schema."""


class ActionStateError(RuntimeError):
    """Raised when a proposal is stale, missing, or unsuitable for a draft."""


@dataclass(frozen=True)
class ProposedAction:
    """Description of one operation; this object is NOT executable."""

    id: str
    # Sequential identifier within the batch: A1, A2, and so forth.

    kind: str
    # An explicitly allowlisted Studio operation description.

    target: tuple[str, ...]
    # Immutable Instance-path segments; never a filesystem path or expression.

    max_depth: int | None = None
    # Hierarchy-inspection depth; present only for inspect_hierarchy.

    source: str | None = None
    # Proposed Luau source, stored as inert text; NEVER evaluated here.

    expected_sha256: str | None = None
    # Required precondition for future script replacement (not yet enforced).


@dataclass(frozen=True)
class ActionBatch:
    """An exact set of proposed actions bound to one registered plan step."""

    batch_id: str
    # Session-unique identifier controlled by trusted application code.

    proposal_id: str
    # Original Orchestrator proposal ID, checked against trusted storage.

    step_id: str
    # Exact S1/S2/... step in the trusted proposal.

    project_name: str | None
    # Project association inherited from the Orchestrator proposal.

    plan_fingerprint: str
    # Fingerprint of the entire parent plan at proposal creation time.

    action_fingerprint: str
    # Fingerprint of these precise action descriptions (including source).

    actions: tuple[ProposedAction, ...]
    # Immutable descriptions. Never interpreted as tool dispatch calls.

    created_at: datetime
    # A timezone-aware UTC timestamp for reporting only.

    @property
    def status(self) -> str:
        """A proposed action batch is always unapproved in v0.1."""

        return "proposed"


@dataclass(frozen=True)
class ActionReview:
    """Read-only report explaining why an action batch cannot execute."""

    batch: ActionBatch
    # Exact action batch being inspected.

    step_review_status: str
    # Human's PLAN-review status, not per-action authorization.

    blockers: tuple[str, ...]
    # Reasons execution remains prohibited even after plan review approval.

    @property
    def can_execute(self) -> bool:
        """No action can execute until a future trusted executor is built."""

        return False


# ============================================================
# Strict JSON schema constants
# ============================================================

# One proposal step may describe multiple candidate actions, but the
# chosen limit prevents overwhelming a future user-facing review screen.
SUPPORTED_ACTIONS = frozenset({
    "studio.inspect_hierarchy",
    "studio.read_script",
    "studio.replace_script_source",
})

# Only known Roblox services or the game root may begin an Instance path.
# Names after the first segment are case-sensitive Instance names.
ALLOWED_ROOTS = frozenset({
    "game", "Workspace", "ReplicatedStorage", "ReplicatedFirst",
    "ServerScriptService", "ServerStorage", "StarterPlayer", "StarterGui",
    "StarterPack", "Lighting", "SoundService", "Teams", "Players",
    "TestService", "Chat", "TextChatService",
})

# Model-supplied keys are deliberately exact; unknown settings must
# not be silently forwarded to a future privileged Studio plugin.
_TOP_FIELDS = {"schema_version", "proposal_id", "step_id", "actions"}
_ACTION_FIELDS = {"id", "kind", "target", "parameters"}
_INSPECT_FIELDS = {"max_depth"}
_READ_FIELDS: set[str] = set()
_REPLACE_FIELDS = {"source", "expected_sha256"}
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_BAD_PATH_CHARACTER = re.compile(r"[\x00-\x1f\x7f/\\]")

# A read/inspect is allowed as a proposal under all plan-step kinds.
# A script replacement may only be proposed under an implement step.
# Neither restriction is an authorization to invoke the corresponding tool.
_READ_KINDS = frozenset({"studio.inspect_hierarchy", "studio.read_script"})


def _unique_keys(pairs: list[tuple[str, object]]) -> dict:
    """Reject duplicate JSON keys instead of accepting the final value."""

    result: dict = {}
    for name, value in pairs:
        if name in result:
            raise ActionValidationError(f"Duplicate JSON key: {name}")
        result[name] = value
    return result


def _reject_json_constant(value: str) -> None:
    """Reject NaN/Infinity, which are not permitted in strict JSON."""

    raise ActionValidationError(f"Nonstandard JSON constant: {value}")


def _object(value: object, expected: set[str], label: str) -> dict:
    """Require an object with exactly the supported names."""

    if not isinstance(value, dict) or set(value) != expected:
        raise ActionValidationError(f"{label} must contain exactly {sorted(expected)}")
    return value


def _path(value: object, *, script: bool) -> tuple[str, ...]:
    """Validate a bounded Roblox Instance path represented as segments."""

    # Segments avoid ambiguous dotted-string lookup and prevent hidden
    # escaping, absolute filesystem paths, or arbitrary code expressions.
    if not isinstance(value, list) or not 1 <= len(value) <= 12:
        raise ActionValidationError("target must have 1 to 12 path segments")
    for segment in value:
        if (
            not isinstance(segment, str)
            or not 1 <= len(segment) <= 100
            or not segment.strip()
            or segment != segment.strip()
            or segment in {".", ".."}
            or _BAD_PATH_CHARACTER.search(segment) is not None
        ):
            raise ActionValidationError("Invalid Roblox Instance-path segment")
    if value[0] not in ALLOWED_ROOTS:
        raise ActionValidationError("Target must start with a known Roblox root")
    if script and (len(value) < 2 or value[0] == "game"):
        raise ActionValidationError("Script operations need a specific service-rooted target")
    if not script and value[0] == "game" and len(value) != 1:
        raise ActionValidationError("Use service roots for paths below game")
    return tuple(value)


def _validate_action(item: object, index: int, *, step_kind: str, max_source_chars: int) -> ProposedAction:
    """Validate one inert description according to its exact operation kind."""

    action = _object(item, _ACTION_FIELDS, f"actions[{index - 1}]")
    if action["id"] != f"A{index}":
        raise ActionValidationError(f"Action {index} must have id A{index}")

    kind = action["kind"]
    if not isinstance(kind, str) or kind not in SUPPORTED_ACTIONS:
        raise ActionValidationError(f"Unsupported action kind: {kind!r}")

    # Prevent a read-only/design/review plan step from proposing writes.
    # The future executor must STILL perform stronger runtime checks.
    if kind not in _READ_KINDS and step_kind != "implement":
        raise ActionValidationError("Script replacement can only be proposed for an implement step")

    target = _path(action["target"], script=kind != "studio.inspect_hierarchy")
    parameters = action["parameters"]

    if kind == "studio.inspect_hierarchy":
        parameters = _object(parameters, _INSPECT_FIELDS, "inspect parameters")
        depth = parameters["max_depth"]
        if type(depth) is not int or not 1 <= depth <= 6:
            raise ActionValidationError("max_depth must be an integer from 1 to 6")
        return ProposedAction(id=f"A{index}", kind=kind, target=target, max_depth=depth)

    if kind == "studio.read_script":
        _object(parameters, _READ_FIELDS, "read parameters")
        return ProposedAction(id=f"A{index}", kind=kind, target=target)

    parameters = _object(parameters, _REPLACE_FIELDS, "replace parameters")
    source = parameters["source"]
    expected = parameters["expected_sha256"]

    # Source is untrusted DATA, never code for Python to run. A future
    # executor must check the actual Script class, current source digest,
    # and exact source shown to the human during per-action authorization.
    if not isinstance(source, str) or not source.strip() or len(source) > max_source_chars:
        raise ActionValidationError("source must be nonempty Luau text within the configured size")
    if not isinstance(expected, str) or _SHA256.fullmatch(expected) is None:
        raise ActionValidationError("expected_sha256 must be 64 lowercase hexadecimal characters")
    return ProposedAction(
        id=f"A{index}", kind=kind, target=target,
        source=source, expected_sha256=expected,
    )


def _actions_digest(actions: tuple[ProposedAction, ...], *, proposal_id: str, step_id: str) -> str:
    """Fingerprint exact action descriptions without granting any access."""

    # Preserve every code character in the serialized fingerprint. The
    # digest detects changes but does NOT authenticate the model or user.
    value = {
        "proposal_id": proposal_id,
        "step_id": step_id,
        "actions": [
            {
                "id": action.id, "kind": action.kind,
                "target": list(action.target),
                "max_depth": action.max_depth,
                "source": action.source,
                "expected_sha256": action.expected_sha256,
            }
            for action in actions
        ],
    }
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


# ============================================================
# Proposal-bound, preview-only action service
# ============================================================

class ActionService:
    """Validate and track inert Studio action drafts without dispatching.

    Important boundaries:
    - Only a trusted controller should supply proposal_id and step_id.
    - The LLM may propose descriptions but cannot create authority.
    - Parent plan review approval is NOT action authorization.
    - Drafting, listing, and reviewing do NOT call Studio or write files.
    - Future executors must independently check targets, hashes, live
      project state, prerequisites, and exact human action authorization.
    """

    def __init__(
        self,
        orchestrator: Orchestrator,
        *,
        max_actions: int = 10,
        max_batches: int = 25,
        max_source_chars: int = 32768,
    ) -> None:
        """Create a bounded session registry associated with one Orchestrator."""

        if not callable(getattr(orchestrator, "get_proposal", None)) or not callable(getattr(orchestrator, "review", None)):
            raise TypeError("orchestrator must provide get_proposal() and review()")
        for label, value, high in (
            ("max_actions", max_actions, 10),
            ("max_batches", max_batches, 100),
            ("max_source_chars", max_source_chars, 131072),
        ):
            if type(value) is not int or not 1 <= value <= high:
                raise ValueError(f"{label} must be an integer from 1 to {high}")

        self._orchestrator = orchestrator
        self.max_actions = max_actions
        self.max_batches = max_batches
        self.max_source_chars = max_source_chars
        self._batches: dict[str, ActionBatch] = {}
        self._lock = RLock()

    def propose_actions(self, text: str, *, proposal_id: str, step_id: str) -> ActionBatch:
        """Parse model text into a reviewed-in-future, nonexecuting action batch."""

        # proposal_id and step_id are trusted caller selections; the
        # model's JSON must match them exactly, not choose its own scope.
        with self._lock:
            if len(self._batches) >= self.max_batches:
                raise ActionStateError("Session action-batch limit reached")
            if not isinstance(proposal_id, str) or not isinstance(step_id, str):
                raise ActionValidationError("Trusted proposal_id and step_id must be strings")
            try:
                proposal = self._orchestrator.get_proposal(proposal_id)
            except ProposalNotFoundError as exc:
                raise ActionStateError("Unknown or discarded parent proposal") from exc

            steps = {step.id: step for step in proposal.plan.steps}
            if step_id not in steps:
                raise ActionValidationError("Selected step does not belong to the proposal")

            # A rejected plan/step must not silently produce new drafts.
            step_review = next(row for row in self._orchestrator.review(proposal_id).steps if row.step_id == step_id)
            if step_review.review_status == "rejected":
                raise ActionStateError("Cannot propose actions for a rejected plan step")

            if not isinstance(text, str) or not text.strip():
                raise ActionValidationError("Action proposal must be complete JSON text")
            if len(text) > 10 + self.max_actions * (self.max_source_chars + 4000):
                raise ActionValidationError("Action proposal exceeds maximum size")
            try:
                payload = json.loads(text, object_pairs_hook=_unique_keys, parse_constant=_reject_json_constant)
            except json.JSONDecodeError as exc:
                raise ActionValidationError("Action proposal is not one valid JSON object") from exc

            data = _object(payload, _TOP_FIELDS, "Action proposal")
            if type(data["schema_version"]) is not int or data["schema_version"] != 1:
                raise ActionValidationError("Only integer schema_version=1 is supported")
            if data["proposal_id"] != proposal_id or data["step_id"] != step_id:
                raise ActionValidationError("Action proposal does not match the trusted proposal and step")

            raw_actions = data["actions"]
            if not isinstance(raw_actions, list) or not 1 <= len(raw_actions) <= self.max_actions:
                raise ActionValidationError("actions must be a nonempty bounded list")

            parsed = tuple(
                _validate_action(row, index, step_kind=steps[step_id].kind, max_source_chars=self.max_source_chars)
                for index, row in enumerate(raw_actions, start=1)
            )
            fingerprint = proposal_fingerprint(proposal)

            # Never pass action text, Luau source, or proposed operation
            # arguments into any executable interface in this release.
            batch = ActionBatch(
                batch_id=str(uuid4()), proposal_id=proposal_id, step_id=step_id,
                project_name=proposal.project_name,
                plan_fingerprint=fingerprint,
                action_fingerprint=_actions_digest(parsed, proposal_id=proposal_id, step_id=step_id),
                actions=parsed,
                created_at=datetime.now(timezone.utc),
            )
            self._batches[batch.batch_id] = batch
            return batch

    def get_batch(self, batch_id: str) -> ActionBatch:
        """Retrieve a saved batch without granting authorization."""

        with self._lock:
            if not isinstance(batch_id, str) or batch_id not in self._batches:
                raise ActionStateError(f"Unknown action batch: {batch_id!r}")
            return self._batches[batch_id]

    def list_batches(self) -> tuple[ActionBatch, ...]:
        """Return immutable session snapshots in creation order."""

        with self._lock:
            return tuple(self._batches.values())

    def discard_batch(self, batch_id: str) -> None:
        """Discard only the temporary draft; never modify the parent plan."""

        with self._lock:
            self.get_batch(batch_id)
            del self._batches[batch_id]

    def review_batch(self, batch_id: str) -> ActionReview:
        """Report human plan-review state while refusing all execution."""

        with self._lock:
            batch = self.get_batch(batch_id)
            blockers: list[str] = []

            # Recalculate the draft fingerprint before displaying it.
            # Even an internal accidental replacement of the immutable
            # record must not be presented as the originally checked batch.
            if _actions_digest(
                batch.actions, proposal_id=batch.proposal_id, step_id=batch.step_id,
            ) != batch.action_fingerprint:
                return ActionReview(
                    batch=batch,
                    step_review_status="stale",
                    blockers=(
                        "The action description has changed since validation",
                        "No per-action authorization exists",
                        "No trusted Roblox Studio executor has been configured",
                    ),
                )

            try:
                proposal = self._orchestrator.get_proposal(batch.proposal_id)
                if proposal_fingerprint(proposal) != batch.plan_fingerprint:
                    raise ActionStateError("Parent plan changed after action proposal")
                step_review = next(
                    (row for row in self._orchestrator.review(batch.proposal_id).steps if row.step_id == batch.step_id),
                    None,
                )
                if step_review is None:
                    raise ActionStateError("Parent step no longer exists")
                status = step_review.review_status
            except (ProposalNotFoundError, ActionStateError):
                status = "stale"
                blockers.append("The parent proposal is missing or has changed")

            if status != "approved":
                blockers.append("Human plan/step review is not currently approved")

            # Deliberate hard stops; NO method in this class consumes an
            # approval or forwards any action to a plugin or external tool.
            blockers.extend((
                "No per-action authorization exists",
                "No trusted Roblox Studio executor has been configured",
                "Step prerequisites and live target state have not been verified",
            ))
            return ActionReview(batch=batch, step_review_status=status, blockers=tuple(blockers))
