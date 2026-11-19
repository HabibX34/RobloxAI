# ============================================================================
# ROBLOXAI | INTEGRATED WORKFLOW HARDENING
# File: server/tests/test_workflow_hardening.py
# Purpose: Provider changes/caps and held-open stdin cannot expand or stall work.
# Security: Synthetic workflow dependencies; only test-owned local processes.
# ============================================================================
import io
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from app.services.module_workflow import ModuleWorkflowError
from app.services.operator_console_input import OperatorConsoleInput,ConsoleInputError
from tests.test_module_workflow import environment,FakeProvider,TARGET
from tests.test_trusted_local_editor import NEW


def test_changed_provider_is_refused_before_attempt_or_model_dispatch(environment):
    runner,peer,session=environment()
    job=runner.create('Use value two',TARGET,'Value')
    def changed(*args):
        provider=FakeProvider();provider._configuration['model']='changed-model';return provider
    runner.provider_factory=changed
    with pytest.raises(ModuleWorkflowError,match='provider_configuration_changed'):
        runner.run(job)
    assert runner.store.get(job)['attempts']==[] and not peer.commands and not FakeProvider.seen


def test_provider_change_during_repair_keeps_original_charges_and_grants_nothing(environment):
    runner,peer,session=environment(approval=True,scoped=True)
    def changing(*args):
        provider=FakeProvider()
        if runner.tester.calls: provider._configuration['generation']['temperature']=.9
        return provider
    runner.provider_factory=changing
    FakeProvider.replies=[{'source':'return {value=3}\n'},{'source':NEW}]
    job=runner.create('Use value two',TARGET,'Value')
    result=runner.run(job)
    assert result['outcome']=='blocked' and result['reason']=='workflow_provider_configuration_changed'
    assert result['runtime']['model_calls']==1 and len(peer.commands)==1 and len(FakeProvider.seen)==1
    assert runner.store.get(job)['definition']['provider_sha256']


@pytest.mark.parametrize('change',[{'base_url':'https://example.com'}, {'base_url':'http://127.0.0.1@remote.example'},
    {'base_url':'http://127.0.0.1/private'}, {'json_mode':False}, {'generation':{'num_predict':32768}}])
def test_actual_worker_configuration_must_be_local_bounded_and_json(environment,change):
    runner,peer,session=environment()
    def invalid(*args):
        provider=FakeProvider();provider._configuration.update(change);return provider
    runner.provider_factory=invalid
    with pytest.raises(ModuleWorkflowError,match='bounded_local'):
        runner.create('Use value two',TARGET,'Value')
    assert not runner.store._path.exists() and not peer.commands


def test_console_reads_literal_unicode_and_eof_without_background_threads():
    reader=OperatorConsoleInput(io.StringIO('answer Ω\nAPPROVE literal\n'))
    assert reader.read_line()=='answer Ω'
    assert reader.read_line()=='APPROVE literal'
    with pytest.raises(EOFError):reader.read_line()
    with pytest.raises(ConsoleInputError):OperatorConsoleInput(io.StringIO('x'*65537)).read_line()


def test_a_held_open_stdin_pipe_does_not_prevent_clean_controller_exit():
    code='''from app.services.operator_console_input import OperatorConsoleInput
import time
r=OperatorConsoleInput()
deadline=time.monotonic()+.25
while time.monotonic()<deadline:
    assert r.read_line(.02) is None
print("clean_exit_without_stdin_thread",flush=True)
'''
    child=subprocess.Popen([sys.executable,'-B','-c',code],cwd=Path(__file__).resolve().parents[1],
        stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        # Keep the parent's writer open while the child exits on its own.
        assert child.wait(timeout=5)==0
        assert child.stdout.read().strip()==b'clean_exit_without_stdin_thread'
        assert child.stderr.read()==b''
    finally:
        if child.poll() is None:child.kill();child.wait(timeout=3)
        child.stdin.close();child.stdout.close();child.stderr.close()
