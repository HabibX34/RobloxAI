# ============================================================================
# ROBLOXAI | MODULE WORKFLOW REGRESSION
# File: server/tests/test_module_workflow.py
# Purpose: Complete loop with real registries/SQLite/HTTP and explicit fake peers.
# Security: Simulated model/native tester results are never native acceptance.
# ============================================================================
from datetime import datetime, timedelta, timezone
import json
from threading import Thread
import time

import pytest

from app.services import module_workflow as workflow
from app.services.autonomy_policy import DEFAULT_ENABLED_OPERATIONS, TrustedWorkScope
from app.services.local_editor_session import LocalEditorSession
from app.services.job_runtime import JobRuntimeLimits
from app.services.native_studio_tests import NativeTestCase, NativeTestSuite
from app.services.workflow_review_inbox import WorkflowReviewInbox
from app.tools.local_editor_contract import EditorScope, source_digest
from tests.test_trusted_local_editor import SyntheticPeer, TARGET, OLD, READ_TOKEN, EDITOR_TOKEN


class FakeProvider:
    """Fixed fixture replies only, no actual Ollama call claimed."""
    replies = []
    seen = []

    def __init__(self, *args):
        self._configuration = {'base_url':'http://127.0.0.1:11434','model':'explicit-fake-provider',
            'timeout_seconds':300,'json_mode':True,'generation':{'num_predict':2048}}
    def generate(self, prompt, system=None, *, check_live):
        check_live()
        self.seen.append(json.loads(prompt))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception): raise reply
        return json.dumps(reply)


class FakeTester:
    """Contract-shaped fixture results, never accepted as real Studio proof."""
    def __init__(self, *args):
        self.enabled = True
        self.registered = NativeTestSuite('Value', (NativeTestCase('ValueTwo', 'check(module.value == 2)'),))
        self.calls = []
        self.zero_cases = False

    def suite(self, suite_id):
        assert suite_id == self.registered.id
        return self.registered

    def run(self, source, suite_id, *, seconds, cancelled):
        cancelled()
        self.calls.append(source)
        passed = source == 'return {value=2}\n'
        return {'schema': 'explicit-simulated-native-test', 'request_id': 'fixture', 'module_sha256': source_digest(source),
            'suite_sha256': self.registered.fingerprint, 'outcome': 'passed' if passed else 'failed',
            'cases': [] if self.zero_cases else [{'id': 'ValueTwo', 'status': 'passed' if passed else 'failed',
                        'assertions': 1, 'reason': 'checks_passed' if passed else 'case_failed'}],
            'cleanup_confirmed': True}


@pytest.fixture
def environment(tmp_path, monkeypatch):
    monkeypatch.setattr(workflow, 'InterruptibleOllamaProvider', FakeProvider)
    monkeypatch.setattr(workflow, 'NativeStudioTester', FakeTester)
    FakeProvider.replies, FakeProvider.seen = [], []
    sessions, peers = [], []
    editor_root, job_root = tmp_path / 'editor', tmp_path / 'jobs'
    editor_root.mkdir()
    job_root.mkdir()

    def build(*, approval=False, scoped=False, inbox=None, previous_source=None):
        scope = EditorScope('WorkflowFixture', ((TARGET, 'ModuleScript'),), 0, 0, 'FixturePlace', True)
        session = LocalEditorSession(scope, editor_root, enabled=True, read_port=0, editor_port=0,
                                     read_token=READ_TOKEN, editor_token=EDITOR_TOKEN)
        sessions.append(session)
        peer = SyntheticPeer(session)
        if previous_source is not None: peer.sources[TARGET] = previous_source
        peers.append(peer)
        config = {'assistant': {'require_approval': approval, 'autonomy': {
            'enabled_operations': sorted(DEFAULT_ENABLED_OPERATIONS | {'studio.replace_script_source', 'workflow.run_native_module_tests'}),
            'writable_projects': ['WorkflowFixture'], 'max_actions_per_run': 40, 'max_run_seconds': 120}}}
        scopes = tuple(TrustedWorkScope(kind, 'WorkflowFixture', operation, TARGET,
                    datetime.now(timezone.utc) + timedelta(minutes=10)) for kind, operation in
                    (('write-scope', 'studio.replace_script_source'), ('test-scope', 'workflow.run_native_module_tests'))) if scoped else ()
        runner = workflow.ModuleWorkflow(session, config, FakeTester(), FakeProvider, directory=job_root,
            trusted_scopes=scopes, write_scope_id='write-scope' if scoped else None,
            test_scope_id='test-scope' if scoped else None, inbox=inbox, enabled=True)
        return runner, peer, session

    yield build
    for peer in peers: peer.close()
    for session in sessions: session.close()


