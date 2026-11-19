# ============================================================================
# ROBLOXAI | OWNED PROCESS CONTAINMENT ACCEPTANCE
# File: server/tests/test_owned_windows_process.py
# Purpose: Real kernel job/descendant/parent-death checks on Windows only.
# Security: Starts only test-owned Python children; no existing PID is selected.
# ============================================================================
import json
import os
from pathlib import Path
import subprocess
import sys
from threading import Event, Thread
import time

import pytest

from app.services.owned_windows_process import OwnedProcessError, OwnedWindowsProcess, ProcessLimits


def await_file(path, seconds=5):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        if path.is_file() and path.stat().st_size:
            return path.read_text(encoding='utf-8')
        time.sleep(.01)
    raise AssertionError('Owned test fixture did not start')


def owned(tmp_path, code, *, limits=None):
    return OwnedWindowsProcess(sys.executable,('-B','-c',code),directory=tmp_path,
        limits=limits or ProcessLimits(memory_bytes=512*1024**2,processes=8,cpu_seconds=30))


@pytest.mark.skipif(os.name!='nt',reason='Native Windows Job Object acceptance')
def test_owned_exit_has_exact_status_and_only_new_pid(tmp_path):
    marker=tmp_path/'started.txt'
    source=f"from pathlib import Path; import time; Path({str(marker)!r}).write_text('owned',encoding='utf-8'); time.sleep(.4); raise SystemExit(7)"
    with owned(tmp_path,source) as process:
        assert await_file(marker)=='owned'
        assert process.process_id in process.process_ids()
        assert os.getpid() not in process.process_ids()
        assert process.wait(seconds=5)==('exited',7)
    assert process.cleanup_confirmed
    process.close()  # Idempotent handle cleanup, no recycled-PID action.


@pytest.mark.skipif(os.name!='nt',reason='Native Windows Job Object acceptance')
def test_wall_timeout_terminates_noncooperative_cpu_loop(tmp_path):
    marker=tmp_path/'started.txt'
    source=f"from pathlib import Path; Path({str(marker)!r}).write_text('busy',encoding='utf-8')\nwhile True: pass"
    process=owned(tmp_path,source)
    try:
        process.start()
        await_file(marker)
        began=time.monotonic()
        assert process.wait(seconds=.15)==('timeout',None)
        assert time.monotonic()-began<3
        assert process.cleanup_confirmed
    finally:
        process.close()


@pytest.mark.skipif(os.name!='nt',reason='Native Windows Job Object acceptance')
def test_cancellation_terminates_the_owned_process_tree(tmp_path):
    marker=tmp_path/'child.txt'
    child=f"from pathlib import Path; import os,time; Path({str(marker)!r}).write_text(str(os.getpid()),encoding='utf-8'); time.sleep(60)"
    parent=f"import subprocess,sys,time; subprocess.Popen([sys.executable,'-B','-c',{child!r}]); time.sleep(60)"
    event=Event()
    process=owned(tmp_path,parent)
    try:
        process.start()
        descendant=int(await_file(marker))
        assert descendant in process.process_ids()
        assert os.getpid() not in process.process_ids()
        event.set()
        assert process.wait(seconds=5,cancelled=event.is_set)==('cancelled',None)
        assert process.cleanup_confirmed and process.termination_requested
    finally:
        process.close()


@pytest.mark.skipif(os.name!='nt',reason='Native Windows Job Object acceptance')
def test_failed_assignment_never_resumes_the_created_process(tmp_path,monkeypatch):
    from app.services import owned_windows_process as module
    marker=tmp_path/'must-not-run.txt'
    kernel=module._Kernel()
    monkeypatch.setattr(kernel.api,'AssignProcessToJobObject',lambda *_:False)
    monkeypatch.setattr(module,'_Kernel',lambda:kernel)
    process=owned(tmp_path,f"from pathlib import Path; Path({str(marker)!r}).write_text('unsafe',encoding='utf-8')")
    with pytest.raises(OwnedProcessError,match='suspended_process_assignment_failed'):
        process.start()
    assert not marker.exists() and process.cleanup_confirmed


@pytest.mark.skipif(os.name!='nt',reason='Native Windows Job Object acceptance')
def test_wait_callback_failure_still_closes_the_owned_tree(tmp_path):
    process=owned(tmp_path,'import time; time.sleep(60)')
    try:
        process.start()
        def failed_budget_check(): raise RuntimeError('injected_budget_stop')
        with pytest.raises(RuntimeError,match='injected_budget_stop'):
            process.wait(seconds=5,cancelled=failed_budget_check)
        assert process.cleanup_confirmed
    finally:
        process.close()


@pytest.mark.skipif(os.name!='nt',reason='Native Windows Job Object acceptance')
def test_parent_crash_closes_job_and_stops_child(tmp_path):
    from app.services import owned_windows_process as module
    marker=tmp_path/'heartbeat.txt'
    child=("from pathlib import Path; import time; "
        f"p=Path({str(marker)!r})\n"
        "while True:\n p.write_text(str(time.monotonic()),encoding='utf-8'); time.sleep(.03)\n")
    controller=("import os,sys,time; from pathlib import Path; "
        f"sys.path.insert(0,{str(Path(module.__file__).resolve().parents[2])!r}); "
        "from app.services.owned_windows_process import OwnedWindowsProcess,ProcessLimits\n"
        f"p=OwnedWindowsProcess(sys.executable,('-B','-c',{child!r}),directory={str(tmp_path)!r},limits=ProcessLimits(memory_bytes=536870912,processes=8,cpu_seconds=30)).start()\n"
        f"deadline=time.monotonic()+5\nwhile not Path({str(marker)!r}).exists() and time.monotonic()<deadline: time.sleep(.01)\n"
        "os._exit(0)\n")
    # The controller itself is also our newly created fixture process. Its
    # abrupt exit deliberately skips __exit__/finally in the owned worker.
    parent=subprocess.Popen([sys.executable,'-B','-c',controller],cwd=tmp_path,
        creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        assert parent.wait(timeout=10)==0
        await_file(marker)
        time.sleep(.2)
        first=marker.read_text(encoding='utf-8')
        time.sleep(.15)
        assert marker.read_text(encoding='utf-8')==first
    finally:
        if parent.poll() is None:
            parent.kill()
        parent.wait(timeout=5)


def test_limits_reject_unbounded_or_boolean_values():
    for values in ({'processes':0},{'processes':33},{'memory_bytes':True},{'cpu_seconds':0},
                   {'cpu_seconds':601},{'memory_bytes':16*1024**3}):
        with pytest.raises(OwnedProcessError): ProcessLimits(**values)


@pytest.mark.skipif(os.name=='nt',reason='Checks explicit non-Windows refusal')
def test_non_windows_worker_is_not_silently_uncontained(tmp_path):
    with pytest.raises(OwnedProcessError,match='windows_owned_worker_required'):
        OwnedWindowsProcess(sys.executable,directory=tmp_path)
