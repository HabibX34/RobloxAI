# ============================================================================
# ROBLOXAI | REHEARSAL HTTP BOUNDARY TESTS
# File: server/tests/test_v2_exchange_rehearsal_http.py
# Purpose: Verify framing, auth, serialization and commit-before-send behavior.
# Notes: Ephemeral loopback listeners and synthetic fixture exchanges only.
# ============================================================================

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import http.client
import json
from pathlib import Path
import socket
import tempfile
import time
import unittest
from unittest.mock import patch
from uuid import uuid4

from lab_checks.v2_exchange_rehearsal import (
    CONTEXT, PROTOCOL, ExchangeJournal, ExchangeRehearsalError, RehearsalExchange,
)
from lab_checks.v2_exchange_rehearsal_transport import RehearsalServer
from offline_checks import v2_live_protocol_design as design
from tests.test_v2_exchange_rehearsal import frame


class RehearsalHttpTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.journal = ExchangeJournal(self.root)
        self.addCleanup(self.journal.close)
        self.exchange = RehearsalExchange(enabled=True, journal=self.journal)
        self.server = RehearsalServer(self.exchange).start()
        self.addCleanup(self.server.close)
        self.token, self.challenge = self.exchange.local_pairing_material()

    def request(self, route, data, secret, *, pairing=False):
        raw = design.canonical(data).encode('utf-8')
        header = 'X-RobloxAI-Token' if pairing else 'X-RobloxAI-Session'
        headers = [('Host', f'127.0.0.1:{self.server.port}'), ('Content-Type', 'application/json'),
                   ('Content-Length', str(len(raw))), (header, secret)]
        with self.complete_frame(route, headers, raw) as response:
            return response.status, json.loads(response.read()), response.getheader('X-RobloxAI-Session')

    def complete_frame(self, route, headers, raw, *, method='POST'):
        from contextlib import contextmanager

        @contextmanager
        def response_to_frame():
            # A strict server may reject a route/header before reading the
            # body. Send both together so Windows cannot reset a later body
            # write instead of returning the response being asserted.
            head = (f'{method} {route} HTTP/1.1\r\n' + ''.join(f'{k}: {v}\r\n' for k,v in headers)
                    + 'Connection: close\r\n\r\n').encode('ascii')
            with closing(socket.create_connection(('127.0.0.1', self.server.port), timeout=3)) as connection:
                connection.sendall(head + raw)
                with http.client.HTTPResponse(connection) as response:
                    response.begin()
                    yield response
        return response_to_frame()

    def pair(self):
        status, response, session = self.request('/rehearsal/pair', {
            'protocol': PROTOCOL, 'kind': 'hello', 'plugin_nonce': str(uuid4()),
            'pair_challenge': self.challenge,
        }, self.token, pairing=True)
        self.assertEqual(status, 200)
        self.assertIsNotNone(session)
        return {key: response[key] for key in CONTEXT}, session

    def offer(self, context, session):
        status, response, _ = self.request('/rehearsal/poll', frame(context, 'poll', 1), session)
        self.assertEqual(status, 200)
        return json.loads(response['proposal_json'])

    def last_state(self):
        row = self.journal._database.execute('SELECT payload FROM events ORDER BY position DESC LIMIT 1').fetchone()
        return json.loads(row[0])['state'] if row else 'empty'

    def test_real_http_offer_receipt_result_and_disconnect_are_durable(self):
        context, session = self.pair()
        offer = self.offer(context, session)
        self.assertEqual(self.last_state(), 'offer_intent')
        status, ack, _ = self.request('/rehearsal/receipt', frame(context, 'receipt', 2, offer), session)
        self.assertEqual((status, ack['acknowledged_kind'], self.last_state()), (200, 'receipt', 'receipt_recorded'))
        status, ack, _ = self.request('/rehearsal/result', frame(context, 'result', 3, offer,
            outcome='unknown', observed_sha256=None), session)
        self.assertEqual((status, ack['acknowledged_kind'], self.last_state()), (200, 'result', 'result_reported'))
        self.assertFalse(ack['commands_enabled'])
        self.assertTrue(ack['simulation_only'])
        self.request('/rehearsal/disconnect', frame(context, 'disconnect', 4), session)
        self.assertEqual(self.last_state(), 'unknown')

    def test_failed_durable_intent_cannot_return_offer_bytes(self):
        context, session = self.pair()
        with patch.object(self.journal, 'append', side_effect=ExchangeRehearsalError('injected_commit_failure')):
            status, response, _ = self.request('/rehearsal/poll', frame(context, 'poll', 1), session)
        self.assertEqual(status, 400)
        self.assertNotIn('proposal_json', response)
        self.assertEqual(self.last_state(), 'empty')

    def test_failed_offer_response_preserves_durable_unknown(self):
        context, session = self.pair()
        handler = self.server._server.RequestHandlerClass
        original = handler.send_json
        def send_json(request, status, data, bearer=None):
            if data.get('kind') == 'offer':
                self.assertEqual(self.last_state(), 'offer_intent')
                raise OSError('injected_socket_failure')
            return original(request, status, data, bearer)
        with patch.object(handler, 'send_json', new=send_json):
            status, response, _ = self.request('/rehearsal/poll', frame(context, 'poll', 1), session)
        self.assertEqual(status, 400)
        self.assertNotIn('proposal_json', response)
        self.assertEqual(self.last_state(), 'unknown')

    def test_lost_receipt_ack_quarantines_recorded_receipt(self):
        context, session = self.pair()
        offer = self.offer(context, session)
        handler = self.server._server.RequestHandlerClass
        original = handler.send_json
        def send_json(request, status, data, bearer=None):
            if data.get('acknowledged_kind') == 'receipt':
                self.assertEqual(self.last_state(), 'receipt_recorded')
                raise OSError('injected_ack_failure')
            return original(request, status, data, bearer)
        with patch.object(handler, 'send_json', new=send_json):
            status, _, _ = self.request('/rehearsal/receipt', frame(context, 'receipt', 2, offer), session)
        self.assertEqual(status, 400)
        self.assertEqual(self.last_state(), 'unknown')

    def test_arbitrary_source_target_approval_and_lease_fields_are_refused(self):
        context, session = self.pair()
        offer = self.offer(context, session)
        for name, value in (('source', 'PRIVATE_TEST_SOURCE'), ('target', 'Workspace/Other'),
                            ('approved', True), ('lease_granted', True)):
            with self.subTest(field=name):
                status, response, _ = self.request('/rehearsal/receipt',
                    frame(context, 'receipt', 2, offer, **{name: value}), session)
                self.assertEqual(status, 400)
                self.assertNotIn(str(value), json.dumps(response))

    def test_concurrent_result_requests_share_one_sequence(self):
        context, session = self.pair()
        offer = self.offer(context, session)
        self.request('/rehearsal/receipt', frame(context, 'receipt', 2, offer), session)
        result = frame(context, 'result', 3, offer, outcome='proposed_observed',
                       observed_sha256=offer['proposed_sha256'])
        with ThreadPoolExecutor(max_workers=2) as executor:
            statuses = list(executor.map(lambda _: self.request('/rehearsal/result', result, session)[0], range(2)))
        self.assertCountEqual(statuses, [200, 400])
        self.assertEqual(self.last_state(), 'unknown')

    def test_wrong_bearer_poisoning_is_terminal_after_offer(self):
        context, session = self.pair()
        offer = self.offer(context, session)
        self.assertEqual(self.request('/rehearsal/receipt', frame(context, 'receipt', 2, offer), 'invalid')[0], 400)
        self.assertEqual(self.request('/rehearsal/receipt', frame(context, 'receipt', 2, offer), session)[0], 400)
        self.assertEqual(self.last_state(), 'unknown')

    def test_native_design_shadow_and_old_routes_have_no_alias(self):
        for route in ('/v2/pair', '/v2/poll', '/pair', '/queue', '/rehearsal/poll?x=1'):
            with self.subTest(route=route):
                self.assertEqual(self.request(route, {}, self.token, pairing=True)[0], 404)

    def test_old_protocol_literals_are_refused_by_rehearsal_pairing(self):
        for protocol in (design.PROTOCOL, 'robloxai-v2-session-prototype-1', 'robloxai-scoped-cas-lab-v2-shadow'):
            with self.subTest(protocol=protocol):
                status, body, _ = self.request('/rehearsal/pair', {
                    'protocol': protocol, 'kind': 'hello', 'plugin_nonce': str(uuid4()),
                    'pair_challenge': self.challenge,
                }, self.token, pairing=True)
                self.assertEqual(status, 400)
                self.assertEqual(body, {'error': 'rehearsal_request_refused'})

    def raw_request(self, headers, raw=b'{}', *, method='POST'):
        with self.complete_frame('/rehearsal/pair', headers, raw, method=method) as response:
            response.read()
            return response.status

    def test_framing_duplicate_headers_and_origin_are_rejected(self):
        host = ('Host', f'127.0.0.1:{self.server.port}')
        content = ('Content-Type', 'application/json')
        length = ('Content-Length', '2')
        token = ('X-RobloxAI-Token', self.token)
        cases = [
            ([host, host, content, length, token], 403),
            ([host, content, length, token, ('Origin', 'https://invalid.example')], 403),
            ([host, content, length, token, ('Referer', 'https://invalid.example')], 403),
            ([host, content, length, length, token], 400),
            ([host, content, length, token, token], 400),
            ([host, content, length, token, ('X-RobloxAI-Session', 'invalid')], 400),
            ([host, content, length, token, ('Transfer-Encoding', 'chunked')], 400),
            ([host, content, length, token, ('Content-Encoding', 'gzip')], 400),
            ([host, content, ('Content-Length', '4097'), token], 400),
            ([host, ('Content-Type', 'text/plain'), length, token], 400),
        ]
        for headers, expected in cases:
            with self.subTest(case=cases.index((headers, expected))):
                self.assertEqual(self.raw_request(headers), expected)

    def test_duplicate_json_nested_values_and_nonfinite_numbers_are_rejected(self):
        for raw in (b'{"protocol":1,"protocol":2}', b'{"nested":{}}', b'{"number":NaN}',
                    b'{"text":"\xff"}', b'[]', b'{' * 100):
            with self.subTest(raw=raw):
                headers = [('Host', f'127.0.0.1:{self.server.port}'), ('Content-Type', 'application/json'),
                           ('Content-Length', str(len(raw))), ('X-RobloxAI-Token', self.token)]
                self.assertEqual(self.raw_request(headers, raw), 400)

    def test_listener_is_only_loopback_on_an_os_assigned_port(self):
        self.assertEqual(self.server._server.server_address[0], '127.0.0.1')
        self.assertNotIn(self.server.port, (8765, 8767, 8768, 8769))
        with self.assertRaises(TypeError):
            RehearsalServer(self.exchange, port=8769)

    def test_slow_connections_keep_the_existing_four_handler_limit(self):
        sockets = []
        try:
            for _ in range(4):
                connection = socket.create_connection(('127.0.0.1', self.server.port), timeout=2)
                connection.sendall(b'POST /rehearsal/pair HTTP/1.1\r\n')
                sockets.append(connection)
            deadline = time.monotonic() + 0.75
            while self.server._server.slots._value != 0 and time.monotonic() < deadline:
                time.sleep(0.005)
            self.assertEqual(self.server._server.slots._value, 0)
            with closing(socket.create_connection(('127.0.0.1', self.server.port), timeout=2)) as extra:
                try:
                    self.assertEqual(extra.recv(1), b'')
                except ConnectionResetError:
                    pass
        finally:
            for connection in sockets:
                connection.close()


if __name__ == '__main__':
    unittest.main()
