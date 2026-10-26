# -----------------============================-----------------
# ROBLOXAI | LOCAL STUDIO PLUGIN BRIDGE
# File: server/app/tools/studio_bridge.py
# Version: 0.1.0  (development Step 13)
# Description: Authenticated, loopback-only, plugin-initiated HTTP transport
#              for the already validated READ-ONLY Studio wire contract.
#
# Security boundaries:
# - A random in-memory pairing secret authenticates the local plugin peer.
# - A single session, per-session monotonic sequence numbers, and unique
#   handshake nonces reject replayed and out-of-order requests.
# - The Python server binds ONLY to IPv4 127.0.0.1 and rejects browser Origins.
# - Only studio.inspect_hierarchy and studio.read_script can be enqueued.
# - A reply is paired-plugin-reported DATA, NOT proof of live Studio state.
# - Neither this module nor the companion Studio plugin changes game objects.
# - No approval or authorization is inferred from pairing or a response.
# -----------------============================-----------------

from __future__ import annotations
# Keeps type annotations from requiring eager evaluation of later classes.

import hmac
# compare_digest() checks secret-bearing header values in constant time.

import json
# Implements strict, bounded JSON envelopes around the Step 11 protocol.

import secrets
# Creates high-entropy pairing secrets that aren't committed to source files.

import threading
# Coordinates HTTP handler threads and pending read-only observations.

import time
# Monotonic elapsed-time measurements are immune to system clock changes.

from collections import deque
# Stores IDs of pending read operations in FIFO order.

from dataclasses import dataclass, field
# Supplies immutable observation results and mutable pending-ticket state.

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
# Python standard-library local HTTP server: no new dependencies required.

from typing import Callable
# Makes the monotonic clock replaceable in deterministic unit tests.

from uuid import UUID, uuid4
# Validates handshake UUID4 nonces and creates unpredictable session IDs.

from app.tools import studio_contract as contract
# Reuses exactly the Step 11 read-only protocol and result correlation rules.


# ============================================================
# Conservative local limits (these are NOT model-generated settings)
# ============================================================

DEFAULT_PORT = 8765
MAX_ENVELOPE_BYTES = contract.MAX_RESPONSE_BYTES + 4096
MAX_CONNECT_BYTES = contract.MAX_HELLO_BYTES
MAX_POLL_BYTES = 1024
MAX_PENDING = 16
MAX_HANDSHAKES = 512
MAX_SEQUENCE = (1 << 53) - 1
POLL_INTERVAL_MS = 600
SESSION_IDLE_SECONDS = 30.0
DELIVERY_RETRY_SECONDS = 3.0


# ============================================================
# Explicit bridge errors, separate from Step 11 protocol errors
# ============================================================

class StudioBridgeError(RuntimeError):
    """A local transport request could not be completed safely."""


class BridgeAuthenticationError(StudioBridgeError):
    """Pairing secret was missing/incorrect or a session wasn't valid."""


class BridgeStateError(StudioBridgeError):
    """A request is replayed, stale, out of order, or currently unavailable."""


class BridgeUnavailableError(StudioBridgeError):
    """The plugin hasn't paired, or doesn't advertise the requested read."""


class BridgeTimeoutError(StudioBridgeError):
    """A previously queued read did not return a matching reply in time."""


# ============================================================
# Immutable external result vs mutable internal pending ticket
# ============================================================

@dataclass(frozen=True)
class BridgeObservation:
    """A result received over an authenticated local pairing session.

    Authentication says which session sent the payload, NOT that the target
    was actually inspected. Step 14 will add read handlers and live checks.
    """

    response: contract.StudioToolResponse
    # Step 11 validates the exact request ID, operation, status and result.

    source: str = "paired_studio_plugin"
    # Describes transport provenance, NOT authenticated Studio attestation.

    live_target_verified: bool = False
    # This release deliberately does not claim to verify live game state.


@dataclass
class _Ticket:
    """Internal state for one trusted Python-side read-only request."""

    request: contract.StudioToolRequest
    # Already validated before entering the pending queue.

    event: threading.Event = field(default_factory=threading.Event)
    # Unblocks one waiting Python caller when a matching response arrives.

    observation: BridgeObservation | None = None
    # Populated only after the exact correlated reply passed strict validation.

    delivered_at: float | None = None
    # Last monotonic dispatch timestamp for read-only redelivery on timeout.


# ============================================================
# Strict wire-envelope parsing and secret-safe validation helpers
# ============================================================

