# -----------------============================-----------------
# ROBLOXAI | SAFE WRITE PREPARATION — CHANGE PREVIEW SERVICE
# File: server/app/services/change_preview_service.py
# Version: 0.1.0  (development Step 17)
# Purpose: Build exact, inert Luau edit previews and guarded rollback drafts.
# Security: NO Studio writes, no Luau execution, no filesystem/database I/O.
#          Hash checks here cannot replace an atomic CAS inside Studio.
# -----------------============================-----------------

from __future__ import annotations

import difflib
import hashlib
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from threading import RLock
from typing import Callable
from uuid import uuid4

from app.assistant.orchestrator import Orchestrator
from app.services.action_service import ActionService, ActionStateError, _actions_digest
from app.services.approval_service import proposal_fingerprint
from app.tools import studio_contract as contract
from app.tools.studio_inspection import InspectionReceipt

_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_SCRIPTS = frozenset({"Script", "LocalScript", "ModuleScript"})
_ALLOWED_PARTS = frozenset({"Part", "MeshPart", "UnionOperation", "WedgePart", "TrussPart"})
_PROPERTY_TYPES: dict[str, type] = {
    "Anchored": bool,
    "CanCollide": bool,
    "CanTouch": bool,
    "CanQuery": bool,
    "Transparency": float,
    "Reflectance": float,
}


class PreviewError(RuntimeError):
    """A draft or evidence source cannot produce a trustworthy preview."""


class ChangeConflictError(PreviewError):
    """An expected source hash or exact source target no longer matches."""


class PreviewExpiredError(PreviewError):
    """The preview or its original observation exceeds its allowed lifetime."""


@dataclass(frozen=True)
class ScriptChangePreview:
    """Immutable local comparison, never a permission or write command.

    Source is present for a trusted diff/backup UI; repr excludes raw Luau.
    Do not log, send to Ollama, or publish these fields by default.
    """

    preview_id: str
    batch_id: str
    proposal_id: str
    step_id: str
    action_id: str
    project_name: str | None
    plan_fingerprint: str
    action_fingerprint: str
    target: tuple[str, ...]
    script_class: str
    expected_sha256: str
    proposed_sha256: str
    original_source: str = field(repr=False)
    proposed_source: str = field(repr=False)
    unified_diff: str = field(repr=False)
    diff_truncated: bool = False
    original_line_count: int = 0
    proposed_line_count: int = 0
    original_bytes: int = 0
    proposed_bytes: int = 0
    observation_request_id: str = ""
    observed_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    prepared_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    expires_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    provenance: str = "authenticated-plugin-reported (not Studio attestation)"

    @property
    def has_change(self) -> bool:
        return self.expected_sha256 != self.proposed_sha256

    @property
    def can_execute(self) -> bool:
        return False


@dataclass(frozen=True)
class DryRunCheck:
    """A fresh read matched this preview's baseline, but CAS is still required."""

    preview_id: str
    target: tuple[str, ...]
    observed_sha256: str
    checked_request_id: str
    checked_at: datetime
    current_source_matches: bool = True

    @property
    def can_execute(self) -> bool:
        return False


@dataclass(frozen=True)
class RollbackDraft:
    """Inert reverse edit with optimistic hash precondition.

    A future trusted executor must atomically compare the Studio source hash
    against expected_current_sha256 and then apply original_source. This
    module never submits a write operation to Studio.
    """

    target: tuple[str, ...]
    script_class: str
    original_source: str = field(repr=False)
    expected_current_sha256: str = ""
    restore_sha256: str = ""
    backup_reference: str = ""
    observed_request_id: str = ""

    @property
    def can_execute(self) -> bool:
        return False


@dataclass(frozen=True)
class ObjectChangeDesign:
    """Bounded property *design*, blocked until property-read support exists.

    Step 14 hierarchy responses only include class/path/child-count. They do
    not include live properties, so no before/after property diff or trusted
    property-version hash can be computed in Step 17.
    """

    target: tuple[str, ...]
    class_name: str
    proposed_values: tuple[tuple[str, bool | float], ...]
    hierarchy_request_id: str
    status: str = "blocked_unverified_live_properties"

    @property
    def can_execute(self) -> bool:
        return False


# ==============================================================
# Strict correlation and time helpers
# ==============================================================

def _now(clock: Callable[[], datetime]) -> datetime:
    value = clock()
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise PreviewError("Clock must provide a timezone-aware datetime")
    return value.astimezone(timezone.utc)


