# ============================================================================
# ROBLOXAI | PRIVATE WORKFLOW CONTENT
# File: server/app/storage/workflow_artifacts.py
# Purpose: Immutable source/plan artifacts, addressed by exact UTF-8 SHA-256.
# Security: Off Git, exclusive creation, bounded reads, no model-owned paths.
# ============================================================================
from hashlib import sha256
import os
import re
import stat

from app.services.local_editor_session import private_directory
from app.storage.workflow_job_store import WorkflowStoreError


class WorkflowArtifacts:
    def __init__(self, directory):
        self.root = private_directory(directory) / 'artifacts'
        self.root.mkdir(mode=0o700, exist_ok=True)
        private_directory(self.root)

    def _path(self, key):
        if type(key) is not str or not re.fullmatch('[0-9a-f]{64}', key):
            raise WorkflowStoreError('workflow_content_hash_required')
        private_directory(self.root)
        return self.root / (key + '.utf8')

    def put(self, text):
        if type(text) is not str:
            raise WorkflowStoreError('workflow_artifact_text_required')
        raw = text.encode('utf-8')
        if not 0 <= len(raw) <= 262144:
            raise WorkflowStoreError('workflow_artifact_size_limit')
        key = sha256(raw).hexdigest()
        path = self._path(key)
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_BINARY', 0) | getattr(os, 'O_NOFOLLOW', 0)
        try:
            fd = os.open(path, flags, 0o600)
        except FileExistsError:
            if self.get(key) != text:
                raise WorkflowStoreError('workflow_artifact_hash_collision')
            return key
        try:
            with os.fdopen(fd, 'wb') as handle:
                handle.write(raw)
                handle.flush()
                os.fsync(handle.fileno())
        except BaseException:
            # Never remove an interrupted artifact and pretend it succeeded.
            # Its hash check quarantines it on the next read/recovery.
            raise
        return key

    def get(self, key):
        path = self._path(key)
        try:
            info = path.lstat()
            if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                    or getattr(info, 'st_file_attributes', 0) & 0x400 or not 0 <= info.st_size <= 262144):
                raise WorkflowStoreError('invalid_workflow_artifact_file')
            fd = os.open(path, os.O_RDONLY | getattr(os, 'O_BINARY', 0) | getattr(os, 'O_NOFOLLOW', 0))
            with os.fdopen(fd, 'rb') as handle:
                actual = os.fstat(handle.fileno())
                if (actual.st_dev, actual.st_ino) != (info.st_dev, info.st_ino) or actual.st_nlink != 1:
                    raise WorkflowStoreError('workflow_artifact_identity_changed')
                raw = handle.read(262145)
            if len(raw) > 262144 or sha256(raw).hexdigest() != key:
                raise WorkflowStoreError('damaged_workflow_artifact')
            return raw.decode('utf-8', errors='strict')
        except (OSError, UnicodeError) as exc:
            raise WorkflowStoreError('workflow_artifact_unavailable') from exc