def _reject_duplicate_keys(pairs: list[tuple[str, object]]) -> dict:
    """Reject duplicate JSON object fields; never accept last-key-wins."""

    result: dict = {}
    for key, value in pairs:
        if key in result:
            raise StudioBridgeError("Duplicate JSON envelope field")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    """Reject NaN and Infinity even though Python's JSON accepts them."""

    raise StudioBridgeError("Nonstandard JSON constants are unsupported")


def _json_loads(raw: bytes, *, limit: int) -> dict:
    """Accept exactly one bounded UTF-8 JSON object with unique fields."""

    if type(raw) is not bytes or not 0 < len(raw) <= limit:
        raise StudioBridgeError("JSON envelope is empty or too large")
    try:
        decoded = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_constant,
        )
    except (UnicodeError, ValueError, RecursionError) as exc:
        if isinstance(exc, StudioBridgeError):
            raise
        raise StudioBridgeError("Invalid UTF-8 JSON envelope") from exc
    if type(decoded) is not dict:
        raise StudioBridgeError("JSON envelope must be an object")
    return decoded


def _json_dumps(value: object, *, limit: int = MAX_ENVELOPE_BYTES) -> bytes:
    """Encode bounded JSON without nonfinite numeric values."""

    try:
        data = json.dumps(value, ensure_ascii=False, allow_nan=False,
                          separators=(",", ":"), sort_keys=True).encode("utf-8")
    except (TypeError, ValueError, UnicodeError, RecursionError) as exc:
        raise StudioBridgeError("Cannot encode bridge message") from exc
    if not 0 < len(data) <= limit:
        raise StudioBridgeError("Encoded envelope exceeds the byte limit")
    return data


def _exact_fields(obj: object, names: set[str]) -> dict:
    """Drop no unknown authority fields, even if otherwise harmless."""

    if type(obj) is not dict or set(obj) != names:
        raise StudioBridgeError("Unexpected bridge envelope fields")
    return obj


def _uuid4(value: object) -> str:
    """Require the canonical lowercase UUID4 format used by Step 11."""

    if type(value) is not str:
        raise StudioBridgeError("Expected a canonical UUID4 value")
    try:
        parsed = UUID(value)
    except (ValueError, AttributeError) as exc:
        raise StudioBridgeError("Expected a canonical UUID4 value") from exc
    if parsed.version != 4 or str(parsed) != value:
        raise StudioBridgeError("Expected a canonical UUID4 value")
    return value


def _sequence(value: object) -> int:
    """Accept positive, Lua-safe integer counters; reject bool/float."""

    if type(value) is not int or not 1 <= value <= MAX_SEQUENCE:
        raise StudioBridgeError("Invalid session sequence number")
    return value


# ============================================================
# Single authenticated Studio session and read-only request queue
# ============================================================

