# -----------------============================-----------------
# ROBLOXAI | SAFE WRITE PREPARATION — LOCAL BACKUP VAULT
# File: server/app/services/backup_vault.py
# Version: 0.1.0  (development Step 17)
# Purpose: Explicit, atomic local backups of trusted source snapshots,
#          plus source-hash-guarded, NONEXECUTING recovery drafts.
# Security: Backups may contain secrets. Never commit to Git or send to LLM.
#          No Roblox Studio write/read is performed by this module.
# -----------------============================-----------------

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from uuid import UUID, uuid4

from app.services.change_preview_service import (
    ChangeConflictError, PreviewError, RollbackDraft, ScriptChangePreview,
    validate_script_receipt,
)
from app.tools import studio_contract as contract
from app.tools.studio_inspection import InspectionReceipt

_FORMAT_VERSION = 1
_MAX_ARCHIVE_BYTES = 160_000
_FIELDS = frozenset({
    "format_version", "backup_id", "created_at", "project_name", "target", "script_class",
    "proposal_id", "step_id", "batch_id", "action_id", "plan_fingerprint",
    "action_fingerprint", "preview_id", "expected_sha256", "proposed_sha256",
    "original_source", "source_bytes", "content_sha256",
})


class BackupError(RuntimeError):
    """A local backup cannot be saved, validated or recovered safely."""


@dataclass(frozen=True)
class BackupRecord:
    """Verified local archive contents; raw Luau is hidden from repr."""

    backup_id: str
    target: tuple[str, ...]
    script_class: str
    expected_sha256: str
    proposed_sha256: str
    original_source: str = field(repr=False)
    project_name: str | None = None
    action_fingerprint: str = ""
    plan_fingerprint: str = ""
    created_at: str = ""
    preview_id: str = ""

    @property
    def can_execute(self) -> bool:
        return False


