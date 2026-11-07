# ============================================================================
# ROBLOXAI | SCHEDULED INSPECTION HTTP AND CLI TESTS
# File: server/tests/test_dependency_scheduler_http.py
# Purpose: Bind generic scheduling to current trusted read receipts and recovery.
# ============================================================================

import json
import subprocess
import sys
import unittest
from unittest.mock import patch, Mock

from app.services.grounded_inspection_run import GroundedInspectionRun
from app.services.job_runtime import DurableJobRuntime, JobRuntimeLimits
from app.storage.inspection_checkpoint_store import InspectionCheckpointError
from tests import test_job_runtime_http as base
from tests import test_job_runtime_cli as cli
from tests import test_inspection_question_review as peer


class ScheduledHTTPTests(unittest.TestCase):
    def setUp(self):
        self.case = base.RuntimeHTTPTests()
        self.case.setUp()
        self.addCleanup(self.case.doCleanups)
        self.store, self.owner = self.case.store, self.case.owner
        def controller(*args, **kwargs):
            return GroundedInspectionRun(*args, **kwargs, durable_step_state=True)
        self.bridge_adapter = patch.object(base, 'GroundedInspectionRun', side_effect=controller)
        self.bridge_adapter.start()
        self.addCleanup(self.bridge_adapter.stop)

    def test_resume_starts_a_fresh_schedule_and_revalidates_each_dependency(self):
        first, limits = self.case.interrupted_s1()
        old_run = self.store.get_job(first.job_id)['attempts'][0]['run_id']
        original = self.store.get(old_run)['schedule']
        self.assertEqual([s['state'] for s in original['steps']], ['verified', 'pending'])
        with self.owner.claim(self.case.intent, resume_job=first.job_id) as second:
            runtime = DurableJobRuntime(self.store, second.attempt_id, limits)
            result, operations = self.case.drive(second, runtime, resume_source=second.resume_source)
            self.assertEqual(result.status, 'completed', result)
            current = self.store.get(result.inspection.run_id)['schedule']
            self.assertEqual([s['state'] for s in current['steps']], ['verified', 'verified'])
            self.assertEqual(current['sequence'], 4)
            self.assertNotEqual(current['last_event_sha256'], original['last_event_sha256'])
            self.assertEqual(operations, ['studio.inspect_hierarchy', 'studio.read_script'])
            self.assertEqual(runtime.snapshot()['actions_reserved'], 3)
            self.assertTrue(current['requires_fresh_verification_on_resume'])

    def test_cumulative_exhaustion_is_saved_without_false_s2_verification(self):
        first, limits = self.case.interrupted_s1(actions=2)
        with self.owner.claim(self.case.intent, resume_job=first.job_id) as second:
            runtime = DurableJobRuntime(self.store, second.attempt_id, limits)
            result, operations = self.case.drive(second, runtime, resume_source=second.resume_source)
            self.assertEqual(result.status, 'budget_exhausted')
            self.assertEqual(operations, ['studio.inspect_hierarchy'])
            steps = self.store.get(result.inspection.run_id)['schedule']['steps']
            self.assertEqual([s['state'] for s in steps], ['verified', 'budget_exhausted'])
            self.assertIsNone(steps[1]['manifest_fingerprint'])

    def test_cancellation_before_s2_does_not_claim_the_step_started(self):
        with self.owner.claim(self.case.intent) as attempt:
            runtime = DurableJobRuntime(self.store, attempt.attempt_id, JobRuntimeLimits())
            result, operations = self.case.drive(attempt, runtime,
                discovery_saved=lambda: self.store.request_job_cancel(attempt.job_id))
            self.assertEqual((result.status, result.reason), ('cancelled', 'operator_cancelled'))
            steps = self.store.get(result.inspection.run_id)['schedule']['steps']
            self.assertEqual([s['state'] for s in steps], ['verified', 'cancelled'])
            self.assertFalse(steps[1]['started'])
            self.assertEqual(operations, ['studio.inspect_hierarchy'])

    def test_late_read_expiry_leaves_no_verified_step(self):
        self.case.test_late_read_after_durable_deadline_cannot_complete_s1()
        run = self.store.recent()[0]['run_id']
        saved = self.store.get(run)
        self.assertEqual(saved['historical_steps'], [])
        self.assertEqual(saved['schedule']['steps'][0]['state'], 'budget_exhausted')

    def test_explicit_question_review_retains_original_pending_schedule(self):
        self.case.test_explicit_module_review_preserves_budget_and_decision_provenance()
        runs = [self.store.get(row['run_id']) for row in self.store.recent()]
        completed = next(row for row in runs if row['status'] == 'completed')
        blocked = next(row for row in runs if row['status'] == 'blocked')
        self.assertEqual([s['state'] for s in blocked['schedule']['steps']], ['pending', 'pending'])
        self.assertEqual([s['state'] for s in completed['schedule']['steps']], ['verified', 'verified'])

    def test_start_storage_failure_prevents_any_read_dispatch(self):
        with self.owner.claim(self.case.intent) as attempt:
            runtime = DurableJobRuntime(self.store, attempt.attempt_id, JobRuntimeLimits())
            with patch.object(self.store, 'schedule_start', side_effect=InspectionCheckpointError('synthetic disk failure')):
                result, operations = self.case.drive(attempt, runtime)
            self.assertEqual(result.reason, 'checkpoint_unavailable')
            self.assertEqual(operations, [])
            self.assertEqual(runtime.snapshot()['actions_reserved'], 0)

    def test_checkpoint_and_verified_event_failure_do_not_release_s2(self):
        with self.owner.claim(self.case.intent) as attempt:
            runtime = DurableJobRuntime(self.store, attempt.attempt_id, JobRuntimeLimits())
            original = self.store._schedule_commit_verified
            def fail(*args):
                original(*args)
                raise InspectionCheckpointError('synthetic commit failure')
            with patch.object(self.store, '_schedule_commit_verified', side_effect=fail):
                result, operations = self.case.drive(attempt, runtime)
            self.assertEqual(result.reason, 'checkpoint_unavailable')
            self.assertEqual(operations, ['studio.inspect_hierarchy'])
            run = self.store.get(result.inspection.run_id)
            self.assertEqual(run['historical_steps'], [])
            self.assertEqual([s['state'] for s in run['schedule']['steps']], ['running', 'pending'])

    def test_unsupported_implement_step_is_blocked_without_write_dispatch(self):
        # Supply a parsed model plan but no executable edit handler. A planner
        # kind is task data, never a capability or an approval record.
        mixed = json.loads(peer.plan())
        mixed['steps'][1]['kind'] = 'implement'
        model = Mock(return_value=Mock(generate=Mock(return_value=json.dumps(mixed))))
        def controller(*args, **kwargs):
            args = (*args[:2], model)
            kwargs['discover_module'] = False
            return GroundedInspectionRun(*args, **kwargs, durable_step_state=True)
        with patch.object(base, 'GroundedInspectionRun', side_effect=controller):
            with self.owner.claim(self.case.intent) as attempt:
                runtime = DurableJobRuntime(self.store, attempt.attempt_id, JobRuntimeLimits())
                result, operations = self.case.drive(attempt, runtime)
                self.assertEqual((result.status, result.reason), ('blocked', 'unsupported_step'))
                self.assertEqual(result.inspection.stopped_at, 'S2')
                self.assertEqual(operations, ['studio.inspect_hierarchy'])
                steps = self.store.get(result.inspection.run_id)['schedule']['steps']
                self.assertEqual([s['state'] for s in steps], ['verified', 'blocked'])
                self.assertFalse(steps[1]['started'])

    def test_cli_rejects_step_state_without_cumulative_limits_before_listener(self):
        result = subprocess.run([sys.executable, 'try_grounded_inspection_run.py', '--project', 'Local',
            '--root', 'ServerScriptService', '--discover-module', '--durable-step-state'],
            cwd=cli.SERVER, capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 2)
        self.assertIn('--durable-step-state requires --cumulative-job-budget', result.stderr)
        self.assertNotIn('pairing token', result.stdout.lower())


class ScheduledCLITests(cli.RuntimeCLITests):
    extra_args = ('--durable-step-state',)

    def check_additional_run_history(self, run, first_run):
        self.assertEqual([s['state'] for s in first_run['schedule']['steps']], ['verified', 'pending'])
        schedule = run['schedule']
        self.assertEqual([s['state'] for s in schedule['steps']], ['verified', 'verified'])
        self.assertEqual(schedule['sequence'], 4)
        self.assertEqual(schedule['definition']['plan_fingerprint'], run['plan_fingerprint'])
        receipts = {s['step_id']: s['manifest_fingerprint'] for s in run['historical_steps']}
        self.assertTrue(all(receipts[s['id']] == s['manifest_fingerprint'] for s in schedule['steps']))
        self.assertFalse(schedule['can_authorize_execution'])


if __name__ == '__main__':
    unittest.main()
