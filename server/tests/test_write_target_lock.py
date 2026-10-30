# ============================================================================
# ROBLOXAI | STEP 18.5A OS PROCESS LOCK TESTS
# File: server/tests/test_write_target_lock.py
# Version: 0.1.0
# Purpose: Verify exclusive exact-target locks including live child processes.
# ============================================================================

import os
from pathlib import Path
import subprocess
import sys

import pytest

from app.services.write_target_lock import StudioTargetLock, TargetLockError

PROJECT = 'DISPOSABLE_SANDBOX_LAB_ONLY'
TARGET = ('ServerStorage', 'RobloxAI_CAS_Sandbox')
OTHER = ('ServerStorage', 'OtherSandbox')


def test_lock_acquire_release_and_stable_file(tmp_path):
    lock = StudioTargetLock(tmp_path, project=PROJECT, target=TARGET)
    assert not lock.held
    with lock:
        assert lock.held
        assert lock.path.is_file()
        initial = lock.path.stat().st_ino
    assert not lock.held
    assert lock.path.is_file() and lock.path.stat().st_ino == initial
    with lock:
        assert lock.held


def test_second_lock_same_process_is_denied(tmp_path):
    one = StudioTargetLock(tmp_path, project=PROJECT, target=TARGET)
    two = StudioTargetLock(tmp_path, project=PROJECT, target=TARGET)
    with one:
        with pytest.raises(TargetLockError, match='already_locked'):
            two.acquire()
    with two:
        assert two.held


def test_same_lock_is_not_reentrant(tmp_path):
    lock = StudioTargetLock(tmp_path, project=PROJECT, target=TARGET)
    with lock:
        with pytest.raises(TargetLockError, match='already_held'):
            lock.acquire()


def test_different_target_acquires_in_parallel(tmp_path):
    with StudioTargetLock(tmp_path, project=PROJECT, target=TARGET) as a:
        with StudioTargetLock(tmp_path, project=PROJECT, target=OTHER) as b:
            assert a.held and b.held and a.path != b.path


def test_different_project_is_a_distinct_lock(tmp_path):
    with StudioTargetLock(tmp_path, project=PROJECT, target=TARGET) as a:
        with StudioTargetLock(tmp_path, project='Other Project', target=TARGET) as b:
            assert a.held and b.held


def test_existing_missing_root_is_rejected(tmp_path):
    lock = StudioTargetLock(tmp_path / 'not-created', project=PROJECT, target=TARGET)
    with pytest.raises(TargetLockError, match='preexist'):
        lock.acquire()


def test_repository_root_rejected(tmp_path):
    (tmp_path / '.git').mkdir()
    with pytest.raises(TargetLockError, match='outside_git'):
        StudioTargetLock(tmp_path, project=PROJECT, target=TARGET).acquire()


def test_ancestor_git_rejected(tmp_path):
    (tmp_path / '.git').mkdir()
    folder = tmp_path / 'locks'; folder.mkdir()
    with pytest.raises(TargetLockError, match='outside_git'):
        StudioTargetLock(folder, project=PROJECT, target=TARGET).acquire()


def test_symlinked_root_rejected_where_supported(tmp_path):
    real = tmp_path / 'real'; real.mkdir()
    alias = tmp_path / 'alias'
    try:
        alias.symlink_to(real, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip('symlink requires privileges on this Windows machine')
    with pytest.raises(TargetLockError, match='symlink'):
        StudioTargetLock(alias, project=PROJECT, target=TARGET).acquire()


def test_lockfile_symlink_rejected_where_supported(tmp_path):
    lock = StudioTargetLock(tmp_path, project=PROJECT, target=TARGET)
    other = tmp_path / 'other'; other.write_bytes(b'\0')
    try:
        lock.path.symlink_to(other)
    except (OSError, NotImplementedError):
        pytest.skip('symlink requires privileges on this Windows machine')
    with pytest.raises(TargetLockError, match='symlink'):
        lock.acquire()


def test_lockfile_hardlink_rejected_where_supported(tmp_path):
    lock = StudioTargetLock(tmp_path, project=PROJECT, target=TARGET)
    other = tmp_path / 'other'; other.write_bytes(b'\0')
    try:
        os.link(other, lock.path)
    except (OSError, NotImplementedError):
        pytest.skip('hard link creation is unavailable')
    with pytest.raises(TargetLockError, match='link_count'):
        lock.acquire()


def test_exception_releases_process_lock(tmp_path):
    lock = StudioTargetLock(tmp_path, project=PROJECT, target=TARGET)
    with pytest.raises(ValueError):
        with lock:
            raise ValueError('forced exception')
    with StudioTargetLock(tmp_path, project=PROJECT, target=TARGET):
        pass


def test_process_exclusion_and_clean_release(tmp_path):
    # Child process holds lock; parent *must not* take it. Running the real
    # executable rather than mocking msvcrt/fcntl catches Windows regressions.
    source = '''
import sys, time
from app.services.write_target_lock import StudioTargetLock
with StudioTargetLock(sys.argv[1], project="DISPOSABLE_SANDBOX_LAB_ONLY", target=("ServerStorage", "RobloxAI_CAS_Sandbox")):
 print("ACQUIRED", flush=True)
 time.sleep(3)
'''
    child = subprocess.Popen([sys.executable, '-c', source, str(tmp_path)],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             text=True, cwd=str(Path(__file__).resolve().parents[1]))
    try:
        status = child.stdout.readline().strip()
        assert status == 'ACQUIRED', child.stderr.read()
        with pytest.raises(TargetLockError, match='busy'):
            StudioTargetLock(tmp_path, project=PROJECT, target=TARGET).acquire()
    finally:
        child.terminate()
        child.communicate(timeout=10)
    with StudioTargetLock(tmp_path, project=PROJECT, target=TARGET) as lock:
        assert lock.held


def test_cli_offline_holds_and_releases(tmp_path):
    cli = Path(__file__).resolve().parents[1] / 'try_write_boundary_lock.py'
    result = subprocess.run([sys.executable, str(cli), '--lock-dir', str(tmp_path)],
                            capture_output=True, text=True, timeout=15)
    assert result.returncode == 0, result.stderr
    assert 'NO Studio connection' in result.stdout
    assert 'LOCK HELD' in result.stdout and 'LOCK RELEASED' in result.stdout


def test_cli_rejects_missing_lock_dir(tmp_path):
    cli = Path(__file__).resolve().parents[1] / 'try_write_boundary_lock.py'
    result = subprocess.run([sys.executable, str(cli), '--lock-dir', str(tmp_path/'missing')],
                            capture_output=True, text=True, timeout=15)
    assert result.returncode == 2
    assert 'LOCK DENIED' in result.stdout