class BackupVault:
    """Persist immutable per-preview snapshots only on an EXPLICIT save call.

    Root must be a trusted local directory chosen by the developer. The
    recommended location is OUTSIDE the RobloxAI Git checkout. A staging
    file is fsynced before same-directory atomic replace. Interrupted
    `.pending` files are never considered valid backups.

    The embedded content hash detects accidental corruption; it is NOT an
    authenticated signature against a malicious local process. Files contain
    raw Luau and must be protected as sensitive information.
    """

    def __init__(self, root: str | Path, *, max_records: int = 1000) -> None:
        if not isinstance(root, (str, Path)) or not str(root).strip():
            raise ValueError("A concrete backup directory must be explicitly provided")
        if type(max_records) is not int or not 1 <= max_records <= 10000:
            raise ValueError("max_records must be an integer from 1 to 10000")
        self.root = Path(root).expanduser().absolute()
        self.max_records = max_records
        self._lock = RLock()

    def _directory(self) -> Path:
        # Fail closed if the directory does not exist, is a symlink, or is a
        # regular file. Creation requires a separate, explicit user action.
        if self.root.is_symlink() or not self.root.is_dir():
            raise BackupError("Backup directory must already exist and must not be a symlink")
        # Backups contain potentially private script source; accidentally
        # storing one under a Git checkout risks publishing it with `git add`.
        # Detect both ordinary repositories and linked-worktree `.git` files.
        for parent in (self.root, *self.root.parents):
            if (parent / ".git").exists():
                raise BackupError("Backup directory must be outside Git repositories")
        return self.root

    @staticmethod
    def _id(backup_id: str) -> str:
        if type(backup_id) is not str:
            raise BackupError("Invalid backup identifier")
        try:
            parsed = UUID(backup_id)
        except (ValueError, AttributeError) as exc:
            raise BackupError("Backup ID must be a canonical UUID") from exc
        if str(parsed) != backup_id:
            raise BackupError("Backup ID must be canonical lowercase UUID")
        return backup_id

    @staticmethod
    def _canonical(document: dict) -> bytes:
        try:
            return json.dumps(document, ensure_ascii=False, sort_keys=True,
                              separators=(",", ":"), allow_nan=False).encode("utf-8")
        except (ValueError, UnicodeError, TypeError) as exc:
            raise BackupError("Cannot encode a valid UTF-8 backup") from exc

    def save(self, preview: ScriptChangePreview) -> BackupRecord:
        """Atomically save one original source snapshot; never apply a patch.

        A file is created ONLY when this method is explicitly invoked. The
        source is bound to exact plan/action fingerprint metadata for audit.
        """
        if type(preview) is not ScriptChangePreview:
            raise BackupError("Only trusted ScriptChangePreview records can be backed up")
        try:
            raw = preview.original_source.encode("utf-8")
            proposed = preview.proposed_source.encode("utf-8")
        except UnicodeError as exc:
            raise BackupError("Luau source must be valid UTF-8") from exc
        if len(raw) > contract.MAX_SCRIPT_SOURCE_BYTES or len(proposed) > contract.MAX_SCRIPT_SOURCE_BYTES:
            raise BackupError("Backup source exceeds protocol limit")
        if (
            hashlib.sha256(raw).hexdigest() != preview.expected_sha256
            or hashlib.sha256(proposed).hexdigest() != preview.proposed_sha256
            or preview.original_bytes != len(raw)
        ):
            raise BackupError("Preview source hashes or byte counts do not match")
        try:
            contract.make_request("studio.read_script", preview.target)
        except contract.StudioProtocolError as exc:
            raise BackupError("Invalid backup target") from exc
        with self._lock:
            root = self._directory()
            if len(self.list_ids()) >= self.max_records:
                raise BackupError("Backup vault record limit reached")
            identifier = str(uuid4())
            document = {
                "format_version": _FORMAT_VERSION,
                "backup_id": identifier,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "project_name": preview.project_name,
                "target": list(preview.target),
                "script_class": preview.script_class,
                "proposal_id": preview.proposal_id,
                "step_id": preview.step_id,
                "batch_id": preview.batch_id,
                "action_id": preview.action_id,
                "plan_fingerprint": preview.plan_fingerprint,
                "action_fingerprint": preview.action_fingerprint,
                "preview_id": preview.preview_id,
                "expected_sha256": preview.expected_sha256,
                "proposed_sha256": preview.proposed_sha256,
                "original_source": preview.original_source,
                "source_bytes": len(raw),
            }
            document["content_sha256"] = hashlib.sha256(self._canonical(document)).hexdigest()
            encoded = self._canonical(document)
            if len(encoded) > _MAX_ARCHIVE_BYTES:
                raise BackupError("Archive exceeds maximum serialized size")
            final = root / f"{identifier}.json"
            staged = root / f".{identifier}.{uuid4()}.pending"
            if final.exists():
                raise BackupError("Refusing to replace an existing backup")
            descriptor: int | None = None
            try:
                # O_EXCL avoids reusing another process's partially created
                # staging file; 0600 restricts Unix file modes when available.
                descriptor = os.open(staged, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                with os.fdopen(descriptor, "wb") as stream:
                    descriptor = None
                    stream.write(encoded)
                    stream.flush()
                    os.fsync(stream.fileno())
                if final.exists():
                    raise BackupError("Backup UUID collision; no overwrite allowed")
                os.replace(staged, final)
            finally:
                if descriptor is not None:
                    os.close(descriptor)
                if staged.exists():
                    staged.unlink()
            return self.load(identifier)

    @staticmethod
    def _unique_keys(pairs: list[tuple[str, object]]) -> dict:
        output: dict = {}
        for key, value in pairs:
            if key in output:
                raise BackupError("Duplicate field in backup")
            output[key] = value
        return output

    def load(self, backup_id: str) -> BackupRecord:
        """Validate all bytes, metadata and hashes before exposing source."""
        identifier = self._id(backup_id)
        with self._lock:
            root = self._directory()
            filename = root / f"{identifier}.json"
            if filename.is_symlink() or not filename.is_file():
                raise BackupError("Backup is missing or is a symbolic link")
            try:
                if filename.stat().st_size > _MAX_ARCHIVE_BYTES:
                    raise BackupError("Backup file exceeds size limit")
                raw = filename.read_bytes()
                if not raw or len(raw) > _MAX_ARCHIVE_BYTES:
                    raise BackupError("Backup file is empty or too large")
                doc = json.loads(raw.decode("utf-8"), object_pairs_hook=self._unique_keys,
                                 parse_constant=lambda _: (_ for _ in ()).throw(BackupError("Invalid JSON constant")))
            except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
                raise BackupError("Backup cannot be read as strict UTF-8 JSON") from exc
            if type(doc) is not dict or set(doc) != _FIELDS:
                raise BackupError("Backup record has missing or extra fields")
            signature = doc["content_sha256"]
            if type(signature) is not str or len(signature) != 64 or any(ch not in "0123456789abcdef" for ch in signature):
                raise BackupError("Invalid backup content digest")
            unsigned = dict(doc)
            del unsigned["content_sha256"]
            if hashlib.sha256(self._canonical(unsigned)).hexdigest() != signature:
                raise BackupError("Backup file content hash mismatch")
            if doc["format_version"] != _FORMAT_VERSION or type(doc["format_version"]) is not int:
                raise BackupError("Unsupported backup archive version")
            if doc["backup_id"] != identifier:
                raise BackupError("Backup ID does not match filename")
            source = doc["original_source"]
            if type(source) is not str:
                raise BackupError("Backup source must be text")
            try:
                source_bytes = source.encode("utf-8")
            except UnicodeError as exc:
                raise BackupError("Backup source is not valid UTF-8") from exc
            if len(source_bytes) > contract.MAX_SCRIPT_SOURCE_BYTES or len(source_bytes) != doc["source_bytes"] or type(doc["source_bytes"]) is not int:
                raise BackupError("Backup source byte count is invalid")
            if hashlib.sha256(source_bytes).hexdigest() != doc["expected_sha256"]:
                raise BackupError("Original source digest does not match source")
            for name in ("expected_sha256", "proposed_sha256", "plan_fingerprint", "action_fingerprint"):
                value = doc[name]
                if type(value) is not str or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
                    raise BackupError(f"Invalid {name}")
            if type(doc["target"]) is not list or not all(type(s) is str for s in doc["target"]):
                raise BackupError("Backup target must contain canonical path segments")
            try:
                target = tuple(doc["target"])
                contract.make_request("studio.read_script", target)
            except contract.StudioProtocolError as exc:
                raise BackupError("Invalid target in saved backup") from exc
            if doc["script_class"] not in ("Script", "LocalScript", "ModuleScript"):
                raise BackupError("Backup script class is not supported")
            for name in ("proposal_id", "step_id", "batch_id", "action_id", "preview_id", "created_at"):
                if type(doc[name]) is not str or not doc[name] or len(doc[name]) > 150:
                    raise BackupError(f"Invalid metadata: {name}")
            if doc["project_name"] is not None and (type(doc["project_name"]) is not str or len(doc["project_name"]) > 150):
                raise BackupError("Invalid project label")
            return BackupRecord(
                identifier, target, doc["script_class"], doc["expected_sha256"],
                doc["proposed_sha256"], source, doc["project_name"],
                doc["action_fingerprint"], doc["plan_fingerprint"],
                doc["created_at"], doc["preview_id"],
            )

    def list_ids(self) -> tuple[str, ...]:
        """Return metadata-only names; neither read nor leak source text."""
        root = self._directory()
        identifiers: list[str] = []
        for item in root.glob("*.json"):
            try:
                self._id(item.stem)
                identifiers.append(item.stem)
            except BackupError:
                continue
        return tuple(sorted(identifiers))

    def propose_recovery(self, backup_id: str, current_receipt: InspectionReceipt) -> RollbackDraft:
        """Propose, but NEVER execute, a guarded recovery after restart.

        A matching post-change hash is a precondition for FUTURE rollback,
        not proof that RobloxAI wrote the source. If Studio has diverged,
        fail closed so new human edits are not silently overwritten.
        """
        record = self.load(backup_id)
        try:
            source, current_hash, observed_class, _ = validate_script_receipt(
                current_receipt, record.target,
                clock=lambda: datetime.now(timezone.utc), max_age_seconds=120,
            )
        except PreviewError as exc:
            raise BackupError("Current Studio source is not validated for recovery") from exc
        if observed_class != record.script_class:
            raise ChangeConflictError("Script class changed since backup")
        if current_hash != record.proposed_sha256:
            raise ChangeConflictError("Studio source differs from backed-up change; no silent rollback")
        if current_hash == record.expected_sha256:
            raise BackupError("Backup has no source change to recover")
        return RollbackDraft(
            target=record.target, script_class=record.script_class,
            original_source=record.original_source,
            expected_current_sha256=record.proposed_sha256,
            restore_sha256=record.expected_sha256,
            backup_reference=record.backup_id,
            observed_request_id=current_receipt.request.request_id,
        )
