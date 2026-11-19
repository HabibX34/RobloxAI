# ============================================================================
# ROBLOXAI | ONE-SHOT TRUSTED LOCAL EDITOR CHANNEL
# File: server/app/tools/local_editor_channel.py
# Purpose: Bind a separate editor peer to the actual live read-only session.
# Security: No HTTP queue/execute route. Only trusted dispatcher offers exist.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass, field
import hmac
import json
import secrets
from threading import Event, RLock, Thread
import time
from uuid import uuid4

from app.tools.exclusive_studio_bridge import _ExclusiveHTTPServer
from app.tools.local_editor_contract import (
    CONTEXT_FIELDS, MAX_BODY_BYTES, MAX_FRAME_BYTES, PROTOCOL,
    EditorError, EditorScope, canonical, claims, decode, exact, identifier,
)
from app.tools.studio_bridge import StudioBridge


@dataclass(repr=False)
class EditorTicket:
    """Owned process object. Repr never prints source or session material."""
    transaction_id: str
    request_id: str
    _command_json: str = field(repr=False)
    deadline: float = field(repr=False)
    guard: object = field(repr=False)
    before_delivery: object = field(repr=False)
    ready: Event = field(default_factory=Event, repr=False)
    delivered: bool = False
    result: dict | None = field(default=None, repr=False)

    def __repr__(self):
        return "EditorTicket(<private one-shot operation>)"

    @property
    def command(self):
        # Public inspection gets a detached view, never the owned packet.
        return json.loads(self._command_json)