def _timestamp(receipt: InspectionReceipt, now: datetime, *, age_seconds: int) -> datetime:
    value = receipt.received_at
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise PreviewError("Read receipt must have a timezone-aware timestamp")
    observed = value.astimezone(timezone.utc)
    if observed > now + timedelta(seconds=5):
        raise PreviewError("A future-dated Studio observation cannot be trusted")
    if now - observed > timedelta(seconds=age_seconds):
        raise PreviewExpiredError("Studio observation is too old for an edit preview")
    return observed


def validate_script_receipt(
    receipt: InspectionReceipt, target: tuple[str, ...], *,
    clock: Callable[[], datetime], max_age_seconds: int = 120,
) -> tuple[str, str, str, datetime]:
    """Recheck the exact paired-session request, response and source digest.

    This is an additional local check atop Step 11's strict wire decoding;
    trusted Python code must not accept an arbitrary model dict as evidence.
    The digest validates returned bytes, NOT Studio identity or freshness.
    """
    if type(receipt) is not InspectionReceipt or receipt.transport_authenticated is not True:
        raise PreviewError("Only a genuine authenticated inspection receipt is accepted")
    req, res = receipt.request, receipt.response
    if (
        req.operation != "studio.read_script"
        or res.operation != req.operation
        or res.request_id != req.request_id
        or req.target != target
        or not receipt.source_sha256_validated
        or not receipt.success
    ):
        raise PreviewError("Read evidence does not match a successful exact script request")
    # The wire validator rejects illegal paths/classes, plus invalid text,
    # even when the service was handed a directly constructed dataclass.
    contract.encode_request(req)
    result = receipt.script
    if result is None or result.target != target or result.class_name not in _SCRIPTS:
        raise PreviewError("Source result target or script class does not match")
    if type(result.source) is not str or type(result.sha256) is not str:
        raise PreviewError("Source and source digest must be strings")
    try:
        old_bytes = result.source.encode("utf-8")
    except UnicodeError as exc:
        raise PreviewError("Source must be valid UTF-8") from exc
    if len(old_bytes) > contract.MAX_SCRIPT_SOURCE_BYTES:
        raise PreviewError("Returned source exceeds Studio protocol limit")
    if _SHA256.fullmatch(result.sha256) is None or hashlib.sha256(old_bytes).hexdigest() != result.sha256:
        raise PreviewError("Script source SHA-256 does not match the returned bytes")
    observed = _timestamp(receipt, _now(clock), age_seconds=max_age_seconds)
    return result.source, result.sha256, result.class_name, observed


def _bounded_diff(old: str, new: str, max_diff_chars: int, max_diff_lines: int) -> tuple[str, bool, int, int]:
    """Bound work as well as output: do not quadratic-diff giant line arrays."""
    original_lines, proposed_lines = old.splitlines(keepends=True), new.splitlines(keepends=True)
    before, after = len(original_lines), len(proposed_lines)
    if before > max_diff_lines or after > max_diff_lines:
        return "[DIFF OMITTED: too many lines; compare source hashes and full trusted editor preview]", True, before, after
    stream = difflib.unified_diff(original_lines, proposed_lines, fromfile="original", tofile="proposed", lineterm="\n")
    chunks: list[str] = []
    count = 0
    for line in stream:
        # Never accumulate unbounded output even if the diff is pathological.
        remaining = max_diff_chars - count
        if len(line) > remaining:
            if remaining > 0:
                chunks.append(line[:remaining])
            return "".join(chunks), True, before, after
        chunks.append(line)
        count += len(line)
    return "".join(chunks), False, before, after


