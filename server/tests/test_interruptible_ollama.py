# ============================================================================
# ROBLOXAI | INTERRUPTIBLE MODEL HTTP TESTS
# File: server/tests/test_interruptible_ollama.py
# Purpose: Exercise real owned workers, delayed HTTP replies and cleanup.
# ============================================================================

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import subprocess
import sys
from threading import Event, Thread
import time
import unittest
from unittest.mock import patch

from app.llm.interruptible_ollama import InterruptibleOllamaProvider
from app.llm.ollama_provider import OllamaProviderError
from app.services.autonomy_policy import AutonomyBudgetError


@contextmanager
def model_server(*, held=False, status=200, reply=None):
    received, release = Event(), Event()
    requests = []
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass
        def do_POST(self):
            requests.append(json.loads(self.rfile.read(int(self.headers['Content-Length']))))
            received.set()
            if held:
                release.wait(6)
            raw = reply if isinstance(reply, bytes) else json.dumps(
                reply if reply is not None else {'response': 'validated fixture reply', 'done_reason': 'stop'}).encode()
            try:
                self.send_response(status)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f'http://127.0.0.1:{server.server_port}', received, release, requests
    finally:
        release.set()
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


class InterruptibleOllamaTests(unittest.TestCase):
    def provider(self, url, **options):
        result = InterruptibleOllamaProvider(url, 'public-fixture-model', generation={'num_predict': 32},
                                            json_mode=True, **options)
        self.addCleanup(result.close)
        return result

    def assert_reaped(self, model):
        self.assertIsNotNone(model._child.poll())
        self.assertTrue(model._child.stdin.closed)
        self.assertTrue(model._child.stdout.closed)
        self.assertTrue(model.transport_report['local_worker_reaped'])
        self.assertFalse(model._io_thread.is_alive())
        self.assertFalse(model.transport_report['remote_quiescence_confirmed'])
        self.assertFalse(model.transport_report['can_authorize_execution'])

    def test_real_worker_success_keeps_input_off_command_line(self):
        with model_server() as (url, received, release, requests):
            model = self.provider(url)
            self.assertEqual(model.generate('private prompt marker', system='private system marker',
                                            check_live=lambda: 20), 'validated fixture reply')
            self.assertTrue(received.is_set())
            self.assertEqual(requests[0]['prompt'], 'private prompt marker')
            self.assertEqual(requests[0]['system'], 'private system marker')
            self.assertEqual(requests[0]['options']['num_predict'], 32)
            self.assertEqual(requests[0]['format'], 'json')
            self.assertEqual(model._child.args[1:], ['-m', 'app.llm.ollama_worker'])
            self.assertNotIn('private', json.dumps(model.transport_report))
            self.assertEqual(model.transport_report['status'], 'completed')
            self.assert_reaped(model)

    def test_provider_failure_codes_survive_without_raw_errors(self):
        cases = [(500, {'error': 'private server error'}, 'ollama_http_error'),
                 (200, b'not JSON private body', 'ollama_invalid_response'),
                 (200, {'error': 'private API detail'}, 'ollama_api_error'),
                 (200, {'response': '', 'done_reason': 'length'}, 'ollama_output_limit'),
                 (200, {'response': ' '}, 'ollama_empty_output')]
        for status, response, code in cases:
            with self.subTest(code=code), model_server(status=status, reply=response) as (url, *_):
                model = self.provider(url)
                with self.assertRaises(OllamaProviderError) as failure:
                    model.generate('fixture', check_live=lambda: 20)
                self.assertEqual(failure.exception.code.value, code)
                self.assertNotIn('private', str(failure.exception))
                self.assertEqual(model.transport_report['status'], 'failed')
                self.assert_reaped(model)

    def test_cancel_delayed_http_reaps_worker_before_remote_reply(self):
        with model_server(held=True) as (url, received, release, requests):
            model = self.provider(url)
            stop = Event()
            def control():
                if stop.is_set():
                    raise AutonomyBudgetError('fixture stop')
                return 20
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(model.generate, 'fixture', check_live=control)
                self.assertTrue(received.wait(4))
                started = time.monotonic()
                stop.set()
                with self.assertRaises(AutonomyBudgetError):
                    future.result(timeout=3)
                self.assertLess(time.monotonic() - started, 2)
                self.assertFalse(release.is_set())
            self.assertEqual(model.transport_report['status'], 'abandoned')
            self.assertEqual(len(requests), 1)
            self.assert_reaped(model)

    def test_deadline_during_http_reaps_worker(self):
        with model_server(held=True) as (url, received, release, requests):
            model = self.provider(url, timeout_seconds=0.8)
            with self.assertRaises(OllamaProviderError) as failure:
                model.generate('fixture', check_live=lambda: 20)
            self.assertEqual(failure.exception.code.value, 'ollama_timeout')
            self.assertFalse(release.is_set())
            self.assert_reaped(model)

    def test_post_reply_stop_refuses_well_formed_late_output(self):
        with model_server() as (url, received, release, requests):
            model = self.provider(url)
            def control():
                if model._child is not None and model._child.poll() is not None:
                    raise AutonomyBudgetError('stop at acceptance')
                return 20
            with self.assertRaises(AutonomyBudgetError):
                model.generate('fixture', check_live=control)
            self.assertEqual(model.transport_report['status'], 'abandoned')
            self.assert_reaped(model)

    def test_cancel_before_spawn_does_not_create_a_worker(self):
        model = self.provider('http://127.0.0.1:1')
        with patch('app.llm.interruptible_ollama.subprocess.Popen') as spawn:
            with self.assertRaises(AutonomyBudgetError):
                model.generate('fixture', check_live=lambda: (_ for _ in ()).throw(AutonomyBudgetError()))
            spawn.assert_not_called()
        self.assertEqual(model.transport_report['status'], 'not_started')

    def test_ctrl_c_cleans_up_owned_worker(self):
        with model_server(held=True) as (url, received, release, requests):
            model = self.provider(url)
            def control():
                if received.is_set():
                    raise KeyboardInterrupt
                return 20
            with self.assertRaises(KeyboardInterrupt):
                model.generate('fixture', check_live=control)
            self.assert_reaped(model)

    def test_invalid_input_and_reuse_refused(self):
        for value in (0, -1, float('nan'), float('inf'), True):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.provider('http://127.0.0.1:1', timeout_seconds=value)
        model = self.provider('http://127.0.0.1:1')
        with self.assertRaises(TypeError):
            model.generate('fixture', check_live=None)
        with self.assertRaises(ValueError):
            model.generate(' ' * 5, check_live=lambda: 1)
        with self.assertRaises(ValueError):
            model.generate('x' * (8 * 1024 * 1024), check_live=lambda: 1)
        with self.assertRaises(AutonomyBudgetError):
            model.generate('fixture', check_live=lambda: (_ for _ in ()).throw(AutonomyBudgetError()))
        with self.assertRaises(ValueError):
            model.generate('fixture', check_live=lambda: 1)

    def test_worker_rejects_malformed_envelope_without_traceback(self):
        child = subprocess.run([sys.executable, '-m', 'app.llm.ollama_worker'],
            input=b'{"private": "untrusted configuration"}', capture_output=True, timeout=5)
        self.assertEqual(child.returncode, 0)
        self.assertEqual(json.loads(child.stdout), {'failure': 'ollama_invalid_response'})
        self.assertEqual(child.stderr, b'')


if __name__ == '__main__':
    unittest.main()
