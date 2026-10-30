# ============================================================================
# ROBLOXAI | DURABLE SANDBOX WRITE TRANSACTION JOURNAL
# File: server/app/services/sandbox_transaction_journal.py
# Version: 0.1.0 (development Step 18.3)
# Purpose: Append-only, strictly validated local transaction events, crash
#          recovery classification, and source-free audit evidence.
# Security: Fixed disposable sandbox ONLY. Not a Studio transport, permission
#          grant, automatic recovery or arbitrary write dispatcher.
# ============================================================================

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from uuid import UUID, uuid4

from app.tools.studio_cas_lab_contract import (
    ORIGINAL_SHA256, PROPOSED_SHA256, SANDBOX_TARGET,
)

_HEX = re.compile(r"\A[a-f0-9]{64}\Z")
_EVENT_LIMIT = 4096
_TRANSITIONS = {
    "prepared": frozenset({"queue_intent", "blocked", "unknown"}),
    "queue_intent": frozenset({"queued", "blocked", "unknown"}),
    "queued": frozenset({"delivered", "blocked", "unknown"}),
    "delivered": frozenset({"plugin_succeeded", "plugin_failed", "unknown"}),
    "plugin_succeeded": frozenset({"verified", "unknown"}),
    "unknown": frozenset({"observed_desired", "observed_expected", "observed_other"}),
}
_NONFINAL = frozenset({"prepared", "queue_intent", "queued", "delivered", "plugin_succeeded"})
_REQUIRED = frozenset({
    "version", "transaction_id", "seq", "created_at", "operation", "target",
    "expected_sha256", "proposed_sha256", "backup_id", "state", "reason",
    "observed_sha256", "request_id", "previous_event_sha256", "event_sha256",
})


class JournalError(RuntimeError):
    """A durable record is untrusted, unavailable or cannot be safely updated."""


def _uuid(value: str) -> str:
    if type(value) is not str:
        raise JournalError("invalid_id")
    try:
        obj = UUID(value)
    except (ValueError, AttributeError) as exc:
        raise JournalError("invalid_id") from exc
    if str(obj) != value:
        raise JournalError("noncanonical_id")
    return value


def _digest(value: str) -> str:
    if type(value) is not str or _HEX.fullmatch(value) is None:
        raise JournalError("invalid_sha256")
    return value


def _canonical(value: dict) -> bytes:
    try:
        return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                          separators=(",", ":")).encode("utf-8")
    except (TypeError, UnicodeError, ValueError) as exc:
        raise JournalError("invalid_json_record") from exc


def _unique(pairs: list[tuple[str, object]]) -> dict:
    out: dict = {}
    for key, value in pairs:
        if key in out:
            raise JournalError("duplicate_json_key")
        out[key] = value
    return out


