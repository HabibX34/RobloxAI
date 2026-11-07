# ============================================================================
# ROBLOXAI | CUMULATIVE JOB RUNTIME TESTS
# File: server/tests/test_job_runtime.py
# Purpose: Exercise durable reservations, lifecycle, ownership and migration.
# ============================================================================

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import asdict, replace
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from app.services.autonomy_policy import AutonomyPolicy, policy_from_config
from app.services.grounded_inspection_run import GroundedInspectionRun
from app.services.inspection_job import InspectionJobOwner, inspection_intent_fingerprint
from app.services.inspection_job_control import InspectionJobBudget
from app.services.job_runtime import DurableJobRuntime, JobRuntimeBudgetError, JobRuntimeLimits
from app.storage.inspection_checkpoint_store import InspectionCheckpointError, InspectionCheckpointStore
from app.tools.studio_bridge import StudioBridge
from app.tools.studio_inspection import StudioInspector
from tests import test_inspection_question_review as fixtures


SERVER = Path(__file__).resolve().parents[1]


class JobRuntimeTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / 'runtime.sqlite3'
        self.owner = InspectionJobOwner(self.path)
        self.store = self.owner.store
        self.policy = AutonomyPolicy(policy_from_config({}))
        self.limits = JobRuntimeLimits(output_tokens=4096)
        self.intent = inspection_intent_fingerprint(
            self.policy, goal=fixtures.GOAL, project_name='Local', root=fixtures.ROOT,
            depth=2, discover_module=False, model_settings={'model': 'synthetic'},
            runtime_limits=asdict(self.limits),
        )

    def runtime(self, attempt, **overrides):
        return DurableJobRuntime(self.store, attempt.attempt_id, replace(self.limits, **overrides))

    def controller(self, runtime, generate):
        factory = Mock(return_value=Mock(generate=generate))
        controller = GroundedInspectionRun(
            self.policy, StudioInspector(StudioBridge()), factory, runtime=runtime,
            total_output_tokens=4096, output_tokens_per_call=512,
        )
        return controller, factory

    def run_controller(self, controller, attempt, **options):
        return controller.run(fixtures.GOAL, project_name='Local', root=fixtures.ROOT,
                              checkpoint_store=self.store, job_attempt_id=attempt.attempt_id, **options)

    def interrupt(self, runtime, attempt):
        runtime.transition('interrupted')
        self.store.finish_job_attempt(attempt.attempt_id, 'interrupted')

    def test_limits_are_strict_bounded_and_not_permissions(self):
        for key, value in [('actions', True), ('model_calls', 0), ('output_tokens', 65537),
                           ('input_characters', 0), ('retries_per_step', -1), ('seconds', float('nan'))]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                replace(self.limits, **{key: value})
        with self.owner.claim(self.intent) as attempt:
            state = self.runtime(attempt).snapshot()
            self.assertFalse(state['can_authorize_execution'])
            self.assertFalse(state['quiescence_confirmed'])
            self.assertEqual(state['input_accounting'], 'unicode_characters_not_tokens')

    def test_reserve_model_counts_prompt_and_system_without_storing_text(self):
        with self.owner.claim(self.intent) as attempt:
            runtime = self.runtime(attempt)
            saved = runtime.reserve_model('PRIVATE_SCRIPT_\u2603', 'PRIVATE_SYSTEM', 512)
            self.assertEqual(saved['input_characters_reserved'], len('PRIVATE_SCRIPT_\u2603PRIVATE_SYSTEM'))
            self.assertEqual((saved['model_calls'], saved['output_tokens_reserved']), (1, 512))
            self.assertNotIn(b'PRIVATE_SCRIPT', self.path.read_bytes())
            saved['limits']['actions'] = 999
            self.assertEqual(runtime.snapshot()['limits']['actions'], 40)

    def test_model_failure_before_first_plan_retains_reservation(self):
        with self.owner.claim(self.intent) as attempt:
            runtime = self.runtime(attempt)
            controller, factory = self.controller(runtime, Mock(side_effect=RuntimeError('private provider detail')))
            result = self.run_controller(controller, attempt)
            self.assertEqual((result.status, result.reason), ('blocked', 'planning_failed'))
            self.assertIsNone(result.inspection)
            state = InspectionCheckpointStore(self.path).get_job(attempt.job_id)['runtime']
            self.assertEqual((state['model_calls'], state['output_tokens_reserved']), (1, 512))
            self.assertEqual(state['phase'], 'blocked')
            self.assertEqual(factory.call_count, 1)
            self.assertNotIn('private provider detail', json.dumps(state))

    def test_budget_expires_at_planning_execution_handoff_without_dispatch(self):
        with self.owner.claim(self.intent) as attempt:
            runtime = self.runtime(attempt)
            controller, factory = self.controller(runtime, Mock(return_value=fixtures.plan()))
            transition = runtime.transition
            def expire_at_handoff(phase):
                if phase == 'running':
                    raise JobRuntimeBudgetError('job_deadline_exhausted')
                return transition(phase)
            with patch.object(runtime, 'transition', side_effect=expire_at_handoff):
                result = self.run_controller(controller, attempt)
            self.assertEqual((result.status, result.reason), ('budget_exhausted', 'job_deadline_exhausted'))
            self.assertIsNone(result.inspection)
            self.assertEqual(factory.call_count, 1)
            self.assertEqual(runtime.snapshot()['actions_reserved'], 0)

    def test_committed_reservation_is_reported_when_legacy_checkpoint_hook_fails(self):
        with self.owner.claim(self.intent) as attempt:
            runtime = self.runtime(attempt)
            controller, factory = self.controller(runtime, Mock())
            # Simulate the older checkpoint write failing after the new
            # ledger commit. No provider is called and nothing is refunded.
            controller._model.on_reserve = Mock(side_effect=InspectionCheckpointError('synthetic write failure'))
            result = self.run_controller(controller, attempt)
            self.assertEqual((result.reason, result.model_calls, result.model_output_tokens_reserved),
                             ('checkpoint_unavailable', 1, 512))
            factory.assert_not_called()
            self.assertEqual(runtime.snapshot()['output_tokens_reserved'], 512)

    def test_initial_model_interruption_cannot_reset_reservations_on_restart(self):
        with self.owner.claim(self.intent) as first:
            runtime = self.runtime(first)
            controller, _ = self.controller(runtime, Mock(side_effect=KeyboardInterrupt))
            with self.assertRaises(KeyboardInterrupt):
                self.run_controller(controller, first)
            self.interrupt(runtime, first)
        with self.owner.claim(self.intent, restart_job=first.job_id) as second:
            runtime = self.runtime(second)
            self.assertEqual(runtime.snapshot()['model_calls'], 1)
            controller, _ = self.controller(runtime, Mock(return_value=fixtures.plan(('Choose a module',))))
            result = self.run_controller(controller, second)
            self.assertEqual((result.reason, result.model_calls, result.model_output_tokens_reserved),
                             ('open_questions', 2, 1024))
            self.assertEqual(self.store.get_job(first.job_id)['runtime']['phase'], 'awaiting_decision')

    def test_model_limit_prevents_provider_after_interrupted_attempt(self):
        with self.owner.claim(self.intent) as first:
            runtime = self.runtime(first, model_calls=1)
            runtime.reserve_model('first', None, 512)
            self.interrupt(runtime, first)
        with self.owner.claim(self.intent, restart_job=first.job_id) as second:
            runtime = self.runtime(second, model_calls=1)
            controller, factory = self.controller(runtime, Mock())
            result = self.run_controller(controller, second)
            self.assertEqual((result.status, result.reason), ('budget_exhausted', 'job_model_call_budget_exhausted'))
            factory.assert_not_called()

    def test_action_limit_is_cumulative_but_attempt_receipts_remain_separate(self):
        with self.owner.claim(self.intent) as first:
            runtime = self.runtime(first, actions=3)
            budget = InspectionJobBudget(self.policy.settings)
            budget.bind_runtime(runtime)
            budget.reserve_actions(2)
            self.assertEqual(budget.snapshot().actions_reserved, 2)
            self.interrupt(runtime, first)
        with self.owner.claim(self.intent, restart_job=first.job_id) as second:
            runtime = self.runtime(second, actions=3)
            budget = InspectionJobBudget(self.policy.settings)
            budget.bind_runtime(runtime)
            budget.reserve_actions(1)
            with self.assertRaisesRegex(JobRuntimeBudgetError, 'job_action_budget_exhausted'):
                budget.reserve_actions(1)
            self.assertEqual(budget.snapshot().actions_reserved, 1)
            self.assertEqual(self.store.get_job(first.job_id)['runtime']['actions_reserved'], 3)

    def test_prompt_limit_refuses_model_before_dispatch(self):
        with self.owner.claim(self.intent) as attempt:
            runtime = self.runtime(attempt, input_characters=1)
            controller, factory = self.controller(runtime, Mock())
            result = self.run_controller(controller, attempt)
            self.assertEqual((result.status, result.reason), ('budget_exhausted', 'job_input_budget_exhausted'))
            factory.assert_not_called()
            self.assertEqual(runtime.snapshot()['model_calls'], 0)

    def test_failed_reservation_is_atomic(self):
        with self.owner.claim(self.intent) as attempt:
            runtime = self.runtime(attempt)
            runtime.reserve_model('ok', None, 4096)
            before = self.path.read_bytes()
            with self.assertRaisesRegex(JobRuntimeBudgetError, 'job_output_budget_exhausted'):
                runtime.reserve_model('later', None, 1)
            self.assertEqual(self.path.read_bytes(), before)
            self.assertEqual(runtime.snapshot()['model_calls'], 1)

    def test_retry_limit_survives_restart_without_automatic_retry(self):
        with self.owner.claim(self.intent) as first:
            runtime = self.runtime(first, retries_per_step=1)
            budget = InspectionJobBudget(self.policy.settings)
            budget.bind_runtime(runtime)
            budget.record_retry('S2')
            self.interrupt(runtime, first)
        with self.owner.claim(self.intent, restart_job=first.job_id) as second:
            runtime = self.runtime(second, retries_per_step=1)
            with self.assertRaisesRegex(JobRuntimeBudgetError, 'job_retry_budget_exhausted'):
                runtime.record_retry('S2')
            self.assertEqual(runtime.snapshot()['retries'], {'S2': 1})

    def test_deadline_includes_pauses_and_downtime(self):
        with patch.object(self.store, '_runtime_now', return_value=1000):
            with self.owner.claim(self.intent) as first:
                runtime = self.runtime(first, seconds=10)
                self.interrupt(runtime, first)
        with self.owner.claim(self.intent, restart_job=first.job_id) as second:
            with patch.object(self.store, '_runtime_now', return_value=1010):
                with self.assertRaisesRegex(JobRuntimeBudgetError, 'job_deadline_exhausted'):
                    self.runtime(second, seconds=10)
            state = self.store.get_job(first.job_id)['runtime']
            self.assertEqual(state['deadline_at'], 1010)
            self.assertEqual(state['sequence'], 2)

    def test_backwards_or_nonfinite_clock_refuses_new_work(self):
        with self.owner.claim(self.intent) as attempt:
            with patch.object(self.store, '_runtime_now', return_value=1000):
                runtime = self.runtime(attempt)
            for now in (999, float('nan'), float('inf')):
                with self.subTest(now=now), patch.object(self.store, '_runtime_now', return_value=now):
                    with self.assertRaisesRegex(JobRuntimeBudgetError, 'job_clock_invalid'):
                        runtime.reserve_actions(1)

    def test_terminal_result_can_be_recorded_after_expiry(self):
        with self.owner.claim(self.intent) as attempt:
            with patch.object(self.store, '_runtime_now', return_value=1000):
                runtime = self.runtime(attempt, seconds=10)
            with patch.object(self.store, '_runtime_now', return_value=1010):
                saved = runtime.transition('budget_exhausted')
                self.assertEqual(saved['phase'], 'budget_exhausted')
                self.assertEqual(saved['remaining_seconds'], 0)

    def test_stop_fences_reservations_and_normalizes_terminal_phase(self):
        with self.owner.claim(self.intent) as attempt:
            runtime = self.runtime(attempt)
            runtime.reserve_actions(1)
            self.store.request_job_cancel(attempt.job_id)
            with self.assertRaises(InspectionCheckpointError):
                runtime.reserve_model('late', None, 512)
            state = runtime.transition('completed')
            self.assertEqual(state['phase'], 'cancelled')
            self.assertEqual(state['actions_reserved'], 1)
            self.assertEqual(state['model_calls'], 0)

    def test_inactive_attempt_cannot_change_new_owner_ledger(self):
        with self.owner.claim(self.intent) as first:
            old = self.runtime(first)
            self.interrupt(old, first)
        with self.owner.claim(self.intent, restart_job=first.job_id) as second:
            current = self.runtime(second)
            with self.assertRaisesRegex(InspectionCheckpointError, 'current active'):
                old.reserve_actions(1)
            self.assertEqual(current.snapshot()['actions_reserved'], 0)

    def test_concurrent_reservations_do_not_overspend(self):
        with self.owner.claim(self.intent) as attempt:
            runtime = self.runtime(attempt, actions=1)
            def reserve():
                try:
                    return self.store.runtime_update(attempt.attempt_id, 'actions', count=1)['actions_reserved']
                except JobRuntimeBudgetError:
                    return 'denied'
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(lambda _: reserve(), range(2)))
            self.assertCountEqual(results, [1, 'denied'])
            self.assertEqual(self.store.get_job(attempt.job_id)['runtime']['actions_reserved'], 1)

    def test_later_process_reads_same_source_free_totals(self):
        with self.owner.claim(self.intent) as attempt:
            runtime = self.runtime(attempt)
            runtime.reserve_actions(2)
            runtime.reserve_model('count only', 'system', 512)
            result = subprocess.run([sys.executable, 'try_read_only_executor.py', '--checkpoint-db', str(self.path),
                                     '--show-job', attempt.job_id], cwd=SERVER, capture_output=True, text=True, timeout=5)
            self.assertEqual(result.returncode, 0, result.stderr)
            saved = json.loads(result.stdout)['runtime']
            self.assertEqual((saved['actions_reserved'], saved['model_calls']), (2, 1))
            self.assertFalse(saved['can_authorize_execution'])

    def test_abrupt_process_exit_preserves_pre_dispatch_reservations(self):
        child = '''
import json, os, sys
from app.services.inspection_job import InspectionJobOwner
from app.services.job_runtime import DurableJobRuntime, JobRuntimeLimits
owner = InspectionJobOwner(sys.argv[1])
with owner.claim(sys.argv[2]) as attempt:
    runtime = DurableJobRuntime(owner.store, attempt.attempt_id, JobRuntimeLimits(output_tokens=4096))
    runtime.reserve_model('synthetic crash input', None, 512)
    print(attempt.job_id, flush=True)
    os._exit(23)
'''
        result = subprocess.run([sys.executable, '-c', child, str(self.path), self.intent],
                                cwd=SERVER, capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 23, result.stderr)
        job_id = result.stdout.strip()
        with self.owner.claim(self.intent, restart_job=job_id) as second:
            runtime = self.runtime(second)
            self.assertEqual((runtime.snapshot()['model_calls'], runtime.snapshot()['output_tokens_reserved']), (1, 512))
            self.assertIsNone(second.resume_source)
            runtime.reserve_model('new attempt input', None, 512)
            self.assertEqual(runtime.snapshot()['model_calls'], 2)

    def test_stop_while_model_is_running_rejects_late_plan(self):
        with self.owner.claim(self.intent) as attempt:
            runtime = self.runtime(attempt)
            def generate(*args, **kwargs):
                self.store.request_job_cancel(attempt.job_id)
                return fixtures.plan()
            controller, _ = self.controller(runtime, generate)
            result = self.run_controller(controller, attempt)
            self.assertEqual((result.status, result.reason), ('cancelled', 'operator_cancelled'))
            self.assertIsNone(result.proposal)
            self.assertIsNone(result.inspection)
            self.assertEqual(runtime.snapshot()['model_calls'], 1)
            self.assertEqual(runtime.snapshot()['phase'], 'cancelled')

    def test_changed_limits_refused_and_legacy_history_cannot_be_retrofitted(self):
        with self.owner.claim(self.intent) as first:
            runtime = self.runtime(first)
            self.interrupt(runtime, first)
        with self.owner.claim(self.intent, restart_job=first.job_id) as second:
            with self.assertRaisesRegex(InspectionCheckpointError, 'limits differ'):
                self.runtime(second, actions=41)
        with self.owner.claim(self.intent) as legacy:
            self.store.finish_job_attempt(legacy.attempt_id, 'interrupted')
        with self.owner.claim(self.intent, restart_job=legacy.job_id) as recovered:
            with self.assertRaisesRegex(InspectionCheckpointError, 'retrofit'):
                self.runtime(recovered)

    def test_unknown_runtime_never_creates_database(self):
        with self.assertRaises(InspectionCheckpointError):
            self.store.runtime_begin(str(uuid4()), asdict(self.limits))
        self.assertFalse(self.path.exists())

    def test_tampered_history_refuses_readback_and_new_work(self):
        with self.owner.claim(self.intent) as attempt:
            runtime = self.runtime(attempt)
            runtime.reserve_actions(1)
            with closing(sqlite3.connect(self.path)) as db, db:
                db.execute("UPDATE inspection_runtime_events SET state_json = '{}' WHERE sequence = 1")
            with self.assertRaisesRegex(InspectionCheckpointError, 'damaged'):
                self.store.get_job(attempt.job_id)
            with self.assertRaisesRegex(InspectionCheckpointError, 'damaged'):
                runtime.reserve_actions(1)

    def test_empty_schema11_migration_preserves_history_and_downgrades(self):
        run = self.store.begin('proposal', 'fingerprint')
        before = self.store.get(run)
        self.store.migrate(11)
        self.store.migrate(1)
        self.assertEqual(self.store.get(run), before)

    def test_schema11_migration_failure_rolls_back(self):
        self.store.begin('proposal', 'fingerprint')
        self.store.migrate(10)
        upgrade = self.store._upgrade_runtime
        def fail(db):
            upgrade(db)
            raise InspectionCheckpointError('synthetic migration failure')
        with patch.object(self.store, '_upgrade_runtime', side_effect=fail):
            with self.assertRaises(InspectionCheckpointError):
                self.store.migrate(11)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], 10)
            self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='inspection_runtime_events'").fetchone())

    def test_used_runtime_blocks_lossy_downgrade(self):
        with self.owner.claim(self.intent) as attempt:
            self.runtime(attempt)
        before = self.path.read_bytes()
        with self.assertRaisesRegex(InspectionCheckpointError, 'discard cumulative'):
            self.store.migrate(10)
        self.assertEqual(self.path.read_bytes(), before)

    def test_invalid_event_values_do_not_change_history(self):
        with self.owner.claim(self.intent) as attempt:
            self.runtime(attempt)
            before = self.path.read_bytes()
            for kind, values in [('actions', {'count': True}), ('actions', {'count': 0}),
                                 ('model', {'count': -1, 'output_tokens': 1}),
                                 ('phase', {'phase': 'planning'}), ('phase', {'phase': []}),
                                 ('retry', {'step_id': '../S1'}), ('check', {'count': 1})]:
                with self.subTest(kind=kind), self.assertRaises((ValueError, JobRuntimeBudgetError)):
                    self.store.runtime_update(attempt.attempt_id, kind, **values)
            self.assertEqual(self.path.read_bytes(), before)

    def test_terminal_runtime_cannot_be_reopened(self):
        with self.owner.claim(self.intent) as attempt:
            runtime = self.runtime(attempt)
            runtime.transition('failed')
            with self.assertRaises(InspectionCheckpointError):
                runtime.transition('running')
            with self.assertRaises(InspectionCheckpointError):
                runtime.reserve_actions(1)

    def test_runtime_identity_does_not_authorize_another_attempt(self):
        with self.owner.claim(self.intent) as first, self.owner.claim(self.intent) as second:
            controller, factory = self.controller(self.runtime(first), Mock())
            with self.assertRaisesRegex(ValueError, 'belong to this durable attempt'):
                self.run_controller(controller, second)
            factory.assert_not_called()

    def test_cli_refuses_runtime_without_durable_mode_before_listener(self):
        result = subprocess.run([sys.executable, 'try_grounded_inspection_run.py', '--project', 'Local',
                                 '--root', 'ServerScriptService', '--discover-module', '--cumulative-job-budget'],
                                cwd=SERVER, capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 2)
        self.assertIn('requires a durable job mode', result.stderr)
        self.assertNotIn('pairing token', result.stdout.lower())

    def test_cli_does_not_silently_ignore_explicit_input_limit(self):
        result = subprocess.run([sys.executable, 'try_grounded_inspection_run.py', '--project', 'Local',
                                 '--root', 'ServerScriptService', '--discover-module', '--job-input-chars', '1'],
                                cwd=SERVER, capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 2)
        self.assertIn('--job-input-chars requires --cumulative-job-budget', result.stderr)
        self.assertNotIn('pairing token', result.stdout.lower())

    def test_runtime_limits_are_part_of_intent_without_changing_legacy_fingerprints(self):
        args = dict(goal=fixtures.GOAL, project_name='Local', root=fixtures.ROOT, depth=2,
                    discover_module=False, model_settings={'model': 'synthetic'})
        legacy = inspection_intent_fingerprint(self.policy, **args)
        self.assertEqual(legacy, inspection_intent_fingerprint(self.policy, **args, runtime_limits=None))
        self.assertNotEqual(legacy, self.intent)
        self.assertNotEqual(self.intent, inspection_intent_fingerprint(
            self.policy, **args, runtime_limits=asdict(replace(self.limits, seconds=901))))


if __name__ == '__main__':
    unittest.main()
