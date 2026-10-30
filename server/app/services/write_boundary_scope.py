# ============================================================================
# ROBLOXAI | STEP 18.5A EXACT-SCOPE WRITE EVIDENCE (NON-EXECUTING)
# File: server/app/services/write_boundary_scope.py
# Version: 0.1.0
# Purpose: Bind a reviewed, trusted policy decision to one immutable script
#          target, source pair, and fresh authenticated read receipt.
# Security: Evidence is NOT a bearer token, Studio permission, or write API.
# ============================================================================

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import re
from uuid import uuid4

from app.services.change_preview_service import ChangePreviewService
from app.services.trusted_write_dispatcher import TrustedWriteDispatcher
from app.tools.studio_inspection import InspectionReceipt


class WriteBoundaryError(RuntimeError):
    """The requested write was not supported by the trusted scope/evidence."""


_SEGMENT = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,63}\Z", re.ASCII)
_PROJECT = re.compile(r"[A-Za-z0-9][A-Za-z0-9 _.-]{0,79}\Z", re.ASCII)
_SERVICES = frozenset({"ServerScriptService", "ServerStorage", "ReplicatedStorage"})
_SCRIPT_CLASSES = frozenset({"Script", "LocalScript", "ModuleScript"})
_DIGEST = re.compile(r"[a-f0-9]{64}\Z", re.ASCII)


def validate_identity(project: str, target: tuple[str, ...], script_class: str) -> None:
    """Intentionally narrow, case-sensitive Studio path subset. No globs."""
    if type(project) is not str or not _PROJECT.fullmatch(project) or project in {".", ".."}:
        raise WriteBoundaryError("invalid_exact_project_name")
    if (type(target) is not tuple or not 2 <= len(target) <= 6
            or target[0] not in _SERVICES
            or any(type(x) is not str or not _SEGMENT.fullmatch(x) for x in target)):
        raise WriteBoundaryError("invalid_exact_script_target")
    if type(script_class) is not str or script_class not in _SCRIPT_CLASSES:
        raise WriteBoundaryError("invalid_script_class")


@dataclass(frozen=True)
class ExactWriteScope:
    """Exact local administrator constraint; *not* proof of authorization.

    A future production service must resolve this from trusted configuration
    and Studio place identity. Never accept it from an LLM or remote request.
    """

    project: str
    target: tuple[str, ...]
    script_class: str
    max_source_bytes: int = 32768

    def __post_init__(self) -> None:
        validate_identity(self.project, self.target, self.script_class)
        if type(self.max_source_bytes) is not int or not 1 <= self.max_source_bytes <= 65536:
            raise WriteBoundaryError("invalid_source_byte_limit")

    @property
    def grants_execution(self) -> bool:
        return False


@dataclass(frozen=True)
class ScopedWriteEvidence:
    """Source-free reviewed evidence, one use in a later controller only.

    SHA-256 is a consistency fingerprint, not authentication, signature,
    durable Studio object identity, or a lock on the source's current version.
    This class deliberately has no Studio mutation or transport method.
    """

    evidence_id: str
    preview_id: str
    project: str
    target: tuple[str, ...]
    script_class: str
    expected_sha256: str
    proposed_sha256: str
    original_bytes: int
    proposed_bytes: int
    plan_fingerprint: str
    action_fingerprint: str
    policy_fingerprint: str
    observation_request_id: str
    recorded_at: str

    @property
    def grants_execution(self) -> bool:
        return False


def _hash_match(data: str, digest: str) -> bool:
    return (type(data) is str and type(digest) is str and _DIGEST.fullmatch(digest) is not None
            and sha256(data.encode("utf-8")).hexdigest() == digest)


def compile_write_evidence(*, gate: TrustedWriteDispatcher, previews: ChangePreviewService,
                           preview_id: str, fresh_receipt: InspectionReceipt,
                           scope: ExactWriteScope, scope_id: str | None = None) -> ScopedWriteEvidence:
    """Evaluate REAL Step 18 trusted registries + a *new* paired source read.

    This only produces an inert evidence record. A later stage must provide
    durable backup, full write-ahead journal, OS locks, additional approvals,
    and Studio-side CAS before any real mutation.
    """
    if (type(gate) is not TrustedWriteDispatcher or type(previews) is not ChangePreviewService
            or gate._previews is not previews or type(scope) is not ExactWriteScope
            or type(fresh_receipt) is not InspectionReceipt):
        raise WriteBoundaryError("trusted_gate_preview_scope_and_receipt_required")
    if type(preview_id) is not str or not preview_id:
        raise WriteBoundaryError("registered_preview_id_required")
    if scope_id is not None and (type(scope_id) is not str or not scope_id):
        raise WriteBoundaryError("invalid_scope_identifier")
    preview = previews.get(preview_id)
    if (preview.preview_id != preview_id or preview.project_name != scope.project
            or preview.target != scope.target or preview.script_class != scope.script_class
            or not preview.has_change or preview.diff_truncated):
        raise WriteBoundaryError("preview_outside_exact_scope")
    if (type(preview.original_bytes) is not int or type(preview.proposed_bytes) is not int
            or preview.original_bytes < 0 or preview.proposed_bytes <= 0
            or max(preview.original_bytes, preview.proposed_bytes) > scope.max_source_bytes):
        raise WriteBoundaryError("source_bytes_outside_scope_limit")
    if (not _hash_match(preview.original_source, preview.expected_sha256)
            or not _hash_match(preview.proposed_source, preview.proposed_sha256)
            or len(preview.original_source.encode("utf-8")) != preview.original_bytes
            or len(preview.proposed_source.encode("utf-8")) != preview.proposed_bytes):
        raise WriteBoundaryError("trusted_source_hash_or_length_mismatch")
    decision = gate.preflight(preview_id, scope_id=scope_id)
    if (decision.outcome != "eligible" or decision.review_status != "authorized"
            or decision.operation != "studio.replace_script_source"
            or decision.preview_id != preview_id or decision.target != scope.target
            or decision.action_fingerprint != preview.action_fingerprint
            or decision.policy_fingerprint != gate._policy.policy_fingerprint):
        raise WriteBoundaryError("current_trusted_policy_or_review_denied")
    # Reuses Step 17's correlation, receipt recency, target class, digest,
    # request-id uniqueness and stale-baseline checks.
    dry = previews.dry_run_check(preview_id, fresh_receipt)
    if (dry.current_source_matches is not True or dry.observed_sha256 != preview.expected_sha256
            or dry.target != scope.target or dry.checked_request_id == preview.observation_request_id):
        raise WriteBoundaryError("source_does_not_match_fresh_authenticated_read")
    # Check again to reject review/policy changes that happen while reading.
    again = gate.preflight(preview_id, scope_id=scope_id)
    if again != decision:
        raise WriteBoundaryError("trusted_policy_changed_during_preflight")
    return ScopedWriteEvidence(
        evidence_id=str(uuid4()), preview_id=preview_id, project=scope.project,
        target=scope.target, script_class=scope.script_class,
        expected_sha256=preview.expected_sha256, proposed_sha256=preview.proposed_sha256,
        original_bytes=preview.original_bytes, proposed_bytes=preview.proposed_bytes,
        plan_fingerprint=preview.plan_fingerprint,
        action_fingerprint=decision.action_fingerprint,
        policy_fingerprint=decision.policy_fingerprint,
        observation_request_id=dry.checked_request_id,
        recorded_at=datetime.now(timezone.utc).isoformat(),
    )
