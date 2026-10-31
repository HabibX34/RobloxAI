# ============================================================================
# ROBLOXAI | STEP 18.5E2 READ-ONLY RECOVERY CLI FAIL-CLOSED TESTS
# File: server/tests/test_scoped_recovery_cli.py
# Version: 0.1.0
# Purpose: No default Studio server, production write, or implicit recovery.
# ============================================================================
from pathlib import Path
import subprocess
import sys

import pytest

SCRIPT=Path(__file__).resolve().parents[1]/"try_scoped_recovery_readback.py"

def call(*args):
    return subprocess.run([sys.executable,str(SCRIPT),*map(str,args)],cwd=SCRIPT.parent,
                          text=True,capture_output=True,timeout=12)


def test_help_is_explicit_read_only():
    p=call("--help")
    assert p.returncode==0
    assert "--recovery-assess" in p.stdout
    assert "--rollback-assess" in p.stdout
    assert "--acknowledge-old-session-stopped" in p.stdout


def test_no_flags_refuses():
    p=call()
    assert p.returncode==2 and "explicit" in p.stdout


def test_no_opt_in_refuses_before_starting_studio():
    p=call("--recovery-assess")
    assert p.returncode==2 and "no server started" in p.stdout


def test_old_session_must_be_stopped():
    p=call("--recovery-assess","--enable-readonly-bridge")
    assert p.returncode==2 and "previous write session" in p.stdout


def test_private_dirs_required():
    p=call("--recovery-assess","--enable-readonly-bridge",
           "--acknowledge-old-session-stopped")
    assert p.returncode==2 and "four off-Git" in p.stdout


def test_production_write_always_blocked():
    p=call("--production-write")
    assert p.returncode==2 and "PRODUCTION WRITES: BLOCKED" in p.stdout


@pytest.mark.parametrize("flag", ["--write","--restore","--rollback","--execute",
                                  "--model-action","--enable-production-writes",
                                  "--source","--target-path","--scoped-port"])
def test_no_write_or_arbitrary_target_flags(flag):
    assert call(flag,"true").returncode!=0


def test_modes_mutually_exclusive():
    assert call("--rollback-assess","--recovery-assess").returncode==2


def test_cli_contains_no_write_or_journal_reconcile():
    text=SCRIPT.read_text(encoding="utf-8")
    for forbidden in ("LocalScopedCASTransport", "UpdateSourceAsync", "queue_reviewed_from_local_cli",
                      "journal.reconcile(", ".queue(", "os.replace(", "StudioTargetLock.acquire()"):
        assert forbidden not in text
    assert "StudioTargetLock" in text
    assert "LocalStudioBridgeServer" in text
    assert "with lock:" in text


def test_read_only_class_has_no_mutation_api():
    from app.services import scoped_failure_matrix as m
    assert not hasattr(m,"write")
    assert not hasattr(m,"rollback")