@pytest.mark.parametrize('approval,scoped', [(False, False), (True, True)])
def test_real_registry_http_edit_test_repair_loop_with_simulated_model_and_tester(environment, approval, scoped):
    runner, peer, session = environment(approval=approval, scoped=scoped)
    FakeProvider.replies = [{'source': 'return {value=3}\n'}, {'source': 'return {value=2}\n'}]
    job = runner.create('Make value equal two', TARGET, 'Value')
    result = runner.run(job)
    assert result['outcome'] == 'completed', result
    assert peer.sources[TARGET] == 'return {value=2}\n'
    assert len(peer.commands) == len(session.journal.rows()) == 2
    assert all(row['state'] == 'verified' for row in session.journal.rows())
    assert result['runtime']['model_calls'] == 2 and result['runtime']['retries'] == {'S3': 1}
    assert result['runtime']['actions_reserved'] >= 12
    assert FakeProvider.seen[1]['diagnostics']['outcome'] == 'failed'
    history = runner.store.get(job)
    assert history['events'][-1]['kind'] == 'completed'
    assert all(row['state'] == 'verified' for row in history['events'][-1]['payload']['schedule']['steps'])
    assert not peer.errors


def test_pending_review_stops_before_backup_or_mutation(environment):
    runner, peer, session = environment(approval=True)
    FakeProvider.replies = [{'source': 'return {value=2}\n'}]
    job = runner.create('Make value equal two', TARGET, 'Value')
    result = runner.run(job)
    assert result['outcome'] == 'awaiting_decision', result
    assert not peer.commands and not session.journal.rows() and not session.vault.list_ids()
    assert runner.store.get(job)['decisions'][-1]['decision'] == 'pending'


def test_unchanged_model_draft_still_fails_tests_and_needs_a_new_repair(environment):
    runner, peer, session = environment()
    FakeProvider.replies = [{'source': OLD}, {'source': 'return {value=2}\n'}]
    result = runner.run(runner.create('Make value equal two', TARGET, 'Value'))
    assert result['outcome'] == 'completed', result
    assert len(peer.commands) == len(session.journal.rows()) == 1
    assert len(runner.tester.calls) == 2 and result['runtime']['model_calls'] == 2


def test_actual_external_inbox_decisions_reach_current_real_services(environment):
    inbox = WorkflowReviewInbox()
    runner, peer, session = environment(approval=True, inbox=inbox)
    FakeProvider.replies = [{'source': 'return {value=2}\n'}]
    job = runner.create('Make value equal two', TARGET, 'Value')
    outcome = {}
    worker = Thread(target=lambda: outcome.update(result=runner.run(job)))
    worker.start()
    subjects = []
    deadline = time.monotonic() + 12
    while worker.is_alive() and time.monotonic() < deadline:
        for prompt in inbox.pending():
            try:
                inbox.submit(prompt['request_id'], prompt['approve_phrase'])
                subjects.append(prompt['subject'])
            except ValueError:
                pass
        time.sleep(.01)
    if worker.is_alive(): runner.store.stop(job)
    worker.join(timeout=4)
    assert not worker.is_alive() and outcome['result']['outcome'] == 'completed', outcome
    assert subjects == ['plan', 'write', 'test']
    assert len(peer.commands) == 1
    assert all(row['decision'] == 'approved' for row in runner.store.get(job)['decisions'])


def test_stop_interrupts_pending_ui_wait_without_a_late_grant(environment):
    inbox = WorkflowReviewInbox()
    runner, peer, session = environment(approval=True, inbox=inbox)
    FakeProvider.replies = [{'source': 'return {value=2}\n'}]
    job = runner.create('Make value equal two', TARGET, 'Value')
    outcome = {}
    worker = Thread(target=lambda: outcome.update(result=runner.run(job)))
    worker.start()
    deadline = time.monotonic() + 5
    while not inbox.pending() and time.monotonic() < deadline: time.sleep(.01)
    pending = inbox.pending()[0]
    runner.store.stop(job)
    worker.join(timeout=3)
    assert not worker.is_alive() and outcome['result']['outcome'] == 'cancelled'
    with pytest.raises(ValueError): inbox.submit(pending['request_id'], pending['approve_phrase'])
    assert not peer.commands and not session.journal.rows()