class LocalEditorChannel:
    """Host-owned identity continuity under the accepted local trust model.

    The legacy read session is checked under its own lock. The peer must
    echo the session it actually obtained from that listener. This prevents
    accidental pairing to a different Studio window, not local impersonation
    or platform attestation. A lost/changed read session revokes this channel.
    """
    def __init__(self, bridge, scope, *, enabled=False, clock=time.monotonic, pairing_token=None,
                 read_fresh_seconds=10, allow_commands=True):
        if type(bridge) is not StudioBridge or type(scope) is not EditorScope:
            raise TypeError("real_bridge_and_explicit_scope_required")
        if type(enabled) is not bool:
            raise TypeError("explicit_editor_opt_in_required")
        if type(allow_commands) is not bool:
            raise TypeError("explicit_delivery_mode_required")
        if type(read_fresh_seconds) not in (int, float) or not 1 <= read_fresh_seconds <= 30:
            raise EditorError("bounded_read_activity_window_required")
        self.enabled, self.bridge, self.scope = enabled, bridge, scope
        self._allow_commands = allow_commands
        self._read_fresh_seconds = read_fresh_seconds
        self._clock, self._lock = clock, RLock()
        self._pairing_token = pairing_token or secrets.token_urlsafe(32)
        if type(self._pairing_token) is not str or not 32 <= len(self._pairing_token) <= 128:
            raise EditorError("invalid_pairing_material")
        self._epoch = str(uuid4())
        self._context = self._secret = None
        self._sequence = 0
        self._closed = False
        self._paired_once = False
        self._offer = None
        self._instances = {}

    def __repr__(self):
        return "LocalEditorChannel(<private read binding and credentials>)"

    @property
    def pairing_token_for_local_console_only(self):
        return self._pairing_token

    @property
    def allow_commands(self):
        return self._allow_commands

    def _read_session(self):
        # Reviewed private-state dependency, isolated from the historical
        # observational adapter (which remains non-authoritative).
        with self.bridge._lock:
            if not self.bridge.connected or self.bridge._clock() - self.bridge._last_seen > self._read_fresh_seconds:
                raise EditorError("fresh_read_session_required")
            return identifier(self.bridge._session_id)

    def _current(self):
        if self._closed or self._context is None:
            raise EditorError("editor_session_unavailable")
        try:
            if self._read_session() != self._context["read_session_id"]:
                raise EditorError("read_session_changed")
        except EditorError:
            self._drop("read_session_unavailable")
            raise

    def binding(self):
        with self._lock:
            try:
                self._current()
            except EditorError:
                self._drop("read_session_unavailable")
                raise
            if not self._instances:
                raise EditorError("selected_instances_required")
            return dict(self._context)

    def bound_instance(self, target, class_name):
        with self._lock:
            self.binding()
            value = self._instances.get((tuple(target), class_name))
            if value is None:
                raise EditorError("selected_instance_required")
            return value

    def pair(self, body, token):
        exact(body, {"protocol", "plugin_nonce", "read_session_id", "place"})
        with self._lock:
            if (not self.enabled or self._closed or self._paired_once or type(token) is not str
                    or not hmac.compare_digest(token, self._pairing_token)):
                raise EditorError("pairing_refused")
            if body["protocol"] != PROTOCOL or claims(body["place"]) != self.scope.place_claims:
                raise EditorError("selected_place_mismatch")
            nonce, read_id = identifier(body["plugin_nonce"]), identifier(body["read_session_id"])
            if nonce == read_id or self._epoch in {nonce, read_id} or self._read_session() != read_id:
                raise EditorError("read_binding_mismatch")
            self._paired_once = True
            self._pairing_token = ""
            self._secret = secrets.token_urlsafe(32)
            self._context = {"host_epoch": self._epoch, "plugin_nonce": nonce, "read_session_id": read_id}
            return {"protocol": PROTOCOL, "type": "paired", "session": self._secret,
                    "context": dict(self._context), "scope": self.scope.wire()}

    def _authenticate(self, body, secret, fields):
        exact(body, {"protocol", "context", "sequence", *fields})
        if (not self.enabled or type(secret) is not str or self._secret is None
                or not hmac.compare_digest(secret, self._secret)):
            raise EditorError("authentication_failed")
        self._current()
        exact(body["context"], CONTEXT_FIELDS)
        if (body["protocol"] != PROTOCOL or body["context"] != self._context
                or type(body["sequence"]) is not int or body["sequence"] != self._sequence + 1
                or body["sequence"] > 1_000_000):
            self._drop("context_or_sequence_changed")
            raise EditorError("context_or_sequence_changed")
        self._sequence = body["sequence"]

    def select_instances(self, body, secret):
        """One-time peer observation of the already configured exact scope.

        It cannot add paths/classes or grant policy authority. The trusted
        plugin pins the actual references before reporting these nonces.
        """
        with self._lock:
            self._authenticate(body, secret, {"targets"})
            if self._instances or type(body["targets"]) is not list or len(body["targets"]) != len(self.scope.targets):
                raise EditorError("one_scope_selection_required")
            selected, nonces = {}, set(self._context.values())
            for item in body["targets"]:
                exact(item, {"path", "class_name", "instance_nonce"})
                if type(item["path"]) is not list or any(type(p) is not str for p in item["path"]):
                    raise EditorError("selected_instance_mismatch")
                key = (tuple(item["path"]), item["class_name"])
                nonce = identifier(item["instance_nonce"])
                if (key not in self.scope.targets or key in selected or nonce in nonces):
                    raise EditorError("selected_instance_mismatch")
                selected[key] = nonce
                nonces.add(nonce)
            self._instances = selected
            return {"protocol": PROTOCOL, "type": "scope_selected"}

    def offer(self, command, *, deadline, guard, before_delivery):
        """Trusted Python-only ingress; never exposed as an HTTP endpoint."""
        with self._lock:
            if not self.allow_commands:
                raise EditorError("reconciliation_session_cannot_deliver_edits")
            self._current()
            if self._offer is not None or deadline <= self._clock() or not callable(guard) or not callable(before_delivery):
                raise EditorError("editor_offer_refused")
            if command["context"] != self._context:
                raise EditorError("offer_context_changed")
            if command["instance_nonce"] != self.bound_instance(command["target"], command["class_name"]):
                raise EditorError("offer_instance_changed")
            ticket = EditorTicket(identifier(command["transaction_id"]), identifier(command["request_id"]),
                                  canonical(command), deadline, guard, before_delivery)
            self._offer = ticket
            return ticket

    def poll(self, body, secret):
        with self._lock:
            # An unauthenticated caller cannot revoke an existing session.
            self._authenticate(body, secret, set())
            ticket = self._offer
            if ticket is None or ticket.delivered or ticket.ready.is_set():
                return {"protocol": PROTOCOL, "type": "idle"}
            try:
                if self._clock() >= ticket.deadline:
                    raise EditorError("offer_expired")
                ticket.guard()
                # Conservatively spend before durable delivery marking. If
                # that write fails, the request is never retried or returned.
                ticket.delivered = True
                ticket.before_delivery()
                remaining = int((ticket.deadline - self._clock()) * 1000)
                if not 1 <= remaining <= 5000:
                    raise EditorError("offer_expired")
                packet = {**ticket.command, "protocol": PROTOCOL, "type": "replace_source", "lease_ms": remaining}
                if len(canonical(packet).encode("ascii")) > MAX_FRAME_BYTES:
                    raise EditorError("command_frame_limit")
                return packet
            except Exception:
                ticket.result = {"outcome": "unknown" if ticket.delivered else "not_delivered", "code": "delivery_guard_failed"}
                ticket.ready.set()
                return {"protocol": PROTOCOL, "type": "idle"}

    def report(self, body, secret):
        with self._lock:
            self._authenticate(body, secret, {"request_id", "transaction_id", "outcome", "code"})
            ticket = self._offer
            if (ticket is None or not ticket.delivered or ticket.ready.is_set()
                    or body["request_id"] != ticket.request_id or body["transaction_id"] != ticket.transaction_id):
                raise EditorError("unowned_or_duplicate_result")
            if body["outcome"] not in {"applied", "conflict", "denied", "unknown"} or body["code"] not in {
                "source_updated", "source_conflict", "scope_changed", "session_stopped",
                "lease_expired", "callback_limit", "editor_error", "postcheck_failed", "invalid_command",
            }:
                raise EditorError("invalid_result")
            # The peer result is only a claim. Dispatcher verifies a new read.
            ticket.result = ({"outcome": "unknown", "code": "late_result"}
                             if self._clock() >= ticket.deadline else
                             {"outcome": body["outcome"], "code": body["code"]})
            ticket.ready.set()
            return {"protocol": PROTOCOL, "type": "result_recorded"}

    def _drop(self, code):
        ticket = self._offer
        if ticket is not None and not ticket.ready.is_set():
            ticket.result = {"outcome": "unknown" if ticket.delivered else "not_delivered", "code": code}
            ticket.ready.set()
        self._closed = True
        self._secret = None
        self._pairing_token = ""

    def disconnect(self, body, secret):
        with self._lock:
            self._authenticate(body, secret, set())
            self._drop("peer_disconnected")
            return {"protocol": PROTOCOL, "type": "disconnected"}

    def finish(self, ticket):
        with self._lock:
            if ticket is not self._offer:
                raise EditorError("unowned_ticket")
            self._offer = None

    def close(self):
        with self._lock:
            self._drop("host_stopped")


