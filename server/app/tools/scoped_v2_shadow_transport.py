# ============================================================================
# ROBLOXAI | STEP 18.5I3B ISOLATED V2 SHADOW TRANSPORT
# File: server/app/tools/scoped_v2_shadow_transport.py
# Version: 0.1.0
# Purpose: Exercise a distinct versioned session over a localhost-only,
#          human-opt-in, COMMAND-FREE transport before any CAS integration.
# Security: DEFAULT OFF. NO write, queue, command delivery, result, Studio,
#           file, journal, plugin install, fallback, or executable action API.
#           Shadow generations are NOT independently attested Studio identity.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import secrets
import threading
import time
from typing import Any, Callable

PROTOCOL = "robloxai-scoped-cas-lab-v2-shadow"
HOST = "127.0.0.1"
DEFAULT_PORT = 8768  # Never aliases read Bridge 8765 or scoped v1 8767.
MAX_JSON_BYTES = 1024
MAX_SEQUENCE = 1_000_000
MAX_GENERATION = 2**63 - 1


class V2ShadowError(RuntimeError):
    """Fixed reason codes only; never include secret inputs or identifiers."""


def _strict_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    data: dict[str, Any] = {}
    for key, value in pairs:
        if key in data:
            raise V2ShadowError("duplicate_json_key")
        data[key] = value
    return data


def _invalid_number(_: str) -> None:
    raise V2ShadowError("invalid_json_constant")


def strict_json(data: bytes, expected_keys: frozenset[str]) -> dict[str, Any]:
    """Small flat JSON only; exact known shape, strict UTF-8 and no duplicates."""
    if type(data) is not bytes or not 2 <= len(data) <= MAX_JSON_BYTES:
        raise V2ShadowError("invalid_frame_size")
    try:
        decoded = json.loads(data.decode("utf-8", errors="strict"),
                             object_pairs_hook=_strict_pairs,
                             parse_constant=_invalid_number)
    except V2ShadowError:
        raise
    except (UnicodeError, ValueError, RecursionError) as error:
        raise V2ShadowError("invalid_json") from error
    if type(decoded) is not dict or set(decoded) != expected_keys:
        raise V2ShadowError("unexpected_frame_shape")
    if any(type(value) in (dict, list) for value in decoded.values()):
        raise V2ShadowError("nested_frame_value_refused")
    return decoded


@dataclass(frozen=True)
class ShadowStatus:
    enabled: bool
    paired: bool
    closed: bool
    independently_attested: bool = False
    permits_studio_mutation: bool = False
    production_writes_enabled: bool = False
    journal_modified: bool = False


class V2ShadowCoordinator:
    """Ephemeral in-process session only, NOT a trusted policy authority.

    Explicit shadow_enabled=True is an opt-in for a connection-only test;
    the default instance cannot pair. A new pairing rotates the generation
    counter, while disconnect/timeout rotates the secret. There are no
    commands, no targets, no sources, no execution, and no stateful queue.
    """
    def __init__(self, *, shadow_enabled: bool = False,
                 idle_seconds: float = 10.0,
                 clock: Callable[[], float] | None = None) -> None:
        if type(shadow_enabled) is not bool:
            raise TypeError("shadow_enabled_must_be_boolean")
        if type(idle_seconds) not in (int, float) or not 2 <= idle_seconds <= 3600:
            raise ValueError("invalid_session_idle_seconds")
        if clock is not None and not callable(clock):
            raise TypeError("clock_must_be_callable")
        self._enabled = shadow_enabled
        self._clock = clock or time.monotonic
        self._idle_seconds = float(idle_seconds)
        self._lock = threading.RLock()
        self._pair_token = secrets.token_urlsafe(32)
        self._session: str | None = None
        self._generation = secrets.randbelow(2**62 - 1) + 1
        self._last_seq = 0
        self._last_seen = 0.0
        self._closed = False

    @property
    def pairing_token_for_local_console_only(self) -> str:
        """Never persist, log, upload or return this token over HTTP."""
        with self._lock:
            if self._closed or not self._enabled:
                raise V2ShadowError("shadow_not_available")
            return self._pair_token

    def _drop(self) -> None:
        self._session = None
        self._last_seq = 0
        self._pair_token = secrets.token_urlsafe(32)

    def _expire(self) -> None:
        if self._session is not None and self._clock() - self._last_seen >= self._idle_seconds:
            self._drop()

    def status(self) -> ShadowStatus:
        with self._lock:
            self._expire()
            return ShadowStatus(self._enabled, self._session is not None, self._closed)

    def pair(self, *, token: object, protocol: object) -> dict[str, Any]:
        with self._lock:
            self._expire()
            if self._closed or not self._enabled:
                raise V2ShadowError("shadow_not_available")
            if self._session is not None:
                raise V2ShadowError("session_already_paired")
            if type(protocol) is not str or protocol != PROTOCOL:
                raise V2ShadowError("strict_v2_shadow_protocol_required")
            if type(token) is not str or not hmac.compare_digest(self._pair_token, token):
                raise V2ShadowError("authentication_failed")
            if self._generation >= MAX_GENERATION:
                raise V2ShadowError("generation_exhausted")
            self._generation += 1
            self._session = secrets.token_urlsafe(32)
            self._last_seq = 0
            self._last_seen = self._clock()
            return {
                "type": "paired", "protocol": PROTOCOL,
                "session": self._session,
                "scoped_generation": self._generation,
                "commands_enabled": False,
            }

    def _authenticate(self, *, session: object, generation: object,
                      sequence: object) -> None:
        self._expire()
        if self._closed or not self._enabled or self._session is None:
            raise V2ShadowError("session_not_available")
        if type(session) is not str or not hmac.compare_digest(self._session, session):
            raise V2ShadowError("session_mismatch")
        if type(generation) is not int or generation != self._generation:
            raise V2ShadowError("generation_mismatch")
        if (type(sequence) is not int or sequence != self._last_seq + 1
                or sequence < 1 or sequence > MAX_SEQUENCE):
            raise V2ShadowError("invalid_sequence")
        self._last_seq = sequence
        self._last_seen = self._clock()

    def poll(self, *, session: object, generation: object, sequence: object) -> dict[str, Any]:
        with self._lock:
            self._authenticate(session=session, generation=generation, sequence=sequence)
            return {"type": "idle", "protocol": PROTOCOL,
                    "scoped_generation": self._generation,
                    "commands_enabled": False}

    def disconnect(self, *, session: object, generation: object,
                   sequence: object) -> dict[str, Any]:
        with self._lock:
            self._authenticate(session=session, generation=generation, sequence=sequence)
            self._drop()
            return {"type": "disconnected", "commands_enabled": False}

    def close(self) -> None:
        with self._lock:
            self._closed = True
            self._drop()


