# ============================================================================
# ROBLOXAI | SCOPED CAS LAB DURABLE SOURCE-FREE JOURNAL
# File: server/app/services/scoped_cas_lab_journal.py
# Version: 0.1.0 (Step 18.5C / Phase 1)
# Purpose: Crash-visible write-ahead intent, immutable event chain and guarded
#          read-only reconciliation for disposable scoped Studio edits.
# Security: SHA-256 is tamper-evident against accidental corruption, NOT a MAC.
#          No script source, server token, or session key is persisted here.
# ============================================================================
from __future__ import annotations

from datetime import datetime, timezone, timedelta
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
from threading import RLock
from uuid import UUID, uuid4

from app.tools.scoped_cas_transport import ALLOWED_TARGET_STRINGS, PROJECT

_STATES = {
    "prepared": {"queue_intent", "unknown"},
    "queue_intent": {"queued", "unknown"},
    "queued": {"delivered", "unknown"},
    "delivered": {"plugin_succeeded", "plugin_failed", "unknown"},
    "plugin_succeeded": {"verified", "unknown"},
    "unknown": {"observed_expected", "observed_desired", "observed_other"},
    "plugin_failed": {"unknown"},
    "observed_other": {"unknown"},
}
_UNRESOLVED = frozenset({"prepared", "queue_intent", "queued", "delivered", "plugin_succeeded", "unknown", "plugin_failed", "observed_other"})
_FINAL = frozenset({"verified", "observed_expected", "observed_desired"})
_DIGEST = re.compile(r"[a-f0-9]{64}\Z")
_MAX_EVENTS = 30
_MAX_FILE_BYTES = 40_000

class ScopedJournalError(RuntimeError):
    """An untrusted or unresolved transaction must never be silently reused."""


def _encode(doc: dict) -> bytes:
    return json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")


def _uuid(value: str) -> str:
    try:
        if type(value) is not str or str(UUID(value)) != value:
            raise ValueError("canonical_uuid_required")
    except (ValueError, TypeError, AttributeError) as exc:
        raise ScopedJournalError("invalid_transaction_id") from exc
    return value

