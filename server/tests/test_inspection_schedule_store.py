# ============================================================================
# ROBLOXAI | DURABLE STEP-STATE STORAGE TESTS
# File: server/tests/test_inspection_schedule_store.py
# Purpose: Verify atomic receipt/state commits, ownership and schema recovery.
# ============================================================================

from contextlib import closing, contextmanager
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

from app.services.autonomy_policy import AutonomyPolicy, AutonomyRunBudget, policy_from_config
from app.services.dependency_scheduler import DependencyScheduler
from app.services.inspection_job import InspectionJobOwner
from app.services.job_runtime import DurableJobRuntime, JobRuntimeBudgetError, JobRuntimeLimits
from app.services.read_only_executor import InspectionRunResult, ReadStepCompletion
from app.storage.inspection_checkpoint_store import InspectionCheckpointError, InspectionCheckpointStore
from tests.test_dependency_scheduler import plan


SERVER = Path(__file__).resolve().parents[1]


class ScheduleStoreTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / 'schedule.sqlite3'
        self.owner = InspectionJobOwner(self.path)
        self.store = self.owner.store
        self.policy = AutonomyPolicy(policy_from_config({}))
        self.intent = 'd' * 64

    @contextmanager
    def setup_run(self):
        with self.owner.claim(self.intent) as attempt:
            runtime = DurableJobRuntime(self.store, attempt.attempt_id, JobRuntimeLimits())
            run = self.store.begin('proposal', 'a' * 64, job_attempt_id=attempt.attempt_id)
            scheduler = DependencyScheduler(plan(('inspect', 'inspect')),
                supported_kinds=frozenset({'inspect'}), evidence=lambda _: None)
            self.store.schedule_begin(run, scheduler.definition('a' * 64))
            yield attempt, runtime, run

    def receipt(self, step):
        return ReadStepCompletion('proposal', step, 'a' * 64, sha256(step.encode()).hexdigest(),
                                  1, datetime.now(timezone.utc))

    def outcome(self, status, completions=(), stopped_at=None, reason=None):
        return InspectionRunResult('proposal', status, reason, stopped_at, tuple(completions),
                                   AutonomyRunBudget(self.policy.settings).snapshot())

    def test_start_and_verification_are_distinct_persistent_states(self):
        with self.setup_run() as (_, _, run):
            self.store.schedule_start(run, 'S1')
            before = self.store.get(run)['schedule']
            self.assertEqual(before['steps'][0]['state'], 'running')
            self.assertEqual(self.store.get(run)['historical_steps'], [])
            self.store.save_step(run, self.receipt('S1'))
            saved = self.store.get(run)['schedule']
            self.assertEqual(saved['steps'][0]['state'], 'verified')
            self.assertEqual(saved['sequence'], 2)
            self.assertFalse(saved['can_authorize_execution'])
            self.assertTrue(saved['requires_fresh_verification_on_resume'])

    def test_checkpoint_without_started_step_is_refused(self):
        with self.setup_run() as (_, _, run):
            with self.assertRaisesRegex(InspectionCheckpointError, 'matching started step'):
                self.store.save_step(run, self.receipt('S1'))
            self.assertEqual(self.store.get(run)['historical_steps'], [])

    def test_dependency_start_is_refused_before_verified_checkpoint(self):
        with self.setup_run() as (_, _, run):
            self.store.schedule_start(run, 'S1')
            with self.assertRaises(InspectionCheckpointError):
                self.store.schedule_start(run, 'S2')
            self.store.save_step(run, self.receipt('S1'))
            self.store.schedule_start(run, 'S2')
            self.assertEqual(self.store.get(run)['schedule']['steps'][1]['state'], 'running')

    def test_duplicate_start_cannot_dispatch_a_step_twice(self):
        with self.setup_run() as (_, _, run):
            self.store.schedule_start(run, 'S1')
            before = self.path.read_bytes()
            with self.assertRaises(InspectionCheckpointError):
                self.store.schedule_start(run, 'S1')
            self.assertEqual(before, self.path.read_bytes())

    def test_failure_after_event_insert_rolls_back_receipt_and_event(self):
        with self.setup_run() as (_, _, run):
            self.store.schedule_start(run, 'S1')
            before = self.path.read_bytes()
            commit = self.store._schedule_commit_verified
            def fail(*args):
                commit(*args)
                raise InspectionCheckpointError('synthetic commit failure')
            with patch.object(self.store, '_schedule_commit_verified', side_effect=fail):
                with self.assertRaises(InspectionCheckpointError):
                    self.store.save_step(run, self.receipt('S1'))
            self.assertEqual(self.path.read_bytes(), before)
            saved = self.store.get(run)
            self.assertEqual(saved['historical_steps'], [])
            self.assertEqual(saved['schedule']['sequence'], 1)

    def test_cancelled_pending_step_is_not_reported_as_started(self):
        with self.setup_run() as (attempt, _, run):
            self.store.request_job_cancel(attempt.job_id)
            with self.assertRaises(InspectionCheckpointError):
                self.store.schedule_start(run, 'S1')
            self.store.finish(run, self.outcome('cancelled', stopped_at='S1', reason='operator_cancelled'))
            step = self.store.get(run)['schedule']['steps'][0]
            self.assertEqual(step['state'], 'cancelled')
            self.assertFalse(step['started'])

    def test_expiry_before_receipt_commit_leaves_no_verified_checkpoint(self):
        with self.setup_run() as (_, runtime, run):
            self.store.schedule_start(run, 'S1')
            with patch.object(self.store, '_runtime_now', return_value=runtime.snapshot()['deadline_at']):
                with self.assertRaises(JobRuntimeBudgetError):
                    self.store.save_step(run, self.receipt('S1'))
            self.assertEqual(self.store.get(run)['historical_steps'], [])

    def test_old_owner_cannot_start_another_step(self):
        with self.setup_run() as (first, runtime, run):
            runtime.transition('interrupted')
            self.store.finish_job_attempt(first.attempt_id, 'interrupted')
        with self.owner.claim(self.intent, restart_job=first.job_id):
            with self.assertRaises(InspectionCheckpointError):
                self.store.schedule_start(run, 'S1')

    def test_completed_summary_requires_every_verified_step(self):
        with self.setup_run() as (_, _, run):
            self.store.schedule_start(run, 'S1')
            s1 = self.receipt('S1')
            self.store.save_step(run, s1)
            with self.assertRaisesRegex(InspectionCheckpointError, 'every verified step'):
                self.store.finish(run, self.outcome('completed', (s1,)))
            self.store.schedule_start(run, 'S2')
            s2 = self.receipt('S2')
            self.store.save_step(run, s2)
            self.store.finish(run, self.outcome('completed', (s1, s2)))
            with self.assertRaises(InspectionCheckpointError):
                self.store.schedule_start(run, 'S2')

    def test_tampered_event_or_deleted_verified_event_refuses_readback(self):
        with self.setup_run() as (_, _, run):
            self.store.schedule_start(run, 'S1')
            self.store.save_step(run, self.receipt('S1'))
            with closing(sqlite3.connect(self.path)) as db, db:
                db.execute('DELETE FROM inspection_schedule_events WHERE sequence = 2')
            with self.assertRaisesRegex(InspectionCheckpointError, 'damaged'):
                self.store.get(run)

    def test_tampered_definition_or_checkpoint_refuses_readback(self):
        with self.setup_run() as (_, _, run):
            self.store.schedule_start(run, 'S1')
            self.store.save_step(run, self.receipt('S1'))
            with closing(sqlite3.connect(self.path)) as db, db:
                db.execute("UPDATE inspection_steps SET manifest_fingerprint = ?", ('b' * 64,))
            with self.assertRaisesRegex(InspectionCheckpointError, 'damaged'):
                self.store.get(run)

    def test_same_plan_fingerprint_is_required(self):
        with self.owner.claim(self.intent) as attempt:
            DurableJobRuntime(self.store, attempt.attempt_id, JobRuntimeLimits())
            run = self.store.begin('proposal', 'a' * 64, job_attempt_id=attempt.attempt_id)
            scheduler = DependencyScheduler(plan(), supported_kinds=frozenset({'inspect'}), evidence=lambda _: None)
            with self.assertRaisesRegex(InspectionCheckpointError, 'current registered plan'):
                self.store.schedule_begin(run, scheduler.definition('b' * 64))

    def test_unanswered_questions_are_saved_but_cannot_start_a_step(self):
        with self.owner.claim(self.intent) as attempt:
            DurableJobRuntime(self.store, attempt.attempt_id, JobRuntimeLimits())
            run = self.store.begin('proposal', 'a' * 64, job_attempt_id=attempt.attempt_id,
                                   open_questions=('Choose a module',))
            definition = DependencyScheduler(plan(('inspect', 'inspect')),
                supported_kinds=frozenset({'inspect'}), evidence=lambda _: None).definition('a' * 64)
            self.store.schedule_begin(run, definition)
            with self.assertRaisesRegex(InspectionCheckpointError, 'Unresolved operator questions'):
                self.store.schedule_start(run, 'S1')
            self.assertEqual(self.store.get(run)['schedule']['sequence'], 0)

    def test_definition_damage_is_refused_before_new_start(self):
        with self.setup_run() as (_, _, run):
            with closing(sqlite3.connect(self.path)) as db, db:
                db.execute("UPDATE inspection_schedules SET definition_json = '{}' ")
            with self.assertRaisesRegex(InspectionCheckpointError, 'damaged'):
                self.store.schedule_start(run, 'S1')

    def test_abrupt_exit_during_atomic_verification_preserves_only_started_state(self):
        child = '''
import json, os, sys
from datetime import datetime, timezone
from app.services.inspection_job import InspectionJobOwner
from app.services.job_runtime import DurableJobRuntime, JobRuntimeLimits
from app.services.read_only_executor import ReadStepCompletion
owner = InspectionJobOwner(sys.argv[1])
with owner.claim(sys.argv[2]) as attempt:
    runtime = DurableJobRuntime(owner.store, attempt.attempt_id, JobRuntimeLimits())
    run = owner.store.begin('proposal', 'a'*64, job_attempt_id=attempt.attempt_id)
    owner.store.schedule_begin(run, {'schema':1, 'plan_fingerprint':'a'*64,
        'steps':[{'id':'S1','kind':'inspect','depends_on':[]}]})
    owner.store.schedule_start(run, 'S1')
    original = owner.store._schedule_commit_verified
    def crash(*args):
        original(*args)
        os._exit(23)
    owner.store._schedule_commit_verified = crash
    print(json.dumps([attempt.job_id, run]), flush=True)
    owner.store.save_step(run, ReadStepCompletion('proposal','S1','a'*64,'b'*64,1,datetime.now(timezone.utc)))
'''
        process = subprocess.run([sys.executable, '-c', child, str(self.path), self.intent],
                                 cwd=SERVER, capture_output=True, text=True, timeout=5)
        self.assertEqual(process.returncode, 23, process.stderr)
        job_id, old_run = json.loads(process.stdout)
        # Acquiring the next owned attempt opens rw and lets SQLite recover
        # its hot journal before a separate read-only history query.
        with self.owner.claim(self.intent, restart_job=job_id) as second:
            old = self.store.get(old_run)
            self.assertEqual(old['historical_steps'], [])
            self.assertEqual(old['schedule']['steps'][0]['state'], 'running')
            self.assertEqual(old['schedule']['sequence'], 1)
            self.assertIsNone(second.resume_source)

    def test_registration_requires_existing_owned_runtime_and_does_not_create_typo_db(self):
        with self.assertRaises(InspectionCheckpointError):
            self.store.schedule_begin(str(uuid4()), {'schema': 1, 'plan_fingerprint': 'a' * 64,
                'steps': [{'id': 'S1', 'kind': 'inspect', 'depends_on': []}]})
        self.assertFalse(self.path.exists())
        with self.owner.claim(self.intent) as attempt:
            run = self.store.begin('proposal', 'a' * 64, job_attempt_id=attempt.attempt_id)
            with self.assertRaisesRegex(InspectionCheckpointError, 'cumulative runtime'):
                self.store.schedule_begin(run, {'schema': 1, 'plan_fingerprint': 'a' * 64,
                    'steps': [{'id': 'S1', 'kind': 'inspect', 'depends_on': []}]})

    def test_migration_preserves_old_history_and_unused_schema_can_downgrade(self):
        run = self.store.begin('proposal', 'fingerprint')
        saved = self.store.get(run)
        self.store.migrate(12)
        self.store.migrate(1)
        self.assertEqual(self.store.get(run), saved)

    def test_migration_failure_rolls_back_tables_and_version(self):
        self.store.begin('proposal', 'fingerprint')
        self.store.migrate(11)
        upgrade = self.store._upgrade_schedules
        def fail(db):
            upgrade(db)
            raise InspectionCheckpointError('synthetic migration failure')
        with patch.object(self.store, '_upgrade_schedules', side_effect=fail):
            with self.assertRaises(InspectionCheckpointError):
                self.store.migrate(12)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], 11)
            self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='inspection_schedules'").fetchone())

    def test_used_step_history_refuses_lossy_downgrade(self):
        with self.setup_run():
            before = self.path.read_bytes()
            with self.assertRaisesRegex(InspectionCheckpointError, 'discard durable step-state'):
                self.store.migrate(11)
            self.assertEqual(self.path.read_bytes(), before)

    def test_cli_readback_is_source_free_and_separate_process(self):
        with self.setup_run() as (_, _, run):
            self.store.schedule_start(run, 'S1')
            self.store.save_step(run, self.receipt('S1'))
            output = subprocess.check_output([sys.executable, 'try_read_only_executor.py',
                '--checkpoint-db', str(self.path), '--show-run', run], cwd=SERVER, text=True, timeout=5)
            record = json.loads(output)['schedule']
            self.assertEqual([s['state'] for s in record['steps']], ['verified', 'pending'])
            self.assertTrue(record['historical_only'])


if __name__ == '__main__':
    unittest.main()
