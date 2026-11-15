# ============================================================================
# ROBLOXAI | V2 REHEARSAL HTTP TRANSPORT
# File: server/lab_checks/v2_exchange_rehearsal_transport.py
# Purpose: Exercise fixture offers and durable acknowledgements on loopback.
# Notes: OS-assigned test port only. No live Studio protocol or editor API.
# ============================================================================

from http.server import BaseHTTPRequestHandler
import json
import threading

from lab_checks.v2_exchange_rehearsal import ExchangeRehearsalError, RehearsalExchange
from app.tools.v2_session_prototype import MAX_BYTES, _BoundedServer, decode


ROUTES = {'/rehearsal/pair': 'hello', '/rehearsal/poll': 'poll',
          '/rehearsal/receipt': 'receipt', '/rehearsal/result': 'result',
          '/rehearsal/disconnect': 'disconnect'}


class RehearsalServer:
    """Explicit synthetic transport with the existing four-handler bound."""

    def __init__(self, exchange):
        if type(exchange) is not RehearsalExchange:
            raise ExchangeRehearsalError('rehearsal_exchange_required')
        owner = self

        class Handler(BaseHTTPRequestHandler):
            server_version = 'RobloxAI-Inert-Rehearsal/0.1'
            sys_version = ''

            def setup(self):
                super().setup()
                self.connection.settimeout(1)

            def log_message(self, *args):
                pass

            def send_json(self, status, data, session=None):
                self.close_connection = True
                raw = json.dumps(data, separators=(',', ':'), ensure_ascii=True).encode('ascii')
                self.send_response(status)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(raw)))
                self.send_header('Cache-Control', 'no-store')
                self.send_header('Connection', 'close')
                if session is not None:
                    self.send_header('X-RobloxAI-Session', session)
                self.end_headers()
                self.wfile.write(raw)

            def reject(self, status):
                owner.exchange.close(reason='fault')
                self.send_json(status, {'error': 'rehearsal_request_refused'})

            def do_GET(self):
                try:
                    self.reject(405)
                except Exception:
                    self.close_connection = True

            do_HEAD = do_OPTIONS = do_DELETE = do_PUT = do_PATCH = do_GET

            def do_POST(self):
                try:
                    if (self.headers.get_all('Host', []) not in ([f'127.0.0.1:{owner.port}'], [f'localhost:{owner.port}'])
                            or 'Origin' in self.headers or 'Referer' in self.headers):
                        self.reject(403)
                        return
                    if self.path not in ROUTES:
                        self.reject(404)
                        return
                    lengths = self.headers.get_all('Content-Length', [])
                    if (self.headers.get_all('Content-Type', []) != ['application/json']
                            or len(lengths) != 1 or not lengths[0].isascii() or not lengths[0].isdigit()
                            or len(lengths[0]) > 5 or not 2 <= int(lengths[0]) <= MAX_BYTES
                            or 'Transfer-Encoding' in self.headers or 'Content-Encoding' in self.headers):
                        self.reject(400)
                        return
                    pairing = ROUTES[self.path] == 'hello'
                    header = 'X-RobloxAI-Token' if pairing else 'X-RobloxAI-Session'
                    other = 'X-RobloxAI-Session' if pairing else 'X-RobloxAI-Token'
                    auth = self.headers.get_all(header, [])
                    if len(auth) != 1 or other in self.headers:
                        self.reject(400)
                        return
                    raw = self.rfile.read(int(lengths[0]))
                    if len(raw) != int(lengths[0]):
                        raise ExchangeRehearsalError('truncated_frame')
                    data = decode(raw)
                    if pairing:
                        answer, session = owner.exchange.pair(auth[0], data)
                        self.send_json(200, answer, session)
                    else:
                        answer = owner.exchange.exchange(auth[0], ROUTES[self.path], data)
                        self.send_json(200, answer)
                except Exception:
                    try:
                        self.reject(400)
                    except Exception:
                        self.close_connection = True

        self.exchange = exchange
        self._server = _BoundedServer(('127.0.0.1', 0), Handler)
        self.port = self._server.server_address[1]
        self._thread = None
        self._watchdog = None

    def start(self):
        if self._thread is not None:
            raise ExchangeRehearsalError('server_already_started')
        self._thread = threading.Thread(target=self._server.serve_forever,
                                        kwargs={'poll_interval': 0.05}, daemon=True)
        self._thread.start()
        self._watchdog = threading.Timer(20, self.exchange.close)
        self._watchdog.daemon = True
        self._watchdog.start()
        return self

    def close(self):
        if self._watchdog is not None:
            self._watchdog.cancel()
        try:
            if self._thread is not None:
                self._server.shutdown()
            self._server.server_close()
        finally:
            self.exchange.close()

    def __enter__(self):
        return self.start()

    def __exit__(self, *args):
        self.close()
