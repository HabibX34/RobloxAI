# ============================================================================
# ROBLOXAI | INTERRUPTIBLE BRIDGE READ TESTS
# File: server/tests/test_interruptible_reads.py
# Purpose: Verify ticket withdrawal, late results and durable stop/deadline.
# ============================================================================

from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
import json
import subprocess
import sys
from threading import Event
import time
import unittest
from unittest.mock import patch
from uuid import uuid4

from app.services.autonomy_policy import AutonomyBudgetError
from app.services.grounded_inspection_run import GroundedInspectionRun
from app.services.inspection_job import inspection_intent_fingerprint
from app.services.job_runtime import DurableJobRuntime, JobRuntimeLimits
from app.storage.inspection_checkpoint_store import InspectionCheckpointError
from app.tools import studio_contract as contract
from app.tools.studio_bridge import BridgeStateError, BridgeTimeoutError, StudioBridge
from app.tools.studio_inspection import StudioInspector
from app.tools.interruptible_bridge_wait import wait_result
from tests import test_job_runtime_http as fixtures
from tests import test_inspection_question_review as peer
from tests.test_read_only_executor_http import answer


class BridgeControlTests(unittest.TestCase):
    def bridge(self):
        bridge = StudioBridge(pairing_token=peer.TOKEN)
        bridge.connect(json.dumps({'type':'hello','versions':[1], 'plugin_version':'interruptible-test',
                                   'capabilities':sorted(contract.READ_OPERATIONS)}).encode(),
                       nonce=str(uuid4()), token=peer.TOKEN)
        self.addCleanup(bridge.stop)
        return bridge

    def test_cancel_before_dispatch_removes_queue_and_ticket(self):
        bridge = self.bridge()
        for _ in range(20):
            request = bridge.enqueue_read(contract.make_request('studio.inspect_hierarchy', peer.ROOT, max_depth=2))
            with self.assertRaises(AutonomyBudgetError):
                wait_result(bridge, request, timeout=10, check_live=lambda: (_ for _ in ()).throw(AutonomyBudgetError()))
        self.assertFalse(bridge._pending)
        self.assertFalse(bridge._tickets)
        self.assertIsNone(bridge._inflight)

    def test_callback_failure_and_keyboard_interrupt_withdraw_ticket(self):
        for failure in (ValueError, KeyboardInterrupt):
            with self.subTest(failure=failure):
                bridge = self.bridge()
                request = bridge.enqueue_read(contract.make_request('studio.inspect_hierarchy', peer.ROOT, max_depth=2))
                with self.assertRaises(failure):
                    wait_result(bridge, request, timeout=10, check_live=lambda: (_ for _ in ()).throw(failure()))
                self.assertFalse(bridge._tickets)
                self.assertFalse(bridge._pending)

    def test_timeout_also_purges_queue(self):
        bridge = self.bridge()
        for _ in range(2):
            request = bridge.enqueue_read(contract.make_request('studio.inspect_hierarchy', peer.ROOT, max_depth=2))
            with self.assertRaises(BridgeTimeoutError):
                wait_result(bridge, request, timeout=.01, check_live=lambda: 1)
            self.assertFalse(bridge._pending)
            self.assertFalse(bridge._tickets)

    def test_invalid_inspector_control_refused_before_enqueue(self):
        bridge = self.bridge()
        inspector = StudioInspector(bridge)
        for operation in (inspector.inspect, inspector.read_script):
            with self.subTest(operation=operation), self.assertRaises(TypeError):
                operation((*peer.ROOT, 'Checkpoint'), check_live=True)
        self.assertFalse(bridge._tickets)


