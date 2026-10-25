# -----------------============================-----------------
# File: action_authorization_service.py
# Description: Records explicit human decisions for ONE validated
#              Roblox Studio action at a time, bound to the exact
#              action batch, source content, parent plan, and step.
#              NEVER runs tools, creates execution tokens, or edits Studio.
# Version: 0.1.0
# -----------------============================-----------------

from __future__ import annotations
# Makes forward-referenced type annotations simpler and safer.

from dataclasses import dataclass
# Creates immutable snapshots of action requests, previews, and decisions.

from datetime import datetime, timedelta, timezone
# Records UTC request timestamps and calculates approval expiration.

from threading import RLock
# Serializes decisions within this service to prevent local replay races.

from typing import Callable
# Describes the injectable UTC clock used by deterministic tests.

from uuid import uuid4
# Generates unpredictable identifiers for authorization requests.

from app.assistant.orchestrator import Orchestrator
# Supplies the trusted proposal registry and current step review status.

from app.services.action_service import ActionBatch, ActionService, ProposedAction
# Supplies already validated, immutable action drafts; NEVER a tool executor.

from app.services.approval_service import proposal_fingerprint
# Rechecks that the parent plan still matches the original exact snapshot.


# ============================================================
# Authorization failures
# ============================================================

class ActionAuthorizationError(RuntimeError):
    """Base error for the local human-action authorization workflow."""


class ActionAuthorizationNotFoundError(ActionAuthorizationError):
    """No authorization request exists for the supplied identifier."""


class ActionAuthorizationStateError(ActionAuthorizationError):
    """A request cannot be decided in its current state."""


class ActionAuthorizationConfirmationError(ActionAuthorizationError):
    """A trusted human's confirmation does not match the exact review."""


# ============================================================
# Immutable authorization records (NO executor capability)
# ============================================================

@dataclass(frozen=True)
class ActionAuthorizationRequest:
    """One human-review request for exactly one stored action draft."""

    request_id: str
    # Unique, process-local request identifier; NOT a bearer token.

    batch_id: str
    # Bound to one registered and still-live action batch.

    proposal_id: str
    # Exact parent proposal registered in the Orchestrator.

    step_id: str
    # Exact step containing the action; does not authorize other steps.

    action_id: str
    # Exact action within the batch: A1, A2, etc.

    project_name: str | None
    # Informational project label captured when the action was proposed.

    plan_fingerprint: str
    # Fingerprint of the complete, already validated parent plan.

    action_fingerprint: str
    # Fingerprint of the complete batch, including all proposed source text.

    created_at: datetime
    # UTC timestamp from the service's clock.

    expires_at: datetime
    # New decisions are refused on or after this timestamp.


@dataclass(frozen=True)
class ActionAuthorizationPreview:
    """The exact information a trusted UI must display to a human."""

    request: ActionAuthorizationRequest
    # Immutable request bound to the selected action and its parent plan.

    goal: str
    # Parent plan's goal; provides context for the proposed operation.

    step_title: str
    # Explains which step is under review.

    kind: str
    # One allowlisted action kind, not an arbitrary tool name.

    target: tuple[str, ...]
    # Exact Roblox Instance-path segments; target existence is unverified.

    max_depth: int | None
    # Inspection depth, if this is a hierarchy-read proposal.

    source: str | None
    # FULL proposed replacement source, without truncation or execution.

    expected_sha256: str | None
    # Claimed expected source hash; NOT checked against live Studio in v0.1.

    authorize_phrase: str
    # Trusted UI collects this *exact* phrase from a human.

    deny_phrase: str
    # Trusted UI collects this exact phrase to reject the action.

    warnings: tuple[str, ...]
    # Reminders about unverified targets and the absence of an executor.

    @property
    def can_execute(self) -> bool:
        """Display and recording must never be mistaken for execution."""
        return False


@dataclass(frozen=True)
class ActionAuthorizationDecision:
    """A recorded human decision; NOT a Studio permission or grant."""

    request_id: str
    # Binds the decision to precisely one request.

    batch_id: str
    # Identifies the exact reviewed action batch.

    action_id: str
    # Identifies the individual action, not the whole batch.

    status: str
    # Either 'authorized' or 'denied', chosen by the trusted UI only.

    plan_fingerprint: str
    # Fingerprint that was displayed when recording this decision.

    action_fingerprint: str
    # Exact source/content fingerprint reviewed by the human.

    decided_at: datetime
    # UTC time of the recorded human decision.

    @property
    def can_execute(self) -> bool:
        """Action review alone can NEVER authorize a Studio tool call."""
        return False


