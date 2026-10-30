# ============================================================================
# ROBLOXAI | STEP 18.5A DURABLE SOURCE-FREE PREFLIGHT EVIDENCE
# File: server/app/services/write_boundary_audit.py
# Version: 0.1.0
# Purpose: O_EXCL+fsync archive of policy-bound exact-source preflight data.
# Security: NO write queue, no Lua source, no tokens, no rollback, no grants.
# ============================================================================

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from threading import RLock
from uuid import UUID

from app.services.write_boundary_scope import ScopedWriteEvidence, validate_identity
from app.services.write_target_lock import StudioTargetLock


class BoundaryAuditError(RuntimeError):
    """A reviewed candidate could not be safely stored or loaded."""


_FIELDS = frozenset({
    "schema_version", "state", "evidence_id", "preview_id", "project", "target",
    "script_class", "expected_sha256", "proposed_sha256", "original_bytes",
    "proposed_bytes", "plan_fingerprint", "action_fingerprint", "policy_fingerprint",
    "observation_request_id", "recorded_at", "receipt_sha256",
})
_SHA = re.compile(r"[a-f0-9]{64}\Z", re.ASCII)
_MAX = 4096


def _uid(value: object) -> str:
    if type(value) is not str:
        raise BoundaryAuditError("invalid_receipt_identifier")
    try:
        identifier = UUID(value)
    except (ValueError, TypeError, AttributeError) as exc:
        raise BoundaryAuditError("invalid_receipt_identifier") from exc
    if str(identifier) != value:
        raise BoundaryAuditError("noncanonical_receipt_identifier")
    return value


