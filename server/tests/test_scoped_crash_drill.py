# ============================================================================
# ROBLOXAI | STEP 18.5F1 GENUINE PROCESS-KILL & RESTART QUARANTINE TESTS
# File: server/tests/test_scoped_crash_drill.py
# Version: 0.1.0
# Purpose: Child is forcibly killed while holding the actual target OS lock;
#          durable journal must prevent new transaction after lock release.
# ============================================================================
from pathlib import Path
import pytest

from app.services.scoped_crash_drill import (
    CrashDrillError, DRILL_DIRECTORY_NAME, SCENARIOS, TARGETS, OLD, NEW,
    private_drill_root, run_crash_drill, CrashDrillResult,
)


@pytest.mark.parametrize('target', ['A','B'])
@pytest.mark.parametrize('scenario', SCENARIOS)
def test_real_killed_child_retains_durable_quarantine(tmp_path,target,scenario):
    root=tmp_path/DRILL_DIRECTORY_NAME
    row=run_crash_drill(root=root,target=target,scenario=scenario)
    assert isinstance(row, CrashDrillResult)
    assert row.target == '/'.join(TARGETS[target])
    assert row.durable_state==scenario
    assert row.child_killed and row.target_lock_reacquired and row.reentry_denied
    assert not row.grants_execution and not row.production_writes_enabled
    assert not row.journal_reconciled
    assert list(root.glob('*/journal/*.jsonl'))


@pytest.mark.parametrize('target', ['Production','OTHER','',None,1])
def test_unknown_target_never_creates_root(tmp_path,target):
    root=tmp_path/DRILL_DIRECTORY_NAME
    with pytest.raises(CrashDrillError):
        run_crash_drill(root=root,target=target,scenario='prepared')
    assert not root.exists()


@pytest.mark.parametrize('scenario', ['verified','observed_expected','rollback','',None,1])
def test_mutating_or_unknown_state_refused(tmp_path,scenario):
    root=tmp_path/DRILL_DIRECTORY_NAME
    with pytest.raises(CrashDrillError):
        run_crash_drill(root=root,target='A',scenario=scenario)
    assert not root.exists()


def test_bad_root_does_not_touch_files(tmp_path):
    root=tmp_path/'live_scoped_journals'
    with pytest.raises(CrashDrillError,match='reserved_disposable'):
        run_crash_drill(root=root,target='A',scenario='queued')
    assert not root.exists()


def test_git_parent_refused(tmp_path):
    (tmp_path/'.git').mkdir()
    with pytest.raises(CrashDrillError,match='outside_git'):
        private_drill_root(tmp_path/DRILL_DIRECTORY_NAME)


def test_existing_root_file_refused(tmp_path):
    path=tmp_path/DRILL_DIRECTORY_NAME
    path.write_text('do not overwrite')
    with pytest.raises(CrashDrillError,match='invalid_drill_root'):
        private_drill_root(path)
    assert path.read_text()=='do not overwrite'


def test_bad_timeout_refused(tmp_path):
    with pytest.raises(CrashDrillError,match='timeout'):
        run_crash_drill(root=tmp_path/DRILL_DIRECTORY_NAME,target='A',scenario='queued',timeout_seconds=0)


def test_real_hashes_differ():
    assert len(OLD)==64 and len(NEW)==64 and OLD!=NEW


def test_no_real_studio_transport_imported_or_connected():
    import inspect
    from app.services import scoped_crash_drill
    src=inspect.getsource(scoped_crash_drill)
    assert 'LocalScopedCASTransport' not in src
    assert 'LocalStudioBridgeServer' not in src
    assert 'queue_reviewed_from_local_cli' not in src
    assert 'script_source' not in src
