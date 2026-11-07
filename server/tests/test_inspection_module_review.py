# ============================================================================
# ROBLOXAI | EXPLICIT MODULE QUESTION CONTINUATION TESTS
# File: server/tests/test_inspection_module_review.py
# Purpose: Verify typed operator choice, fresh evidence and durable recovery.
# ============================================================================

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, ExitStack
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import time
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from tests import test_inspection_question_review as base
from app.services.inspection_job import InspectionJobOwner
from app.storage.inspection_checkpoint_store import InspectionCheckpointError, InspectionCheckpointStore
from app.tools.studio_bridge import LocalStudioBridgeServer, StudioBridge
from app.tools import studio_contract as contract


TARGET = (*base.ROOT, 'Checkpoint')


class ModuleReviewTests(unittest.TestCase):
    def setUp(self):
        self.case = base.QuestionReviewTests()
        self.case.setUp()
        self.addCleanup(self.case.doCleanups)
        self.owner = self.case.owner
        self.intent = self.case.intent

    def claim(self, job_id):
        return self.owner.claim(self.intent, answer_job=job_id, answers={'Q1': 'Read the fixture if freshly observed'},
                                model_planned_resume=True, module_choice=TARGET)

    def drive(self, attempt, *, mode='match', pause=False):
        bridge = StudioBridge(pairing_token=base.TOKEN)
        server = LocalStudioBridgeServer(bridge, port=0)
        server.start()
        code, session = base.post(server, '/v1/connect', {
            'type': 'hello', 'versions': [1], 'plugin_version': 'typed-review-tests',
            'capabilities': sorted(contract.READ_OPERATIONS),
        }, nonce=str(uuid4()))
        self.assertEqual(code, 200)
        generate = Mock(side_effect=AssertionError('Typed continuation must not call the model'))
        controller = self.case.controller(generate, bridge=bridge)
        class Interrupted(Exception):
            pass
        def stop():
            raise Interrupted()
        operations = []
        try:
            with ExitStack() as cleanup:
                pool = cleanup.enter_context(ThreadPoolExecutor(max_workers=1))
                cleanup.callback(controller.cancel)
                future = pool.submit(
                    controller.run, base.GOAL, project_name='Local', root=base.ROOT,
                    checkpoint_store=self.owner.store, job_attempt_id=attempt.attempt_id,
                    question_review=attempt.question_review, resume_source=attempt.resume_source,
                    discovery_saved=stop if pause else None, select_observed_modules=True,
                )
                sequence = 0
                deadline = time.monotonic() + 8
                while not future.done() and time.monotonic() < deadline:
                    sequence += 1
                    code, request = base.post(server, '/v1/poll', {
                        'type': 'poll', 'session_id': session['session_id'], 'sequence': sequence,
                    })
                    self.assertEqual(code, 200)
                    if request['type'] == 'idle':
                        time.sleep(0.005)
                        continue
                    operations.append(request['operation'])
                    if request['operation'] == 'studio.inspect_hierarchy':
                        nodes = [{'path': list(base.ROOT), 'class_name': 'ServerScriptService', 'child_count': 0}]
                        if mode != 'missing':
                            nodes[0]['child_count'] = 1
                            nodes.append({'path': list(TARGET), 'class_name': 'Folder' if mode == 'class' else 'ModuleScript',
                                          'child_count': 0})
                        data = {'root': list(base.ROOT), 'nodes': nodes, 'truncated': mode == 'truncated'}
                    else:
                        self.assertEqual(request['target'], list(TARGET))
                        source = 'return "synthetic typed module"'
                        data = {'target': request['target'], 'class_name': 'Script' if mode == 'read_class' else 'ModuleScript',
                                'source': source, 'sha256': hashlib.sha256(source.encode()).hexdigest()}
                    reply = {'type': 'response', 'version': 1, 'request_id': request['request_id'],
                             'operation': request['operation'], 'status': 'ok', 'result': data, 'error': None}
                    sequence += 1
                    self.assertEqual(base.post(server, '/v1/result', {
                        'type': 'result', 'session_id': session['session_id'], 'sequence': sequence, 'response': reply,
                    })[0], 200)
                if pause:
                    with self.assertRaises(Interrupted):
                        future.result(timeout=3)
                    output = None
                else:
                    output = future.result(timeout=3)
            generate.assert_not_called()
            return output, operations
        finally:
            controller.cancel()
            server.close()

    def test_exact_module_runs_without_replanning_and_preserves_source(self):
        first, blocked = self.case.blocked()
        original = self.owner.store.get(blocked.inspection.run_id)
        with self.claim(first.job_id) as attempt:
            output, operations = self.drive(attempt)
            self.assertEqual((output.status, output.model_calls, output.model_output_tokens_reserved), ('completed', 1, 512))
            self.assertEqual(operations, ['studio.inspect_hierarchy', 'studio.read_script'])
            self.owner.store.finish_job_attempt(attempt.attempt_id, 'completed')
        job = InspectionCheckpointStore(self.case.path).get_job(first.job_id)
        choice = job['attempts'][1]['operator_module_choice']
        self.assertEqual(choice['target'], TARGET)
        self.assertEqual(choice['question_run_id'], blocked.inspection.run_id)
        self.assertFalse(choice['can_authorize_execution'])
        self.assertEqual(self.owner.store.get(blocked.inspection.run_id), original)
        self.assertNotIn(b'synthetic typed module', self.case.path.read_bytes())
        with self.assertRaisesRegex(InspectionCheckpointError, 'explicit module choice history'):
            self.owner.store.migrate(8)
        with self.assertRaises(InspectionCheckpointError):
            with self.claim(first.job_id):
                self.fail('Completed job accepted another attempt')

    def test_missing_changed_or_incomplete_hierarchy_blocks_before_script_read(self):
        for mode in ('missing', 'class', 'truncated'):
            with self.subTest(mode=mode):
                first, _ = self.case.blocked()
                with self.claim(first.job_id) as attempt:
                    output, operations = self.drive(attempt, mode=mode)
                    self.assertEqual(output.status, 'blocked')
                    self.assertEqual(operations, ['studio.inspect_hierarchy'])
                    self.assertEqual(output.model_calls, 1)

    def test_read_receipt_class_change_is_not_certified(self):
        first, _ = self.case.blocked()
        with self.claim(first.job_id) as attempt:
            output, operations = self.drive(attempt, mode='read_class')
            self.assertEqual(output.status, 'blocked')
            self.assertEqual([step.step_id for step in output.inspection.completions], ['S1'])
            self.assertEqual(len(operations), 2)

    def test_resume_after_s1_restores_the_exact_module_choice(self):
        first, _ = self.case.blocked()
        with self.claim(first.job_id) as interrupted:
            _, operations = self.drive(interrupted, pause=True)
            self.assertEqual(operations, ['studio.inspect_hierarchy'])
            self.owner.store.finish_job_attempt(interrupted.attempt_id, 'interrupted')
        with self.assertRaisesRegex(InspectionCheckpointError, 'checkpoint resume'):
            with self.owner.claim(self.intent, restart_job=first.job_id):
                self.fail('Restart discarded the typed continuation')
        with self.owner.claim(self.intent, resume_job=first.job_id, model_planned_resume=True) as attempt:
            self.assertEqual(attempt.resume_source.module_choice, TARGET)
            output, operations = self.drive(attempt)
            self.assertEqual((output.status, output.model_calls), ('completed', 1))
            self.assertEqual(operations, ['studio.inspect_hierarchy', 'studio.read_script'])
            self.owner.store.finish_job_attempt(attempt.attempt_id, 'completed')
        job = self.owner.store.get_job(first.job_id)
        self.assertEqual(job['attempts'][-1]['operator_module_choice']['target'], TARGET)

    def test_tampered_choice_and_changed_intent_are_refused(self):
        first, _ = self.case.blocked()
        with self.assertRaisesRegex(InspectionCheckpointError, 'differs'):
            with self.owner.claim('changed', answer_job=first.job_id, answers={'Q1': 'x'},
                                  model_planned_resume=True, module_choice=TARGET):
                self.fail('Changed current intent was accepted')
        with self.claim(first.job_id):
            pass
        with closing(sqlite3.connect(self.case.path)) as db, db:
            db.execute("UPDATE inspection_question_module_choices SET target_json = '[\"Workspace\",\"Other\"]'")
        with self.assertRaisesRegex(InspectionCheckpointError, 'context is damaged'):
            self.owner.store.get_job(first.job_id)
        with closing(sqlite3.connect(self.case.path)) as db, db:
            db.execute('UPDATE inspection_question_module_choices SET target_json = ?', (json.dumps(TARGET),))
            db.execute('UPDATE inspection_question_reviews SET plan_json = ?', (sqlite3.Binary(b'{}'),))
        with self.assertRaisesRegex(InspectionCheckpointError, 'context is damaged'):
            self.owner.store.get_job(first.job_id)

    def test_outside_scope_is_refused_before_any_execution(self):
        first, _ = self.case.blocked()
        with self.owner.claim(self.intent, answer_job=first.job_id, answers={'Q1': 'x'},
                              model_planned_resume=True, module_choice=('Workspace', 'Other')) as attempt:
            generate = Mock()
            with self.assertRaisesRegex(ValueError, 'outside'):
                self.case.controller(generate).run(base.GOAL, project_name='Local', root=base.ROOT,
                    checkpoint_store=self.owner.store, job_attempt_id=attempt.attempt_id,
                    question_review=attempt.question_review)
            generate.assert_not_called()

    def test_schema9_empty_downgrade_and_rollback(self):
        run_id = self.owner.store.begin('proposal', 'fingerprint')
        old = self.owner.store.get(run_id)
        for version in (9, 8, 7, 6, 5, 4, 3, 2, 1):
            self.owner.store.migrate(version)
            self.assertEqual(self.owner.store.get(run_id), old)
        self.owner.store.migrate(8)
        original = self.owner.store._upgrade_module_choices
        def fail(db):
            original(db)
            raise InspectionCheckpointError('simulated migration crash')
        with patch.object(self.owner.store, '_upgrade_module_choices', side_effect=fail):
            with self.assertRaises(InspectionCheckpointError):
                self.owner.store.migrate(9)
        with closing(sqlite3.connect(self.case.path)) as db:
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], 8)
            self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name = 'inspection_question_module_choices'").fetchone())

    def test_missing_answers_and_nonmatching_plan_cannot_use_typed_continuation(self):
        first, _ = self.case.blocked()
        with self.assertRaises(InspectionCheckpointError):
            with self.owner.claim(self.intent, answer_job=first.job_id, answers={},
                                  model_planned_resume=True, module_choice=TARGET):
                self.fail('Unanswered questions were bypassed')
        self.assertEqual(len(self.owner.store.get_job(first.job_id)['attempts']), 1)
        payload = json.loads(base.plan(('Choose a fixture',)))
        payload['steps'].append({'id': 'S3', 'title': 'Third', 'description': 'Read again',
                                 'kind': 'inspect', 'depends_on': ['S2']})
        with self.owner.claim(self.intent) as other:
            result = self.case.controller(Mock(return_value=json.dumps(payload))).run(
                base.GOAL, project_name='Local', root=base.ROOT, checkpoint_store=self.owner.store,
                job_attempt_id=other.attempt_id,
            )
            self.owner.store.finish_job_attempt(other.attempt_id, 'blocked', reason=result.reason)
        with self.assertRaisesRegex(InspectionCheckpointError, 'S1 then S2'):
            with self.claim(other.job_id):
                self.fail('An unsupported plan was compiled')

    def test_cli_refuses_outside_scope_before_database_or_listener(self):
        answer_file = self.case.path.parent / 'answers.json'
        answer_file.write_text('{"Q1":"fixture"}')
        outcome = subprocess.run([sys.executable, 'try_grounded_inspection_run.py', '--project', 'Local',
            '--root', 'ServerScriptService', '--goal', base.GOAL, '--answer-questions', str(uuid4()),
            '--answers-file', str(answer_file), '--checkpoint-db', str(self.case.path),
            '--review-module', 'Workspace/Other'], cwd=Path(__file__).resolve().parents[1],
            capture_output=True, text=True, timeout=5)
        self.assertEqual(outcome.returncode, 1)
        self.assertIn('outside', outcome.stdout)
        self.assertNotIn('pairing token', outcome.stdout.lower())
        self.assertFalse(self.case.path.exists())

    def test_cli_requires_explicit_question_review_for_typed_choice(self):
        server = Path(__file__).resolve().parents[1]
        outcome = subprocess.run([sys.executable, 'try_grounded_inspection_run.py', '--project', 'Local',
            '--root', 'ServerScriptService', '--goal', base.GOAL, '--review-module', '/'.join(TARGET)],
            cwd=server, capture_output=True, text=True, timeout=5)
        self.assertEqual(outcome.returncode, 2)
        self.assertIn('--review-module requires --answer-questions', outcome.stderr)
        self.assertNotIn('pairing token', outcome.stdout.lower())


if __name__ == '__main__':
    unittest.main()