def _fsync_directory(path: Path) -> None:
    """Best effort for platforms where directory fsync is unsupported (Windows)."""
    if os.name != "posix":
        return
    try:
        fd = os.open(path, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    except OSError:
        # Only regular file fsync + atomic replace can be promised everywhere.
        pass


@dataclass(frozen=True)
class JournalEvent:
    transaction_id: str
    seq: int
    operation: str
    state: str
    expected_sha256: str
    proposed_sha256: str
    backup_id: str
    request_id: str | None
    observed_sha256: str | None
    reason: str
    event_sha256: str
    created_at: str

    @property
    def may_retry_automatically(self) -> bool:
        return False


class SandboxTransactionJournal:
    """Append-only local transaction ledger with no source text or Studio API.

    The root must already exist, be outside Git, and not be a symlink. Each
    new event is written O_EXCL, flushed and fsynced; past events are never
    rewritten. SHA-256 links are corruption evidence, not authentication from
    a malicious local process. An interrupted sequence is NOT permission to
    replay a request. Every process restart must inspect state first.
    """

    def __init__(self, root: str | Path) -> None:
        if not isinstance(root, (str, Path)) or not str(root).strip():
            raise JournalError("explicit_journal_directory_required")
        self.root = Path(root).expanduser().absolute()
        self._lock = RLock()

    def _root(self) -> Path:
        if self.root.is_symlink() or not self.root.is_dir():
            raise JournalError("journal_directory_missing_or_symlink")
        for parent in (self.root, *self.root.parents):
            if (parent / ".git").exists():
                raise JournalError("journal_must_stay_outside_git")
        return self.root

    def _folder(self, transaction_id: str) -> Path:
        return self._root() / _uuid(transaction_id)

    @staticmethod
    def _validate_doc(doc: dict) -> None:
        if type(doc) is not dict or frozenset(doc) != _REQUIRED:
            raise JournalError("invalid_journal_fields")
        if type(doc["version"]) is not int or doc["version"] != 1:
            raise JournalError("unsupported_journal_version")
        _uuid(doc["transaction_id"])
        _uuid(doc["backup_id"])
        if type(doc["seq"]) is not int or not 0 <= doc["seq"] <= 1000:
            raise JournalError("invalid_sequence")
        if type(doc["operation"]) is not str or doc["operation"] not in {"apply", "restore"}:
            raise JournalError("invalid_operation")
        if doc["target"] != list(SANDBOX_TARGET):
            raise JournalError("target_not_fixed_sandbox")
        expected = ORIGINAL_SHA256 if doc["operation"] == "apply" else PROPOSED_SHA256
        proposed = PROPOSED_SHA256 if doc["operation"] == "apply" else ORIGINAL_SHA256
        if doc["expected_sha256"] != expected or doc["proposed_sha256"] != proposed:
            raise JournalError("invalid_fixture_hash")
        if type(doc["state"]) is not str or doc["state"] not in (set(_TRANSITIONS) | {"verified", "blocked", "plugin_failed", "observed_desired", "observed_expected", "observed_other"}):
            raise JournalError("invalid_state")
        if type(doc["reason"]) is not str or len(doc["reason"]) > 120:
            raise JournalError("invalid_reason")
        if type(doc["created_at"]) is not str or len(doc["created_at"]) > 60:
            raise JournalError("invalid_time")
        try:
            if datetime.fromisoformat(doc["created_at"]).tzinfo is None:
                raise ValueError()
        except ValueError as exc:
            raise JournalError("invalid_time") from exc
        if doc["request_id"] is not None:
            _uuid(doc["request_id"])
        if doc["observed_sha256"] is not None:
            _digest(doc["observed_sha256"])
        if doc["previous_event_sha256"] is not None:
            _digest(doc["previous_event_sha256"])
        _digest(doc["event_sha256"])

    def _append(self, folder: Path, doc: dict) -> JournalEvent:
        self._validate_doc(doc)
        if folder.is_symlink() or not folder.is_dir():
            raise JournalError("journal_transaction_directory_invalid")
        file = folder / f"{doc['seq']:04d}.json"
        payload = _canonical(doc)
        if len(payload) > _EVENT_LIMIT:
            raise JournalError("journal_event_too_large")
        try:
            fd = os.open(file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            try:
                with os.fdopen(fd, "wb") as stream:
                    stream.write(payload)
                    stream.flush()
                    os.fsync(stream.fileno())
            except BaseException:
                # The file may be partially written. It is NEVER retried under
                # the same sequence number: fail closed for manual inspection.
                raise
            _fsync_directory(folder)
        except OSError as exc:
            raise JournalError("cannot_durably_append_journal_event") from exc
        return self._event(doc)

    @staticmethod
    def _event(doc: dict) -> JournalEvent:
        return JournalEvent(doc["transaction_id"], doc["seq"], doc["operation"],
                            doc["state"], doc["expected_sha256"], doc["proposed_sha256"],
                            doc["backup_id"], doc["request_id"], doc["observed_sha256"],
                            doc["reason"], doc["event_sha256"], doc["created_at"])

    @staticmethod
    def _sign(doc: dict) -> dict:
        unsigned = {k: v for k, v in doc.items() if k != "event_sha256"}
        return {**unsigned, "event_sha256": hashlib.sha256(_canonical(unsigned)).hexdigest()}

    def create(self, *, operation: str, backup_id: str) -> JournalEvent:
        """Record the private backup ID BEFORE any mutation can be queued."""
        if type(operation) is not str or operation not in ("apply", "restore"):
            raise JournalError("unsupported_operation")
        _uuid(backup_id)
        with self._lock:
            root = self._root()
            # A new experiment cannot silently follow an interrupted write.
            for tx in self.list_ids():
                if self.load(tx).state in _NONFINAL | {"unknown"}:
                    raise JournalError("unresolved_transaction_must_be_inspected_first")
            identifier = str(uuid4())
            folder = root / identifier
            try:
                os.mkdir(folder, 0o700)
            except OSError as exc:
                raise JournalError("cannot_create_transaction_directory") from exc
            _fsync_directory(root)
            expected = ORIGINAL_SHA256 if operation == "apply" else PROPOSED_SHA256
            proposed = PROPOSED_SHA256 if operation == "apply" else ORIGINAL_SHA256
            doc = self._sign({
                "version": 1, "transaction_id": identifier, "seq": 0,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "operation": operation, "target": list(SANDBOX_TARGET),
                "expected_sha256": expected, "proposed_sha256": proposed,
                "backup_id": backup_id, "state": "prepared", "reason": "",
                "observed_sha256": None, "request_id": None,
                "previous_event_sha256": None,
            })
            return self._append(folder, doc)

    def _read_all(self, transaction_id: str) -> list[dict]:
        folder = self._folder(transaction_id)
        if folder.is_symlink() or not folder.is_dir():
            raise JournalError("transaction_missing_or_symlink")
        files = sorted(folder.iterdir())
        if not files or len(files) > 1001:
            raise JournalError("invalid_journal_length")
        docs: list[dict] = []
        for index, file in enumerate(files):
            if file.is_symlink() or not file.is_file() or file.name != f"{index:04d}.json":
                raise JournalError("journal_missing_event_or_unexpected_file")
            raw = file.read_bytes()
            if not 0 < len(raw) <= _EVENT_LIMIT:
                raise JournalError("journal_record_size_invalid")
            try:
                doc = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique,
                                 parse_constant=lambda _: (_ for _ in ()).throw(JournalError("invalid_constant")))
            except (ValueError, UnicodeError, TypeError) as exc:
                raise JournalError("invalid_journal_json") from exc
            self._validate_doc(doc)
            if doc["transaction_id"] != transaction_id or doc["seq"] != index:
                raise JournalError("journal_identity_or_order_invalid")
            expected_hash = hashlib.sha256(_canonical({k: v for k, v in doc.items() if k != "event_sha256"})).hexdigest()
            if expected_hash != doc["event_sha256"]:
                raise JournalError("journal_event_corrupt")
            if index == 0:
                if doc["state"] != "prepared" or doc["previous_event_sha256"] is not None:
                    raise JournalError("invalid_initial_event")
            else:
                prev = docs[-1]
                if (doc["previous_event_sha256"] != prev["event_sha256"]
                    or doc["operation"] != prev["operation"]
                    or doc["backup_id"] != prev["backup_id"]
                    or doc["state"] not in _TRANSITIONS.get(prev["state"], frozenset())):
                    raise JournalError("invalid_transition_or_hash_chain")
                # Once assigned, the server request id cannot be substituted.
                if prev["request_id"] is not None and doc["request_id"] != prev["request_id"]:
                    raise JournalError("request_identity_changed")
            docs.append(doc)
        return docs

    def load(self, transaction_id: str) -> JournalEvent:
        with self._lock:
            return self._event(self._read_all(transaction_id)[-1])

    def history(self, transaction_id: str) -> tuple[JournalEvent, ...]:
        with self._lock:
            return tuple(self._event(doc) for doc in self._read_all(transaction_id))

    def append(self, transaction_id: str, state: str, *, reason: str = "",
               request_id: str | None = None, observed_sha256: str | None = None) -> JournalEvent:
        """Append a legal transition only; replayed/invalid transitions fail closed."""
        if type(state) is not str or type(reason) is not str:
            raise JournalError("invalid_transition")
        if request_id is not None:
            _uuid(request_id)
        if observed_sha256 is not None:
            _digest(observed_sha256)
        with self._lock:
            docs = self._read_all(transaction_id)
            last = docs[-1]
            if state not in _TRANSITIONS.get(last["state"], frozenset()):
                raise JournalError("illegal_journal_transition")
            if last["request_id"] is not None and request_id not in (None, last["request_id"]):
                raise JournalError("different_request_id")
            next_doc = self._sign({
                **last, "seq": last["seq"] + 1,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "state": state, "reason": reason,
                "observed_sha256": observed_sha256,
                "request_id": request_id or last["request_id"],
                "previous_event_sha256": last["event_sha256"],
            })
            return self._append(self._folder(transaction_id), next_doc)

    def list_ids(self) -> tuple[str, ...]:
        root = self._root()
        items: list[str] = []
        for file in root.iterdir():
            if file.is_symlink():
                raise JournalError("symlink_in_journal_root")
            if file.is_dir():
                _uuid(file.name)
                items.append(file.name)
            else:
                raise JournalError("unexpected_file_in_journal_root")
        return tuple(sorted(items))

    def needs_human_reconciliation(self, transaction_id: str) -> bool:
        """A lost process does not transform in-flight work into success."""
        return self.load(transaction_id).state in _NONFINAL | {"unknown"}

    def mark_unknown_after_restart(self, transaction_id: str) -> JournalEvent:
        """Manual recovery call; never queues or repeats a Studio operation."""
        current = self.load(transaction_id)
        if current.state == "unknown":
            return current
        if current.state not in _NONFINAL:
            raise JournalError("transaction_already_final")
        return self.append(transaction_id, "unknown", reason="process_restarted_before_final_verification")

    def record_observation(self, transaction_id: str, observed_sha256: str) -> JournalEvent:
        """Annotate an UNKNOWN request without asserting who changed Studio."""
        current = self.load(transaction_id)
        if current.state != "unknown":
            raise JournalError("manual_observation_requires_unknown_status")
        _digest(observed_sha256)
        state = ("observed_desired" if observed_sha256 == current.proposed_sha256
                 else "observed_expected" if observed_sha256 == current.expected_sha256
                 else "observed_other")
        return self.append(transaction_id, state, reason="post_restart_plugin_reported_read",
                           observed_sha256=observed_sha256)