def test_zero_case_native_pass_claim_cannot_complete(environment):
    runner, peer, _ = environment()
    runner.tester.zero_cases = True
    FakeProvider.replies = [{'source': 'return {value=2}\n'}]
    result = runner.run(runner.create('Make value equal two', TARGET, 'Value'))
    assert result['outcome'] == 'blocked' and result['reason'] == 'native_test_pass_has_no_valid_cases'


def test_reply_loss_preserves_model_charge_and_requires_new_review_on_recovery(environment):
    first, peer, session = environment()
    FakeProvider.replies = [RuntimeError('private provider failure')]
    job = first.create('Make value equal two', TARGET, 'Value')
    result = first.run(job)
    assert result['outcome'] == 'interrupted' and result['runtime']['model_calls'] == 1
    peer.close()
    session.close()
    second, new_peer, _ = environment()
    resumed = second.run(job)
    assert resumed['outcome'] == 'awaiting_decision'
    assert resumed['runtime']['model_calls'] == 1
    assert second.store.get(job)['decisions'][-1]['context']['kind'] == 'uncertain_model_reply'
    assert not new_peer.commands


def test_recovery_adopts_freshly_checked_verified_write_without_replaying_it(environment):
    first, peer, session = environment()
    FakeProvider.replies = [{'source': 'return {value=2}\n'}]
    job = first.create('Make value equal two', TARGET, 'Value')
    def interrupt(event):
        if event['kind'] == 'edit_result': raise RuntimeError('injected post-commit controller failure')
    result = first.run(job, progress=interrupt)
    assert result['outcome'] == 'interrupted'
    assert len(peer.commands) == 1 and session.journal.rows()[0]['state'] == 'verified'
    original_runtime = result['runtime']
    source = peer.sources[TARGET]
    peer.close()
    session.close()
    second, fresh_peer, _ = environment(previous_source=source)
    resumed = second.run(job)
    assert resumed['outcome'] == 'completed', resumed
    assert not fresh_peer.commands and resumed['runtime']['model_calls'] == 1
    assert resumed['runtime']['deadline_at'] == original_runtime['deadline_at']
    assert resumed['runtime']['actions_reserved'] > original_runtime['actions_reserved']
    assert any(e['kind'] == 'recovered' and e['payload']['write_replayed'] is False for e in second.store.get(job)['events'])


def test_changed_source_after_verified_write_blocks_recovery_before_any_new_write(environment):
    first, peer, session = environment()
    FakeProvider.replies = [{'source': 'return {value=2}\n'}]
    job = first.create('Make value equal two', TARGET, 'Value')
    def interrupt(event):
        if event['kind'] == 'edit_result': raise RuntimeError('injected post-commit failure')
    assert first.run(job, progress=interrupt)['outcome'] == 'interrupted'
    peer.close()
    session.close()
    second, fresh_peer, _ = environment(previous_source='return {external=99}\n')
    resumed = second.run(job)
    assert resumed['outcome'] == 'blocked' and resumed['reason'] == 'recovered_module_source_changed'
    assert not fresh_peer.commands and resumed['runtime']['model_calls'] == 1


def test_action_exhaustion_blocks_before_editor_intent_without_refunding_model(environment):
    runner, peer, session = environment()
    FakeProvider.replies = [{'source': 'return {value=2}\n'}]
    job = runner.create('Make value equal two', TARGET, 'Value', limits=JobRuntimeLimits(actions=2))
    result = runner.run(job)
    assert result['outcome'] == 'budget_exhausted'
    assert result['runtime']['model_calls'] == 1 and result['runtime']['actions_reserved'] == 2
    assert not peer.commands and not session.journal.rows()


def test_model_cannot_supply_approval_and_invalid_replies_are_bounded(environment):
    runner, peer, session = environment()
    FakeProvider.replies = [{'source': 'return {value=2}', 'approved': True}] * 3
    result = runner.run(runner.create('Make value equal two', TARGET, 'Value'))
    assert result['outcome'] == 'budget_exhausted'
    assert result['runtime']['model_calls'] == 3 and result['runtime']['retries'] == {'S2': 2}
    assert not peer.commands and not session.journal.rows()


def test_required_native_test_policy_is_checked_before_job_creation(environment):
    runner, peer, session = environment()
    runner.config['assistant']['autonomy']['enabled_operations'].remove('workflow.run_native_module_tests')
    with pytest.raises(workflow.ModuleWorkflowError, match='required_workflow_operation_disabled'):
        runner.create('Make value equal two', TARGET, 'Value')
    assert not runner.store._path.exists() and not peer.commands and not session.journal.rows()
