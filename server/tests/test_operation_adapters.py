# ============================================================================
# ROBLOXAI | TRUSTED OPERATION ADAPTER TESTS
# File: server/tests/test_operation_adapters.py
# Purpose: Verify concrete adapters, current review evidence and compatibility.
# ============================================================================

from contextlib import closing
from dataclasses import asdict
import sqlite3
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from app.assistant.orchestrator import Orchestrator
from app.services.action_service import ActionService
from app.services.approval_service import ApprovalService
from app.services.autonomy_policy import AutonomyPolicy, policy_from_config
from app.services.grounded_inspection_run import _ModuleDiscoveryPlanner
from app.services.inspection_job import inspection_intent_fingerprint
from app.services.job_runtime import JobRuntimeLimits
from app.services.operation_adapters import OperationAdapters, ReadOperationAdapter, ReportReviewAdapter, OperationReviewError
from app.services.read_only_executor import TrustedReadOnlyExecutor
from app.storage.inspection_checkpoint_store import InspectionCheckpointStore, InspectionCheckpointError
from app.tools.studio_bridge import StudioBridge
from app.tools.studio_inspection import StudioInspector


SERVER = Path(__file__).resolve().parents[1]


class OperationAdapterTests(unittest.TestCase):
    def setUp(self):
        self.policy = AutonomyPolicy(policy_from_config({}))
        self.orchestrator = Orchestrator(_ModuleDiscoveryPlanner(True))
        self.proposal = self.orchestrator.propose('Read and review a report', project_name='Local')
        self.approvals = ApprovalService(self.orchestrator)
        self.orchestrator.attach_approval_service(self.approvals)
        self.executor = TrustedReadOnlyExecutor(ActionService(self.orchestrator), self.orchestrator,
            self.policy, StudioInspector(StudioBridge()))
        self.read = ReadOperationAdapter(self.executor)
        self.callback = lambda p: p.approval.approve_phrase
        self.review = ReportReviewAdapter(self.approvals, lambda p: self.callback(p))
        self.store = Mock()
        self.store.save_operation_review_decision.return_value = 'b' * 64
        self.budget = Mock()
        self.budget.remaining_seconds.return_value = 10

    def execute(self, subject=lambda: 'a' * 64):
        return self.review.execute(self.proposal.proposal_id, 'S3', store=self.store, run_id='run',
            budget=self.budget, subject=subject, policy_fingerprint=self.policy.policy_fingerprint)

    def test_registry_accepts_only_concrete_trusted_adapters(self):
        for fake in ({'kind': 'inspect', 'approved': True}, Mock()):
            with self.subTest(fake=type(fake)), self.assertRaises(TypeError):
                OperationAdapters(fake)
        with self.assertRaises(TypeError):
            OperationAdapters(self.read, Mock())
        registry = OperationAdapters(self.read, self.review)
        self.assertEqual(registry.supported_kinds, frozenset({'inspect', 'review'}))
        with self.assertRaises(TypeError):
            registry._adapters['implement'] = self.read

    def test_unknown_kind_never_gets_a_handler(self):
        registry = OperationAdapters(self.read, self.review)
        for kind in ('implement', 'test', 'shell', 'studio.write_script'):
            with self.subTest(kind=kind), self.assertRaisesRegex(OperationReviewError, 'unsupported_step'):
                registry.require(kind)

    def test_read_adapter_delegates_to_the_existing_executor(self):
        with patch.object(self.executor, 'execute', return_value='synthetic receipt') as dispatch:
            self.assertEqual(self.read.execute('batch', 'A1', timeout=1), 'synthetic receipt')
            dispatch.assert_called_once_with('batch', 'A1', timeout=1)
        self.assertIsNone(self.read.evidence(self.proposal.proposal_id, 'S1'))

    def test_pending_is_saved_before_ui_and_decision_uses_approval_service(self):
        def callback(preview):
            self.store.record_operation_review_request.assert_called_once()
            self.store.save_operation_review_decision.assert_not_called()
            self.assertEqual(self.approvals.get_status(preview.approval.request.request_id), 'pending')
            self.assertFalse(preview.can_authorize_execution)
            return preview.approval.approve_phrase
        self.callback = callback
        receipt = self.execute()
        self.assertEqual((receipt.kind, receipt.step_id), ('review', 'S3'))
        request = self.approvals.list_requests()[0]
        self.assertEqual(self.approvals.get_decision(request.request_id).status, 'approved')
        self.assertEqual(self.review.evidence(self.proposal.proposal_id, 'S3'), 'b' * 64)

    def test_invalid_subject_stops_before_request_or_ui(self):
        for value in (True, None, 'approved'):
            with self.subTest(value=value), self.assertRaises(OperationReviewError):
                self.execute(lambda: value)
        self.assertEqual(self.approvals.list_requests(), ())
        self.store.record_operation_review_request.assert_not_called()

    def test_subject_change_after_ui_refuses_decision(self):
        values = iter(('a' * 64, 'c' * 64))
        with self.assertRaisesRegex(OperationReviewError, 'review_evidence_changed'):
            self.execute(lambda: next(values))
        self.store.save_operation_review_decision.assert_not_called()

    def test_wrong_confirmation_and_rejection_are_distinct(self):
        self.callback = lambda _: 'approved'
        with self.assertRaisesRegex(OperationReviewError, 'review_confirmation_refused'):
            self.execute()
        self.store.save_operation_review_decision.assert_not_called()

    def test_rejection_is_saved_but_never_becomes_completion_evidence(self):
        self.callback = lambda p: p.approval.reject_phrase
        with self.assertRaisesRegex(OperationReviewError, 'operator_rejected_review'):
            self.execute()
        decision = self.store.save_operation_review_decision.call_args.args[1]
        self.assertEqual(decision.status, 'rejected')
        self.assertIsNone(self.review.evidence(self.proposal.proposal_id, 'S3'))

    def test_interruption_keeps_pending_provenance_without_decision(self):
        def interrupt(_):
            raise KeyboardInterrupt
        self.callback = interrupt
        with self.assertRaises(KeyboardInterrupt):
            self.execute()
        self.store.record_operation_review_request.assert_called_once()
        self.store.save_operation_review_decision.assert_not_called()

    def test_fresh_adapter_never_restores_an_existing_approval_as_evidence(self):
        self.execute()
        fresh = ReportReviewAdapter(self.approvals, self.callback)
        self.assertIsNone(fresh.evidence(self.proposal.proposal_id, 'S3'))
        with self.assertRaisesRegex(OperationReviewError, 'review_request_refused'):
            fresh.execute(self.proposal.proposal_id, 'S3', store=self.store, run_id='run',
                budget=self.budget, subject=lambda: 'a' * 64, policy_fingerprint=self.policy.policy_fingerprint)

    def test_discarded_proposal_invalidates_live_review_receipt(self):
        self.execute()
        self.orchestrator.discard_proposal(self.proposal.proposal_id)
        self.assertIsNone(self.review.evidence(self.proposal.proposal_id, 'S3'))

    def test_opt_in_is_bound_to_intent_without_changing_legacy_fingerprint(self):
        args = dict(goal='Read report', project_name='Local', root=('ServerScriptService',), depth=2,
            discover_module=True, model_settings=None, runtime_limits=asdict(JobRuntimeLimits()), durable_step_state=True)
        ordinary = inspection_intent_fingerprint(self.policy, **args)
        self.assertEqual(ordinary, inspection_intent_fingerprint(self.policy, **args, review_inspection=False))
        self.assertNotEqual(ordinary, inspection_intent_fingerprint(self.policy, **args, review_inspection=True))

    def test_cli_requires_explicit_supported_preset_before_listener(self):
        process = subprocess.run([sys.executable, 'try_grounded_inspection_run.py', '--project', 'Local',
            '--root', 'ServerScriptService', '--discover-module', '--review-inspection'],
            cwd=SERVER, capture_output=True, text=True, timeout=5)
        self.assertEqual(process.returncode, 2)
        self.assertIn('--review-inspection requires', process.stderr)
        self.assertNotIn('pairing token', process.stdout.lower())

    def test_empty_schema13_upgrade_and_downgrade_preserve_history(self):
        with tempfile.TemporaryDirectory() as folder:
            store = InspectionCheckpointStore(Path(folder) / 'migration.sqlite3')
            run = store.begin('proposal', 'fingerprint')
            saved = store.get(run)
            store.migrate(13)
            store.migrate(1)
            self.assertEqual(store.get(run), saved)

    def test_schema13_migration_failure_rolls_back(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'migration.sqlite3'
            store = InspectionCheckpointStore(path)
            store.begin('proposal', 'fingerprint')
            store.migrate(12)
            upgrade = store._upgrade_operation_reviews
            def fail(db):
                upgrade(db)
                raise InspectionCheckpointError('synthetic migration failure')
            with patch.object(store, '_upgrade_operation_reviews', side_effect=fail):
                with self.assertRaises(InspectionCheckpointError):
                    store.migrate(13)
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], 12)
                self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='inspection_operation_reviews'").fetchone())


if __name__ == '__main__':
    unittest.main()
