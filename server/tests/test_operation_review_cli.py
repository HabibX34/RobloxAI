# ============================================================================
# ROBLOXAI | DURABLE REPORT REVIEW CLI RECOVERY TEST
# File: server/tests/test_operation_review_cli.py
# Purpose: Verify fresh review after EOF and crash during decision commit.
# ============================================================================

import hashlib
import json
from pathlib import Path
from queue import Empty, Queue
import subprocess
import sys
import tempfile
from threading import Thread
import time
import unittest
from uuid import uuid4

from app.storage.inspection_checkpoint_store import InspectionCheckpointStore
from tests.test_job_runtime_cli import _post


SERVER = Path(__file__).resolve().parents[1]
CRASH = '''
import os
from app.storage.inspection_checkpoint_store import InspectionCheckpointStore
from try_grounded_inspection_run import main
original = InspectionCheckpointStore._schedule_append
def crash(db, run_id, state, step_id, status, **options):
    original(db, run_id, state, step_id, status, **options)
    if step_id == 'S3' and status == 'verified':
        os._exit(23)
InspectionCheckpointStore._schedule_append = staticmethod(crash)
raise SystemExit(main())
'''


class OperationReviewCLITests(unittest.TestCase):
    def test_pending_review_reissued_after_eof_and_atomic_commit_crash(self):
        for crash in (False, True):
            with self.subTest(crash=crash), tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / 'review.sqlite3'
                command = [sys.executable, '-u', 'try_grounded_inspection_run.py', '--project', 'Review CLI fixture',
                    '--root', 'ServerScriptService', '--discover-module', '--checkpoint-db', str(path), '--port', '0',
                    '--cumulative-job-budget', '--durable-step-state', '--review-inspection']
                store = InspectionCheckpointStore(path)

                def drive(options, *, approve, fail_commit=False):
                    cmd = [sys.executable, '-u', '-c', CRASH, *command[3:], *options] if fail_commit else command + options
                    with subprocess.Popen(cmd, cwd=SERVER, text=True, stdin=subprocess.PIPE,
                                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as child:
                        initial = Queue()
                        def read_initial():
                            for _ in range(4):
                                initial.put(child.stdout.readline())
                        reader = Thread(target=read_initial, daemon=True)
                        reader.start()
                        try:
                            try:
                                lines = [initial.get(timeout=5) for _ in range(4)]
                            except Empty:
                                self.fail('Review CLI did not reach pairing')
                            reader.join(timeout=1)
                            self.assertTrue(lines[0].startswith('Inspection job ID:'))
                            job = lines[0].strip().split(': ', 1)[1]
                            port = int(lines[2].strip().rsplit(':', 1)[1])
                            token = lines[3].strip().split(': ', 1)[1]
                            session = _post(port, token, '/v1/connect', {'type': 'hello', 'versions': [1],
                                'plugin_version': 'review-cli-test',
                                'capabilities': ['studio.inspect_hierarchy', 'studio.read_script']}, str(uuid4()))
                            child.stdin.write('\n')
                            child.stdin.flush()
                            sequence = 0
                            operations = []
                            deadline = time.monotonic() + 8
                            while len(operations) < 2 and time.monotonic() < deadline:
                                sequence += 1
                                request = _post(port, token, '/v1/poll', {'type': 'poll',
                                    'session_id': session['session_id'], 'sequence': sequence})
                                if request['type'] == 'idle':
                                    time.sleep(0.005)
                                    continue
                                operations.append(request['operation'])
                                if request['operation'] == 'studio.inspect_hierarchy':
                                    root = request['target']
                                    data = {'root': root, 'truncated': False, 'nodes': [
                                        {'path': root, 'class_name': 'ServerScriptService', 'child_count': 1},
                                        {'path': [*root, 'Checkpoint'], 'class_name': 'ModuleScript', 'child_count': 0}]}
                                else:
                                    source = 'return "public operation review fixture"'
                                    data = {'target': request['target'], 'class_name': 'ModuleScript',
                                            'source': source, 'sha256': hashlib.sha256(source.encode()).hexdigest()}
                                sequence += 1
                                _post(port, token, '/v1/result', {'type': 'result', 'session_id': session['session_id'],
                                    'sequence': sequence, 'response': {'type': 'response', 'version': 1,
                                        'request_id': request['request_id'], 'operation': request['operation'],
                                        'status': 'ok', 'error': None, 'result': data}})
                            self.assertEqual(operations, ['studio.inspect_hierarchy', 'studio.read_script'])
                            while time.monotonic() < deadline:
                                attempt = store.get_job(job)['attempts'][-1]
                                reviews = attempt.get('operation_reviews', [])
                                if reviews:
                                    pending = reviews[0]
                                    break
                                time.sleep(0.005)
                            else:
                                self.fail('Pending review did not commit before the console decision')
                            self.assertEqual(pending['status'], 'pending')
                            if approve:
                                child.stdin.write('APPROVE ' + pending['request']['request_id'] + '\n')
                                child.stdin.flush()
                            output, errors = child.communicate(timeout=5)
                            self.assertEqual(errors, '')
                            expected = 23 if fail_commit else 0 if approve else 130
                            self.assertEqual(child.returncode, expected)
                            self.assertNotIn(token, output)
                            if not approve or fail_commit:
                                return job, pending, None
                            return job, pending, json.loads(output[output.index('{'):])
                        finally:
                            if child.poll() is None:
                                child.kill()
                                child.wait(timeout=5)
                            reader.join(timeout=2)

                job_id, original_pending, _ = drive(['--durable-job'], approve=crash, fail_commit=crash)
                # On crash, the resume CLI acquires ownership and recovers the
                # hot SQLite journal before these later read-only queries.
                same, new_pending, result = drive(['--resume-job', job_id], approve=True)
                self.assertEqual(same, job_id)
                self.assertEqual(result['inspection_status'], 'completed')
                self.assertEqual(result['completed_steps'], ['S1', 'S2', 'S3'])
                self.assertEqual(result['reviewed_steps'], ['S3'])
                self.assertEqual(result['actions_reserved'], 2)
                self.assertEqual(result['job_runtime']['actions_reserved'], 4)
                self.assertEqual(result['model_calls'], 0)
                self.assertNotEqual(original_pending['request']['request_id'], new_pending['request']['request_id'])
                history = json.loads(subprocess.check_output([sys.executable, 'try_read_only_executor.py',
                    '--checkpoint-db', str(path), '--show-job', job_id], cwd=SERVER, text=True, timeout=5))
                self.assertEqual([a['status'] for a in history['attempts']], ['interrupted', 'completed'])
                old = store.get(history['attempts'][0]['run_id'])
                current = store.get(history['attempts'][-1]['run_id'])
                a, b = old['operation_reviews'][0], current['operation_reviews'][0]
                self.assertEqual(a['status'], 'pending')
                self.assertEqual(b['status'], 'approved')
                self.assertEqual(b['request']['supersedes_request_id'], a['request']['request_id'])
                self.assertFalse(b['can_authorize_execution'])
                self.assertEqual([s['state'] for s in old['schedule']['steps']], ['verified', 'verified', 'running'])
                self.assertEqual([s['state'] for s in current['schedule']['steps']], ['verified'] * 3)
                self.assertEqual(current['discovery_checkpoint']['refreshed_from_run_id'], old['run_id'])


if __name__ == '__main__':
    unittest.main()