class ScopedLabJournal:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).expanduser().absolute()
        self._lock = RLock()

    def _root(self) -> Path:
        if not self.root.is_dir() or self.root.is_symlink():
            raise ScopedJournalError("existing_private_journal_directory_required")
        for parent in (self.root, *self.root.parents):
            if parent.is_symlink() or (parent / ".git").exists():
                raise ScopedJournalError("journal_must_be_outside_git_and_symlinks")
        return self.root

    def _file(self, txid: str) -> Path:
        return self._root() / (_uuid(txid) + ".jsonl")

    def history(self, txid: str) -> list[dict]:
        with self._lock:
            p = self._file(txid)
            if p.is_symlink() or not p.is_file():
                raise ScopedJournalError("missing_or_linked_journal")
            st = p.stat(follow_symlinks=False)
            if (not stat.S_ISREG(st.st_mode) or st.st_nlink != 1
                    or not 1 <= st.st_size <= _MAX_FILE_BYTES):
                raise ScopedJournalError("invalid_journal_file_identity_or_size")
            data = p.read_bytes()
            if not data.endswith(b"\n"):
                raise ScopedJournalError("torn_journal_record")
            rows = data.splitlines()
            if not 1 <= len(rows) <= _MAX_EVENTS:
                raise ScopedJournalError("invalid_journal_event_count")
            seen = []
            prev = "0" * 64
            for i, line in enumerate(rows):
                def unique(pairs):
                    result = {}
                    for key, val in pairs:
                        if key in result:
                            raise ScopedJournalError("duplicate_journal_json_key")
                        result[key] = val
                    return result
                try:
                    doc = json.loads(line.decode("ascii"), object_pairs_hook=unique)
                except (UnicodeError, ValueError) as exc:
                    raise ScopedJournalError("invalid_journal_json") from exc
                if type(doc) is not dict or set(doc) != {"txid","seq","time","project","target","expected","proposed","backup_id","request_id","state","prev","digest"}:
                    raise ScopedJournalError("journal_schema_mismatch")
                if (doc["txid"] != txid or type(doc["seq"]) is not int or doc["seq"] != i
                        or doc["project"] != PROJECT or doc["target"] not in ALLOWED_TARGET_STRINGS
                        or type(doc["time"]) is not str or len(doc["time"]) > 50
                        or type(doc["request_id"]) is not str or len(doc["request_id"]) > 40
                        or type(doc["state"]) is not str
                        or not all(type(doc[k]) is str and _DIGEST.fullmatch(doc[k]) for k in ("expected", "proposed"))
                        or doc["expected"] == doc["proposed"] or doc["prev"] != prev):
                    raise ScopedJournalError("invalid_journal_event")
                _uuid(doc["backup_id"])
                if i == 0:
                    if doc["state"] != "prepared":
                        raise ScopedJournalError("invalid_initial_state")
                elif (doc["state"] not in _STATES.get(seen[-1]["state"], set())
                      or any(doc[k] != seen[0][k] for k in ("target", "expected", "proposed", "backup_id", "project"))):
                    raise ScopedJournalError("invalid_journal_transition_or_identity")
                unsigned = dict(doc)
                digest = unsigned.pop("digest")
                if type(digest) is not str or not _DIGEST.fullmatch(digest) or sha256(_encode(unsigned)).hexdigest() != digest:
                    raise ScopedJournalError("corrupt_journal_hash_chain")
                prev = digest
                seen.append(doc)
            return seen

    def audit(self) -> list[dict]:
        result = []
        with self._lock:
            for p in sorted(self._root().iterdir()):
                if p.name.endswith(".jsonl"):
                    result.append(self.history(p.name[:-6])[-1])
                elif p.name.startswith(".") or p.name.endswith(".pending"):
                    raise ScopedJournalError("unrecognized_partial_journal_file")
        return result

    def assert_clear(self, target: str) -> None:
        for row in self.audit():
            if row["target"] == target and row["state"] in _UNRESOLVED:
                raise ScopedJournalError("unresolved_prior_scoped_write")

    def create(self, *, target: str, expected: str, proposed: str, backup_id: str) -> str:
        if target not in ALLOWED_TARGET_STRINGS or type(target) is not str:
            raise ScopedJournalError("invalid_scoped_target")
        if not all(type(x) is str and _DIGEST.fullmatch(x) for x in (expected, proposed)) or expected == proposed:
            raise ScopedJournalError("invalid_scope_hashes")
        _uuid(backup_id)
        with self._lock:
            self.assert_clear(target)
            txid = str(uuid4())
            p = self._file(txid)
            self._append_record(p, txid, 0, "prepared", target, expected, proposed, backup_id, "", "0"*64, first=True)
            return txid

    def _append_record(self, p: Path, txid: str, seq: int, state: str, target: str,
                       expected: str, proposed: str, backup_id: str, request_id: str,
                       previous: str, *, first: bool) -> None:
        doc = {"txid":txid,"seq":seq,"time":datetime.now(timezone.utc).isoformat(),
               "project":PROJECT,"target":target,"expected":expected,"proposed":proposed,
               "backup_id":backup_id,"request_id":request_id,"state":state,"prev":previous}
        doc["digest"] = sha256(_encode(doc)).hexdigest()
        flags = os.O_WRONLY | (os.O_CREAT | os.O_EXCL if first else os.O_APPEND)
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        fd = os.open(p, flags, 0o600)
        try:
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
                raise ScopedJournalError("journal_file_identity_invalid")
            data = _encode(doc) + b"\n"
            if not first and st.st_size + len(data) > _MAX_FILE_BYTES:
                raise ScopedJournalError("journal_size_limit")
            os.write(fd, data)
            os.fsync(fd)
        finally:
            os.close(fd)

    def append(self, txid: str, state: str, *, request_id: str = "") -> dict:
        if type(request_id) is not str or len(request_id) > 40:
            raise ScopedJournalError("invalid_request_id")
        with self._lock:
            events = self.history(txid)
            last = events[-1]
            if state not in _STATES.get(last["state"], set()) or len(events) >= _MAX_EVENTS:
                raise ScopedJournalError("invalid_state_transition")
            self._append_record(self._file(txid), txid, len(events), state, last["target"],
                                last["expected"], last["proposed"], last["backup_id"],
                                request_id, last["digest"], first=False)
            return self.history(txid)[-1]

    def reconcile(self, txid: str, observed: str, *, old_session_stopped: bool) -> dict:
        if old_session_stopped is not True:
            raise ScopedJournalError("explicit_old_session_shutdown_required")
        with self._lock:
            rows = self.history(txid)
            current = rows[-1]
            if current["state"] not in _UNRESOLVED:
                raise ScopedJournalError("already_final")
            if any(row["state"] in {"queue_intent","queued","delivered","plugin_succeeded"} for row in rows):
                latest = max(datetime.fromisoformat(row["time"]) for row in rows if row["state"] in {"queue_intent","queued","delivered","plugin_succeeded"})
                if datetime.now(timezone.utc) < latest + timedelta(seconds=190):
                    raise ScopedJournalError("old_confirmation_window_not_expired")
            if current["state"] != "unknown":
                current = self.append(txid, "unknown")
            if type(observed) is not str or not _DIGEST.fullmatch(observed):
                raise ScopedJournalError("invalid_observed_digest")
            result = ("observed_desired" if observed == current["proposed"] else
                      "observed_expected" if observed == current["expected"] else "observed_other")
            return self.append(txid, result)