# ============================================================
# Session-only action authorization registry
# ============================================================

class ActionAuthorizationService:
    """Collect exact-action human decisions without executing anything.

    Security boundaries:
    - Only a trusted console/UI may submit an authorize() or deny() call.
      The LLM must NEVER receive this interface as one of its tools.
    - Plan/step review must already be approved and remain approved.
    - The request binds to one action ID, one batch and both fingerprints.
    - The full unmodified proposed source must be displayed for writes.
    - An action authorization is a review decision, NOT an executable token.
    - Requests live only in the current process; restarting clears them.
    - A discarded or modified batch or proposal invalidates past decisions.
    - No scripts, hierarchy, files, memory or database can be modified here.
    """

    def __init__(
        self,
        actions: ActionService,
        orchestrator: Orchestrator,
        *,
        ttl_minutes: int = 20,
        max_requests: int = 100,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        """Bind the authorization registry to one real action/plan session."""

        # Explicit type checks reject bool, which is a subclass of int.
        if type(ttl_minutes) is not int or not 1 <= ttl_minutes <= 1440:
            raise ValueError("ttl_minutes must be an integer from 1 to 1440")
        if type(max_requests) is not int or not 1 <= max_requests <= 1000:
            raise ValueError("max_requests must be an integer from 1 to 1000")
        if clock is not None and not callable(clock):
            raise TypeError("clock must be callable")
        if not isinstance(actions, ActionService):
            raise TypeError("actions must be an ActionService")
        if not isinstance(orchestrator, Orchestrator):
            raise TypeError("orchestrator must be an Orchestrator")

        # ActionService v0.1 does not yet expose a public proposal_source.
        # Checking the actual injected object's identity prevents a human
        # decision being attached to a batch from a different orchestrator.
        if actions._orchestrator is not orchestrator:
            raise ValueError("ActionService belongs to a different Orchestrator")

        # Nothing here talks to the Ollama provider or to Roblox Studio.
        self._actions = actions
        self._orchestrator = orchestrator
        self.ttl_minutes = ttl_minutes
        self.max_requests = max_requests
        self._clock = clock or (lambda: datetime.now(timezone.utc))

        # Keep pending requests, displayed previews, and decisions local.
        self._requests: dict[str, ActionAuthorizationRequest] = {}
        self._reviewed: set[str] = set()
        self._decisions: dict[str, ActionAuthorizationDecision] = {}
        self._lock = RLock()

    def _now(self) -> datetime:
        """Obtain an offset-aware UTC time, rejecting an invalid clock."""

        timestamp = self._clock()
        if not isinstance(timestamp, datetime) or timestamp.tzinfo is None or timestamp.utcoffset() is None:
            raise ActionAuthorizationError("clock must return a timezone-aware datetime")
        return timestamp.astimezone(timezone.utc)

    def _load(self, request_id: str) -> ActionAuthorizationRequest:
        """Load a known request; NEVER invent an ID or create a grant."""

        if not isinstance(request_id, str) or request_id not in self._requests:
            raise ActionAuthorizationNotFoundError(f"Unknown authorization request: {request_id!r}")
        return self._requests[request_id]

    def _current(
        self, request: ActionAuthorizationRequest,
    ) -> tuple[ActionBatch, ProposedAction] | None:
        """Verify that the exact batch and plan are still review-approved."""

        try:
            # A discarded or unknown action batch becomes stale.
            batch = self._actions.get_batch(request.batch_id)
            if (
                batch.batch_id != request.batch_id
                or batch.proposal_id != request.proposal_id
                or batch.step_id != request.step_id
                or batch.project_name != request.project_name
                or batch.plan_fingerprint != request.plan_fingerprint
                or batch.action_fingerprint != request.action_fingerprint
            ):
                return None

            # ActionService recomputes the complete action digest and
            # verifies that the parent plan and step still exist.
            review = self._actions.review_batch(request.batch_id)
            if review.step_review_status != "approved":
                return None
            if any("changed" in blocker or "missing" in blocker for blocker in review.blockers):
                return None

            # Independently check that the parent plan hash is unchanged.
            proposal = self._orchestrator.get_proposal(request.proposal_id)
            if proposal_fingerprint(proposal) != request.plan_fingerprint:
                return None

            # Only the exact individual action may use this request.
            action = next((item for item in batch.actions if item.id == request.action_id), None)
            if action is None:
                return None
            return batch, action
        except (KeyError, ValueError, RuntimeError, TypeError):
            # Invalidated or discarded session state fails closed.
            return None

    def _status_unlocked(self, request: ActionAuthorizationRequest) -> str:
        """Recompute current validity instead of trusting an old decision."""

        # Stale source/plan/rejected reviews have priority over expiration.
        if self._current(request) is None:
            return "stale"

        # An expired decision is never valid for future use, even if its
        # historical decision object still exists in this service.
        if self._now() >= request.expires_at:
            return "expired"

        # A recorded decision does not confer permission to run tools.
        decision = self._decisions.get(request.request_id)
        return decision.status if decision is not None else "pending"

    def get_status(self, request_id: str) -> str:
        """Return pending, authorized, denied, expired, or stale."""

        with self._lock:
            return self._status_unlocked(self._load(request_id))

    def get_request(self, request_id: str) -> ActionAuthorizationRequest:
        """Read a request without claiming its preview was displayed."""

        with self._lock:
            return self._load(request_id)

    def list_requests(self) -> tuple[ActionAuthorizationRequest, ...]:
        """List immutable requests in creation order, without editing them."""

        with self._lock:
            return tuple(self._requests.values())

    def request_action(self, batch_id: str, action_id: str) -> ActionAuthorizationRequest:
        """Request an explicit human decision for one exact action."""

        with self._lock:
            # Use only validated ActionService batches, not a raw LLM dict.
            if not isinstance(batch_id, str) or not isinstance(action_id, str):
                raise ValueError("batch_id and action_id must be strings")
            try:
                batch = self._actions.get_batch(batch_id)
                review = self._actions.review_batch(batch_id)
            except (ValueError, RuntimeError, TypeError) as exc:
                raise ActionAuthorizationStateError("Unknown or stale action batch") from exc

            # Plan review alone is insufficient for execution, but is a
            # required prior HUMAN review before action authorization.
            if review.step_review_status != "approved" or any(
                "changed" in blocker or "missing" in blocker for blocker in review.blockers
            ):
                raise ActionAuthorizationStateError("Parent plan/step review must be currently approved")

            action = next((item for item in batch.actions if item.id == action_id), None)
            if action is None:
                raise ValueError(f"Unknown action ID: {action_id!r}")

            # A pending/authorized request for the same exact action must
            # not be duplicated. Denials and expirations can be re-reviewed.
            for existing in self._requests.values():
                if existing.batch_id == batch_id and existing.action_id == action_id:
                    if self._status_unlocked(existing) in {"pending", "authorized"}:
                        raise ActionAuthorizationStateError("An active request already exists for this action")

            if len(self._requests) >= self.max_requests:
                raise ActionAuthorizationStateError("Action review request limit reached")

            # Bind the request to the reviewed batch and its parent plan.
            now = self._now()
            request = ActionAuthorizationRequest(
                request_id=str(uuid4()),
                batch_id=batch.batch_id,
                proposal_id=batch.proposal_id,
                step_id=batch.step_id,
                action_id=action.id,
                project_name=batch.project_name,
                plan_fingerprint=batch.plan_fingerprint,
                action_fingerprint=batch.action_fingerprint,
                created_at=now,
                expires_at=now + timedelta(minutes=self.ttl_minutes),
            )
            self._requests[request.request_id] = request
            return request

    def preview(self, request_id: str) -> ActionAuthorizationPreview:
        """Return the ENTIRE selected action for review and mark it shown."""

        with self._lock:
            request = self._load(request_id)
            if self._status_unlocked(request) != "pending":
                raise ActionAuthorizationStateError("Only pending action requests may be previewed")

            # A valid current request has one exactly matching action.
            _, action = self._current(request)  # type: ignore[misc]
            proposal = self._orchestrator.get_proposal(request.proposal_id)
            step = next(step for step in proposal.plan.steps if step.id == request.step_id)

            # Include complete replacement text and expected source hash.
            # Never truncate the source, even if a CLI chooses to scroll.
            review = ActionAuthorizationPreview(
                request=request,
                goal=proposal.plan.goal,
                step_title=step.title,
                kind=action.kind,
                target=action.target,
                max_depth=action.max_depth,
                source=action.source,
                expected_sha256=action.expected_sha256,
                authorize_phrase=f"AUTHORIZE {request.request_id}",
                deny_phrase=f"DENY {request.request_id}",
                warnings=(
                    "Action target and expected script hash have NOT been checked against live Studio",
                    "This decision does NOT permit tool execution or Studio modification",
                    "Prerequisites still require verification by a future trusted executor",
                ),
            )
            self._reviewed.add(request_id)
            return review

    def _require_ready(self, request_id: str) -> ActionAuthorizationRequest:
        """Enforce freshness and a prior exact preview before any decision."""

        request = self._load(request_id)
        state = self._status_unlocked(request)
        if state != "pending":
            raise ActionAuthorizationStateError(f"Cannot decide an action request in status {state}")
        if request_id not in self._reviewed:
            raise ActionAuthorizationStateError("Review the exact action before deciding")
        return request

    def authorize(
        self,
        request_id: str,
        *,
        confirmation: str,
        reviewed_action_fingerprint: str,
        reviewed_plan_fingerprint: str,
    ) -> ActionAuthorizationDecision:
        """Record human action consent, never return an execution token."""

        with self._lock:
            request = self._require_ready(request_id)

            # Require fingerprints for BOTH reviewed objects, because a
            # plan-wide review decision alone must never authorize an action.
            if (
                type(reviewed_action_fingerprint) is not str
                or reviewed_action_fingerprint != request.action_fingerprint
                or type(reviewed_plan_fingerprint) is not str
                or reviewed_plan_fingerprint != request.plan_fingerprint
            ):
                raise ActionAuthorizationConfirmationError("Reviewed action/plan fingerprint mismatch")

            # Only direct human console/UI input may supply confirmation.
            if type(confirmation) is not str or confirmation != f"AUTHORIZE {request_id}":
                raise ActionAuthorizationConfirmationError("Exact human authorization phrase required")

            decision = ActionAuthorizationDecision(
                request_id=request_id,
                batch_id=request.batch_id,
                action_id=request.action_id,
                status="authorized",
                plan_fingerprint=request.plan_fingerprint,
                action_fingerprint=request.action_fingerprint,
                decided_at=self._now(),
            )
            self._decisions[request_id] = decision
            return decision

    def deny(self, request_id: str, *, confirmation: str) -> ActionAuthorizationDecision:
        """Record a human denial for the exact action (without executing)."""

        with self._lock:
            request = self._require_ready(request_id)
            if type(confirmation) is not str or confirmation != f"DENY {request_id}":
                raise ActionAuthorizationConfirmationError("Exact human denial phrase required")
            decision = ActionAuthorizationDecision(
                request_id=request_id,
                batch_id=request.batch_id,
                action_id=request.action_id,
                status="denied",
                plan_fingerprint=request.plan_fingerprint,
                action_fingerprint=request.action_fingerprint,
                decided_at=self._now(),
            )
            self._decisions[request_id] = decision
            return decision

    def get_decision(self, request_id: str) -> ActionAuthorizationDecision | None:
        """Return historical review metadata, never executable authority."""

        with self._lock:
            self._load(request_id)
            return self._decisions.get(request_id)

    def action_status(self, batch_id: str, action_id: str) -> str:
        """Read the newest matching request status, or 'not_requested'."""

        with self._lock:
            # Ensure callers cannot claim a request status for an unknown
            # batch or a different action within the same batch.
            batch = self._actions.get_batch(batch_id)
            if action_id not in {action.id for action in batch.actions}:
                raise ValueError(f"Unknown action ID: {action_id!r}")
            matches = (
                request for request in reversed(tuple(self._requests.values()))
                if request.batch_id == batch_id and request.action_id == action_id
            )
            current = next(matches, None)
            return self._status_unlocked(current) if current is not None else "not_requested"
