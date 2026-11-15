# ============================================================================
# ROBLOXAI | ISOLATED AUTHENTICATED SANDBOX CAS TRANSPORT
# File: server/app/tools/studio_sandbox_cas_transport.py
# Version: 0.1.1 (development Step 18.2; bounded HTTP rejection cleanup)
# Purpose: Pair an isolated Studio CAS lab on localhost and queue ONE fixed,
#          manually confirmed sandbox-fixture action per process lifetime.
# Security: NEVER connects to the existing read-only Studio bridge. No model
#          actions, arbitrary paths, source text, project writes or dynamic
#          operation dispatch. Studio mutations require a separate, opt-in
#          local plugin and human confirmation INSIDE Studio.
# ============================================================================

from __future__ import annotations

import hmac
import json
import re
import secrets
import threading
import time
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable
from uuid import uuid4

from app.tools.studio_cas_lab_contract import (
    APPLY_CONFIRMATION,
    RESTORE_CONFIRMATION,
    ORIGINAL_SHA256,
    PROPOSED_SHA256,
)

PROTOCOL = "robloxai-sandbox-cas-v1"
TARGET = "ServerStorage/RobloxAI_CAS_Sandbox"
BIND_ADDRESS = "127.0.0.1"
DEFAULT_PORT = 8766  # Separate from the established read-only Bridge (8765).
MAX_JSON_BYTES = 4096
QUEUE_TTL_SECONDS = 180.0
DELIVERED_TTL_SECONDS = 180.0
HEX64 = re.compile(r"\A[a-f0-9]{64}\Z")
REPLY_CODES = frozenset({"applied", "restored", "conflict", "user_denied", "timeout", "rejected", "read_error", "update_error", "uncertain"})
REPLY_OUTCOMES = frozenset({"succeeded", "conflict", "blocked", "failed", "unknown"})


class SandboxTransportError(RuntimeError):
    """No change is implied. For uncertainty, inspect Studio manually."""


@dataclass(frozen=True)
class SandboxStatus:
    """Public, sanitized diagnostic record: never contains bearer secrets."""

    paired: bool
    transaction_id: str | None
    operation: str | None
    state: str
    outcome: str | None
    error_code: str | None
    observed_sha256: str | None
    independently_attested: bool = False
    real_studio_change_verified_independently: bool = False


@dataclass
class _Transaction:
    request_id: str
    operation: str
    expected_sha256: str
    proposed_sha256: str
    state: str  # queued | delivered | finished | unknown | expired
    created_at: float
    delivered_at: float | None = None
    outcome: str | None = None
    error_code: str | None = None
    observed_sha256: str | None = None


