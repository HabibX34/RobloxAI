# ============================================================================
# ROBLOXAI | PENDING EXPIRY REAL HTTP TESTS
# File: server/tests/test_v2_pending_expiry.py
# Purpose: Verify a held authenticated reply survives host closure safely.
# Notes: Synthetic loopback peers test transport behavior, not Studio UI.
# ============================================================================

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import http.client
import json
import os
from pathlib import Path
import socket
import struct
import tempfile
import time
import unittest

from app.services.v2_connection_evidence import (
    ConnectionEvidenceError, ConnectionEvidenceSession, SOURCE_PINS, audit_journals, digest,
)
from app.services.v2_connection_gate_report import checked_host
from app.services.v2_pending_expiry import PendingExpirySession
from tests.test_v2_connection_evidence_http import event, post, read_pair, v2_pair


class PendingExpiryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def session(self, folder=None, *, seconds=1):
        return PendingExpirySession(folder or self.root, 'pending_expiry',
                                    read_port=0, peer_port=0, run_seconds=seconds)

    def test_second_reply_is_pending_at_expiry_and_socket_finishes_after_closed_audit(self):
        notifications = []
        with self.session() as session, ThreadPoolExecutor(max_workers=1) as executor:
            session._notify = notifications.append
            _, read, _ = read_pair(session)
            context, secret, token, challenge = v2_pair(session)
            port = session.lab.peer.port
            status, first, _ = post(port, '/v2/poll', event(context, 1), secret)
            self.assertEqual((status, first['kind'], first['seq']), (200, 'idle', 1))
            response = executor.submit(post, port, '/v2/probe', event(context, 2, 'probe'), secret)
            self.assertTrue(session._delay_started.wait(1))
            self.assertFalse(response.done())
            self.assertFalse(session.observe())
            session.lab.watchdog.join(timeout=2)
            self.assertFalse(session.lab.watchdog.is_alive())
            self.assertTrue(session.observe())
            self.assertFalse(response.done())
            receipt = checked_host(session.finish())
            before = {path.name: path.read_bytes() for path in self.root.iterdir()}
            diagnostic = session.complete_delay(receipt)
            status, late, _ = response.result(timeout=2)
            self.assertEqual((status, late['kind'], late['seq']), (200, 'idle', 2))
            self.assertTrue(session.lab.coordinator.status()['closed'])
            self.assertEqual(before, {path.name: path.read_bytes() for path in self.root.iterdir()})
            self.assertEqual(audit_journals(self.root), receipt['audit'])
            self.assertEqual(receipt['sources'], SOURCE_PINS)
            self.assertEqual(receipt['max_idle_sequence'], 2)
            self.assertTrue(receipt['restart']['refused_before_listener'])
            self.assertTrue(diagnostic['held_across_host_expiry'])
            self.assertEqual(diagnostic['socket_result'], 'write_completed')
            self.assertEqual(diagnostic['hold_milliseconds'], 1250)
            self.assertEqual(diagnostic['host_receipt_sha256'], digest(receipt))
            self.assertFalse(diagnostic['native_reply_receipt_confirmed'])
            self.assertFalse(diagnostic['can_authorize_execution'])
            self.assertFalse(diagnostic['native_gate_accepted'])
            encoded = json.dumps([receipt, diagnostic, notifications])
            for value in (secret, token, challenge, read['session_id'], *context.values()):
                self.assertNotIn(value, encoded)
            self.assertEqual(len(notifications), 1)

    def test_interrupted_capture_cancels_held_response_and_never_sends_late_idle(self):
        with self.session() as session, ThreadPoolExecutor(max_workers=1) as executor:
            read_pair(session)
            context, secret, _, _ = v2_pair(session)
            port = session.lab.peer.port
            post(port, '/v2/poll', event(context, 1), secret)
            response = executor.submit(post, port, '/v2/probe', event(context, 2, 'probe'), secret)
            self.assertTrue(session._delay_started.wait(1))
            receipt = checked_host(session.finish(interrupted=True))
            diagnostic = session.complete_delay(receipt)
            with self.assertRaises(OSError):
                response.result(timeout=2)
            self.assertEqual(diagnostic['socket_result'], 'cancelled')
            self.assertFalse(diagnostic['held_across_host_expiry'])
            self.assertEqual(receipt['end_reason'], 'operator_interrupted')

    def test_invalid_authentication_cannot_trigger_delay(self):
        with self.session() as session:
            read_pair(session)
            context, _, _, _ = v2_pair(session)
            status, _, _ = post(session.lab.peer.port, '/v2/probe', event(context, 2, 'probe'), 'invalid')
            self.assertEqual(status, 400)
            self.assertFalse(session._delay_started.is_set())
            receipt = session.finish()
            self.assertEqual(session.complete_delay(receipt)['socket_result'], 'not_triggered')

    def test_context_exit_releases_held_handler_without_waiting_for_full_delay(self):
        # This case tests cancellation during context exit, not expiry.
        # Allow setup the real supported window so fsync/HTTP scheduling
        # cannot expire authority before the handler reaches the barrier.
        # Keeping the original <1s cleanup assertion against a 20.25s hold
        # makes the cancellation requirement stronger and independent of
        # how long pairing/setup took on a busy Windows runner.
        session = self.session(seconds=20)
        with ThreadPoolExecutor(max_workers=1) as executor:
            with session:
                self.assertEqual(read_pair(session)[0], 200)
                context, secret, _, _ = v2_pair(session)
                port = session.lab.peer.port
                self.assertEqual(post(port, '/v2/poll', event(context, 1), secret)[0], 200)
                response = executor.submit(post, port, '/v2/probe', event(context, 2, 'probe'), secret)
                self.assertTrue(session._delay_started.wait(3))
                self.assertFalse(session.lab.finished())
                self.assertFalse(response.done())
                started = time.monotonic()
            self.assertLess(time.monotonic() - started, 1)
            self.assertTrue(session._delay_done.is_set())
            with self.assertRaises(OSError):
                response.result(timeout=2)
        self.assertEqual(session._socket_result, 'cancelled')

    def test_regular_sessions_do_not_inherit_delay_handler(self):
        other = self.root / 'other'
        other.mkdir()
        with self.session() as delayed, ConnectionEvidenceSession(
                other, 'v2_disconnect', read_port=0, peer_port=0) as normal:
            read_pair(delayed)
            v2_pair(delayed)
            read_pair(normal)
            context, secret, _, _ = v2_pair(normal)
            for sequence in (1, 2, 3):
                self.assertEqual(post(normal.lab.peer.port, '/v2/poll', event(context, sequence), secret)[0], 200)
            self.assertFalse(delayed._delay_started.is_set())

    def test_client_socket_reset_is_reported_without_claiming_native_delivery(self):
        with self.session() as session:
            read_pair(session)
            context, secret, _, _ = v2_pair(session)
            port = session.lab.peer.port
            post(port, '/v2/poll', event(context, 1), secret)
            with closing(http.client.HTTPConnection('127.0.0.1', port, timeout=3)) as connection:
                connection.request('POST', '/v2/probe', json.dumps(event(context, 2, 'probe')),
                                   {'Content-Type': 'application/json', 'X-RobloxAI-Session': secret})
                self.assertTrue(session._delay_started.wait(1))
                # Reset the accepted connection while its reply is still held.
                linger_format = 'HH' if os.name == 'nt' else 'ii'
                connection.sock.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack(linger_format, 1, 0))
            session.lab.watchdog.join(timeout=2)
            receipt = session.finish()
            diagnostic = session.complete_delay(receipt)
            self.assertEqual(diagnostic['socket_result'], 'socket_closed')
            self.assertTrue(diagnostic['held_across_host_expiry'])
            self.assertFalse(diagnostic['native_reply_receipt_confirmed'])

    def test_wrong_scenario_refuses_before_files_or_listeners(self):
        with self.assertRaises(ConnectionEvidenceError):
            PendingExpirySession(self.root, 'idle_timeout')
        self.assertEqual(list(self.root.iterdir()), [])

    def test_diagnostic_requires_its_own_finished_receipt(self):
        with self.session() as session:
            with self.assertRaises(ConnectionEvidenceError):
                session.complete_delay({})

    def test_production_hold_exceeds_the_twenty_second_native_window(self):
        session = PendingExpirySession(self.root, 'pending_expiry')
        self.assertEqual(session._hold_seconds, 20.25)
        self.assertEqual(list(self.root.iterdir()), [])


if __name__ == '__main__':
    unittest.main()
