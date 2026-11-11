# ============================================================================
# ROBLOXAI | PENDING EXPIRY CLI TESTS
# File: server/tests/test_v2_pending_expiry_cli.py
# Purpose: Verify opt-in flags and complete capture through the real CLI.
# Notes: Test subprocesses use short windows and ephemeral loopback ports.
# ============================================================================

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from uuid import uuid4

from app.services.v2_connection_evidence import digest
from app.services.v2_connection_gate_report import aggregate, load_json
from app.tools.studio_contract import READ_OPERATIONS
from app.tools.v2_session_prototype import CONTEXT, PROTOCOL
from tests.test_v2_connection_evidence_http import event, post
import try_v2_connection_evidence as cli


class PendingExpiryCliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.command = [sys.executable, str(Path(cli.__file__).resolve())]

    def test_delay_flag_refuses_other_modes_before_effects(self):
        for flags in ([], ['--report', str(self.root)], ['--serve', '--scenario', 'idle_timeout']):
            with self.subTest(flags=flags):
                result = subprocess.run([*self.command, *flags, '--delay-pending-reply'],
                                        cwd=self.root, capture_output=True, text=True, timeout=5)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('--serve --scenario pending_expiry', result.stderr)
                self.assertEqual(list(self.root.iterdir()), [])

    def test_default_stays_disabled_without_importing_delay_helper(self):
        bootstrap = '''
import sys
sys.path.insert(0, sys.argv[1])
import try_v2_connection_evidence as cli
assert cli.main([]) == 0
assert 'app.services.v2_pending_expiry' not in sys.modules
'''
        result = subprocess.run([sys.executable, '-c', bootstrap, str(Path(cli.__file__).parent)],
                                cwd=self.root, capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0)
        self.assertIn('DISABLED', result.stdout)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_real_cli_saves_host_receipt_then_bound_delay_diagnostic(self):
        journals = self.root / 'journals'
        evidence = self.root / 'evidence'
        journals.mkdir()
        evidence.mkdir()
        bootstrap = '''
import sys
sys.path.insert(0, sys.argv.pop(1))
from app.services import v2_pending_expiry as delay
import try_v2_connection_evidence as cli
class TestSession(delay.PendingExpirySession):
    def __init__(self, directory, scenario, **kwargs):
        super().__init__(directory, scenario, read_port=0, peer_port=0, run_seconds=1, **kwargs)
    def __enter__(self):
        result = super().__enter__()
        print('TEST_READ_PORT:' + str(self.lab.read_server.port), flush=True)
        return result
    def arm(self):
        result = super().arm()
        print('TEST_PEER_PORT:' + str(self.lab.peer.port), flush=True)
        return result
delay.PendingExpirySession = TestSession
raise SystemExit(cli.main())
'''
        command = [sys.executable, '-u', '-c', bootstrap, str(Path(cli.__file__).parent),
                   '--serve', '--scenario', 'pending_expiry', '--delay-pending-reply',
                   '--journal-dir', str(journals), '--evidence-dir', str(evidence)]
        with subprocess.Popen(command, cwd=self.root, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True) as process:
            lines = queue.Queue()
            def drain():
                for line in process.stdout:
                    lines.put(line.rstrip())
                lines.put(None)
            reader = threading.Thread(target=drain)
            reader.start()
            secrets = {}
            ports = {}
            read_paired = peer_paired = False
            late_response = None
            with ThreadPoolExecutor(max_workers=1) as executor:
                try:
                    deadline = time.monotonic() + 10
                    while time.monotonic() < deadline:
                        try:
                            line = lines.get(timeout=1)
                        except queue.Empty:
                            continue
                        if line is None:
                            break
                        for name in ('read', 'peer'):
                            marker = 'TEST_' + name.upper() + '_PORT:'
                            if marker in line:
                                ports[name] = int(line.split(marker)[1])
                        for name, marker in (
                            ('read', 'PRIVATE READ TOKEN (do not share): '),
                            ('v2', 'PRIVATE V2 TOKEN (do not share): '),
                            ('challenge', 'V2 PAIR CHALLENGE: '),
                        ):
                            if marker in line:
                                secrets[name] = line.split(marker)[1]
                        if not read_paired and 'read' in secrets and 'read' in ports:
                            status, _, _ = post(ports['read'], '/v1/connect', {
                                'type': 'hello', 'versions': [1], 'capabilities': sorted(READ_OPERATIONS),
                                'plugin_version': 'synthetic-delay-cli-test',
                            }, secrets['read'], 'X-RobloxAI-Token', str(uuid4()))
                            self.assertEqual(status, 200)
                            read_paired = True
                            process.stdin.write('ARM CONNECTION ONLY\n')
                            process.stdin.flush()
                        if not peer_paired and 'peer' in ports and all(k in secrets for k in ('v2', 'challenge')):
                            status, body, bearer = post(ports['peer'], '/v2/pair', {
                                'protocol': PROTOCOL, 'kind': 'hello', 'plugin_nonce': str(uuid4()),
                                'pair_challenge': secrets['challenge'],
                            }, secrets['v2'], 'X-RobloxAI-Token')
                            self.assertEqual(status, 200)
                            context = {key: body[key] for key in CONTEXT}
                            secrets['bearer'] = bearer
                            self.assertEqual(post(ports['peer'], '/v2/poll', event(context, 1), bearer)[0], 200)
                            late_response = executor.submit(post, ports['peer'], '/v2/probe',
                                                            event(context, 2, 'probe'), bearer)
                            peer_paired = True
                    self.assertTrue(read_paired and peer_paired)
                    self.assertEqual(process.wait(timeout=5), 0)
                    self.assertEqual(late_response.result(timeout=2)[0], 200)
                finally:
                    if process.poll() is None:
                        process.kill()
                        process.wait(timeout=5)
                    reader.join(timeout=5)
            self.assertFalse(reader.is_alive())
            self.assertEqual(process.stderr.read(), '')
        hosts = list(evidence.glob('*.host.json'))
        diagnostics = list(evidence.glob('*.pending.json'))
        self.assertEqual((len(hosts), len(diagnostics)), (1, 1))
        host = load_json(hosts[0])
        diagnostic = load_json(diagnostics[0])
        self.assertEqual(diagnostic['host_receipt_sha256'], digest(host))
        self.assertTrue(diagnostic['held_across_host_expiry'])
        self.assertEqual(diagnostic['socket_result'], 'write_completed')
        self.assertEqual(host['end_reason'], 'window_expired')
        self.assertEqual(host['summary']['state'], 'unknown')
        self.assertTrue(host['restart']['refused_before_listener'])
        for secret in secrets.values():
            self.assertNotIn(secret, json.dumps([host, diagnostic]))
        # Short synthetic windows and absent Studio declarations remain incomplete.
        report = aggregate(evidence)
        self.assertFalse(report['coverage_complete_for_manual_review'])
        self.assertFalse(report['native_gate_accepted'])


if __name__ == '__main__':
    unittest.main()