class ChangePreviewService:
    """Store bounded, exact in-memory previews for ActionService write drafts.

    Construction, prepare, dry_run_check and rollback_proposal NEVER send an
    instruction to Studio or write a file. A successful dry-run is not a
    capability: only a future Studio-side atomic compare-and-swap can prevent
    the target changing after this function returns.
    """

    def __init__(
        self, actions: ActionService, orchestrator: Orchestrator, *,
        clock: Callable[[], datetime] | None = None,
        ttl_seconds: int = 120,
        max_previews: int = 25,
        max_diff_chars: int = 12000,
        max_diff_lines: int = 600,
    ) -> None:
        if not isinstance(actions, ActionService) or not isinstance(orchestrator, Orchestrator):
            raise TypeError("A real ActionService and Orchestrator are required")
        for name, value, lo, hi in (
            ("ttl_seconds", ttl_seconds, 1, 3600),
            ("max_previews", max_previews, 1, 100),
            ("max_diff_chars", max_diff_chars, 100, 100000),
            ("max_diff_lines", max_diff_lines, 10, 2000),
        ):
            if type(value) is not int or not lo <= value <= hi:
                raise ValueError(f"{name} must be an integer in {lo}..{hi}")
        if clock is not None and not callable(clock):
            raise TypeError("clock must be callable")
        self._actions, self._orchestrator = actions, orchestrator
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self.ttl_seconds = ttl_seconds
        self.max_previews = max_previews
        self.max_diff_chars = max_diff_chars
        self.max_diff_lines = max_diff_lines
        self._previews: dict[str, ScriptChangePreview] = {}
        self._lock = RLock()

    def _current_action(self, batch_id: str, action_id: str):
        """Resolve from the trusted registries; model-supplied action IDs do not authorize."""
        try:
            batch = self._actions.get_batch(batch_id)
            proposal = self._orchestrator.get_proposal(batch.proposal_id)
        except (ActionStateError, RuntimeError, KeyError) as exc:
            raise PreviewError("Unknown, discarded or stale action batch") from exc
        if proposal_fingerprint(proposal) != batch.plan_fingerprint or (
            _actions_digest(batch.actions, proposal_id=batch.proposal_id, step_id=batch.step_id)
            != batch.action_fingerprint
        ):
            raise PreviewError("Parent plan or batch fingerprint changed")
        steps = {step.id: step for step in proposal.plan.steps}
        if batch.step_id not in steps or steps[batch.step_id].kind != "implement":
            raise PreviewError("Only an implement plan step may preview a replacement")
        review_row = next((r for r in self._orchestrator.review(batch.proposal_id).steps if r.step_id == batch.step_id), None)
        if review_row is None or review_row.review_status == "rejected":
            raise PreviewError("Missing or rejected plan step")
        action = next((a for a in batch.actions if a.id == action_id), None)
        if action is None or action.kind != "studio.replace_script_source":
            raise PreviewError("Selected action is not an existing script-replacement draft")
        if action.source is None or action.expected_sha256 is None or _SHA256.fullmatch(action.expected_sha256) is None:
            raise PreviewError("Replacement must carry exact Luau text and expected SHA-256")
        return batch, action

    def prepare(self, batch_id: str, action_id: str, receipt: InspectionReceipt) -> ScriptChangePreview:
        """Compare proposed Luau text with a current matching script-read receipt."""
        with self._lock:
            if len(self._previews) >= self.max_previews:
                raise PreviewError("Session preview registry limit reached")
            batch, action = self._current_action(batch_id, action_id)
            old, original_sha, script_class, observed = validate_script_receipt(
                receipt, action.target, clock=self._clock, max_age_seconds=self.ttl_seconds,
            )
            if original_sha != action.expected_sha256:
                raise ChangeConflictError("Expected source hash disagrees with current Studio read")
            try:
                proposed = action.source.encode("utf-8")
            except UnicodeError as exc:
                raise PreviewError("Proposed Luau is not valid UTF-8") from exc
            if len(proposed) > contract.MAX_SCRIPT_SOURCE_BYTES:
                raise PreviewError("Proposed Luau exceeds Studio source byte limit")
            digest = hashlib.sha256(proposed).hexdigest()
            diff, truncated, old_lines, new_lines = _bounded_diff(
                old, action.source, self.max_diff_chars, self.max_diff_lines,
            )
            now = _now(self._clock)
            preview = ScriptChangePreview(
                preview_id=str(uuid4()), batch_id=batch.batch_id,
                proposal_id=batch.proposal_id, step_id=batch.step_id,
                action_id=action.id, project_name=batch.project_name,
                plan_fingerprint=batch.plan_fingerprint, action_fingerprint=batch.action_fingerprint,
                target=action.target, script_class=script_class,
                expected_sha256=original_sha, proposed_sha256=digest,
                original_source=old, proposed_source=action.source,
                unified_diff=diff, diff_truncated=truncated,
                original_line_count=old_lines, proposed_line_count=new_lines,
                original_bytes=len(old.encode("utf-8")), proposed_bytes=len(proposed),
                observation_request_id=receipt.request.request_id,
                observed_at=observed, prepared_at=now,
                expires_at=now + timedelta(seconds=self.ttl_seconds),
            )
            self._previews[preview.preview_id] = preview
            return preview

    def get(self, preview_id: str) -> ScriptChangePreview:
        """Fetch an existing preview and reject stale plan or action data."""
        with self._lock:
            if type(preview_id) is not str or preview_id not in self._previews:
                raise PreviewError("Unknown or discarded preview")
            preview = self._previews[preview_id]
            if _now(self._clock) >= preview.expires_at:
                raise PreviewExpiredError("Preview has expired; reread Studio source")
            batch, action = self._current_action(preview.batch_id, preview.action_id)
            if (
                batch.plan_fingerprint != preview.plan_fingerprint
                or batch.action_fingerprint != preview.action_fingerprint
                or action.target != preview.target
                or action.expected_sha256 != preview.expected_sha256
                or action.source != preview.proposed_source
            ):
                raise PreviewError("Preview no longer matches trusted plan/action")
            return preview

    def discard(self, preview_id: str) -> None:
        """Forget local sensitive sources without touching Studio or backups."""
        with self._lock:
            self.get(preview_id)
            del self._previews[preview_id]

    def dry_run_check(self, preview_id: str, fresh_receipt: InspectionReceipt) -> DryRunCheck:
        """Fail closed if a *new* authenticated read diverges from the baseline.

        This is not a write authorization. A Studio-side compare-and-swap is
        still essential because source can change immediately afterward.
        """
        preview = self.get(preview_id)
        _, current_sha, current_class, observed = validate_script_receipt(
            fresh_receipt, preview.target, clock=self._clock,
            max_age_seconds=self.ttl_seconds,
        )
        if fresh_receipt.request.request_id == preview.observation_request_id or observed < preview.prepared_at:
            raise PreviewError("A fresh read taken after preview creation is required")
        if current_class != preview.script_class:
            raise ChangeConflictError("Script class changed")
        if current_sha != preview.expected_sha256:
            raise ChangeConflictError("Studio source changed after the preview baseline")
        return DryRunCheck(preview.preview_id, preview.target, current_sha,
                           fresh_receipt.request.request_id, observed)

    def rollback_proposal(self, preview_id: str, after_receipt: InspectionReceipt) -> RollbackDraft:
        """Design a guarded reverse edit only if a NEW read matches proposed text.

        A matching digest does not prove the preview was actually applied by
        RobloxAI; a user may have edited Studio manually to the same source.
        It only makes the reverse operation a conditional candidate.
        """
        preview = self.get(preview_id)
        if not preview.has_change:
            raise PreviewError("No-op edit has no rollback operation")
        _, current_sha, script_class, observed = validate_script_receipt(
            after_receipt, preview.target, clock=self._clock,
            max_age_seconds=self.ttl_seconds,
        )
        if after_receipt.request.request_id == preview.observation_request_id or observed < preview.prepared_at:
            raise PreviewError("Rollback needs a new, post-preview source observation")
        if script_class != preview.script_class or current_sha != preview.proposed_sha256:
            raise ChangeConflictError("Cannot propose rollback over a different current source")
        return RollbackDraft(
            target=preview.target, script_class=preview.script_class,
            original_source=preview.original_source,
            expected_current_sha256=current_sha,
            restore_sha256=preview.expected_sha256,
            backup_reference=preview.preview_id,
            observed_request_id=after_receipt.request.request_id,
        )


