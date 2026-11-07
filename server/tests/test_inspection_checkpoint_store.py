# ============================================================================
# ROBLOXAI | INSPECTION CHECKPOINT REGRESSION TESTS
# File: server/tests/test_inspection_checkpoint_store.py
# Purpose: Verify durable evidence and isolation from unrelated databases.
# ============================================================================

import json
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest

from app.storage.inspection_checkpoint_store import InspectionCheckpointError, InspectionCheckpointStore


SERVER = Path(__file__).resolve().parents[1]


def test_abrupt_exit_keeps_committed_checkpoint_and_cli_lists_it(tmp_path):
    path = tmp_path / "inspection history.sqlite3"
    # Simulate a process losing control after its first committed step.
    child = """
import os, sys
from datetime import datetime, timezone
from app.services.read_only_executor import ReadStepCompletion
from app.storage.inspection_checkpoint_store import InspectionCheckpointStore, ModelBudgetCheckpoint

store = InspectionCheckpointStore(sys.argv[1])
run_id = store.begin("proposal", "plan", model_budget=ModelBudgetCheckpoint(1, 512, 1024))
store.reserve_model_output(run_id, ModelBudgetCheckpoint(2, 1024, 1024))
store.save_step(run_id, ReadStepCompletion("proposal", "S1", "plan", "manifest", 1, datetime.now(timezone.utc)))
os._exit(17)
"""
    process = subprocess.run([sys.executable, "-c", child, str(path)], cwd=SERVER, timeout=10)
    assert process.returncode == 17
    command = [sys.executable, "try_read_only_executor.py", "--checkpoint-db", str(path)]
    runs = json.loads(subprocess.check_output(command + ["--list-runs"], cwd=SERVER, timeout=10))
    assert len(runs) == 1 and runs[0]["status"] == "unfinished"
    history = json.loads(subprocess.check_output(
        command + ["--show-run", runs[0]["run_id"]], cwd=SERVER, timeout=10,
    ))
    assert history["finished_at"] is None
    assert [step["step_id"] for step in history["historical_steps"]] == ["S1"]
    assert history["job_state"]["model_calls"] == 2
    assert history["job_state"]["model_output_tokens_reserved"] == 1024


def test_unrelated_database_refused_without_mutation(tmp_path):
    path = tmp_path / "existing.sqlite3"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE messages (content TEXT)")
        db.execute("INSERT INTO messages VALUES ('keep this')")
    before = path.read_bytes()
    store = InspectionCheckpointStore(path)
    with pytest.raises(InspectionCheckpointError):
        store.begin("proposal", "plan")
    assert path.read_bytes() == before


def test_history_lookup_never_creates_new_database(tmp_path):
    path = tmp_path / "missing.sqlite3"
    with pytest.raises(InspectionCheckpointError):
        InspectionCheckpointStore(path).recent()
    assert not path.exists()


def test_v1_history_is_readable_and_survives_reversible_migration(tmp_path):
    path = tmp_path / "old.sqlite3"
    with sqlite3.connect(path) as db:
        InspectionCheckpointStore._initialize(db)
        db.execute("""
            INSERT INTO inspection_runs (run_id, proposal_id, plan_fingerprint, started_at, status)
            VALUES ('old', 'proposal', 'plan', 'start', 'completed')
        """)
        db.execute("""
            INSERT INTO inspection_steps VALUES ('old', 'S1', 'manifest', 1, 'recorded')
        """)
    db.close()
    store = InspectionCheckpointStore(path)
    old = store.get("old")
    assert old["historical_steps"][0]["step_id"] == "S1"
    assert old["job_state"] is None and old["read_decisions"] == []
    command = [sys.executable, "try_read_only_executor.py", "--checkpoint-db", str(path), "--checkpoint-schema"]
    for target in (10, 9, 8, 7, 6, 5, 4, 3, 2, 1):
        assert json.loads(subprocess.check_output(
            command + [str(target)], cwd=SERVER, timeout=10,
        )) == {"checkpoint_schema": target}
        with sqlite3.connect(path) as db:
            assert db.execute("PRAGMA user_version").fetchone()[0] == target
        db.close()
        assert store.get("old") == old


def test_used_v2_evidence_prevents_destructive_downgrade(tmp_path):
    from app.storage.inspection_checkpoint_store import ModelBudgetCheckpoint

    path = tmp_path / "used.sqlite3"
    store = InspectionCheckpointStore(path)
    run = store.begin("proposal", "plan", open_questions=("Which target?",),
                      model_budget=ModelBudgetCheckpoint(1, 512, 1024))
    with pytest.raises(InspectionCheckpointError, match="version 2 evidence"):
        store.migrate(1)
    assert store.get(run)["job_state"]["open_questions"] == ["Which target?"]
    assert store.get(run)["job_state"]["model_output_tokens_reserved"] == 512


def test_failed_upgrade_rolls_back_schema_and_preserves_history(monkeypatch, tmp_path):
    path = tmp_path / "rollback.sqlite3"
    with sqlite3.connect(path) as db:
        InspectionCheckpointStore._initialize(db)
        db.execute("""
            INSERT INTO inspection_runs (run_id, proposal_id, plan_fingerprint, started_at, status)
            VALUES ('old', 'proposal', 'plan', 'start', 'completed')
        """)
    db.close()
    store = InspectionCheckpointStore(path)
    before = store.get("old")
    upgrade = store._upgrade

    def fail(db):
        upgrade(db)
        raise sqlite3.OperationalError("Simulated interruption before commit.")

    monkeypatch.setattr(store, "_upgrade", fail)
    with pytest.raises(InspectionCheckpointError):
        store.migrate(2)
    with sqlite3.connect(path) as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 1
        assert db.execute("SELECT name FROM sqlite_master WHERE name = 'inspection_job_state'").fetchone() is None
    db.close()
    assert store.get("old") == before
