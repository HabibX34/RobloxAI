# ============================================================================
# ROBLOXAI | DURABLE INSPECTION JOB TESTS
# File: server/tests/test_inspection_job.py
# Purpose: Exercise exclusive ownership, process exit, and restart fencing.
# ============================================================================

from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys

import pytest

from app.services.autonomy_policy import AutonomyPolicy, AutonomyRunBudget, policy_from_config
from app.services.inspection_job import InspectionJobOwner, inspection_intent_fingerprint
from app.services.read_only_executor import InspectionRunResult, ReadStepCompletion
from app.services.write_target_lock import TargetLockError
from app.storage.inspection_checkpoint_store import InspectionCheckpointError


SERVER = Path(__file__).resolve().parents[1]
SPEC = {
    "goal": "Read a module", "project_name": "Local", "root": ("ServerScriptService",),
    "depth": 2, "discover_module": True, "model_settings": None,
}


def intent(**overrides):
    policy = overrides.pop("policy", AutonomyPolicy(policy_from_config({})))
    return inspection_intent_fingerprint(policy, **{**SPEC, **overrides})


def test_process_exit_releases_owner_and_restarts_without_old_evidence(tmp_path):
    path = tmp_path / "checkpoint.sqlite3"
    fingerprint = intent()
    child = """
from datetime import datetime, timezone
import json, os, sys
from app.services.inspection_job import InspectionJobOwner
from app.services.read_only_executor import ReadStepCompletion
owner = InspectionJobOwner(sys.argv[1])
with owner.claim(sys.argv[2]) as attempt:
    run = owner.store.begin("proposal", "plan", job_attempt_id=attempt.attempt_id)
    owner.store.save_step(run, ReadStepCompletion("proposal", "S1", "plan", "manifest", 1, datetime.now(timezone.utc)))
    print(json.dumps([attempt.job_id, attempt.attempt_id, run]), flush=True)
    input()
    os._exit(17)
"""
    owner = InspectionJobOwner(path)
    with subprocess.Popen(
        [sys.executable, "-c", child, str(path), fingerprint], cwd=SERVER,
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
    ) as process:
        try:
            job_id, old_attempt, old_run = json.loads(process.stdout.readline())
            with pytest.raises(TargetLockError, match="target_lock_busy"):
                with owner.claim(fingerprint, restart_job=job_id):
                    pytest.fail("A second process acquired the same job")
            process.stdin.write("\n")
            process.stdin.flush()
            assert process.wait(timeout=10) == 17
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=10)

    # A new owner must use the exact operator intent and current policy.
    changed_policy = AutonomyPolicy(policy_from_config({"assistant": {"require_approval": False}}))
    for mismatch in (intent(root=("Workspace",)), intent(policy=changed_policy)):
        assert mismatch != fingerprint
        with pytest.raises(InspectionCheckpointError, match="differs"):
            with owner.claim(mismatch, restart_job=job_id):
                pytest.fail("A stale configuration was accepted")

    with pytest.raises(InspectionCheckpointError, match="requires a saved S1"):
        with owner.claim(fingerprint, resume_job=job_id):
            pytest.fail("A legacy S1 without a hierarchy fingerprint was accepted")
    assert len(owner.store.get_job(job_id)["attempts"]) == 1

    with owner.claim(fingerprint, restart_job=job_id) as restarted:
        state = owner.store.get_job(job_id)
        old, new = state["attempts"]
        assert old["attempt_id"] == old_attempt and old["status"] == "interrupted"
        assert new["attempt_id"] == restarted.attempt_id and new["run_id"] is None
        assert [step["step_id"] for step in owner.store.get(old_run)["historical_steps"]] == ["S1"]
        with pytest.raises(InspectionCheckpointError, match="inactive job attempt"):
            owner.store.save_step(
                old_run, ReadStepCompletion("proposal", "S2", "plan", "manifest", 1, datetime.now(timezone.utc)),
            )
        with pytest.raises(InspectionCheckpointError, match="completion evidence"):
            owner.store.finish_job_attempt(restarted.attempt_id, "completed")
        owner.store.finish_job_attempt(restarted.attempt_id, "interrupted", reason="operator_interrupted")

    command = [sys.executable, "try_read_only_executor.py", "--checkpoint-db", str(path), "--show-job", job_id]
    reopened = json.loads(subprocess.check_output(command, cwd=SERVER, timeout=10))
    assert reopened["attempts"][1]["reason"] == "operator_interrupted"
    assert reopened["attempts"][0]["run_id"] == old_run


def test_terminal_linked_run_cannot_restart_even_without_attempt_finalization(tmp_path):
    owner = InspectionJobOwner(tmp_path / "checkpoint.sqlite3")
    fingerprint = intent()
    with owner.claim(fingerprint) as attempt:
        run_id = owner.store.begin("proposal", "plan", job_attempt_id=attempt.attempt_id)
        evidence = ReadStepCompletion("proposal", "S1", "plan", "manifest", 1, datetime.now(timezone.utc))
        owner.store.save_step(run_id, evidence)
        budget = AutonomyRunBudget(policy_from_config({})).snapshot()
        owner.store.finish(run_id, InspectionRunResult("proposal", "completed", None, None, (evidence,), budget))

    with pytest.raises(InspectionCheckpointError, match="terminal outcome"):
        with owner.claim(fingerprint, restart_job=attempt.job_id):
            pytest.fail("A completed run was restarted")
    saved = owner.store.get_job(attempt.job_id)["attempts"]
    assert len(saved) == 1 and saved[0]["run_status"] == "completed"
    with pytest.raises(InspectionCheckpointError, match="durable inspection jobs"):
        owner.store.migrate(2)


def test_interrupted_attempts_are_bounded(tmp_path):
    owner = InspectionJobOwner(tmp_path / "checkpoint.sqlite3")
    fingerprint = intent()
    with owner.claim(fingerprint) as first:
        owner.store.finish_job_attempt(first.attempt_id, "interrupted")
    for _ in range(2):
        with owner.claim(fingerprint, restart_job=first.job_id) as attempt:
            owner.store.finish_job_attempt(attempt.attempt_id, "interrupted")
    with pytest.raises(InspectionCheckpointError, match="attempt limit"):
        with owner.claim(fingerprint, restart_job=first.job_id):
            pytest.fail("A fourth attempt was accepted")