class StudioBridge:
    """Manages a paired plugin session; never runs Studio operations itself.

    A trusted Python controller may call enqueue_read() and wait_result().
    The plugin can ONLY poll those requests and return validated responses.
    No API in this class accepts writes or runs arbitrary model-produced code.
    """

    def __init__(self, *, pairing_token: str | None = None,
                 clock: Callable[[], float] | None = None,
                 max_pending: int = MAX_PENDING,
                 session_idle_seconds: float = SESSION_IDLE_SECONDS,
                 retry_seconds: float = DELIVERY_RETRY_SECONDS) -> None:
        # Use strict configuration types, avoiding accidental bool-as-int.
        if type(max_pending) is not int or not 1 <= max_pending <= 64:
            raise ValueError("max_pending must be an integer between 1 and 64")
        if type(session_idle_seconds) not in (int, float) or not 2 <= session_idle_seconds <= 3600:
            raise ValueError("session_idle_seconds must be between 2 and 3600")
        if type(retry_seconds) not in (int, float) or not 0.1 <= retry_seconds <= 120:
            raise ValueError("retry_seconds must be between 0.1 and 120")
        if clock is not None and not callable(clock):
            raise TypeError("clock must be callable")
        if pairing_token is None:
            pairing_token = secrets.token_urlsafe(32)
        if type(pairing_token) is not str or not 32 <= len(pairing_token) <= 128:
            raise ValueError("pairing_token must be a secret string of 32-128 characters")
        if not pairing_token.isascii() or not pairing_token.isprintable() or any(c.isspace() for c in pairing_token):
            raise ValueError("pairing_token must be printable ASCII without spaces")

        self.pairing_token = pairing_token
        # Deliberately only retained in memory, never saved to configuration.
        self.max_pending = max_pending
        self.session_idle_seconds = float(session_idle_seconds)
        self.retry_seconds = float(retry_seconds)
        self._clock = clock or time.monotonic
        self._lock = threading.RLock()
        # Serializes hello/poll/result across simultaneously handled requests.
        self._session_id: str | None = None
        self._session_sequence = 0
        self._last_seen = 0.0
        self._capabilities: tuple[str, ...] = ()
        self._handshake_nonces: set[str] = set()
        self._tickets: dict[str, _Ticket] = {}
        self._pending: deque[str] = deque()
        self._inflight: str | None = None
        self._closed = False

    def authenticate(self, submitted_token: object) -> None:
        """Refuse any request without the exact in-memory pairing secret."""

        if type(submitted_token) is not str or not hmac.compare_digest(self.pairing_token, submitted_token):
            raise BridgeAuthenticationError("Invalid bridge pairing secret")

    def _check_open(self) -> None:
        if self._closed:
            raise BridgeStateError("Studio bridge has been stopped")

    def _expire_idle_session(self) -> None:
        """Release stale plugin pairing and make unfinished reads retryable."""

        if self._session_id is not None and self._clock() - self._last_seen >= self.session_idle_seconds:
            self._drop_session()

    def _drop_session(self) -> None:
        """Remove only connection state; retain queued read requests."""

        if self._inflight is not None and self._inflight in self._tickets:
            self._tickets[self._inflight].delivered_at = None
            self._pending.appendleft(self._inflight)
        self._inflight = None
        self._session_id = None
        self._session_sequence = 0
        self._capabilities = ()
        self._last_seen = 0.0

    @property
    def connected(self) -> bool:
        """True only if the currently paired plugin has not timed out."""

        with self._lock:
            self._expire_idle_session()
            return self._session_id is not None and not self._closed

    def connect(self, hello_wire: bytes, *, nonce: str, token: str) -> dict:
        """Pair one plugin using its exact read-only Step-11 hello packet."""

        self.authenticate(token)
        nonce = _uuid4(nonce)
        # Decode and negotiate independently of the HTTP layer.
        hello = contract.decode_hello(hello_wire)
        negotiation = contract.negotiate_hello(hello)
        with self._lock:
            self._check_open()
            self._expire_idle_session()
            if nonce in self._handshake_nonces:
                raise BridgeStateError("Handshake nonce has already been used")
            if len(self._handshake_nonces) >= MAX_HANDSHAKES:
                raise BridgeStateError("Handshake limit exceeded; restart the bridge")
            if self._session_id is not None:
                raise BridgeStateError("Another Studio plugin is already connected")
            # Remember even unsuccessful capability negotiations? We only
            # reserve nonces once a valid compatible hello is received.
            self._handshake_nonces.add(nonce)
            self._session_id = str(uuid4())
            self._session_sequence = 0
            self._last_seen = self._clock()
            self._capabilities = negotiation.capabilities
            return {
                "type": "connected", "session_id": self._session_id,
                "version": negotiation.version,
                "capabilities": list(negotiation.capabilities),
                "poll_interval_ms": POLL_INTERVAL_MS,
            }

    def _current_session(self, envelope: dict, *, message_type: str) -> None:
        """Reject stale sessions and consumed sequence counters atomically."""

        self._check_open()
        self._expire_idle_session()
        session = _uuid4(envelope["session_id"])
        sequence = _sequence(envelope["sequence"])
        if self._session_id is None or session != self._session_id:
            raise BridgeAuthenticationError("No matching active plugin session")
        if sequence <= self._session_sequence:
            raise BridgeStateError("Replayed or out-of-order plugin sequence")
        # Accept gaps to tolerate HTTP errors where a request might not
        # reach the server; still require strictly increasing counters.
        self._session_sequence = sequence
        self._last_seen = self._clock()

    def enqueue_read(self, request: contract.StudioToolRequest) -> str:
        """Add one STRICTLY validated read request from trusted Python code."""

        contract.encode_request(request)
        # Revalidation prevents manually constructed invalid frozen records.
        with self._lock:
            self._check_open()
            self._expire_idle_session()
            if self._session_id is None:
                raise BridgeUnavailableError("No Studio plugin is paired")
            if request.operation not in self._capabilities:
                raise BridgeUnavailableError("The paired plugin does not advertise this read capability")
            if len(self._tickets) >= self.max_pending:
                raise BridgeStateError("Read-only request queue is at capacity")
            if request.request_id in self._tickets:
                raise BridgeStateError("Duplicate request ID cannot be queued")
            self._tickets[request.request_id] = _Ticket(request)
            self._pending.append(request.request_id)
            return request.request_id

    def poll(self, envelope: dict) -> dict:
        """Return a read-only Step-11 request or a harmless idle envelope."""

        _exact_fields(envelope, {"type", "session_id", "sequence"})
        if envelope["type"] != "poll":
            raise StudioBridgeError("Expected a poll envelope")
        with self._lock:
            self._current_session(envelope, message_type="poll")
            if self._inflight is not None:
                ticket = self._tickets.get(self._inflight)
                if ticket is None:
                    self._inflight = None
                elif ticket.delivered_at is not None and self._clock() - ticket.delivered_at >= self.retry_seconds:
                    # Safe to redeliver only because all operations are read-only.
                    ticket.delivered_at = self._clock()
                    return json.loads(contract.encode_request(ticket.request))
                else:
                    return {"type": "idle", "version": contract.PROTOCOL_VERSION}
            while self._pending:
                request_id = self._pending.popleft()
                ticket = self._tickets.get(request_id)
                if ticket is None:
                    continue
                if ticket.request.operation not in self._capabilities:
                    # A newly paired plugin with fewer capabilities cannot
                    # receive the old request; leave it queued for later.
                    self._pending.appendleft(request_id)
                    return {"type": "idle", "version": contract.PROTOCOL_VERSION}
                self._inflight = request_id
                ticket.delivered_at = self._clock()
                return json.loads(contract.encode_request(ticket.request))
            return {"type": "idle", "version": contract.PROTOCOL_VERSION}

    def submit_result(self, envelope: dict) -> dict:
        """Accept exactly one correlated reply from an authenticated session."""

        _exact_fields(envelope, {"type", "session_id", "sequence", "response"})
        if envelope["type"] != "result":
            raise StudioBridgeError("Expected a result envelope")
        with self._lock:
            self._current_session(envelope, message_type="result")
            if self._inflight is None or self._inflight not in self._tickets:
                raise BridgeStateError("No outstanding read request to satisfy")
            ticket = self._tickets[self._inflight]
            # Serialize and parse the nested response using Step 11's
            # exact schema/UUID/operation/source-hash validation.
            wire = _json_dumps(envelope["response"], limit=contract.MAX_RESPONSE_BYTES)
            response = contract.decode_response(wire, expected_request=ticket.request)
            ticket.observation = BridgeObservation(response=response)
            ticket.event.set()
            request_id = self._inflight
            self._inflight = None
            return {"type": "ack", "request_id": request_id}

    def disconnect(self, envelope: dict) -> dict:
        """Explicitly drop the plugin session without changing project data."""

        _exact_fields(envelope, {"type", "session_id", "sequence"})
        if envelope["type"] != "disconnect":
            raise StudioBridgeError("Expected a disconnect envelope")
        with self._lock:
            self._current_session(envelope, message_type="disconnect")
            self._drop_session()
            return {"type": "disconnected"}

    def wait_result(self, request_id: str, *, timeout: float = 10.0) -> BridgeObservation:
        """Wait for one correlated read; timeouts discard only that request."""

        if type(timeout) not in (int, float) or not 0 < timeout <= 300:
            raise ValueError("timeout must be between 0 and 300 seconds")
        with self._lock:
            ticket = self._tickets.get(request_id)
            if ticket is None:
                raise BridgeStateError("Unknown or previously consumed request ID")
        signaled = ticket.event.wait(timeout)
        with self._lock:
            if self._tickets.get(request_id) is not ticket:
                raise BridgeStateError("Request was already consumed")
            del self._tickets[request_id]
            if self._inflight == request_id:
                self._inflight = None
            if not signaled or ticket.observation is None:
                raise BridgeTimeoutError("Studio read timed out or bridge stopped")
            return ticket.observation

    def stop(self) -> None:
        """Shut down session state and release waiting callers safely."""

        with self._lock:
            self._closed = True
            self._drop_session()
            for ticket in self._tickets.values():
                ticket.event.set()
            # Do not write a SQLite record or persistent pairing secret.