class ReadControlHTTPTests(unittest.TestCase):
    setUp = fixtures.RuntimeHTTPTests.setUp
    connected = fixtures.RuntimeHTTPTests.connected

    def next_request(self, server, session):
        deadline = time.monotonic() + 5
        sequence = 0
        while time.monotonic() < deadline:
            sequence += 1
            code, request = peer.post(server, '/v1/poll', {'type':'poll',
                'session_id':session['session_id'], 'sequence':sequence})
            self.assertEqual(code, 200)
            if request['type'] != 'idle':
                return request, sequence
            time.sleep(.005)
        self.fail('No in-flight read')

    def test_separate_process_stop_withdraws_inflight_and_refuses_late_reply(self):
        with self.owner.claim(self.intent) as attempt:
            runtime = DurableJobRuntime(self.store, attempt.attempt_id, JobRuntimeLimits())
            with self.connected() as (bridge, server, session), ThreadPoolExecutor(max_workers=1) as pool:
                run = GroundedInspectionRun(self.policy, StudioInspector(bridge), lambda *_: None,
                    discover_module=True, runtime=runtime, durable_step_state=True, interruptible_transports=True)
                future = pool.submit(run.run, peer.GOAL, project_name='Local', root=peer.ROOT,
                    checkpoint_store=self.store, job_attempt_id=attempt.attempt_id)
                try:
                    request, sequence = self.next_request(server, session)
                    stopped = subprocess.run([sys.executable, 'try_read_only_executor.py', '--checkpoint-db', str(self.path),
                        '--cancel-job', attempt.job_id], capture_output=True, text=True, timeout=5)
                    self.assertEqual(stopped.returncode, 0, stopped.stderr)
                    result = future.result(timeout=3)
                    self.assertEqual((result.status, result.reason), ('cancelled', 'operator_cancelled'))
                    self.assertFalse(bridge._tickets)
                    self.assertIsNone(bridge._inflight)
                    code, _ = peer.post(server, '/v1/result', {'type':'result','session_id':session['session_id'],
                        'sequence':sequence+1, 'response':answer(request)})
                    self.assertNotEqual(code, 200)
                    self.assertEqual(result.inspection.budget.actions_reserved, 1)
                    self.assertEqual(runtime.snapshot()['actions_reserved'], 1)
                    self.assertFalse(result.inspection.completions)
                    self.assertFalse(self.store.get(result.inspection.run_id)['historical_steps'])
                    self.store.finish_job_attempt(attempt.attempt_id, 'cancelled', reason='operator_cancelled')
                finally:
                    run.cancel()
        saved = self.store.get_job(attempt.job_id)
        self.assertEqual(saved['runtime']['phase'], 'cancelled')
        self.assertFalse(saved['cancellation']['quiescence_confirmed'])
        with self.assertRaises(InspectionCheckpointError):
            with self.owner.claim(self.intent, restart_job=attempt.job_id):
                self.fail('Cancelled job revived')

    def test_stop_at_result_acceptance_invalidates_receipt(self):
        with self.connected() as (bridge, server, session):
            stop = Event()
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(StudioInspector(bridge).inspect, peer.ROOT, timeout=10,
                    check_live=lambda: (_ for _ in ()).throw(AutonomyBudgetError()) if stop.is_set() else 10)
                request, sequence = self.next_request(server, session)
                stop.set()
                peer.post(server, '/v1/result', {'type':'result','session_id':session['session_id'],
                    'sequence':sequence+1,'response':answer(request)})
                with self.assertRaises(AutonomyBudgetError):
                    future.result(timeout=3)
                self.assertFalse(bridge._tickets)

    def test_controlled_job_deadline_discards_pending_read(self):
        # Expire only after a read ticket exists. A real one-second deadline
        # can elapse during pairing/setup on a loaded Windows runner, which
        # correctly reserves zero actions but never tests ticket withdrawal.
        now = [1000]
        with self.owner.claim(self.intent) as attempt, patch.object(
                self.store, '_runtime_now', side_effect=lambda: now[0]):
            runtime = DurableJobRuntime(self.store, attempt.attempt_id, JobRuntimeLimits(seconds=1))
            with self.connected() as (bridge, server, session):
                controller = GroundedInspectionRun(self.policy, StudioInspector(bridge), lambda *_: None,
                    runtime=runtime, discover_module=True, interruptible_transports=True)
                enqueue = bridge.enqueue_read
                tickets = []
                def expire_after_enqueue(*args, **kwargs):
                    ticket = enqueue(*args, **kwargs)
                    tickets.append(ticket)
                    now[0] = 1001
                    return ticket
                with patch.object(bridge, 'enqueue_read', side_effect=expire_after_enqueue):
                    result = controller.run(peer.GOAL, project_name='Local', root=peer.ROOT,
                        checkpoint_store=self.store, job_attempt_id=attempt.attempt_id)
                self.assertEqual(len(tickets), 1)
                self.assertEqual((result.status, result.reason), ('budget_exhausted', 'job_deadline_exhausted'))
                self.assertFalse(bridge._tickets)
                self.assertFalse(bridge._pending)
                self.assertEqual(runtime.snapshot()['actions_reserved'], 1)

    def test_current_reply_consumed_once_with_or_without_control(self):
        for controlled in (False, True):
            with self.subTest(controlled=controlled), self.connected() as (bridge, server, session):
                request = bridge.enqueue_read(contract.make_request('studio.inspect_hierarchy', peer.ROOT, max_depth=2))
                _, packet = peer.post(server, '/v1/poll', {'type':'poll','session_id':session['session_id'],'sequence':1})
                peer.post(server, '/v1/result', {'type':'result','session_id':session['session_id'],
                    'sequence':2,'response':answer(packet)})
                observed = wait_result(bridge, request, timeout=10, check_live=lambda:10) if controlled else bridge.wait_result(request)
                self.assertEqual(observed.response.request_id, request)
                with self.assertRaises(BridgeStateError):
                    bridge.wait_result(request)
                self.assertFalse(bridge._tickets)

    def test_mode_bound_to_intent_and_requires_durable_limits(self):
        common = dict(goal=peer.GOAL, project_name='Local', root=peer.ROOT, depth=2,
                      discover_module=True, model_settings=None)
        base = inspection_intent_fingerprint(self.policy, **common, runtime_limits=asdict(JobRuntimeLimits()))
        controlled = inspection_intent_fingerprint(self.policy, **common, runtime_limits=asdict(JobRuntimeLimits()),
                                                   interruptible_transports=True)
        self.assertNotEqual(base, controlled)
        for value in (True, 1):
            with self.subTest(value=value), self.assertRaises(InspectionCheckpointError):
                inspection_intent_fingerprint(self.policy, **common, interruptible_transports=value)
        with self.assertRaises(ValueError):
            GroundedInspectionRun(self.policy, StudioInspector(StudioBridge()), lambda *_: None,
                                  interruptible_transports=True)


if __name__ == '__main__':
    unittest.main()
