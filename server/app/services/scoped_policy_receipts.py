# ============================================================================
# ROBLOXAI | STEP 18.5C PHASE 2 SCOPED POLICY RECEIPT STORE
# File: server/app/services/scoped_policy_receipts.py
# Version: 0.1.0
# Purpose: Persist source-free, exact reviewed policy evidence for ONE
#          journaled disposable scoped CAS transaction outside Git.
# Security: Hash-linked evidence is not a MAC, signature or Studio attestation.
#           Store NEVER authorizes a write by itself.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
from threading import RLock
from uuid import UUID

from app.tools.scoped_cas_transport import ALLOWED_TARGETS, PROJECT

class ScopedPolicyReceiptError(RuntimeError):
    """Receipt missing, corrupt, redirected, or outside the fixed lab scope."""

_SHA = re.compile(r"[0-9a-f]{64}\Z", re.ASCII)
_MAX = 4096
_FIELDS = frozenset({"version", "transaction_id", "backup_id", "preview_id", "project",
                     "target", "script_class", "expected_sha256", "proposed_sha256",
                     "plan_fingerprint", "action_fingerprint", "policy_fingerprint",
                     "review_status", "created_at", "receipt_sha256"})


def _canonical(record: dict) -> bytes:
    return json.dumps(record, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":"), allow_nan=False).encode("ascii")


def _uuid(value: object) -> str:
    try:
        if type(value) is not str or str(UUID(value)) != value:
            raise ValueError("noncanonical_uuid")
    except (ValueError, TypeError, AttributeError) as exc:
        raise ScopedPolicyReceiptError("invalid_policy_identifier") from exc
    return value


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ScopedPolicyReceiptError("duplicate_policy_field")
        result[key] = value
    return result


@dataclass(frozen=True)
class ScopedPolicyReceipt:
    transaction_id: str
    backup_id: str
    preview_id: str
    project: str
    target: tuple[str, ...]
    script_class: str
    expected_sha256: str
    proposed_sha256: str
    plan_fingerprint: str
    action_fingerprint: str
    policy_fingerprint: str
    review_status: str
    receipt_sha256: str

    @property
    def grants_execution(self) -> bool:
        return False