def _unique(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise BoundaryAuditError("duplicate_receipt_key")
        data[key] = value
    return data


def _canonical(doc: dict) -> bytes:
    return json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode("utf-8")


@dataclass(frozen=True)
class ArchivedPreflight:
    evidence: ScopedWriteEvidence
    receipt_sha256: str
    state: str = "inert_preflight_only"

    @property
    def grants_execution(self) -> bool:
        return False


class WriteBoundaryAudit:
    """One immutable, source-free receipt per trusted preview (NOT a write log).

    The file checksum catches accidental corruption, not malicious local
    modifications. No attempt to infer Studio identity from this audit.
    """

    def __init__(self, root: str | Path) -> None:
        if not isinstance(root, (str, Path)) or not str(root).strip():
            raise BoundaryAuditError("explicit_private_audit_directory_required")
        self.root = Path(root).expanduser().absolute()
        self._guard = RLock()

    def _root(self) -> Path:
        if not self.root.is_dir() or self.root.is_symlink():
            raise BoundaryAuditError("private_audit_directory_must_preexist")
        for parent in (self.root, *self.root.parents):
            if parent.is_symlink() or (parent / ".git").exists():
                raise BoundaryAuditError("audit_directory_must_be_outside_git_and_symlinks")
        return self.root

    @staticmethod
    def _validate(doc: object) -> None:
        if (type(doc) is not dict or frozenset(doc) != _FIELDS
                or type(doc.get("schema_version")) is not int or doc["schema_version"] != 1
                or doc["state"] != "inert_preflight_only"):
            raise BoundaryAuditError("invalid_preflight_receipt_schema")
        _uid(doc["evidence_id"]); _uid(doc["preview_id"]); _uid(doc["observation_request_id"])
        if type(doc["target"]) is not list:
            raise BoundaryAuditError("invalid_target_encoding")
        try:
            validate_identity(doc["project"], tuple(doc["target"]), doc["script_class"])
        except Exception as exc:
            raise BoundaryAuditError("invalid_bound_scope_identity") from exc
        for item in ("expected_sha256", "proposed_sha256", "plan_fingerprint",
                     "action_fingerprint", "policy_fingerprint", "receipt_sha256"):
            if type(doc[item]) is not str or _SHA.fullmatch(doc[item]) is None:
                raise BoundaryAuditError("invalid_sha256_field")
        if doc["expected_sha256"] == doc["proposed_sha256"]:
            raise BoundaryAuditError("empty_write_candidate")
        for item in ("original_bytes", "proposed_bytes"):
            if type(doc[item]) is not int or not 0 <= doc[item] <= 65536:
                raise BoundaryAuditError("invalid_source_length")
        if doc["proposed_bytes"] == 0:
            raise BoundaryAuditError("empty_proposed_source")
        if type(doc["recorded_at"]) is not str or len(doc["recorded_at"]) > 60:
            raise BoundaryAuditError("invalid_receipt_timestamp")
        try:
            stamp = datetime.fromisoformat(doc["recorded_at"])
        except ValueError as exc:
            raise BoundaryAuditError("invalid_receipt_timestamp") from exc
        if stamp.tzinfo is None or stamp.utcoffset() is None:
            raise BoundaryAuditError("receipt_requires_aware_timestamp")
        unsigned = {k: v for k, v in doc.items() if k != "receipt_sha256"}
        if sha256(_canonical(unsigned)).hexdigest() != doc["receipt_sha256"]:
            raise BoundaryAuditError("preflight_receipt_digest_mismatch")

    def save(self, evidence: ScopedWriteEvidence, *, lock: StudioTargetLock) -> ArchivedPreflight:
        if type(evidence) is not ScopedWriteEvidence or type(lock) is not StudioTargetLock:
            raise BoundaryAuditError("trusted_evidence_and_target_lock_required")
        if not lock.held or lock.project != evidence.project or lock.target != evidence.target:
            raise BoundaryAuditError("matching_exclusive_target_lock_required")
        if lock.root == self.root:
            raise BoundaryAuditError("audit_and_target_lock_directories_must_differ")
        fields = asdict(evidence)
        fields["target"] = list(evidence.target)
        body = {"schema_version": 1, "state": "inert_preflight_only", **fields}
        body["receipt_sha256"] = sha256(_canonical(body)).hexdigest()
        self._validate(body)
        raw = _canonical(body)
        if not 0 < len(raw) <= _MAX:
            raise BoundaryAuditError("preflight_receipt_too_large")
        with self._guard:
            path = self._root() / (_uid(evidence.preview_id) + ".json")
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
            if hasattr(os, "O_BINARY"):
                flags |= os.O_BINARY
            if hasattr(os, "O_NOFOLLOW"):
                flags |= os.O_NOFOLLOW
            try:
                fd = os.open(path, flags, 0o600)
                with os.fdopen(fd, "wb") as stream:
                    stream.write(raw)
                    stream.flush()
                    os.fsync(stream.fileno())
            except OSError as exc:
                raise BoundaryAuditError("preflight_receipt_already_exists_or_cannot_be_stored") from exc
            if os.name == "posix":
                # Directory sync for durability where the platform supports it.
                directory_fd = None
                try:
                    directory_fd = os.open(self.root, os.O_RDONLY)
                    os.fsync(directory_fd)
                except OSError:
                    pass
                finally:
                    if directory_fd is not None:
                        os.close(directory_fd)
            return self.load(evidence.preview_id)

    def load(self, preview_id: str) -> ArchivedPreflight:
        with self._guard:
            file = self._root() / (_uid(preview_id) + ".json")
            if file.is_symlink() or not file.is_file():
                raise BoundaryAuditError("preflight_receipt_missing_or_symlink")
            raw = file.read_bytes()
            if not 0 < len(raw) <= _MAX:
                raise BoundaryAuditError("preflight_receipt_size_invalid")
            try:
                doc = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique,
                                 parse_constant=lambda _: (_ for _ in ()).throw(
                                     BoundaryAuditError("invalid_json_constant")))
            except (UnicodeError, TypeError, ValueError) as exc:
                raise BoundaryAuditError("invalid_preflight_receipt_json") from exc
            self._validate(doc)
            if doc["preview_id"] != preview_id:
                raise BoundaryAuditError("preflight_receipt_wrong_identity")
            fields = {k: v for k, v in doc.items() if k not in ("schema_version", "state", "receipt_sha256")}
            fields["target"] = tuple(fields["target"])
            return ArchivedPreflight(ScopedWriteEvidence(**fields), doc["receipt_sha256"])
