# ============================================================================
# ROBLOXAI | STEP 18.5A GUARDED INERT PREFLIGHT
# File: server/app/services/write_boundary_preflight.py
# Version: 0.1.0
# Purpose: Lock exact target, fetch fresh read, recheck real reviews/policy,
#          persist a no-source preflight receipt, release lock. NO WRITES.
# ============================================================================

from __future__ import annotations

from app.services.change_preview_service import ChangePreviewService
from app.services.trusted_write_dispatcher import TrustedWriteDispatcher
from app.services.write_boundary_audit import WriteBoundaryAudit, ArchivedPreflight
from app.services.write_boundary_scope import ExactWriteScope, compile_write_evidence, WriteBoundaryError
from app.services.write_target_lock import StudioTargetLock
from app.tools.studio_inspection import StudioInspector


def audited_write_preflight(*, gate: TrustedWriteDispatcher, previews: ChangePreviewService,
                            inspector: StudioInspector, preview_id: str,
                            scope: ExactWriteScope, lock: StudioTargetLock,
                            audit: WriteBoundaryAudit, scope_id: str | None = None) -> ArchivedPreflight:
    """The only new workflow in Step 18.5A. Entirely non-executing.

    Any future *real* writer must hold a lock throughout backup+queue+readback
    and reconcile prior durable unknowns. This short dry run releases its lock
    immediately; its receipt must NEVER be treated as permission to write.
    """
    if (type(inspector) is not StudioInspector or type(lock) is not StudioTargetLock
            or type(audit) is not WriteBoundaryAudit or type(scope) is not ExactWriteScope):
        raise WriteBoundaryError("real_inspector_lock_audit_and_scope_required")
    if (lock.project, lock.target) != (scope.project, scope.target):
        raise WriteBoundaryError("exact_target_lock_scope_mismatch")
    with lock:
        fresh = inspector.read_script(scope.target, timeout=20)
        evidence = compile_write_evidence(
            gate=gate, previews=previews, preview_id=preview_id,
            fresh_receipt=fresh, scope=scope, scope_id=scope_id,
        )
        return audit.save(evidence, lock=lock)
