# ============================================================================
# ROBLOXAI | DURABLE READ-ONLY INSPECTION OWNERSHIP
# File: server/app/services/inspection_job.py
# Purpose: Own one inspection attempt across process exits and fresh starts.
# ============================================================================

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import stat
from uuid import UUID, uuid4

from app.services.autonomy_policy import AutonomyPolicy, PolicyRequest
from app.services.write_target_lock import StudioTargetLock
from app.storage.inspection_checkpoint_store import (
    DiscoveryCheckpoint, InspectionCheckpointError, InspectionCheckpointStore, QuestionReviewSource,
)
from app.tools import studio_contract as contract


def inspection_intent_fingerprint(
    policy: AutonomyPolicy, *, goal: str, project_name: str, root: tuple[str, ...],
    depth: int, discover_module: bool, model_settings: dict | None,
    runtime_limits: dict | None = None,
    durable_step_state: bool = False,
    review_inspection: bool = False,
    review_followup: bool = False,
    interruptible_transports: bool = False,
) -> str:
    """Revalidate the operator's current read intent and hash its exact settings."""
    request = contract.make_request("studio.inspect_hierarchy", root, max_depth=depth)
    if (not isinstance(goal, str) or not 1 <= len(goal.strip()) <= 1000
            or not isinstance(project_name, str) or not 1 <= len(project_name.strip()) <= 120):
        raise InspectionCheckpointError("A durable inspection needs a bounded goal and project label.")
    decision = policy.evaluate(PolicyRequest(
        operation=request.operation, project_name=project_name.strip(),
        target=request.target, actions_in_batch=1,
    ))
    if request.target[0] == "game" or decision.outcome != "unattended":
        raise InspectionCheckpointError("Current policy refused the selected inspection scope.")
    # Only a digest is persisted. A restart requires the operator to supply
    # the same inputs and the current policy to produce the same fingerprint.
    payload = {
        "intent_version": 1, "goal": goal.strip(), "project": project_name.strip(),
        "root": request.target, "depth": request.max_depth,
        "mode": "discover_module" if discover_module else "model_planned",
        "policy": decision.policy_fingerprint, "model": model_settings,
    }
    if runtime_limits is not None:
        from app.services.job_runtime import JobRuntimeLimits
        payload['runtime_limits'] = JobRuntimeLimits(**runtime_limits).__dict__
    if type(durable_step_state) is not bool or durable_step_state and runtime_limits is None:
        raise InspectionCheckpointError('Durable step state requires cumulative job limits.')
    if durable_step_state:
        payload['durable_step_state'] = True
    if type(review_inspection) is not bool or review_inspection and (not durable_step_state or not discover_module):
        raise InspectionCheckpointError('Report review requires deterministic discovery with durable step state.')
    if review_inspection:
        payload['review_inspection'] = True
    if type(review_followup) is not bool or review_followup and not review_inspection:
        raise InspectionCheckpointError('Review follow-up requires report review.')
    if review_followup:
        payload['review_followup'] = True
    if type(interruptible_transports) is not bool or interruptible_transports and runtime_limits is None:
        raise InspectionCheckpointError('Interruptible transports require cumulative job limits.')
    if interruptible_transports:
        payload['interruptible_transports'] = True
    encoded = json.dumps(payload, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode("ascii")).hexdigest()


@dataclass(frozen=True)
class OwnedInspectionAttempt:
    job_id: str
    attempt_id: str
    resume_source: DiscoveryCheckpoint | None = None
    question_review: QuestionReviewSource | None = None


class InspectionJobOwner:
    """Hold the existing cross-process kernel lock until a run shuts down."""

    def __init__(self, checkpoint_db: str | Path) -> None:
        path = Path(checkpoint_db).expanduser().absolute()
        if path.is_symlink():
            raise InspectionCheckpointError("A durable job requires a regular checkpoint file path.")
        self.path = path.resolve()
        self.store = InspectionCheckpointStore(self.path)

    @contextmanager
    def claim(
        self, fingerprint: str, *, restart_job: str | None = None, resume_job: str | None = None,
        model_planned_resume: bool = False,
        answer_job: str | None = None, answers: dict[str, str] | None = None,
        module_choice: tuple[str, ...] | None = None,
    ):
        if sum(value is not None for value in (restart_job, resume_job, answer_job)) > 1:
            raise InspectionCheckpointError("Choose restart, resume, or question review.")
        if (answer_job is None) != (answers is None):
            raise InspectionCheckpointError("Question review requires a job and an answer mapping.")
        if answer_job is not None and not model_planned_resume:
            raise InspectionCheckpointError("Question review requires model-planned inspection.")
        if module_choice is not None and answer_job is None:
            raise InspectionCheckpointError('Module choice requires explicit question review.')
        existing_job = answer_job or resume_job or restart_job
        try:
            job_id = UUID(existing_job) if existing_job is not None else uuid4()
        except (TypeError, ValueError, AttributeError) as exc:
            raise InspectionCheckpointError("Invalid inspection job UUID.") from exc
        if self.path.exists():
            info = self.path.stat()
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise InspectionCheckpointError("A durable job requires a regular, unlinked checkpoint file.")
        elif existing_job is not None:
            raise InspectionCheckpointError("Restart requires the original checkpoint database.")

        # Reuse the OS lock implementation with a separate namespace. The
        # synthetic key identifies a database and job, never a Studio target.
        database_key = hashlib.sha256(os.path.normcase(str(self.path)).encode("utf-8")).hexdigest()
        lock = StudioTargetLock(
            self.path.parent, project=f"InspectionJob {database_key}",
            target=("ServerStorage", f"Job_{job_id.hex}"),
        )
        with lock:
            attempt_id, source = self.store.open_job_attempt(
                str(job_id), fingerprint, restart=restart_job is not None, resume=resume_job is not None,
                model_planned_resume=model_planned_resume,
                answer_questions=answer_job is not None, answers=answers,
                module_choice=module_choice,
            )
            yield OwnedInspectionAttempt(
                str(job_id), attempt_id,
                source if isinstance(source, DiscoveryCheckpoint) else None,
                source if isinstance(source, QuestionReviewSource) else None,
            )
