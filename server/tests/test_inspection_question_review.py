# ============================================================================
# ROBLOXAI | DURABLE OPERATOR QUESTION REVIEW TESTS
# File: server/tests/test_inspection_question_review.py
# Purpose: Test explicit answers, durable provenance, budgets and fresh reads.
# ============================================================================

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import hashlib
import http.client
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from app.services.autonomy_policy import AutonomyPolicy, policy_from_config
from app.services.grounded_inspection_run import GroundedInspectionRun
from app.services.inspection_job import InspectionJobOwner, inspection_intent_fingerprint
from app.services.inspection_question_review import read_operator_answers
from app.storage.inspection_checkpoint_store import InspectionCheckpointError, InspectionCheckpointStore
from app.tools.studio_bridge import LocalStudioBridgeServer, StudioBridge
from app.tools.studio_inspection import StudioInspector
from app.tools import studio_contract as contract


TOKEN = 'Q' * 48
ROOT = ('ServerScriptService',)
GOAL = 'Inspect one module after operator clarification'


def plan(questions=()):
    return json.dumps({
        'schema_version': 1, 'goal': GOAL, 'assumptions': [], 'open_questions': list(questions),
        'steps': [
            {'id': 'S1', 'title': 'Discover', 'description': 'Inspect selected root', 'kind': 'inspect', 'depends_on': []},
            {'id': 'S2', 'title': 'Read', 'description': 'Read an observed ModuleScript', 'kind': 'inspect', 'depends_on': ['S1']},
        ],
    })


def post(server, endpoint, data, *, nonce=None):
    headers = {'Content-Type': 'application/json', 'X-RobloxAI-Token': TOKEN}
    if nonce:
        headers['X-RobloxAI-Nonce'] = nonce
    client = http.client.HTTPConnection('127.0.0.1', server.port, timeout=3)
    try:
        client.request('POST', endpoint, body=json.dumps(data).encode(), headers=headers)
        response = client.getresponse()
        return response.status, json.loads(response.read())
    finally:
        client.close()


class QuestionReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'questions.sqlite3'
        self.owner = InspectionJobOwner(self.path)
        self.policy = AutonomyPolicy(policy_from_config({}))
        self.intent = inspection_intent_fingerprint(
            self.policy, goal=GOAL, project_name='Local', root=ROOT, depth=2,
            discover_module=False, model_settings={'model': 'synthetic'},
        )

    def controller(self, generate, *, bridge=None, total=4096):
        return GroundedInspectionRun(
            self.policy, StudioInspector(bridge or StudioBridge(pairing_token=TOKEN)),
            Mock(return_value=Mock(generate=generate)), total_output_tokens=total, output_tokens_per_call=512,
        )

    def blocked(self, *, total=4096):
        with self.owner.claim(self.intent) as attempt:
            output = self.controller(Mock(return_value=plan(('Which observed module should be read?',))), total=total).run(
                GOAL, project_name='Local', root=ROOT, checkpoint_store=self.owner.store,
                job_attempt_id=attempt.attempt_id,
            )
            self.assertEqual((output.status, output.reason), ('blocked', 'open_questions'))
            self.assertEqual(output.inspection.budget.actions_reserved, 0)
            self.owner.store.finish_job_attempt(attempt.attempt_id, 'blocked', reason=output.reason)
        return attempt, output

    def test_pending_questions_and_answers_are_durable_read_only_history(self):
        first, output = self.blocked()
        before = self.path.read_bytes()
        job = InspectionCheckpointStore(self.path).get_job(first.job_id)
        self.assertEqual(job['attempts'][0]['planning_questions'], {'Q1': 'Which observed module should be read?'})
        self.assertEqual(self.path.read_bytes(), before)
        with self.owner.claim(self.intent, answer_job=first.job_id, answers={'Q1': 'Any observed module'}, model_planned_resume=True) as reviewed:
            self.assertIsNone(reviewed.resume_source)
            self.assertEqual(reviewed.question_review.run_id, output.inspection.run_id)
        record = InspectionCheckpointStore(self.path).get_job(first.job_id)['attempts'][1]['question_review']
        self.assertEqual(record['provenance'], 'operator_answer_file')
        self.assertFalse(record['can_authorize_execution'])
        self.assertEqual(record['answers'], {'Q1': 'Any observed module'})
        with self.assertRaisesRegex(InspectionCheckpointError, 'question review history'):
            self.owner.store.migrate(7)

    def test_answers_must_exactly_cover_saved_question_ids(self):
        first, _ = self.blocked()
        for answers in ({}, {'Q2': 'x'}, {'Q1': ''}, {'Q1': False}, {'Q1': 'x'*501}, {'Q1': 'x', 'Q2': 'y'}):
            with self.subTest(answers=answers):
                with self.assertRaises(InspectionCheckpointError):
                    with self.owner.claim(self.intent, answer_job=first.job_id, answers=answers, model_planned_resume=True):
                        self.fail('Invalid answers were accepted')
                self.assertEqual(len(self.owner.store.get_job(first.job_id)['attempts']), 1)

    def test_changed_intent_and_normal_restart_refuse_question_jobs(self):
        first, _ = self.blocked()
        for options in ({'restart_job': first.job_id}, {'resume_job': first.job_id},
                        {'answer_job': first.job_id, 'answers': {'Q1': 'x'}, 'model_planned_resume': True}):
            with self.subTest(options=options), self.assertRaises(InspectionCheckpointError):
                with self.owner.claim('changed' if 'answer_job' in options else self.intent, **options):
                    self.fail('Changed intent or ordinary recovery accepted a question job')

    def test_tampered_plan_is_refused_without_new_attempt(self):
        first, _ = self.blocked()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE inspection_question_reviews SET plan_json = '{}' ")
        with self.assertRaisesRegex(InspectionCheckpointError, 'damaged'):
            with self.owner.claim(self.intent, answer_job=first.job_id, answers={'Q1': 'x'}, model_planned_resume=True):
                self.fail('Damaged plan accepted')

    def test_tampered_answer_provenance_is_refused_on_readback(self):
        first, _ = self.blocked()
        with self.owner.claim(self.intent, answer_job=first.job_id, answers={'Q1': 'Any'}, model_planned_resume=True):
            pass
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE inspection_question_answers SET answers_json = '[\"changed\"]'")
        with self.assertRaisesRegex(InspectionCheckpointError, 'provenance is damaged'):
            self.owner.store.get_job(first.job_id)

    def test_cli_requires_answer_file_before_starting_listener(self):
        server = Path(__file__).resolve().parents[1]
        result = subprocess.run([
            sys.executable, 'try_grounded_inspection_run.py', '--project', 'Local',
            '--root', 'ServerScriptService', '--goal', GOAL, '--answer-questions', str(uuid4()),
        ], cwd=server, capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 2)
        self.assertIn('--answer-questions requires --answers-file', result.stderr)
        self.assertNotIn('pairing token', result.stdout.lower())

    def test_prior_action_prevents_question_review(self):
        first, _ = self.blocked()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('UPDATE inspection_runs SET actions_reserved = 1')
        with self.assertRaisesRegex(InspectionCheckpointError, 'no prior Studio dispatch'):
            with self.owner.claim(self.intent, answer_job=first.job_id, answers={'Q1': 'x'}, model_planned_resume=True):
                self.fail('Prior dispatch accepted')

    def test_cumulative_budget_is_not_reset_by_answering(self):
        first, _ = self.blocked(total=512)
        generate = Mock(return_value=plan())
        with self.owner.claim(self.intent, answer_job=first.job_id, answers={'Q1': 'Any'}, model_planned_resume=True) as attempt:
            outcome = self.controller(generate, total=512).run(
                GOAL, project_name='Local', root=ROOT, checkpoint_store=self.owner.store,
                job_attempt_id=attempt.attempt_id, question_review=attempt.question_review,
            )
            self.assertEqual(outcome.status, 'budget_exhausted')
            self.assertEqual((outcome.model_calls, outcome.model_output_tokens_reserved), (1, 512))
            generate.assert_not_called()

    def test_failed_review_model_call_keeps_pre_dispatch_reservation(self):
        first, _ = self.blocked()
        with self.owner.claim(self.intent, answer_job=first.job_id, answers={'Q1': 'Any'}, model_planned_resume=True) as attempt:
            outcome = self.controller(Mock(side_effect=RuntimeError('synthetic unavailable'))).run(
                GOAL, project_name='Local', root=ROOT, checkpoint_store=self.owner.store,
                job_attempt_id=attempt.attempt_id, question_review=attempt.question_review,
            )
            self.assertEqual(outcome.reason, 'planning_failed')
            saved = self.owner.store.get_job(first.job_id)['attempts'][1]['question_review']
            self.assertEqual((saved['model_calls'], saved['output_tokens_reserved']), (2, 1024))
            self.owner.store.finish_job_attempt(attempt.attempt_id, 'blocked', reason=outcome.reason)
        with self.assertRaises(InspectionCheckpointError):
            with self.owner.claim(self.intent, answer_job=first.job_id, answers={'Q1': 'Any'}, model_planned_resume=True):
                self.fail('Uncertain replanning call was replayed')

    def test_new_questions_remain_blocked_and_carry_budget(self):
        first, _ = self.blocked()
        with self.owner.claim(self.intent, answer_job=first.job_id, answers={'Q1': 'Any'}, model_planned_resume=True) as second:
            result = self.controller(Mock(return_value=plan(('Which reported class is desired?',)))).run(
                GOAL, project_name='Local', root=ROOT, checkpoint_store=self.owner.store,
                job_attempt_id=second.attempt_id, question_review=second.question_review,
            )
            self.assertEqual((result.reason, result.model_calls), ('open_questions', 2))
            self.owner.store.finish_job_attempt(second.attempt_id, 'blocked', reason=result.reason)
        with self.owner.claim(self.intent, answer_job=first.job_id, answers={'Q1': 'ModuleScript'}, model_planned_resume=True) as third:
            self.assertEqual(third.question_review.model_budget.calls, 2)
            self.assertEqual(third.question_review.prior_clarifications,
                             (('Which observed module should be read?', 'Any'),))
        self.assertEqual(len(self.owner.store.get_job(first.job_id)['attempts']), 3)

    def test_interrupted_review_before_saved_plan_cannot_reset_budget(self):
        first, _ = self.blocked()
        with self.owner.claim(self.intent, answer_job=first.job_id, answers={'Q1': 'Any'}, model_planned_resume=True) as attempt:
            self.owner.store.finish_job_attempt(attempt.attempt_id, 'interrupted')
        with self.assertRaisesRegex(InspectionCheckpointError, 'cannot be replayed'):
            with self.owner.claim(self.intent, restart_job=first.job_id):
                self.fail('Review budget was reset by restart')

    def test_answer_file_rejects_duplicate_ids_and_unbounded_data(self):
        file = Path(self.temp.name) / 'answers.json'
        for raw in ('{"Q1":"a","Q1":"b"}', '["a"]', '{"Q1":false}', '{"Q1":""}', 'x'*16385, '{"bad":"x"}'):
            file.write_text(raw)
            with self.subTest(raw=raw[:40]), self.assertRaises(InspectionCheckpointError):
                read_operator_answers(str(file))
        file.write_text('{"Q1":"Any observed module"}', encoding='utf-8-sig')
        self.assertEqual(read_operator_answers(str(file)), {'Q1': 'Any observed module'})

    def test_empty_schema8_migration_and_rollback_preserve_history(self):
        store = InspectionCheckpointStore(self.path)
        run = store.begin('proposal', 'fingerprint')
        old = store.get(run)
        store.migrate(8)
        store.migrate(1)
        self.assertEqual(store.get(run), old)
        store.migrate(7)
        original = store._upgrade_questions
        def fail(db):
            original(db)
            raise InspectionCheckpointError('synthetic migration failure')
        with patch.object(store, '_upgrade_questions', side_effect=fail):
            with self.assertRaises(InspectionCheckpointError):
                store.migrate(8)
        with closing(sqlite3.connect(self.path)) as db, db:
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], 7)
            self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name = 'inspection_question_reviews'").fetchone())
        self.assertEqual(store.get(run), old)

    def test_answered_job_replans_and_uses_fresh_authenticated_reads(self):
        first, _ = self.blocked()
        calls = []
        def generate(prompt, system=None):
            calls.append(prompt)
            if len(calls) == 1:
                self.assertIn('Any observed module', prompt)
                self.assertIn('not tool authorization', prompt)
                # Operator answers must be in the current request, rather
                # than optional project reference data that can be omitted.
                request, reference = prompt.split('Project reference data', 1)
                self.assertIn('Operator follow-up', request)
                self.assertIn('Any observed module', request)
                self.assertIn('Keep any genuinely unresolved', request)
                self.assertNotIn('Any observed module', reference)
                return plan()
            return '{"candidate":1}'
        bridge = StudioBridge(pairing_token=TOKEN)
        server = LocalStudioBridgeServer(bridge, port=0)
        server.start()
        self.addCleanup(server.close)
        code, session = post(server, '/v1/connect', {
            'type': 'hello', 'versions': [1], 'capabilities': sorted(contract.READ_OPERATIONS),
            'plugin_version': 'question-test',
        }, nonce=str(uuid4()))
        self.assertEqual(code, 200)
        with self.owner.claim(self.intent, answer_job=first.job_id, answers={'Q1': 'Any observed module'}, model_planned_resume=True) as attempt:
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(
                    self.controller(generate, bridge=bridge).run, GOAL, project_name='Local', root=ROOT,
                    checkpoint_store=self.owner.store, job_attempt_id=attempt.attempt_id,
                    question_review=attempt.question_review, select_observed_modules=True,
                )
                sequence = 0
                operations = []
                deadline = time.monotonic() + 8
                while not future.done() and time.monotonic() < deadline:
                    sequence += 1
                    code, request = post(server, '/v1/poll', {'type': 'poll', 'session_id': session['session_id'], 'sequence': sequence})
                    self.assertEqual(code, 200)
                    if request['type'] == 'idle':
                        time.sleep(0.005)
                        continue
                    operations.append(request['operation'])
                    if request['operation'] == 'studio.inspect_hierarchy':
                        data = {'root': list(ROOT), 'truncated': False, 'nodes': [
                            {'path': list(ROOT), 'class_name': 'ServerScriptService', 'child_count': 1},
                            {'path': [*ROOT, 'Checkpoint'], 'class_name': 'ModuleScript', 'child_count': 0},
                        ]}
                    else:
                        source = 'return "synthetic private body"'
                        data = {'target': request['target'], 'class_name': 'ModuleScript', 'source': source,
                                'sha256': hashlib.sha256(source.encode()).hexdigest()}
                    reply = {'type': 'response', 'version': 1, 'request_id': request['request_id'],
                             'operation': request['operation'], 'status': 'ok', 'result': data, 'error': None}
                    sequence += 1
                    self.assertEqual(post(server, '/v1/result', {
                        'type': 'result', 'session_id': session['session_id'], 'sequence': sequence, 'response': reply,
                    })[0], 200)
                output = future.result(timeout=3)
            self.assertEqual(output.status, 'completed', output)
            self.assertEqual((output.model_calls, output.model_output_tokens_reserved), (3, 1536))
            self.assertEqual(operations, ['studio.inspect_hierarchy', 'studio.read_script'])
            self.owner.store.finish_job_attempt(attempt.attempt_id, 'completed')
        saved = InspectionCheckpointStore(self.path).get_job(first.job_id)
        self.assertEqual([item['status'] for item in saved['attempts']], ['blocked', 'completed'])
        self.assertFalse(saved['attempts'][1]['question_review']['can_authorize_execution'])
        self.assertNotIn(b'synthetic private body', self.path.read_bytes())
        with self.assertRaises(InspectionCheckpointError):
            with self.owner.claim(self.intent, answer_job=first.job_id, answers={'Q1': 'Any'}, model_planned_resume=True):
                self.fail('Completed job accepted another review')


if __name__ == '__main__':
    unittest.main()