class SandboxCASCoordinator:
    """One-shot in-memory write LAB coordinator, not a production dispatcher.

    External HTTP clients can PAIR, POLL, and REPORT. They can NEVER queue a
    mutation. Only a local Python CLI invocation can call `queue()`. The only
    possible action is a known fixed fixture, not arbitrary source text.

    A missing result is UNKNOWN after delivery, and this service never
    retries a delivered command. The secret and session die with the process.
    """

    def __init__(self, *, clock: Callable[[], float] | None = None) -> None:
        if clock is not None and not callable(clock):
            raise TypeError("clock must be callable")
        self._clock = clock or time.monotonic
        self._lock = threading.RLock()
        self._pair_token = secrets.token_urlsafe(32)
        self._session: str | None = None
        self._last_seq = 0
        self._transaction: _Transaction | None = None
        self._ever_queued = False
        self._closed = False

    @property
    def pairing_token_for_local_console_only(self) -> str:
        """Never send this value to GitHub/chat/logs/files or other APIs."""
        return self._pair_token

    def _expire(self) -> None:
        transaction = self._transaction
        if transaction is None:
            return
        now = self._clock()
        if transaction.state == "queued" and now - transaction.created_at > QUEUE_TTL_SECONDS:
            transaction.state = "expired"
            transaction.outcome = "blocked"
            transaction.error_code = "queue_expired"
        elif (transaction.state == "delivered" and transaction.delivered_at is not None
              and now - transaction.delivered_at > DELIVERED_TTL_SECONDS):
            transaction.state = "unknown"
            transaction.outcome = "unknown"
            transaction.error_code = "report_missing_after_delivery"

    def status(self) -> SandboxStatus:
        with self._lock:
            self._expire()
            t = self._transaction
            return SandboxStatus(
                paired=self._session is not None,
                transaction_id=t.request_id if t else None,
                operation=t.operation if t else None,
                state=t.state if t else "idle",
                outcome=t.outcome if t else None,
                error_code=t.error_code if t else None,
                observed_sha256=t.observed_sha256 if t else None,
            )

    def close(self) -> None:
        with self._lock:
            self._expire()
            self._closed = True
            if self._transaction is not None and self._transaction.state == "delivered":
                self._transaction.state = "unknown"
                self._transaction.outcome = "unknown"
                self._transaction.error_code = "server_closed_after_delivery"
            self._session = None
            self._pair_token = ""  # Invalidate secrets on shutdown.

    def pair(self, token: str, protocol: str) -> dict[str, str]:
        with self._lock:
            if self._closed or self._session is not None or type(token) is not str:
                raise SandboxTransportError("pairing_unavailable")
            if type(protocol) is not str or protocol != PROTOCOL:
                raise SandboxTransportError("unsupported_protocol")
            if not hmac.compare_digest(token, self._pair_token):
                raise SandboxTransportError("authentication_failed")
            self._session = secrets.token_urlsafe(32)
            return {"type": "paired", "protocol": PROTOCOL, "session": self._session}

    def _authenticate(self, session: str, seq: Any) -> None:
        if self._closed or self._session is None or type(session) is not str:
            raise SandboxTransportError("session_unavailable")
        if not hmac.compare_digest(self._session, session):
            raise SandboxTransportError("authentication_failed")
        if type(seq) is not int or seq != self._last_seq + 1 or seq > 1_000_000:
            raise SandboxTransportError("invalid_sequence")
        self._last_seq = seq

    def queue(self, operation: str, confirmation: str) -> str:
        """CLI-only one-shot queue. No HTTP handler calls this method."""
        with self._lock:
            if self._closed or self._session is None:
                raise SandboxTransportError("not_paired")
            if self._ever_queued:
                raise SandboxTransportError("one_transaction_per_process")
            if type(operation) is not str or operation not in ("apply", "restore"):
                raise SandboxTransportError("unsupported_operation")
            phrase = APPLY_CONFIRMATION if operation == "apply" else RESTORE_CONFIRMATION
            if type(confirmation) is not str or confirmation != phrase:
                raise SandboxTransportError("human_confirmation_required")
            expected = ORIGINAL_SHA256 if operation == "apply" else PROPOSED_SHA256
            proposed = PROPOSED_SHA256 if operation == "apply" else ORIGINAL_SHA256
            transaction = _Transaction(str(uuid4()), operation, expected, proposed,
                                       "queued", self._clock())
            self._transaction = transaction
            self._ever_queued = True
            return transaction.request_id

    def poll(self, session: str, seq: Any) -> dict[str, Any]:
        with self._lock:
            self._authenticate(session, seq)
            self._expire()
            t = self._transaction
            if t is None or t.state != "queued":
                return {"type": "idle"}
            t.state = "delivered"
            t.delivered_at = self._clock()
            return {
                "type": "command", "protocol": PROTOCOL, "request_id": t.request_id,
                "operation": t.operation, "target": TARGET,
                "expected_sha256": t.expected_sha256, "proposed_sha256": t.proposed_sha256,
                "confirmation_required_in_studio": True,
                "expires_after_delivery_seconds": int(DELIVERED_TTL_SECONDS),
            }

    def report(self, session: str, seq: Any, *, request_id: Any,
               outcome: Any, code: Any, observed_sha256: Any) -> dict[str, str]:
        with self._lock:
            self._authenticate(session, seq)
            self._expire()
            t = self._transaction
            if t is None or t.state != "delivered":
                raise SandboxTransportError("no_outstanding_delivered_command")
            if type(request_id) is not str or not hmac.compare_digest(t.request_id, request_id):
                raise SandboxTransportError("request_mismatch")
            if type(outcome) is not str or outcome not in REPLY_OUTCOMES:
                raise SandboxTransportError("invalid_outcome")
            if type(code) is not str or code not in REPLY_CODES:
                raise SandboxTransportError("invalid_error_code")
            if observed_sha256 == "":
                observed_sha256 = None  # Luau JSON encodes the explicit no-read sentinel as "".
            if observed_sha256 is not None and (
                type(observed_sha256) is not str or not HEX64.fullmatch(observed_sha256)
            ):
                raise SandboxTransportError("invalid_digest")
            # A self-reported 'success' without the exact desired fingerprint
            # can never be accepted. No identity attestation is inferred.
            if outcome == "succeeded" and (
                observed_sha256 != t.proposed_sha256
                or code != ("applied" if t.operation == "apply" else "restored")
            ):
                t.outcome = "unknown"
                t.error_code = "inconsistent_success_report"
                t.state = "unknown"
            else:
                t.outcome = outcome
                t.error_code = code
                t.state = "finished" if outcome != "unknown" else "unknown"
            t.observed_sha256 = observed_sha256
            return {"type": "acknowledged", "result": t.state}

    def abort_queued_for_local_cli(self) -> None:
        """Only cancel commands NOT YET seen by Studio. Delivered != safe to retry."""
        with self._lock:
            self._expire()
            if self._transaction is None or self._transaction.state != "queued":
                raise SandboxTransportError("cannot_cancel_delivered_or_final_command")
            self._transaction.state = "expired"
            self._transaction.outcome = "blocked"
            self._transaction.error_code = "user_cancelled_before_delivery"


