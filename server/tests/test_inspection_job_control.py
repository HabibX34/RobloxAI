# ============================================================================
# ROBLOXAI | DURABLE OPERATOR STOP TESTS
# File: server/tests/test_inspection_job_control.py
# Purpose: Verify persisted stop decisions, in-flight responses and ownership.
# ============================================================================

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, ExitStack
from dataclasses import replace
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from threading import Event
import time
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from tests import test_inspection_question_review as base
from app.services.grounded_inspection_run import GroundedInspectionRun
from app.services.autonomy_policy import AutonomyBudgetError
from app.services.inspection_job_control import InspectionJobBudget
from app.services.read_only_executor import InspectionRunResult, ReadStepCompletion
from app.storage.inspection_checkpoint_store import InspectionCheckpointError, InspectionCheckpointStore, ModelBudgetCheckpoint
from app.tools.studio_bridge import LocalStudioBridgeServer, StudioBridge
from app.tools.studio_inspection import StudioInspector
from app.tools import studio_contract as contract


SERVER = Path(__file__).resolve().parents[1]


class DurableStopTests(unittest.TestCase):
    def setUp(self):
        self.case = base.QuestionReviewTests()
        self.case.setUp()
        self.addCleanup(self.case.doCleanups)
        self.owner = self.case.owner
        self.store = self.owner.store
        self.intent = self.case.intent

    def cancel_cli(self, job_id):
        # This child writes while the parent still holds the job's OS lock.
        result = subprocess.run([sys.executable, 'try_read_only_executor.py', '--checkpoint-db', str(self.case.path),
                                 '--cancel-job', job_id], cwd=SERVER, capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn('pairing token', result.stdout.lower())
        record = json.loads(result.stdout)
        self.assertTrue(record['cancel_requested'])
        self.assertFalse(record['quiescence_confirmed'])
        self.assertFalse(record['can_authorize_execution'])
        return record

    def test_unknown_cancel_never_creates_a_database_or_changes_history(self):
        missing = InspectionCheckpointStore(self.case.path)
        with self.assertRaises(InspectionCheckpointError):
            missing.request_job_cancel(str(uuid4()))
        self.assertFalse(self.case.path.exists())
        first, _ = self.case.blocked()
        before = self.case.path.read_bytes()
        for job_id in ('bad', str(uuid4())):
            with self.subTest(job=job_id), self.assertRaises(InspectionCheckpointError):
                self.store.request_job_cancel(job_id)
        self.assertEqual(self.case.path.read_bytes(), before)
        self.assertFalse(self.store.job_cancel_requested(first.job_id))

    def test_pending_questions_stop_is_durable_idempotent_and_blocks_recovery(self):
        first, output = self.case.blocked()
        original = self.store.get(output.inspection.run_id)
        record = self.cancel_cli(first.job_id)
        self.assertEqual(self.store.request_job_cancel(first.job_id), record)
        reopened = InspectionCheckpointStore(self.case.path)
        self.assertTrue(reopened.job_cancel_requested(first.job_id))
        self.assertEqual(reopened.get_job(first.job_id)['cancellation'], record)
        for options in ({'restart_job': first.job_id}, {'resume_job': first.job_id},
                        {'answer_job': first.job_id, 'answers': {'Q1': 'x'}, 'model_planned_resume': True}):
            with self.subTest(options=options), self.assertRaisesRegex(InspectionCheckpointError, 'durable operator stop'):
                with self.owner.claim(self.intent, **options):
                    self.fail('A stopped job was revived')
        self.assertEqual(len(reopened.get_job(first.job_id)['attempts']), 1)
        self.assertEqual(reopened.get(output.inspection.run_id), original)
        with self.assertRaisesRegex(InspectionCheckpointError, 'durable stop history'):
            reopened.migrate(9)
        with self.owner.claim(self.intent) as separate:
            self.assertFalse(reopened.job_cancel_requested(separate.job_id))

    def test_cancel_before_planning_never_calls_provider(self):
        generate = Mock(return_value=base.plan())
        with self.owner.claim(self.intent) as attempt:
            self.store.request_job_cancel(attempt.job_id)
            output = self.case.controller(generate).run(base.GOAL, project_name='Local', root=base.ROOT,
                checkpoint_store=self.store, job_attempt_id=attempt.attempt_id)
            self.assertEqual((output.status, output.reason, output.model_calls), ('cancelled', 'operator_cancelled', 0))
            self.assertIsNone(output.inspection)
            generate.assert_not_called()
            self.store.finish_job_attempt(attempt.attempt_id, 'cancelled', reason=output.reason)

    def test_late_model_reply_after_stop_is_not_used_for_inspection(self):
        started, release = Event(), Event()
        def generate(*_, **__):
            started.set()
            self.assertTrue(release.wait(5))
            return base.plan()
        with self.owner.claim(self.intent) as attempt:
            controller = self.case.controller(generate)
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(controller.run, base.GOAL, project_name='Local', root=base.ROOT,
                                     checkpoint_store=self.store, job_attempt_id=attempt.attempt_id)
                try:
                    self.assertTrue(started.wait(3))
                    record = self.cancel_cli(attempt.job_id)
                    self.assertFalse(record['quiescence_confirmed'])
                finally:
                    release.set()
                output = future.result(timeout=5)
            self.assertEqual((output.status, output.reason), ('cancelled', 'operator_cancelled'))
            self.assertEqual((output.model_calls, output.model_output_tokens_reserved), (1, 512))
            self.assertIsNone(output.proposal)
            self.assertIsNone(output.inspection)

    def drive(self, *, stop_at):
        bridge = StudioBridge(pairing_token=base.TOKEN)
        server = LocalStudioBridgeServer(bridge, port=0)
        server.start()
        self.addCleanup(server.close)
        code, session = base.post(server, '/v1/connect', {'type': 'hello', 'versions': [1],
            'plugin_version': 'durable-stop-tests', 'capabilities': sorted(contract.READ_OPERATIONS)}, nonce=str(uuid4()))
        self.assertEqual(code, 200)
        operations = []
        with self.owner.claim(self.intent) as attempt:
            generate = Mock(return_value=base.plan())
            controller = GroundedInspectionRun(self.case.policy, StudioInspector(bridge),
                Mock(return_value=Mock(generate=generate)), total_output_tokens=4096, output_tokens_per_call=512)
            def checkpoint_pause():
                if stop_at == 's1':
                    self.cancel_cli(attempt.job_id)
            with ExitStack() as cleanup:
                if stop_at == 'save':
                    save = self.store.save_step
                    def cancelled_save(*args, **kwargs):
                        self.cancel_cli(attempt.job_id)
                        return save(*args, **kwargs)
                    cleanup.enter_context(patch.object(self.store, 'save_step', side_effect=cancelled_save))
                pool = cleanup.enter_context(ThreadPoolExecutor(max_workers=1))
                cleanup.callback(controller.cancel)
                future = pool.submit(controller.run, base.GOAL, project_name='Local', root=base.ROOT,
                    checkpoint_store=self.store, job_attempt_id=attempt.attempt_id, discovery_saved=checkpoint_pause)
                sequence = 0
                deadline = time.monotonic() + 8
                while not future.done() and time.monotonic() < deadline:
                    sequence += 1
                    code, request = base.post(server, '/v1/poll', {'type': 'poll', 'session_id': session['session_id'], 'sequence': sequence})
                    self.assertEqual(code, 200)
                    if request['type'] == 'idle':
                        time.sleep(0.005)
                        continue
                    operations.append(request['operation'])
                    self.assertEqual(request['operation'], 'studio.inspect_hierarchy')
                    if stop_at == 'read':
                        self.cancel_cli(attempt.job_id)
                    response = {'type': 'response', 'version': 1, 'request_id': request['request_id'],
                        'operation': request['operation'], 'status': 'ok', 'error': None,
                        'result': {'root': list(base.ROOT), 'truncated': False,
                            'nodes': [{'path': list(base.ROOT), 'class_name': 'ServerScriptService', 'child_count': 0}]}}
                    sequence += 1
                    self.assertEqual(base.post(server, '/v1/result', {'type': 'result', 'session_id': session['session_id'],
                        'sequence': sequence, 'response': response})[0], 200)
                output = future.result(timeout=3)
            self.assertEqual(output.status, 'cancelled', output)
            self.assertEqual(output.reason, 'operator_cancelled')
            self.assertEqual(operations, ['studio.inspect_hierarchy'])
            self.assertEqual(output.model_calls, 1)
            self.assertEqual(generate.call_count, 1)
            self.store.finish_job_attempt(attempt.attempt_id, output.status, reason=output.reason)
        job = InspectionCheckpointStore(self.case.path).get_job(attempt.job_id)
        run = self.store.get(job['attempts'][-1]['run_id'])
        self.assertEqual(job['attempts'][-1]['status'], 'cancelled')
        self.assertEqual(run['status'], 'cancelled')
        self.assertEqual([step['step_id'] for step in run['historical_steps']], ['S1'] if stop_at == 's1' else [])
        self.assertEqual(run['actions_reserved'], 1)

    def test_second_process_stop_after_s1_prevents_s2(self):
        self.drive(stop_at='s1')

    def test_late_read_reply_is_not_certified_after_stop(self):
        self.drive(stop_at='read')

    def test_stop_between_receipt_and_checkpoint_is_recorded_as_cancelled(self):
        self.drive(stop_at='save')

    def test_atomic_terminal_completion_and_cancel_order(self):
        with self.owner.claim(self.intent) as attempt:
            run_id = self.store.begin('proposal', 'fingerprint', job_attempt_id=attempt.attempt_id)
            budget = InspectionJobBudget(self.case.policy.settings).snapshot()
            outcome = InspectionRunResult('proposal', 'completed', None, None, (), budget, None, run_id)
            self.store.request_job_cancel(attempt.job_id)
            committed = self.store.finish(run_id, outcome)
            self.assertEqual((committed.status, committed.reason), ('cancelled', 'operator_cancelled'))
            self.assertTrue(committed.budget.cancelled)
            self.store.finish_job_attempt(attempt.attempt_id, committed.status, reason=committed.reason)
        with self.owner.claim(self.intent) as finished:
            completed = self.store.begin('other', 'fingerprint', job_attempt_id=finished.attempt_id)
            committed = self.store.finish(completed, replace(outcome, proposal_id='other', run_id=completed))
            self.assertEqual(committed.status, 'completed')
            # Covers a crash between final run persistence and attempt finalization.
            with self.assertRaisesRegex(InspectionCheckpointError, 'terminal outcome'):
                self.store.request_job_cancel(finished.job_id)
            self.assertFalse(self.store.job_cancel_requested(finished.job_id))

    def test_stop_fences_step_and_model_reservation_writes(self):
        with self.owner.claim(self.intent) as attempt:
            run_id = self.store.begin('proposal', 'fingerprint', job_attempt_id=attempt.attempt_id)
            self.store.request_job_cancel(attempt.job_id)
            with self.assertRaisesRegex(InspectionCheckpointError, 'prevents new checkpoint work'):
                self.store.save_step(run_id, ReadStepCompletion('proposal', 'S1', 'fingerprint', 'manifest', 1, datetime.now(timezone.utc)))
            with self.assertRaisesRegex(InspectionCheckpointError, 'prevents new checkpoint work'):
                self.store.reserve_model_output(run_id, ModelBudgetCheckpoint(2, 1024, 4096))
            self.assertEqual(self.store.get(run_id)['historical_steps'], [])

    def test_tampered_stop_history_is_refused(self):
        first, _ = self.case.blocked()
        self.store.request_job_cancel(first.job_id)
        with closing(sqlite3.connect(self.case.path)) as db, db:
            db.execute("UPDATE inspection_job_cancellations SET requested_at = 'changed'")
        with self.assertRaisesRegex(InspectionCheckpointError, 'history is damaged'):
            self.store.get_job(first.job_id)
        with self.assertRaises(InspectionCheckpointError):
            self.store.job_cancel_requested(first.job_id)

    def test_schema10_migration_history_and_rollback(self):
        run_id = self.store.begin('proposal', 'fingerprint')
        original = self.store.get(run_id)
        for version in (10, 9, 8, 7, 6, 5, 4, 3, 2, 1):
            self.store.migrate(version)
            self.assertEqual(self.store.get(run_id), original)
        self.store.migrate(9)
        upgrade = self.store._upgrade_cancellations
        def fail(db):
            upgrade(db)
            raise InspectionCheckpointError('migration interrupted')
        with patch.object(self.store, '_upgrade_cancellations', side_effect=fail):
            with self.assertRaises(InspectionCheckpointError):
                self.store.migrate(10)
        with closing(sqlite3.connect(self.case.path)) as db:
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], 9)
            self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name = 'inspection_job_cancellations'").fetchone())

    def test_cancel_check_is_sticky_and_rejects_nonboolean_results(self):
        flags = iter((True, False))
        budget = InspectionJobBudget(self.case.policy.settings, cancel_check=lambda: next(flags))
        for _ in range(2):
            with self.assertRaises(AutonomyBudgetError):
                budget.remaining_seconds()
            self.assertTrue(budget.snapshot().cancelled)
        invalid = InspectionJobBudget(self.case.policy.settings, cancel_check=lambda: 'yes')
        with self.assertRaisesRegex(ValueError, 'must return bool'):
            invalid.remaining_seconds()


if __name__ == '__main__':
    unittest.main()
