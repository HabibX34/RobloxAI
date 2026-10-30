# ============================================================================
# ROBLOXAI | STEP 18.4 DURABLE SANDBOX POLICY EVIDENCE RECEIPTS
# File: server/app/services/sandbox_policy_receipts.py
# Version: 0.1.0
# Purpose: Atomically persist source-free policy + exact review fingerprints
#          for each journaled disposable Studio CAS transaction.
# Security: Integrity hashes are corruption evidence, NOT signatures or an
#           independent identity attestation. No source or secrets stored.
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
from uuid import UUID

from app.tools.studio_cas_lab_contract import SANDBOX_TARGET, ORIGINAL_SHA256, PROPOSED_SHA256


class PolicyReceiptError(RuntimeError):
    """Trusted policy evidence could not be safely saved or validated."""


_SHA = re.compile(r"[0-9a-f]{64}\Z")
_MAX = 4096
_FIELDS = frozenset({
    "schema_version", "transaction_id", "operation", "backup_id", "preview_id",
    "project_name", "target", "expected_sha256", "proposed_sha256",
    "plan_fingerprint", "action_fingerprint", "policy_fingerprint",
    "review_status", "created_at", "receipt_sha256",
})


def _canon(doc: dict) -> bytes:
    return json.dumps(doc, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def _uuid(value: object) -> str:
    if type(value) is not str:
        raise PolicyReceiptError("invalid_transaction_identifier")
    try:
        parsed = UUID(value)
    except (ValueError, AttributeError) as exc:
        raise PolicyReceiptError("invalid_transaction_identifier") from exc
    if str(parsed) != value:
        raise PolicyReceiptError("noncanonical_transaction_identifier")
    return value


def _unique(pairs):
    doc = {}
    for key, value in pairs:
        if key in doc:
            raise PolicyReceiptError("duplicate_receipt_field")
        doc[key] = value
    return doc


@dataclass(frozen=True)
class PolicyReceipt:
    transaction_id: str
    operation: str
    backup_id: str
    preview_id: str
    project_name: str
    target: tuple[str, ...]
    expected_sha256: str
    proposed_sha256: str
    plan_fingerprint: str
    action_fingerprint: str
    policy_fingerprint: str
    review_status: str
    created_at: str
    receipt_sha256: str

    @property
    def grants_studio_execution(self) -> bool:
        return False


class SandboxPolicyReceiptStore:
    """Strict, off-Git, one-file-per-transaction local evidence archive."""

    def __init__(self, root: str | Path) -> None:
        if not isinstance(root, (str, Path)) or not str(root).strip():
            raise PolicyReceiptError("explicit_policy_receipt_directory_required")
        self.root = Path(root).expanduser().absolute()
        self._lock = RLock()

    def _root(self) -> Path:
        if self.root.is_symlink() or not self.root.is_dir():
            raise PolicyReceiptError("policy_receipt_directory_missing_or_symlink")
        for parent in (self.root, *self.root.parents):
            if (parent / ".git").exists() or parent.is_symlink():
                raise PolicyReceiptError("policy_receipts_must_stay_outside_git_and_symlinks")
        return self.root

    @staticmethod
    def _validate(doc: dict) -> None:
        if type(doc) is not dict or frozenset(doc) != _FIELDS or doc.get("schema_version") != 1 or type(doc["schema_version"]) is not int:
            raise PolicyReceiptError("invalid_policy_receipt_schema")
        _uuid(doc["transaction_id"]); _uuid(doc["backup_id"]); _uuid(doc["preview_id"])
        if doc["operation"] not in ("apply", "restore") or type(doc["operation"]) is not str:
            raise PolicyReceiptError("invalid_policy_operation")
        if doc["project_name"] != "DISPOSABLE_SANDBOX_LAB_ONLY":
            raise PolicyReceiptError("invalid_policy_project")
        if type(doc["target"]) is not list or doc["target"] != list(SANDBOX_TARGET):
            raise PolicyReceiptError("invalid_policy_target")
        expected, proposed = ((ORIGINAL_SHA256, PROPOSED_SHA256) if doc["operation"] == "apply" else
                              (PROPOSED_SHA256, ORIGINAL_SHA256))
        if doc["expected_sha256"] != expected or doc["proposed_sha256"] != proposed:
            raise PolicyReceiptError("invalid_policy_fixture_hashes")
        for key in ("plan_fingerprint", "action_fingerprint", "policy_fingerprint", "receipt_sha256"):
            if type(doc[key]) is not str or _SHA.fullmatch(doc[key]) is None:
                raise PolicyReceiptError("invalid_policy_fingerprint")
        if doc["review_status"] != "authorized":
            raise PolicyReceiptError("explicit_human_review_missing")
        if type(doc["created_at"]) is not str or len(doc["created_at"]) > 60:
            raise PolicyReceiptError("invalid_policy_timestamp")
        try:
            when = datetime.fromisoformat(doc["created_at"])
        except ValueError as exc:
            raise PolicyReceiptError("invalid_policy_timestamp") from exc
        if when.tzinfo is None or when.utcoffset() is None:
            raise PolicyReceiptError("policy_timestamp_must_be_aware")
        body = {k: v for k, v in doc.items() if k != "receipt_sha256"}
        if doc["receipt_sha256"] != hashlib.sha256(_canon(body)).hexdigest():
            raise PolicyReceiptError("policy_receipt_hash_mismatch")

    @staticmethod
    def _from(doc: dict) -> PolicyReceipt:
        return PolicyReceipt(doc["transaction_id"], doc["operation"], doc["backup_id"],
                             doc["preview_id"], doc["project_name"], tuple(doc["target"]),
                             doc["expected_sha256"], doc["proposed_sha256"],
                             doc["plan_fingerprint"], doc["action_fingerprint"],
                             doc["policy_fingerprint"], doc["review_status"],
                             doc["created_at"], doc["receipt_sha256"])

    def save(self, *, transaction_id: str, operation: str, backup_id: str,
             preview_id: str, plan_fingerprint: str, action_fingerprint: str,
             policy_fingerprint: str) -> PolicyReceipt:
        """Write once; O_EXCL+fsync; no update/removal on authorization changes."""
        doc = {
            "schema_version": 1, "transaction_id": transaction_id,
            "operation": operation, "backup_id": backup_id,
            "preview_id": preview_id, "project_name": "DISPOSABLE_SANDBOX_LAB_ONLY",
            "target": list(SANDBOX_TARGET),
            "expected_sha256": ORIGINAL_SHA256 if operation == "apply" else PROPOSED_SHA256,
            "proposed_sha256": PROPOSED_SHA256 if operation == "apply" else ORIGINAL_SHA256,
            "plan_fingerprint": plan_fingerprint, "action_fingerprint": action_fingerprint,
            "policy_fingerprint": policy_fingerprint, "review_status": "authorized",
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        doc["receipt_sha256"] = hashlib.sha256(_canon(doc)).hexdigest()
        self._validate(doc)
        raw = _canon(doc)
        if len(raw) > _MAX:
            raise PolicyReceiptError("policy_receipt_too_large")
        with self._lock:
            path = self._root() / (transaction_id + ".json")
            try:
                fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(fd, "wb") as stream:
                    stream.write(raw)
                    stream.flush()
                    os.fsync(stream.fileno())
            except OSError as exc:
                raise PolicyReceiptError("cannot_durably_store_policy_receipt") from exc
            if os.name == "posix":
                try:
                    fd = os.open(self.root, os.O_RDONLY)
                    try:
                        os.fsync(fd)
                    finally:
                        os.close(fd)
                except OSError:
                    pass
            return self.load(transaction_id)

    def load(self, transaction_id: str) -> PolicyReceipt:
        with self._lock:
            path = self._root() / (_uuid(transaction_id) + ".json")
            if path.is_symlink() or not path.is_file():
                raise PolicyReceiptError("policy_receipt_missing_or_symlink")
            raw = path.read_bytes()
            if not 0 < len(raw) <= _MAX:
                raise PolicyReceiptError("policy_receipt_size_invalid")
            try:
                doc = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique,
                                 parse_constant=lambda _: (_ for _ in ()).throw(PolicyReceiptError("invalid_constant")))
            except (UnicodeError, ValueError, TypeError) as exc:
                raise PolicyReceiptError("invalid_policy_receipt_json") from exc
            self._validate(doc)
            if doc["transaction_id"] != transaction_id:
                raise PolicyReceiptError("policy_receipt_identity_mismatch")
            return self._from(doc)