# ============================================================
# HTTP transport: restrict every request to IPv4 localhost + JSON
# ============================================================

class LocalStudioBridgeServer:
    """Small local HTTP adapter; never accessible from network interfaces."""

    def __init__(self, bridge: StudioBridge, *, port: int = DEFAULT_PORT) -> None:
        if not isinstance(bridge, StudioBridge):
            raise TypeError("bridge must be a StudioBridge")
        if type(port) is not int or not 0 <= port <= 65535:
            raise ValueError("port must be between 0 and 65535")
        self.bridge = bridge
        # Use a closure so handlers have no global mutable connection state.
        server_bridge = bridge

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            # Plain local HTTP is used only with a fresh pairing secret.
            # No TLS claim: hostile local processes remain in the threat model.

            def log_message(self, format_string: str, *args: object) -> None:
                # Avoid logging raw Authorization/secret-bearing URL bodies.
                # The CLI can print explicit statuses if needed.
                return

            def _respond(self, code: int, content: object) -> None:
                data = _json_dumps(content)
                self.send_response(code)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(data)
                self.close_connection = True

            def _security_headers(self) -> bool:
                # Reject non-loopback clients and DNS-rebinding Host values.
                if self.client_address[0] != "127.0.0.1":
                    self._respond(403, {"error": "loopback_only"})
                    return False
                valid_hosts = {
                    f"127.0.0.1:{self.server.server_port}",
                    f"localhost:{self.server.server_port}",
                }
                if self.headers.get("Host") not in valid_hosts:
                    self._respond(403, {"error": "host_rejected"})
                    return False
                if self.headers.get("Origin") is not None:
                    self._respond(403, {"error": "browser_origin_rejected"})
                    return False
                return True

            def do_GET(self) -> None:
                if not self._security_headers():
                    return
                if self.path != "/v1/health":
                    self._respond(404, {"error": "not_found"})
                    return
                # A minimal health check reveals NO token or game content.
                self._respond(200, {"service": "RobloxAI Studio Bridge", "protocol_version": 1})

            def do_POST(self) -> None:
                if not self._security_headers():
                    return
                endpoints = {
                    "/v1/connect": MAX_CONNECT_BYTES,
                    "/v1/poll": MAX_POLL_BYTES,
                    "/v1/result": MAX_ENVELOPE_BYTES,
                    "/v1/disconnect": MAX_POLL_BYTES,
                }
                if self.path not in endpoints:
                    self._respond(404, {"error": "not_found"})
                    return
                # Authentication occurs BEFORE reading or parsing bodies.
                try:
                    server_bridge.authenticate(self.headers.get("X-RobloxAI-Token"))
                except BridgeAuthenticationError:
                    self._respond(401, {"error": "authentication_failed"})
                    return
                if self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower() != "application/json":
                    self._respond(415, {"error": "json_required"})
                    return
                raw_length = self.headers.get("Content-Length")
                if raw_length is None or not raw_length.isascii() or not raw_length.isdecimal():
                    self._respond(411, {"error": "content_length_required"})
                    return
                length = int(raw_length) if len(raw_length) < 12 else MAX_ENVELOPE_BYTES + 1
                if length < 1 or length > endpoints[self.path]:
                    self._respond(413, {"error": "body_limit_exceeded"})
                    return
                self.connection.settimeout(5.0)
                try:
                    raw_body = self.rfile.read(length)
                    if len(raw_body) != length:
                        raise StudioBridgeError("Incomplete JSON envelope")
                    if self.path == "/v1/connect":
                        reply = server_bridge.connect(
                            raw_body,
                            nonce=self.headers.get("X-RobloxAI-Nonce", ""),
                            token=self.headers.get("X-RobloxAI-Token", ""),
                        )
                    else:
                        envelope = _json_loads(raw_body, limit=endpoints[self.path])
                        if self.path == "/v1/poll":
                            reply = server_bridge.poll(envelope)
                        elif self.path == "/v1/result":
                            reply = server_bridge.submit_result(envelope)
                        else:
                            reply = server_bridge.disconnect(envelope)
                    self._respond(200, reply)
                except (BridgeAuthenticationError, BridgeStateError) as exc:
                    status = 401 if isinstance(exc, BridgeAuthenticationError) else 409
                    self._respond(status, {"error": "session_rejected"})
                except (StudioBridgeError, contract.StudioProtocolError, TimeoutError, OSError):
                    self._respond(400, {"error": "invalid_bridge_message"})

            def do_OPTIONS(self) -> None:
                # No CORS permissions: browser pages cannot use this API.
                self._respond(405, {"error": "method_not_allowed"})

        # IPv4 loopback is literal. Never bind to 0.0.0.0 or public IPs.
        self._httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self._httpd.daemon_threads = True
        self._thread: threading.Thread | None = None

    @property
    def port(self) -> int:
        """The actual listening port (also supports port=0 tests)."""

        return self._httpd.server_port

    def start(self) -> None:
        """Begin local-only service on a background HTTP-handler thread."""

        if self._thread is not None:
            raise BridgeStateError("Bridge HTTP server is already started")
        self._thread = threading.Thread(target=lambda: self._httpd.serve_forever(poll_interval=0.05),
                                        name="RobloxAIStudioBridge", daemon=True)
        self._thread.start()

    def close(self) -> None:
        """Stop accepting local requests and wake any pending read waiters."""

        if self._thread is not None:
            self._httpd.shutdown()
            self._thread.join(timeout=3)
            self._thread = None
        self._httpd.server_close()
        self.bridge.stop()
