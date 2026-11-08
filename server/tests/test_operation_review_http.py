# ============================================================================
# ROBLOXAI | READ-AND-REVIEW ADAPTER INTEGRATION TESTS
# File: server/tests/test_operation_review_http.py
# Purpose: Exercise real read transport and durable human decision recovery.
# ============================================================================

from contextlib import closing
from dataclasses import replace
import json
import sqlite3
import unittest
from unittest.mock import patch

from app.services.autonomy_policy import AutonomyPolicy, policy_from_config
from app.services.grounded_inspection_run import GroundedInspectionRun
from app.services.job_runtime import DurableJobRuntime, JobRuntimeLimits
from app.storage.inspection_checkpoint_store import InspectionCheckpointError
from app.tools.studio_bridge import StudioBridgeError
from app.tools.studio_inspection import StudioInspector
from app.services.read_only_executor import TrustedReadOnlyExecutor
from tests import test_job_runtime_http as base


class OperationReviewHTTPTests(unittest.TestCase):
    def setUp(self):
        self.case = base.RuntimeHTTPTests()
        self.case.setUp()
        self.addCleanup(self.case.doCleanups)
        self.store, self.owner = self.case.store, self.case.owner
        self.previews = []
        self.decide = lambda preview: preview.approval.approve_phrase
        def review(preview):
            self.previews.append(preview)
            return self.decide(preview)
        def controller(*args, **kwargs):
            self.factory = args[2]
            self.controller = GroundedInspectionRun(*args, **kwargs, durable_step_state=True,
                review_inspection=True, review_callback=review)
            return self.controller
        adapter = patch.object(base, 'GroundedInspectionRun', side_effect=controller)
        adapter.start()
        self.addCleanup(adapter.stop)

    def run_owned(self, **options):
        with self.owner.claim(self.case.intent) as attempt:
            runtime = DurableJobRuntime(self.store, attempt.attempt_id, JobRuntimeLimits())
            result, operations = self.case.drive(attempt, runtime, **options)
            return attempt, runtime, result, operations

    def test_observed_report_review_completes_separately_from_reads(self):
        attempt, runtime, result, operations = self.run_owned()
        self.assertEqual(result.status, 'completed', result)
        self.assertEqual(operations, ['studio.inspect_hierarchy', 'studio.read_script'])
        self.assertEqual([s.step_id for s in result.inspection.completions], ['S1', 'S2'])
        self.assertEqual([s.step_id for s in result.inspection.operation_completions], ['S3'])
        self.assertEqual(runtime.snapshot()['actions_reserved'], 2)
        self.factory.assert_not_called()
        saved = self.store.get(result.inspection.run_id)
        self.assertEqual([s['state'] for s in saved['schedule']['steps']], ['verified'] * 3)
        self.assertEqual(saved['schedule']['sequence'], 6)
        self.assertEqual(len(saved['historical_steps']), 2)
        review = saved['operation_reviews'][0]
        self.assertEqual(review['status'], 'approved')
        self.assertFalse(review['can_authorize_execution'])
        self.assertEqual(review['request']['subject_sha256'], self.previews[0].subject_sha256)
        self.assertEqual([row[1] for row in self.previews[0].observations], operations)
        self.assertNotIn(b'public synthetic runtime fixture', self.case.path.read_bytes())

    def test_failed_script_read_cannot_reach_operator_review(self):
        with patch.object(StudioInspector, 'read_script', side_effect=StudioBridgeError('synthetic read failure')):
            _, _, result, operations = self.run_owned()
        self.assertEqual((result.status, result.reason), ('failed', 'read_failed'))
        self.assertEqual(operations, ['studio.inspect_hierarchy'])
        self.assertEqual(self.previews, [])
        self.assertNotIn('operation_reviews', self.store.get(result.inspection.run_id))

    def interrupted_review(self):
        def stop(_):
            # Pending provenance must already be durable before the UI runs.
            attempt = self.store.get_job(self.active.job_id)['attempts'][-1]
            saved = self.store.get(attempt['run_id'])['operation_reviews'][0]
            self.assertEqual(saved['status'], 'pending')
            raise KeyboardInterrupt
        self.decide = stop
        with self.owner.claim(self.case.intent) as first:
            self.active = first
            runtime = DurableJobRuntime(self.store, first.attempt_id, JobRuntimeLimits())
            result, operations = self.case.drive(first, runtime)
            self.assertIsNone(result)
            self.assertEqual(operations, ['studio.inspect_hierarchy', 'studio.read_script'])
            runtime.transition('interrupted')
            self.store.finish_job_attempt(first.attempt_id, 'interrupted')
        return first

    def test_resume_reissues_review_after_fresh_reads_without_restoring_grant(self):
        first = self.interrupted_review()
        old_run = self.store.get_job(first.job_id)['attempts'][0]['run_id']
        old = self.store.get(old_run)
        self.assertEqual([s['state'] for s in old['schedule']['steps']], ['verified', 'verified', 'running'])
        self.decide = lambda preview: preview.approval.approve_phrase
        with self.owner.claim(self.case.intent, resume_job=first.job_id, model_planned_resume=True) as second:
            runtime = DurableJobRuntime(self.store, second.attempt_id, JobRuntimeLimits())
            result, operations = self.case.drive(second, runtime, resume_source=second.resume_source)
            self.assertEqual(result.status, 'completed', result)
            self.assertEqual(operations, ['studio.inspect_hierarchy', 'studio.read_script'])
            self.assertEqual(runtime.snapshot()['actions_reserved'], 4)
            self.assertEqual(result.model_calls, 0)
            new = self.store.get(result.inspection.run_id)
            a, b = old['operation_reviews'][0], new['operation_reviews'][0]
            self.assertNotEqual(a['request']['request_id'], b['request']['request_id'])
            self.assertEqual(b['request']['supersedes_request_id'], a['request']['request_id'])
            self.assertEqual(a['status'], 'pending')
            self.assertEqual(b['status'], 'approved')
            self.assertNotEqual(a['request']['subject_sha256'], b['request']['subject_sha256'])
            self.assertEqual(new['discovery_checkpoint']['refreshed_from_run_id'], old_run)
            self.assertEqual(new['s2_checkpoint_sha256'], old['s2_checkpoint_sha256'])
            self.assertEqual(new['discovery_checkpoint']['model_plan_sha256'], old['discovery_checkpoint']['model_plan_sha256'])

    def test_rejection_is_durable_and_does_not_verify_review_step(self):
        self.decide = lambda preview: preview.approval.reject_phrase
        _, runtime, result, operations = self.run_owned()
        self.assertEqual((result.status, result.reason), ('blocked', 'operator_rejected_review'))
        saved = self.store.get(result.inspection.run_id)
        self.assertEqual(saved['operation_reviews'][0]['status'], 'rejected')
        self.assertEqual(saved['schedule']['steps'][-1]['state'], 'blocked')
        self.assertEqual(result.inspection.operation_completions, ())
        self.assertEqual(runtime.snapshot()['actions_reserved'], 2)

    def test_fresh_restart_keeps_prior_request_provenance_but_requires_new_review(self):
        first = self.interrupted_review()
        old = self.store.get_job(first.job_id)['attempts'][0]['operation_reviews'][0]
        self.decide = lambda preview: preview.approval.approve_phrase
        with self.owner.claim(self.case.intent, restart_job=first.job_id) as second:
            runtime = DurableJobRuntime(self.store, second.attempt_id, JobRuntimeLimits())
            result, operations = self.case.drive(second, runtime)
            self.assertEqual(result.status, 'completed')
            new = self.store.get(result.inspection.run_id)['operation_reviews'][0]
            self.assertEqual(new['request']['supersedes_request_id'], old['request']['request_id'])
            self.assertNotEqual(new['request']['request_id'], old['request']['request_id'])
            self.assertEqual(len(self.previews), 2)
            self.assertEqual(len(operations), 2)

    def test_changed_read_checkpoint_on_resume_prevents_reissue(self):
        first = self.interrupted_review()
        self.decide = lambda preview: preview.approval.approve_phrase
        original = TrustedReadOnlyExecutor._checkpoint_digest
        def changed(receipt):
            return 'c' * 64 if receipt is not None and receipt.script is not None else original(receipt)
        with self.owner.claim(self.case.intent, resume_job=first.job_id, model_planned_resume=True) as second:
            runtime = DurableJobRuntime(self.store, second.attempt_id, JobRuntimeLimits())
            with patch.object(TrustedReadOnlyExecutor, '_checkpoint_digest', staticmethod(changed)):
                result, _ = self.case.drive(second, runtime, resume_source=second.resume_source)
            self.assertEqual(result.reason, 'resume_evidence_changed')
            self.assertEqual(len(self.previews), 1)
            self.assertNotIn('operation_reviews', self.store.get(result.inspection.run_id))

    def test_old_typed_decision_cannot_be_replayed_into_new_pending_request(self):
        _, _, first, _ = self.run_owned()
        old_request = self.previews[0].approval.request.request_id
        old_decision = self.controller._review_adapter.approvals.get_decision(old_request)
        def replay_then_decide(preview):
            run_id = next(row['run_id'] for row in self.store.recent() if row['status'] == 'unfinished')
            with self.assertRaisesRegex(InspectionCheckpointError, 'unavailable or already decided'):
                self.store.save_operation_review_decision(run_id, old_decision)
            return preview.approval.approve_phrase
        self.decide = replay_then_decide
        _, _, second, _ = self.run_owned()
        self.assertEqual(second.status, 'completed')
        self.assertNotEqual(self.previews[1].approval.request.request_id, old_request)

    def test_invalid_confirmation_does_not_become_a_saved_decision(self):
        self.decide = lambda _: True
        _, _, result, _ = self.run_owned()
        self.assertEqual(result.reason, 'review_confirmation_refused')
        self.assertEqual(self.store.get(result.inspection.run_id)['operation_reviews'][0]['status'], 'pending')

    def test_changed_evidence_during_ui_invalidates_review_before_decision(self):
        def change(preview):
            self.controller._executor._completions.clear()
            return preview.approval.approve_phrase
        self.decide = change
        _, _, result, _ = self.run_owned()
        self.assertEqual(result.reason, 'review_evidence_changed')
        self.assertIsNone(self.store.get(result.inspection.run_id)['operation_reviews'][0]['decision'])

    def test_cancel_while_reviewing_refuses_late_approval(self):
        with self.owner.claim(self.case.intent) as attempt:
            runtime = DurableJobRuntime(self.store, attempt.attempt_id, JobRuntimeLimits())
            def cancel(preview):
                self.store.request_job_cancel(attempt.job_id)
                return preview.approval.approve_phrase
            self.decide = cancel
            result, _ = self.case.drive(attempt, runtime)
            self.assertEqual((result.status, result.reason), ('cancelled', 'operator_cancelled'))
            saved = self.store.get(result.inspection.run_id)
            self.assertEqual(saved['operation_reviews'][0]['status'], 'pending')
            self.assertEqual(saved['schedule']['steps'][-1]['state'], 'cancelled')

    def test_expired_approval_request_cannot_be_accepted(self):
        def expire(preview):
            self.controller._review_adapter.approvals._clock = lambda: preview.approval.request.expires_at
            return preview.approval.approve_phrase
        self.decide = expire
        _, _, result, _ = self.run_owned()
        self.assertEqual(result.reason, 'review_confirmation_refused')
        self.assertEqual(result.inspection.operation_completions, ())

    def test_original_job_deadline_applies_during_human_review(self):
        now = [1000]
        with self.owner.claim(self.case.intent) as attempt, patch.object(self.store, '_runtime_now', side_effect=lambda: now[0]):
            runtime = DurableJobRuntime(self.store, attempt.attempt_id, JobRuntimeLimits(seconds=10))
            def expire(preview):
                now[0] = 1010
                return preview.approval.approve_phrase
            self.decide = expire
            result, _ = self.case.drive(attempt, runtime)
            self.assertEqual((result.status, result.reason), ('budget_exhausted', 'job_deadline_exhausted'))
            self.assertEqual(self.store.get(result.inspection.run_id)['operation_reviews'][0]['status'], 'pending')

    def test_decision_and_verified_event_are_one_atomic_commit(self):
        original = self.store._schedule_append
        def fail(db, run_id, state, step_id, status, **options):
            original(db, run_id, state, step_id, status, **options)
            if step_id == 'S3' and status == 'verified':
                raise InspectionCheckpointError('synthetic decision commit failure')
        with patch.object(self.store, '_schedule_append', side_effect=fail):
            _, _, result, _ = self.run_owned()
        self.assertEqual(result.reason, 'checkpoint_unavailable')
        saved = self.store.get(result.inspection.run_id)
        self.assertEqual(saved['operation_reviews'][0]['status'], 'pending')
        self.assertEqual(saved['schedule']['steps'][-1]['state'], 'running')

    def test_history_corruption_is_refused(self):
        _, _, result, _ = self.run_owned()
        with closing(sqlite3.connect(self.case.path)) as db, db:
            db.execute("UPDATE inspection_operation_reviews SET decision_json = '{}' ")
        with self.assertRaisesRegex(InspectionCheckpointError, 'damaged'):
            self.store.get(result.inspection.run_id)

    def test_pending_review_history_blocks_lossy_downgrade(self):
        first = self.interrupted_review()
        before = self.case.path.read_bytes()
        with self.assertRaisesRegex(InspectionCheckpointError, 'report-review history'):
            self.store.migrate(12)
        self.assertEqual(self.case.path.read_bytes(), before)

    def test_explicit_report_review_still_requires_operator_in_both_approval_modes(self):
        for mode in (True, False):
            with self.subTest(mode=mode):
                self.case.policy = AutonomyPolicy(policy_from_config({'assistant': {'require_approval': mode}}))
                before = len(self.previews)
                _, _, result, _ = self.run_owned()
                self.assertEqual(result.status, 'completed')
                self.assertEqual(len(self.previews), before + 1)


if __name__ == '__main__':
    unittest.main()