class LocalV2ShadowTransport:
    """Optional loopback listener: /pair, /poll, /disconnect only.

    The listener itself is safe to instantiate because it has no write path;
    no TCP port is opened until this explicit constructor is called.
    Callers must provide an explicitly enabled coordinator. Never interpret
    successful shadow pairing as actual Studio identity attestation.
    """
    def __init__(self, *, coordinator: V2ShadowCoordinator, port: int = DEFAULT_PORT) -> None:
        if type(coordinator) is not V2ShadowCoordinator or not coordinator.status().enabled:
            raise V2ShadowError("explicit_enabled_shadow_coordinator_required")
        if type(port) is not int or not 0 <= port <= 65535:
            raise ValueError("invalid_port")
        parent = self

        class Handler(BaseHTTPRequestHandler):
            server_version = "RobloxAI-V2Shadow/0.1"
            sys_version = ""

            def log_message(self, fmt: str, *args: Any) -> None:
                # No console logs of tokens, sessions, JSON, URLs or headers.
                pass

            def _send(self, status: int, body: dict[str, Any]) -> None:
                raw = json.dumps(body, separators=(",", ":")).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self) -> None:
                self._send(405, {"type": "error", "code": "post_only"})

            def do_OPTIONS(self) -> None:
                self._send(405, {"type": "error", "code": "post_only"})

            def do_POST(self) -> None:
                hosts = self.headers.get_all("Host", [])
                if (len(hosts) != 1 or hosts[0] not in
                    {f"127.0.0.1:{parent.port}", f"localhost:{parent.port}"}
                        or self.headers.get("Origin") is not None
                        or self.headers.get("Referer") is not None):
                    self._send(403, {"type": "error", "code": "invalid_origin"})
                    return
                if self.path not in ("/pair", "/poll", "/disconnect"):
                    self._send(404, {"type": "error", "code": "route_not_available"})
                    return
                if self.headers.get_all("Content-Type", []) != ["application/json"]:
                    self._send(415, {"type": "error", "code": "json_required"})
                    return
                lengths = self.headers.get_all("Content-Length", [])
                if (len(lengths) != 1 or not lengths[0].isascii() or not lengths[0].isdigit()
                        or not 2 <= int(lengths[0]) <= MAX_JSON_BYTES):
                    self._send(400, {"type": "error", "code": "invalid_frame_size"})
                    return
                try:
                    raw = self.rfile.read(int(lengths[0]))
                    if self.path == "/pair":
                        fields = strict_json(raw, frozenset(("type", "protocol")))
                        if fields["type"] != "pair":
                            raise V2ShadowError("wrong_message_type")
                        if len(self.headers.get_all("X-RobloxAI-Token", [])) != 1:
                            raise V2ShadowError("pairing_token_required")
                        answer = parent.coordinator.pair(token=self.headers["X-RobloxAI-Token"],
                                                         protocol=fields["protocol"])
                    else:
                        fields = strict_json(raw, frozenset(("type", "seq", "scoped_generation")))
                        if fields["type"] != self.path[1:]:
                            raise V2ShadowError("wrong_message_type")
                        if len(self.headers.get_all("X-RobloxAI-Session", [])) != 1:
                            raise V2ShadowError("session_required")
                        method = parent.coordinator.poll if self.path == "/poll" else parent.coordinator.disconnect
                        answer = method(session=self.headers["X-RobloxAI-Session"],
                                        generation=fields["scoped_generation"],
                                        sequence=fields["seq"])
                except (V2ShadowError, ValueError, UnicodeError):
                    self._send(400, {"type": "error", "code": "invalid_or_stale_shadow_request"})
                    return
                self._send(200, answer)

        self.coordinator = coordinator
        self._server = ThreadingHTTPServer((HOST, port), Handler)
        self._server.daemon_threads = True
        self._thread: threading.Thread | None = None
        self.port = self._server.server_address[1]

    def start(self) -> None:
        if self._thread is not None:
            raise V2ShadowError("listener_already_started")
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    def close(self) -> None:
        try:
            if self._thread is not None:
                self._server.shutdown()
            self._server.server_close()
        finally:
            self.coordinator.close()
            if self._thread is not None:
                self._thread.join(timeout=3)