class LocalEditorServer:
    """Separate loopback listener. No endpoint creates offers or permissions."""
    def __init__(self, channel, *, port=8767):
        from http.server import BaseHTTPRequestHandler
        if type(channel) is not LocalEditorChannel or not channel.enabled:
            raise EditorError("trusted_local_editor_opt_in_required")
        if type(port) is not int or not 0 <= port <= 65535:
            raise EditorError("invalid_editor_port")
        self.channel, self._thread = channel, None
        owner = self

        class Handler(BaseHTTPRequestHandler):
            server_version = "RobloxAI-LocalEditor/1"
            sys_version = ""

            def log_message(self, *_):
                pass  # No credentials, source, query strings or paths in logs.

            def reply(self, status, body):
                raw = canonical(body).encode("ascii")
                self.close_connection = True
                self.send_response(status)
                for key, value in (("Content-Type", "application/json"), ("Cache-Control", "no-store"),
                                   ("X-Content-Type-Options", "nosniff"), ("Connection", "close"),
                                   ("Content-Length", str(len(raw)))):
                    self.send_header(key, value)
                self.end_headers()
                try:
                    self.wfile.write(raw)
                except OSError:
                    pass  # Durable delivery remains unresolved; never replay.

            def headers_valid(self):
                return (self.headers.get_all("Host") in [[f"127.0.0.1:{owner.port}"], [f"localhost:{owner.port}"]]
                        and self.headers.get_all("Origin") is None
                        and self.headers.get_all("Transfer-Encoding") is None)

            def do_GET(self):
                if not self.headers_valid() or self.path != "/editor/health":
                    self.reply(404, {"error": "not_found"})
                else:
                    self.reply(200, {"service": "RobloxAI local editor", "protocol": PROTOCOL})

            def do_POST(self):
                if not self.headers_valid():
                    self.reply(403, {"error": "headers_rejected"})
                    return
                routes = {"/editor/pair": channel.pair, "/editor/select": channel.select_instances, "/editor/poll": channel.poll,
                          "/editor/result": channel.report, "/editor/disconnect": channel.disconnect}
                if self.path not in routes:
                    self.reply(404, {"error": "not_found"})
                    return
                try:
                    lengths = self.headers.get_all("Content-Length", [])
                    if (len(lengths) != 1 or len(lengths[0]) > 4 or not lengths[0].isascii()
                            or not lengths[0].isdigit() or not 1 <= int(lengths[0]) <= MAX_BODY_BYTES
                            or self.headers.get_all("Content-Type") != ["application/json"]):
                        raise EditorError("request_framing_refused")
                    self.connection.settimeout(2)
                    body = decode(self.rfile.read(int(lengths[0])))
                    name = "X-RobloxAI-Token" if self.path == "/editor/pair" else "X-RobloxAI-Editor-Session"
                    headers = self.headers.get_all(name, [])
                    if len(headers) != 1:
                        raise EditorError("authentication_failed")
                    self.reply(200, routes[self.path](body, headers[0]))
                except EditorError as exc:
                    self.reply(403, {"error": str(exc)})
                except (OSError, ValueError):
                    self.reply(400, {"error": "invalid_request"})
                except Exception:
                    channel.close()
                    self.reply(503, {"error": "editor_unavailable"})

            def do_OPTIONS(self):
                self.reply(405, {"error": "method_not_allowed"})

        self._httpd = _ExclusiveHTTPServer(("127.0.0.1", port), Handler)

    @property
    def port(self):
        return self._httpd.server_address[1]

    def start(self):
        if self._thread is not None:
            raise EditorError("server_already_started")
        self._thread = Thread(target=self._httpd.serve_forever, kwargs={"poll_interval": .05}, daemon=True)
        self._thread.start()

    def close(self):
        self.channel.close()
        if self._thread is not None:
            self._httpd.shutdown()
        self._httpd.server_close()
        if self._thread is not None:
            self._thread.join(timeout=3)