class ScopedPolicyReceiptStore:
    def __init__(self, root: Path | str):
        if not isinstance(root, (str, Path)) or not str(root).strip():
            raise ScopedPolicyReceiptError("explicit_private_policy_directory_required")
        self.root = Path(root).expanduser().absolute()
        self._lock = RLock()

    def _root(self) -> Path:
        if not self.root.is_dir() or self.root.is_symlink():
            raise ScopedPolicyReceiptError("private_policy_directory_missing_or_symlink")
        for ancestor in (self.root, *self.root.parents):
            if ancestor.is_symlink() or (ancestor / ".git").exists():
                raise ScopedPolicyReceiptError("policy_receipts_must_be_outside_git")
        return self.root

    @staticmethod
    def _validate(doc: object) -> dict:
        if type(doc) is not dict or frozenset(doc) != _FIELDS or type(doc.get("version")) is not int or doc["version"] != 1:
            raise ScopedPolicyReceiptError("invalid_policy_receipt_schema")
        for key in ("transaction_id", "backup_id", "preview_id"):
            _uuid(doc[key])
        if doc["project"] != PROJECT or type(doc["project"]) is not str:
            raise ScopedPolicyReceiptError("wrong_policy_project")
        if type(doc["target"]) is not list or tuple(doc["target"]) not in ALLOWED_TARGETS:
            raise ScopedPolicyReceiptError("target_outside_scoped_allowlist")
        if doc["script_class"] != "ModuleScript" or doc["review_status"] != "authorized":
            raise ScopedPolicyReceiptError("unauthorized_policy_class_or_review")
        for key in ("expected_sha256", "proposed_sha256", "plan_fingerprint", "action_fingerprint",
                    "policy_fingerprint", "receipt_sha256"):
            if type(doc[key]) is not str or _SHA.fullmatch(doc[key]) is None:
                raise ScopedPolicyReceiptError("invalid_receipt_fingerprint")
        if doc["expected_sha256"] == doc["proposed_sha256"]:
            raise ScopedPolicyReceiptError("no_source_change")
        if type(doc["created_at"]) is not str or len(doc["created_at"]) > 60:
            raise ScopedPolicyReceiptError("invalid_policy_timestamp")
        try:
            when = datetime.fromisoformat(doc["created_at"])
        except ValueError as exc:
            raise ScopedPolicyReceiptError("invalid_policy_timestamp") from exc
        if when.tzinfo is None or when.utcoffset() is None:
            raise ScopedPolicyReceiptError("timezone_aware_policy_timestamp_required")
        unsigned = {k: v for k, v in doc.items() if k != "receipt_sha256"}
        if doc["receipt_sha256"] != sha256(_canonical(unsigned)).hexdigest():
            raise ScopedPolicyReceiptError("policy_receipt_integrity_mismatch")
        return doc

    def save(self, *, transaction_id: str, backup_id: str, preview_id: str,
             target: tuple[str, ...], expected_sha256: str, proposed_sha256: str,
             plan_fingerprint: str, action_fingerprint: str,
             policy_fingerprint: str) -> ScopedPolicyReceipt:
        doc = {"version": 1, "transaction_id": transaction_id, "backup_id": backup_id,
               "preview_id": preview_id, "project": PROJECT, "target": list(target),
               "script_class": "ModuleScript", "expected_sha256": expected_sha256,
               "proposed_sha256": proposed_sha256, "plan_fingerprint": plan_fingerprint,
               "action_fingerprint": action_fingerprint, "policy_fingerprint": policy_fingerprint,
               "review_status": "authorized", "created_at": datetime.now(timezone.utc).isoformat()}
        doc["receipt_sha256"] = sha256(_canonical(doc)).hexdigest()
        self._validate(doc)
        raw = _canonical(doc)
        if len(raw) > _MAX:
            raise ScopedPolicyReceiptError("policy_receipt_size_limit")
        with self._lock:
            path = self._root() / (_uuid(transaction_id) + ".json")
            try:
                flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
                if hasattr(os, "O_NOFOLLOW"):
                    flags |= os.O_NOFOLLOW
                fd = os.open(path, flags, 0o600)
                with os.fdopen(fd, "wb") as f:
                    f.write(raw)
                    f.flush()
                    os.fsync(f.fileno())
            except OSError as exc:
                raise ScopedPolicyReceiptError("cannot_durably_create_policy_receipt") from exc
            # Commit the newly created directory entry too, when supported.
            # On Windows fsync of a directory is not portable; file fsync and
            # O_EXCL still provide the available conservative local boundary.
            if os.name == "posix":
                try:
                    root_fd = os.open(self.root, os.O_RDONLY)
                    try:
                        os.fsync(root_fd)
                    finally:
                        os.close(root_fd)
                except OSError as exc:
                    raise ScopedPolicyReceiptError("cannot_fsync_policy_directory") from exc
            return self.load(transaction_id)

    def load(self, transaction_id: str) -> ScopedPolicyReceipt:
        with self._lock:
            path = self._root() / (_uuid(transaction_id) + ".json")
            if path.is_symlink() or not path.is_file():
                raise ScopedPolicyReceiptError("missing_or_linked_policy_receipt")
            info = path.stat(follow_symlinks=False)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not 0 < info.st_size <= _MAX:
                raise ScopedPolicyReceiptError("invalid_policy_receipt_file_identity")
            try:
                doc = json.loads(path.read_bytes().decode("ascii"), object_pairs_hook=_unique,
                                 parse_constant=lambda _: (_ for _ in ()).throw(ScopedPolicyReceiptError("invalid_number")))
            except (UnicodeError, ValueError, TypeError) as exc:
                raise ScopedPolicyReceiptError("invalid_policy_receipt_json") from exc
            self._validate(doc)
            if doc["transaction_id"] != transaction_id:
                raise ScopedPolicyReceiptError("policy_transaction_mismatch")
            return ScopedPolicyReceipt(doc["transaction_id"], doc["backup_id"], doc["preview_id"],
                                       doc["project"], tuple(doc["target"]), doc["script_class"],
                                       doc["expected_sha256"], doc["proposed_sha256"],
                                       doc["plan_fingerprint"], doc["action_fingerprint"],
                                       doc["policy_fingerprint"], doc["review_status"], doc["receipt_sha256"])
