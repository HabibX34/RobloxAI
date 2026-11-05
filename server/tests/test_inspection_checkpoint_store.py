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
from app.storage.inspection_checkpoint_store import InspectionCheckpointStore

store = InspectionCheckpointStore(sys.argv[1])
run_id = store.begin("proposal", "plan")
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