def _unique_object_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate_json_key")
        out[key] = value
    return out


def strict_json(raw: bytes) -> dict[str, Any]:
    """Small JSON objects only; reject duplicate keys, NaN and arrays."""
    if type(raw) is not bytes or not (2 <= len(raw) <= MAX_JSON_BYTES):
        raise ValueError("invalid_request_size")
    obj = json.loads(raw.decode("utf-8", errors="strict"), object_pairs_hook=_unique_object_pairs,
                     parse_constant=lambda _: (_ for _ in ()).throw(ValueError("invalid_constant")))
    if type(obj) is not dict:
        raise ValueError("top_level_object_required")
    return obj


class LocalSandboxCASTransport:
    """Loopback HTTP server with a wholly separate, opt-in session/port.

    HTTP is a passive plugin polling channel. It has NO /queue, /write,
    /apply, /restore, /execute or arbitrary dispatch route. Commands are
    created only by direct trusted Python CLI use of coordinator.queue().
    """

    def __init__(self, coordinator: SandboxCASCoordinator | None = None,
                 *, port: int = DEFAULT_PORT) -> None:
        if type(port) is not int or not 0 <= port <= 65535:
            raise ValueError("port must be 0..65535")
        self.coordinator = coordinator or SandboxCASCoordinator()
        if not isinstance(self.coordinator, SandboxCASCoordinator):
            raise TypeError("coordinator must be SandboxCASCoordinator")
        parent = self

        class Handler(BaseHTTPRequestHandler):
            server_version = "RobloxAI-SandboxCAS/0.1"
            sys_version = ""

            def log_message(self, fmt: str, *args: Any) -> None:
                # Never emit tokens, session IDs, headers or paths to logs.
                pass

            def _send(self, code: int, body: dict[str, Any]) -> None:
                encoded = json.dumps(body, separators=(",", ":"), ensure_ascii=True).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Content-Length", str(len(encoded)))
                self.end_headers()
                self.wfile.write(encoded)

            def do_GET(self) -> None:
                self._reject(405, "post_only")

            def _reject(self, status: int, reason: str) -> None:
                """Discard a small framed body before closing an error reply.

                An early close with unread POST bytes can reset the socket on
                Windows before the client sees its rejection. This cleanup
                never parses data or calls the coordinator. Invalid/duplicate
                lengths, transfer encodings and bodies over 4 KiB are not read.
                One absolute 250 ms deadline also bounds missing/drip-fed input.
                """
                lengths = self.headers.get_all("Content-Length", [])
                if (len(lengths) == 1 and self.headers.get_all("Transfer-Encoding") is None
                        and len(lengths[0]) <= 4 and lengths[0].isascii() and lengths[0].isdigit()
                        and 0 < int(lengths[0]) <= MAX_JSON_BYTES):
                    remaining = int(lengths[0])
                    deadline = time.monotonic() + 0.25
                    previous_timeout = self.connection.gettimeout()
                    try:
                        while remaining:
                            seconds = deadline - time.monotonic()
                            if seconds <= 0:
                                break
                            self.connection.settimeout(seconds)
                            chunk = self.rfile.read1(remaining)
                            if not chunk:
                                break
                            remaining -= len(chunk)
                    except OSError:
                        # A missing or disconnected body cannot turn rejection
                        # into a successful dispatch, retry or authorization.
                        pass
                    finally:
                        self.connection.settimeout(previous_timeout)
                self.close_connection = True
                self._send(status, {"type": "error", "code": reason})

            def do_POST(self) -> None:
                # Guard browser requests and DNS rebinding even though server
                # binds only to the loopback interface.
                host = self.headers.get("Host", "")
                valid_hosts = {f"127.0.0.1:{parent.port}", f"localhost:{parent.port}"}
                if host not in valid_hosts or self.headers.get("Origin") is not None:
                    self._reject(403, "invalid_origin")
                    return
                if self.path not in ("/pair", "/poll", "/result"):
                    self._reject(404, "unknown_route")
                    return
                if not self.headers.get("Content-Type", "").lower().startswith("application/json"):
                    self._reject(415, "json_required")
                    return
                try:
                    raw_length = self.headers.get("Content-Length")
                    if raw_length is None or not raw_length.isascii() or not raw_length.isdigit():
                        raise ValueError("invalid_content_length")
                    length = int(raw_length)
                    if not (2 <= length <= MAX_JSON_BYTES):
                        raise ValueError("invalid_content_length")
                    data = strict_json(self.rfile.read(length))
                    if self.path == "/pair":
                        if set(data) != {"protocol"}:
                            raise SandboxTransportError("unexpected_pair_fields")
                        result = parent.coordinator.pair(
                            self.headers.get("X-RobloxAI-Token", ""), data["protocol"])
                    elif self.path == "/poll":
                        if set(data) != {"seq"}:
                            raise SandboxTransportError("unexpected_poll_fields")
                        result = parent.coordinator.poll(
                            self.headers.get("X-RobloxAI-Session", ""), data["seq"])
                    else:
                        if set(data) != {"seq", "request_id", "outcome", "code", "observed_sha256"}:
                            raise SandboxTransportError("unexpected_result_fields")
                        result = parent.coordinator.report(
                            self.headers.get("X-RobloxAI-Session", ""), data["seq"],
                            request_id=data["request_id"], outcome=data["outcome"],
                            code=data["code"], observed_sha256=data["observed_sha256"])
                except (ValueError, TypeError, UnicodeError, json.JSONDecodeError, SandboxTransportError) as exc:
                    detail = str(exc)
                    # Short stable error codes; no untrusted source echoed.
                    code = detail if re.fullmatch(r"[a-z0-9_]{1,64}", detail) else "invalid_request"
                    self._send(400, {"type": "error", "code": code})
                    return
                except Exception:
                    self._send(500, {"type": "error", "code": "internal_error"})
                    return
                self._send(200, result)

        self._server = ThreadingHTTPServer((BIND_ADDRESS, port), Handler)
        self.port = int(self._server.server_address[1])
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread is not None:
            raise SandboxTransportError("server_already_started")
        self._thread = threading.Thread(target=self._server.serve_forever,
                                        name="RobloxAISandboxCASLoopback", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self.coordinator.close()
        if self._thread is not None:
            self._server.shutdown()
        self._server.server_close()
        if self._thread is not None:
            self._thread.join(timeout=3)

    def __enter__(self) -> "LocalSandboxCASTransport":
        self.start()
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.stop()
