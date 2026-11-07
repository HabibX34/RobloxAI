# ============================================================================
# ROBLOXAI | DURABLE JOB RUNTIME HTTP INTEGRATION TESTS
# File: server/tests/test_job_runtime_http.py
# Purpose: Exercise real read transport, recovery, stop and decision provenance.
# ============================================================================

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from app.services.autonomy_policy import AutonomyPolicy, policy_from_config
from app.services.grounded_inspection_run import GroundedInspectionRun
from app.services.inspection_job import InspectionJobOwner, inspection_intent_fingerprint
from app.services.job_runtime import DurableJobRuntime, JobRuntimeLimits
from app.tools.studio_bridge import LocalStudioBridgeServer, StudioBridge
from app.tools.studio_inspection import StudioInspector
from app.tools import studio_contract as contract
from tests import test_inspection_question_review as peer


class RuntimeHTTPTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / 'http-runtime.sqlite3'
        self.owner = InspectionJobOwner(self.path)
        self.store = self.owner.store
        self.policy = AutonomyPolicy(policy_from_config({}))
        self.intent = inspection_intent_fingerprint(
            self.policy, goal=peer.GOAL, project_name='Local', root=peer.ROOT,
            depth=2, discover_module=True, model_settings=None,
            runtime_limits=asdict(JobRuntimeLimits()),
        )

    @contextmanager
    def connected(self):
        bridge = StudioBridge(pairing_token=peer.TOKEN)
        server = LocalStudioBridgeServer(bridge, port=0)
        server.start()
        try:
            code, session = peer.post(server, '/v1/connect', {
                'type': 'hello', 'versions': [1], 'plugin_version': 'runtime-http-test',
                'capabilities': sorted(contract.READ_OPERATIONS),
            }, nonce=str(uuid4()))
            self.assertEqual(code, 200)
            yield bridge, server, session
        finally:
            server.close()

    def drive(self, attempt, runtime, *, discovery_saved=None, resume_source=None,
              before_reply=None, question_review=None):
        with self.connected() as (bridge, server, session):
            controller = GroundedInspectionRun(
                self.policy, StudioInspector(bridge), Mock(), runtime=runtime,
                discover_module=question_review is None,
            )
            operations = []
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(controller.run, peer.GOAL, project_name='Local', root=peer.ROOT,
                    checkpoint_store=self.store, job_attempt_id=attempt.attempt_id,
                    discovery_saved=discovery_saved, resume_source=resume_source, question_review=question_review)
                try:
                    sequence = 0
                    deadline = time.monotonic() + 6
                    while not future.done() and time.monotonic() < deadline:
                        sequence += 1
                        code, request = peer.post(server, '/v1/poll', {
                            'type': 'poll', 'session_id': session['session_id'], 'sequence': sequence})
                        self.assertEqual(code, 200)
                        if request['type'] == 'idle':
                            time.sleep(0.005)
                            continue
                        operations.append(request['operation'])
                        if request['operation'] == 'studio.inspect_hierarchy':
                            data = {'root': list(peer.ROOT), 'truncated': False, 'nodes': [
                                {'path': list(peer.ROOT), 'class_name': 'ServerScriptService', 'child_count': 1},
                                {'path': [*peer.ROOT, 'Checkpoint'], 'class_name': 'ModuleScript', 'child_count': 0},
                            ]}
                        else:
                            source = 'return "public synthetic runtime fixture"'
                            data = {'target': request['target'], 'class_name': 'ModuleScript', 'source': source,
                                    'sha256': hashlib.sha256(source.encode()).hexdigest()}
                        if before_reply:
                            before_reply()
                        response = {'type': 'response', 'version': 1, 'request_id': request['request_id'],
                                    'operation': request['operation'], 'status': 'ok', 'result': data, 'error': None}
                        sequence += 1
                        self.assertEqual(peer.post(server, '/v1/result', {
                            'type': 'result', 'session_id': session['session_id'],
                            'sequence': sequence, 'response': response})[0], 200)
                    if not future.done():
                        controller.cancel()
                    try:
                        result = future.result(timeout=3)
                    except KeyboardInterrupt:
                        return None, operations
                    return result, operations
                finally:
                    controller.cancel()

    def interrupted_s1(self, actions=40):
        limits = JobRuntimeLimits(actions=actions)
        with self.owner.claim(self.intent) as first:
            runtime = DurableJobRuntime(self.store, first.attempt_id, limits)
            def interrupt():
                raise KeyboardInterrupt
            result, operations = self.drive(first, runtime, discovery_saved=interrupt)
            self.assertIsNone(result)
            self.assertEqual(operations, ['studio.inspect_hierarchy'])
            runtime.transition('interrupted')
            self.store.finish_job_attempt(first.attempt_id, 'interrupted')
        return first, limits

    def test_resume_uses_fresh_reads_and_counts_all_attempts(self):
        first, limits = self.interrupted_s1()
        with self.owner.claim(self.intent, resume_job=first.job_id) as second:
            runtime = DurableJobRuntime(self.store, second.attempt_id, limits)
            result, operations = self.drive(second, runtime, resume_source=second.resume_source)
            self.assertEqual(result.status, 'completed', result)
            self.assertEqual(operations, ['studio.inspect_hierarchy', 'studio.read_script'])
            self.assertEqual(result.inspection.budget.actions_reserved, 2)
            self.assertEqual(runtime.snapshot()['actions_reserved'], 3)
            self.assertEqual(runtime.snapshot()['model_calls'], 0)
            self.store.finish_job_attempt(second.attempt_id, 'completed')
        job = self.store.get_job(first.job_id)
        self.assertEqual(job['runtime']['phase'], 'completed')
        self.assertEqual(job['runtime']['attempt_status'], 'completed')
        saved = self.store.get(result.inspection.run_id)
        self.assertEqual(saved['discovery_checkpoint']['refreshed_from_run_id'], second.resume_source.run_id)
        self.assertNotIn(b'public synthetic runtime fixture', self.path.read_bytes())

    def test_exhausted_cumulative_actions_prevent_s2_dispatch(self):
        first, limits = self.interrupted_s1(actions=2)
        with self.owner.claim(self.intent, resume_job=first.job_id) as second:
            runtime = DurableJobRuntime(self.store, second.attempt_id, limits)
            result, operations = self.drive(second, runtime, resume_source=second.resume_source)
            self.assertEqual((result.status, result.reason), ('budget_exhausted', 'job_action_budget_exhausted'))
            self.assertEqual(operations, ['studio.inspect_hierarchy'])
            self.assertEqual(result.inspection.budget.actions_reserved, 1)
            self.assertEqual(runtime.snapshot()['actions_reserved'], 2)
            self.assertEqual([step.step_id for step in result.inspection.completions], ['S1'])

    def test_stop_after_s1_preserves_runtime_and_prevents_s2(self):
        with self.owner.claim(self.intent) as attempt:
            runtime = DurableJobRuntime(self.store, attempt.attempt_id, JobRuntimeLimits())
            result, operations = self.drive(attempt, runtime,
                discovery_saved=lambda: self.store.request_job_cancel(attempt.job_id))
            self.assertEqual((result.status, result.reason), ('cancelled', 'operator_cancelled'))
            self.assertEqual(operations, ['studio.inspect_hierarchy'])
            self.assertEqual(runtime.snapshot()['phase'], 'cancelled')
            self.assertEqual(runtime.snapshot()['actions_reserved'], 1)
            self.assertFalse(runtime.snapshot()['quiescence_confirmed'])

    def test_late_read_after_durable_deadline_cannot_complete_s1(self):
        now = [1000]
        with self.owner.claim(self.intent) as attempt, patch.object(self.store, '_runtime_now', side_effect=lambda: now[0]):
            runtime = DurableJobRuntime(self.store, attempt.attempt_id, JobRuntimeLimits(seconds=10))
            def expire():
                now[0] = 1010
            result, operations = self.drive(attempt, runtime, before_reply=expire)
            self.assertEqual((result.status, result.reason), ('budget_exhausted', 'job_deadline_exhausted'))
            self.assertEqual(operations, ['studio.inspect_hierarchy'])
            self.assertEqual(result.inspection.completions, ())
            self.assertEqual(runtime.snapshot()['actions_reserved'], 1)

    def test_explicit_module_review_preserves_budget_and_decision_provenance(self):
        limits = JobRuntimeLimits()
        with self.owner.claim(self.intent) as first:
            runtime = DurableJobRuntime(self.store, first.attempt_id, limits)
            model = Mock(return_value=Mock(generate=Mock(return_value=peer.plan(('Which module?',)))))
            controller = GroundedInspectionRun(self.policy, StudioInspector(StudioBridge()), model, runtime=runtime)
            blocked = controller.run(peer.GOAL, project_name='Local', root=peer.ROOT,
                                    checkpoint_store=self.store, job_attempt_id=first.attempt_id)
            self.assertEqual(blocked.reason, 'open_questions')
            self.store.finish_job_attempt(first.attempt_id, 'blocked', reason=blocked.reason)
        with self.owner.claim(self.intent, answer_job=first.job_id, answers={'Q1': 'Use Checkpoint'},
                              model_planned_resume=True, module_choice=(*peer.ROOT, 'Checkpoint')) as second:
            runtime = DurableJobRuntime(self.store, second.attempt_id, limits)
            result, operations = self.drive(second, runtime, question_review=second.question_review)
            self.assertEqual(result.status, 'completed', result)
            self.assertEqual(result.model_calls, 1)
            self.assertEqual(runtime.snapshot()['model_calls'], 1)
            self.assertEqual(runtime.snapshot()['output_tokens_reserved'], 2048)
            self.assertEqual(operations, ['studio.inspect_hierarchy', 'studio.read_script'])
            job = self.store.get_job(first.job_id)
            decision = job['attempts'][-1]['operator_module_choice']
            self.assertEqual(decision['question_run_id'], blocked.inspection.run_id)
            self.assertFalse(decision['can_authorize_execution'])
            self.assertEqual(job['attempts'][-1]['question_review']['source_run_id'], blocked.inspection.run_id)


if __name__ == '__main__':
    unittest.main()