def design_bounded_property_change(
    receipt: InspectionReceipt, target: tuple[str, ...], proposed_values: dict[str, object],
) -> ObjectChangeDesign:
    """Design a bounded property change without pretending to read properties.

    No property read or write operation exists in the current Studio bridge.
    Consequently, this design is necessarily blocked, even when the object's
    class and canonical path were observed in the hierarchy.
    """
    if type(receipt) is not InspectionReceipt or receipt.transport_authenticated is not True or receipt.hierarchy is None:
        raise PreviewError("A successful authenticated hierarchy receipt is required")
    if receipt.request.operation != "studio.inspect_hierarchy" or receipt.response.request_id != receipt.request.request_id:
        raise PreviewError("Hierarchy receipt has mismatched request identity")
    if type(target) is not tuple:
        raise PreviewError("Object target must be a canonical tuple path")
    try:
        contract.make_request("studio.inspect_hierarchy", target, max_depth=1)
    except contract.StudioProtocolError as exc:
        raise PreviewError("Invalid object target path") from exc
    node = next((row for row in receipt.hierarchy.nodes if row.path == target), None)
    if node is None or node.class_name not in _ALLOWED_PARTS:
        raise PreviewError("Selected object is not an observed supported Part subclass")
    if type(proposed_values) is not dict or not 1 <= len(proposed_values) <= 6:
        raise PreviewError("One to six exact proposed property values are required")
    checked: list[tuple[str, bool | float]] = []
    for prop, value in sorted(proposed_values.items()):
        expected_type = _PROPERTY_TYPES.get(prop)
        if expected_type is None:
            raise PreviewError("Property is not on Step 17's bounded design allowlist")
        if prop in ("Transparency", "Reflectance"):
            if type(value) not in (int, float) or not 0.0 <= value <= 1.0:
                raise PreviewError("Transparency and Reflectance must be finite numbers in [0,1]")
            checked.append((prop, float(value)))
        elif type(value) is not expected_type:
            raise PreviewError("Boolean Part properties require actual boolean values")
        else:
            checked.append((prop, value))
    return ObjectChangeDesign(target, node.class_name, tuple(checked), receipt.request.request_id)
