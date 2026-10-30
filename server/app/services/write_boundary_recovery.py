# ============================================================================
# ROBLOXAI | STEP 18.5A CONDITIONAL ROLLBACK ASSESSMENT (READ-ONLY)
# File: server/app/services/write_boundary_recovery.py
# Version: 0.1.0
# Purpose: Evaluate a trusted Step 17 rollback draft against a fresh source.
# Security: NO Studio writer, no rollback submission or implicit permission.
# ============================================================================

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import re

from app.services.change_preview_service import RollbackDraft, validate_script_receipt
from app.services.write_boundary_scope import ExactWriteScope, WriteBoundaryError
from app.tools.studio_inspection import InspectionReceipt


_HASH = re.compile(r"[a-f0-9]{64}\Z", re.ASCII)


@dataclass(frozen=True)
class ConditionalRollbackAssessment:
    """An independent readback comparison; NEVER an executable command."""

    state: str  # candidate_only | source_conflict
    project: str
    target: tuple[str, ...]
    expected_current_sha256: str
    observed_sha256: str
    restore_sha256: str
    received_request_id: str

    @property
    def grants_execution(self) -> bool:
        return False


def assess_conditional_rollback(*, draft: RollbackDraft, current: InspectionReceipt,
                                scope: ExactWriteScope) -> ConditionalRollbackAssessment:
    """Checks a prospective reversal; no backup load or execution is allowed.

    A source hash match means only that Studio *reported* the post-change
    bytes. It is not independent proof of edit provenance or object identity.
    A future writer must require separate human approval and atomic Studio CAS
    before changing source. It must not convert candidate_only into success.
    """
    if (type(draft) is not RollbackDraft or type(current) is not InspectionReceipt
            or type(scope) is not ExactWriteScope):
        raise WriteBoundaryError("trusted_rollback_draft_scope_and_read_required")
    if (draft.target != scope.target or draft.script_class != scope.script_class
            or not isinstance(draft.original_source, str)):
        raise WriteBoundaryError("rollback_target_or_class_outside_scope")
    if (type(draft.expected_current_sha256) is not str or not _HASH.fullmatch(draft.expected_current_sha256)
            or type(draft.restore_sha256) is not str or not _HASH.fullmatch(draft.restore_sha256)
            or draft.restore_sha256 == draft.expected_current_sha256):
        raise WriteBoundaryError("invalid_rollback_source_hashes")
    source_size = len(draft.original_source.encode('utf-8'))
    if (source_size > scope.max_source_bytes
            or sha256(draft.original_source.encode('utf-8')).hexdigest() != draft.restore_sha256):
        raise WriteBoundaryError("restore_source_not_hash_bound_or_too_large")
    _, observed_sha, klass, _ = validate_script_receipt(
        current, scope.target, clock=lambda: datetime.now(timezone.utc), max_age_seconds=60)
    if klass != scope.script_class:
        raise WriteBoundaryError("rollback_target_class_changed")
    if current.request.request_id == draft.observed_request_id:
        raise WriteBoundaryError("new_read_required_for_rollback_assessment")
    return ConditionalRollbackAssessment(
        state="candidate_only" if observed_sha == draft.expected_current_sha256 else "source_conflict",
        project=scope.project, target=scope.target,
        expected_current_sha256=draft.expected_current_sha256,
        observed_sha256=observed_sha, restore_sha256=draft.restore_sha256,
        received_request_id=current.request.request_id,
    )
