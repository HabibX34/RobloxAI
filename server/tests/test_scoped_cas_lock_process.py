# ============================================================================
# ROBLOXAI | STEP 18.5C PHASE 1 CROSS-PROCESS TARGET LOCK TEST
# File: server/tests/test_scoped_cas_lock_process.py
# Version: 0.1.0
# ============================================================================
from pathlib import Path
import subprocess
import sys

PROBE=Path(__file__).resolve().parents[1]/'try_scoped_cas_lock.py'


def test_actual_second_python_process_denied_then_permitted(tmp_path):
    locks=tmp_path/'locks';locks.mkdir()
    a=subprocess.Popen([sys.executable,str(PROBE),'--lock-dir',str(locks),'--target','A','--hold-seconds','2'],
                       stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,cwd=PROBE.parent)
    try:
        first=a.stdout.readline().strip()
        assert 'SCOPED LOCK HELD' in first,first
        b=subprocess.run([sys.executable,str(PROBE),'--lock-dir',str(locks),'--target','A'],
                         capture_output=True,text=True,timeout=7,cwd=PROBE.parent)
        assert b.returncode==0
        assert 'SCOPED LOCK DENIED: target_lock_busy' in b.stdout
        c=subprocess.run([sys.executable,str(PROBE),'--lock-dir',str(locks),'--target','B'],
                         capture_output=True,text=True,timeout=7,cwd=PROBE.parent)
        assert c.returncode==0
        assert 'SCOPED LOCK HELD' in c.stdout
    finally:
        a.communicate(timeout=10)
    assert a.returncode==0
    d=subprocess.run([sys.executable,str(PROBE),'--lock-dir',str(locks),'--target','A'],
                     capture_output=True,text=True,timeout=7,cwd=PROBE.parent)
    assert d.returncode==0
    assert 'SCOPED LOCK HELD' in d.stdout
    assert list(locks.glob('*.lock'))
