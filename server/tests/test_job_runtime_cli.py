# ============================================================================
# ROBLOXAI | CUMULATIVE JOB CLI RECOVERY TEST
# File: server/tests/test_job_runtime_cli.py
# Purpose: Drive two real CLI processes with fresh synthetic read-only peers.
# ============================================================================

import hashlib
import http.client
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


SERVER = Path(__file__).resolve().parents[1]


def _post(port, token, route, value, nonce=None):
    connection = http.client.HTTPConnection('127.0.0.1', port, timeout=3)
    try:
        headers = {'Content-Type': 'application/json', 'X-RobloxAI-Token': token}
        if nonce:
            headers['X-RobloxAI-Nonce'] = nonce
        connection.request('POST', route, body=json.dumps(value), headers=headers)
        response = connection.getresponse()
        if response.status != 200:
            raise AssertionError('Synthetic CLI peer request was rejected')
        return json.loads(response.read())
    finally:
        connection.close()


class RuntimeCLITests(unittest.TestCase):
    extra_args = ()

    def check_additional_run_history(self, run, first_run):
        """Optional assertions for adapters reusing this real CLI scenario."""

    def test_two_cli_attempts_preserve_cumulative_budget_and_lineage(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'cli-runtime.sqlite3'
            command = [sys.executable, '-u', 'try_grounded_inspection_run.py', '--project', 'Runtime CLI test',
                       '--root', 'ServerScriptService', '--discover-module', '--checkpoint-db', str(path),
                       '--port', '0', '--cumulative-job-budget']
            command.extend(self.extra_args)
            store = InspectionCheckpointStore(path)

            def drive(options, pause=False):
                with subprocess.Popen(command + options, cwd=SERVER, text=True, stdin=subprocess.PIPE,
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE) as child:
                    # Bound initial reads so a setup regression cannot hang
                    # the suite. Credentials stay inside this local function.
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
                            self.fail('CLI did not reach its read-only pairing boundary')
                        reader.join(timeout=1)
                        self.assertTrue(lines[0].startswith('Inspection job ID:'))
                        job_id = lines[0].strip().split(': ', 1)[1]
                        port = int(lines[2].strip().rsplit(':', 1)[1])
                        token = lines[3].strip().split(': ', 1)[1]
                        session = _post(port, token, '/v1/connect', {
                            'type': 'hello', 'versions': [1], 'plugin_version': 'runtime-cli-test',
                            'capabilities': ['studio.inspect_hierarchy', 'studio.read_script'],
                        }, str(uuid4()))
                        child.stdin.write('\n')
                        child.stdin.flush()
                        sequence = 0
                        operations = []
                        expected = 1 if pause else 2
                        deadline = time.monotonic() + 6
                        while len(operations) < expected and time.monotonic() < deadline:
                            sequence += 1
                            request = _post(port, token, '/v1/poll', {
                                'type': 'poll', 'session_id': session['session_id'], 'sequence': sequence})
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
                                source = 'return "public CLI runtime fixture"'
                                data = {'target': request['target'], 'class_name': 'ModuleScript', 'source': source,
                                        'sha256': hashlib.sha256(source.encode()).hexdigest()}
                            sequence += 1
                            _post(port, token, '/v1/result', {
                                'type': 'result', 'session_id': session['session_id'], 'sequence': sequence,
                                'response': {'type': 'response', 'version': 1, 'request_id': request['request_id'],
                                             'operation': request['operation'], 'status': 'ok', 'error': None, 'result': data}})
                        self.assertEqual(len(operations), expected)
                        if pause:
                            while time.monotonic() < deadline:
                                attempt = store.get_job(job_id)['attempts'][-1]
                                if attempt['run_id'] and len(store.get(attempt['run_id'])['historical_steps']) == 1:
                                    break
                                time.sleep(0.005)
                            else:
                                self.fail('CLI did not persist S1')
                        # EOF at the saved pause exercises the same durable
                        # interruption path without platform-specific signals.
                        output, errors = child.communicate(timeout=5)
                        self.assertEqual(errors, '')
                        self.assertEqual(child.returncode, 130 if pause else 0)
                        if pause:
                            self.assertIn('Inspection stopped by operator', output)
                            return job_id, None
                        result = json.loads(output[output.index('{'):])
                        self.assertNotIn(token, json.dumps(result))
                        return job_id, result
                    finally:
                        if child.poll() is None:
                            child.kill()
                            child.wait(timeout=5)
                        reader.join(timeout=2)

            job_id, _ = drive(['--durable-job', '--pause-after-s1'], pause=True)
            self.assertEqual(store.get_job(job_id)['runtime']['actions_reserved'], 1)
            same_job, result = drive(['--resume-job', job_id])
            self.assertEqual(same_job, job_id)
            self.assertEqual(result['inspection_status'], 'completed')
            self.assertEqual(result['actions_reserved'], 2)
            self.assertEqual(result['job_runtime']['actions_reserved'], 3)
            self.assertEqual(result['job_runtime']['model_calls'], 0)
            saved = json.loads(subprocess.check_output([
                sys.executable, 'try_read_only_executor.py', '--checkpoint-db', str(path), '--show-job', job_id,
            ], cwd=SERVER, text=True, timeout=5))
            self.assertEqual([a['status'] for a in saved['attempts']], ['interrupted', 'completed'])
            self.assertEqual(saved['runtime']['phase'], 'completed')
            self.assertEqual(saved['runtime']['actions_reserved'], 3)
            run = store.get(saved['attempts'][-1]['run_id'])
            self.assertEqual(run['discovery_checkpoint']['refreshed_from_run_id'], saved['attempts'][0]['run_id'])
            self.assertEqual([s['step_id'] for s in run['historical_steps']], ['S1', 'S2'])
            self.check_additional_run_history(run, store.get(saved['attempts'][0]['run_id']))


if __name__ == '__main__':
    unittest.main()
