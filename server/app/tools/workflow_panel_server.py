# ============================================================================
# ROBLOXAI | EXCLUSIVE LOOPBACK WORKFLOW PANEL TRANSPORT
# File: server/app/tools/workflow_panel_server.py
# Purpose: Strict bounded authenticated UI requests; no model/tool endpoints.
# Security: No Origin/CORS, query strings, replay or arbitrary registration.
# ============================================================================
from http.server import BaseHTTPRequestHandler
import json
from threading import BoundedSemaphore, Event, Thread

from app.services.workflow_panel import PanelError, WorkflowPanel
from app.tools.exclusive_studio_bridge import _ExclusiveHTTPServer


def decode_packet(raw):
    def unique(pairs):
        row = {}
        for k, v in pairs:
            if k in row: raise PanelError('duplicate_panel_key')
            row[k] = v
        return row
    if not 1 <= len(raw) <= 16384:
        raise PanelError('panel_body_limit')
    try:
        value = json.loads(raw.decode('utf-8', errors='strict'), object_pairs_hook=unique,
            parse_constant=lambda _: (_ for _ in ()).throw(PanelError('nonfinite_panel_value')))
        if type(value) is not dict:
            raise PanelError('panel_object_required')
        # Python versions differ in JSON nesting behavior. Bound the accepted
        # tree explicitly rather than relying on an interpreter recursion limit.
        stack, nodes = [(value, 0)], 0
        while stack:
            node, depth = stack.pop()
            nodes += 1
            if depth > 8 or nodes > 2048: raise PanelError('panel_structure_limit')
            if type(node) is dict: stack.extend((v, depth+1) for v in node.values())
            elif type(node) is list: stack.extend((v, depth+1) for v in node)
        return value
    except (ValueError, RecursionError, UnicodeError):
        raise PanelError('invalid_panel_json') from None


class _PanelHTTPServer(_ExclusiveHTTPServer):
    request_queue_size = 8

    def __init__(self, *args):
        self.slots = BoundedSemaphore(8)
        super().__init__(*args)

    def process_request(self, request, address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.slots.release()


class WorkflowPanelServer:
    def __init__(self, panel, *, port=8769):
        if type(panel) is not WorkflowPanel or type(port) is not int or not 0 <= port <= 65535:
            raise PanelError('explicit_panel_server_required')
        self.panel, self._thread, self._watch = panel, None, None
        self._stop = Event()
        owner = self

        class Handler(BaseHTTPRequestHandler):
            server_version, sys_version = 'RobloxAI-Panel/1', ''

            def setup(self):
                super().setup()
                self.connection.settimeout(2)

            def log_message(self, *_):
                pass

            def reply(self, status, value):
                raw = json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(',', ':')).encode('ascii')
                if len(raw) > 524288:
                    status, raw = 503, b'{"error":"panel_response_limit"}'
                self.close_connection = True
                self.send_response(status)
                for k, v in (('Content-Type', 'application/json'), ('Cache-Control', 'no-store'),
                             ('X-Content-Type-Options', 'nosniff'), ('Connection', 'close'),
                             ('Content-Length', str(len(raw)))):
                    self.send_header(k, v)
                self.end_headers()
                try: self.wfile.write(raw)
                except OSError: pass

            def do_POST(self):
                try:
                    if (self.headers.get_all('Host') != [f'127.0.0.1:{owner.port}']
                            or any(self.headers.get_all(k) is not None for k in
                                   ('Origin', 'Transfer-Encoding', 'Content-Encoding', 'Expect'))
                            or self.headers.get_all('Content-Type') != ['application/json']):
                        raise PanelError('panel_headers_rejected')
                    lengths = self.headers.get_all('Content-Length', [])
                    if (len(lengths) != 1 or len(lengths[0]) > 5 or not lengths[0].isascii()
                            or not lengths[0].isdigit() or not 1 <= int(lengths[0]) <= 16384):
                        raise PanelError('panel_framing_rejected')
                    route = self.path.removeprefix('/panel/')
                    if self.path != '/panel/' + route or route not in (
                            'pair', 'poll', 'request', 'review', 'stop', 'settings', 'disconnect'):
                        raise PanelError('panel_route_not_found')
                    header = 'X-RobloxAI-Panel-Token' if route == 'pair' else 'X-RobloxAI-Panel-Session'
                    credentials = self.headers.get_all(header, [])
                    if len(credentials) != 1 or not 1 <= len(credentials[0]) <= 128:
                        raise PanelError('panel_authentication_failed')
                    raw = self.rfile.read(int(lengths[0]))
                    if len(raw) != int(lengths[0]): raise PanelError('panel_incomplete_body')
                    body = decode_packet(raw)
                    result = panel.pair(body, credentials[0]) if route == 'pair' else panel.dispatch(route, body, credentials[0])
                    self.reply(200, result)
                except (PanelError, ValueError):
                    self.reply(403, {'error': 'panel_request_refused'})
                except OSError:
                    self.reply(400, {'error': 'panel_incomplete_request'})
                except Exception:
                    # Unexpected controller failure stops work before a generic
                    # source-free error. It never leaks private exception text.
                    panel.close()
                    self.reply(503, {'error': 'panel_unavailable'})

            def do_GET(self): self.reply(405, {'error': 'method_not_allowed'})
            def do_OPTIONS(self): self.reply(405, {'error': 'method_not_allowed'})

        self._httpd = _PanelHTTPServer(('127.0.0.1', port), Handler)

    @property
    def port(self): return self._httpd.server_address[1]

    def start(self):
        if self._thread is not None: raise PanelError('panel_already_started')
        def watch():
            while not self._stop.wait(.1):
                try: self.panel.check_heartbeat()
                except Exception:
                    self.panel.close()
                    return
        self._thread = Thread(target=self._httpd.serve_forever, kwargs={'poll_interval': .05}, daemon=True)
        self._watch = Thread(target=watch, daemon=True)
        self._thread.start()
        self._watch.start()

    def close(self):
        self._stop.set()
        try:
            self.panel.close()
        finally:
            if self._thread is not None: self._httpd.shutdown()
            self._httpd.server_close()
            for t in (self._thread, self._watch):
                if t is not None: t.join(timeout=3)
