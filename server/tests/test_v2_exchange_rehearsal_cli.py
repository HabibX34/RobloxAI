# ============================================================================
# ROBLOXAI | EXCHANGE REHEARSAL PROCESS TESTS
# File: server/tests/test_v2_exchange_rehearsal_cli.py
# Purpose: Verify disabled defaults, closed audit and crash quarantine.
# Notes: Test workers are synthetic and are killed only after committed events.
# ============================================================================

import json
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import threading
import unittest

from lab_checks.v2_exchange_rehearsal import JOURNAL_NAME, ExchangeJournal
import try_v2_exchange_rehearsal as cli


class RehearsalCliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.command = [sys.executable, str(Path(cli.__file__).resolve())]

    def run_cli(self, *args):
        return subprocess.run([*self.command, *map(str, args)], cwd=self.root,
                              capture_output=True, text=True, timeout=8)

    def test_default_is_disabled_and_creates_no_files(self):
        result = self.run_cli()
        self.assertEqual(result.returncode, 0)
        output = json.loads(result.stdout)
        self.assertFalse(output['enabled'])
        self.assertFalse(output['listeners_started'])
        self.assertFalse(output['commands_enabled'])
        self.assertEqual(list(self.root.iterdir()), [])

    def test_setup_and_live_action_flags_refuse_before_effects(self):
        for flags in (['--self-test'], ['--journal-dir', str(self.root)], ['--serve'],
                      ['--target', 'Workspace/Other'], ['--source', 'PRIVATE_TEST_SOURCE'],
                      ['--approve'], ['--lease'], ['--port', '8769']):
            with self.subTest(flags=flags):
                result = self.run_cli(*flags)
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn('PRIVATE_TEST_SOURCE', result.stdout + result.stderr)
                self.assertEqual(list(self.root.iterdir()), [])

    def test_self_test_real_http_then_audit_and_restart_preserve_history(self):
        result = self.run_cli('--self-test', '--journal-dir', self.root)
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        self.assertTrue(output['offer_returned'])
        self.assertTrue(output['receipt_recorded'])
        self.assertTrue(output['result_recorded'])
        self.assertFalse(output['studio_connected'])
        self.assertEqual(output['audit']['state'], 'unknown')
        self.assertTrue(output['audit']['quarantined'])
        self.assertEqual(output['audit']['peer_reported_outcome'], 'proposed_observed')
        before = {path.name: path.read_bytes() for path in self.root.iterdir()}
        self.assertEqual(set(before), {JOURNAL_NAME})
        audited = self.run_cli('--audit', self.root)
        self.assertEqual(audited.returncode, 0)
        self.assertEqual(json.loads(audited.stdout), output['audit'])
        repeated = self.run_cli('--self-test', '--journal-dir', self.root)
        self.assertEqual(repeated.returncode, 1)
        self.assertNotIn('Traceback', repeated.stderr)
        self.assertEqual(before, {path.name: path.read_bytes() for path in self.root.iterdir()})

    def test_audit_requires_existing_closed_journal_and_never_creates_one(self):
        result = self.run_cli('--audit', self.root)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(list(self.root.iterdir()), [])
        with ExchangeJournal(self.root):
            result = self.run_cli('--audit', self.root)
            self.assertEqual(result.returncode, 1)

    def test_off_git_directory_requirement_prevents_repository_writes(self):
        (self.root / '.git').mkdir()
        result = self.run_cli('--self-test', '--journal-dir', self.root)
        self.assertEqual(result.returncode, 1)
        self.assertEqual([path.name for path in self.root.iterdir()], ['.git'])

    def test_killed_worker_cannot_restart_after_offer_receipt_or_result(self):
        bootstrap = '''
import sys
sys.path.insert(0, sys.argv[1])
from pathlib import Path
from uuid import uuid4
from lab_checks.v2_exchange_rehearsal import ExchangeJournal, RehearsalExchange, PROTOCOL, CONTEXT, IDENTITY
from lab_checks.v2_exchange_rehearsal_transport import RehearsalServer
from try_v2_exchange_rehearsal import post
import json
with ExchangeJournal(Path(sys.argv[2])) as journal:
    exchange = RehearsalExchange(enabled=True, journal=journal)
    with RehearsalServer(exchange) as server:
        token, challenge = exchange.local_pairing_material()
        paired, secret = post(server.port, 'pair', {'protocol':PROTOCOL, 'kind':'hello',
            'plugin_nonce':str(uuid4()), 'pair_challenge':challenge}, token, pairing=True)
        frame = {'protocol':PROTOCOL, **{key:paired[key] for key in CONTEXT}}
        offered, _ = post(server.port, 'poll', {**frame, 'kind':'poll', 'seq':1}, secret)
        proposal = json.loads(offered['proposal_json'])
        bound = {**frame, **{key:proposal[key] for key in IDENTITY}}
        if sys.argv[3] != 'offer':
            post(server.port, 'receipt', {**bound, 'kind':'receipt', 'seq':2}, secret)
        if sys.argv[3] == 'result':
            post(server.port, 'result', {**bound, 'kind':'result', 'seq':3,
                'outcome':'proposed_observed', 'observed_sha256':proposal['proposed_sha256']}, secret)
        print('COMMITTED', flush=True)
        sys.stdin.read()
'''
        for stage in ('offer', 'receipt', 'result'):
            with self.subTest(stage=stage):
                folder = self.root / stage
                folder.mkdir()
                command = [sys.executable, '-u', '-c', bootstrap, str(Path(cli.__file__).parent), str(folder), stage]
                with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      stderr=subprocess.PIPE, text=True) as worker:
                    lines = queue.Queue()
                    def read_marker():
                        lines.put(worker.stdout.readline().strip())
                    reader = threading.Thread(target=read_marker)
                    reader.start()
                    try:
                        self.assertEqual(lines.get(timeout=5), 'COMMITTED')
                    finally:
                        worker.kill()
                        worker.wait(timeout=5)
                        reader.join(timeout=2)
                    self.assertFalse(reader.is_alive())
                    self.assertEqual(worker.stderr.read(), '')
                before = {path.name: path.read_bytes() for path in folder.iterdir()}
                self.assertIn(JOURNAL_NAME, before)
                result = self.run_cli('--self-test', '--journal-dir', folder)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(before, {path.name: path.read_bytes() for path in folder.iterdir()})


if __name__ == '__main__':
    unittest.main()
