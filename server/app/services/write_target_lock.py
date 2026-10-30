# ============================================================================
# ROBLOXAI | STEP 18.5A CROSS-PROCESS TARGET LOCK
# File: server/app/services/write_target_lock.py
# Version: 0.1.0
# Purpose: Hold an OS-backed exclusive lock for one exact project/script.
# Security: No network, Studio execution, stale-lock breaking or lock deletion.
# ============================================================================

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import stat
from threading import RLock

from app.services.write_boundary_scope import validate_identity


class TargetLockError(RuntimeError):
    """Exclusive process-wide ownership of the exact target was not obtained."""


_REGISTRY_LOCK = RLock()
_REGISTRY: set[str] = set()


def _root(path: Path) -> Path:
    if not path.is_dir() or path.is_symlink():
        raise TargetLockError("private_lock_directory_must_preexist_without_symlink")
    for parent in (path, *path.parents):
        if parent.is_symlink() or (parent / ".git").exists():
            raise TargetLockError("lock_directory_must_be_outside_git_and_symlinks")
    return path


def _key(project: str, target: tuple[str, ...]) -> str:
    validate_identity(project, target, "ModuleScript")  # validates path independent of real class
    raw = json.dumps([project, list(target)], separators=(",", ":"), ensure_ascii=True).encode("ascii")
    return hashlib.sha256(raw).hexdigest()


class StudioTargetLock:
    """Exclusive lock across Python processes on both Windows and POSIX.

    The lock *file persists* after unlock. Never delete or rename it, since
    doing so can create two independent locks for the same logical target.
    A crashed process releases its kernel lock. A future real write dispatcher
    must ALSO inspect durable journal state before trusting the free lock.
    """

    def __init__(self, root: str | Path, *, project: str, target: tuple[str, ...]) -> None:
        if not isinstance(root, (str, Path)) or not str(root).strip():
            raise TargetLockError("explicit_private_lock_directory_required")
        self.root = Path(root).expanduser().absolute()
        self.project = project
        self.target = target
        self.key = _key(project, target)
        self.path = self.root / (self.key + ".lock")
        self._fd: int | None = None

    @property
    def held(self) -> bool:
        return self._fd is not None

    def acquire(self) -> "StudioTargetLock":
        if self._fd is not None:
            raise TargetLockError("lock_already_held")
        root = _root(self.root)
        name = str(self.path)
        with _REGISTRY_LOCK:
            if name in _REGISTRY:
                raise TargetLockError("target_already_locked_in_this_process")
            flags = os.O_RDWR | os.O_CREAT
            if hasattr(os, "O_BINARY"):
                flags |= os.O_BINARY
            if hasattr(os, "O_NOFOLLOW"):
                flags |= os.O_NOFOLLOW
            if self.path.is_symlink():
                raise TargetLockError("symlinked_lock_file_refused")
            try:
                fd = os.open(self.path, flags, 0o600)
            except OSError as exc:
                raise TargetLockError("lock_file_cannot_be_opened") from exc
            try:
                info = os.fstat(fd)
                disk = self.path.stat(follow_symlinks=False)
                if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                        or not stat.S_ISREG(disk.st_mode)
                        or (info.st_dev, info.st_ino) != (disk.st_dev, disk.st_ino)):
                    raise TargetLockError("lock_file_identity_or_link_count_invalid")
                if info.st_size == 0:
                    os.write(fd, b"\0")
                    os.fsync(fd)
                if os.name == "nt":
                    import msvcrt
                    os.lseek(fd, 0, os.SEEK_SET)
                    try:
                        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                    except OSError as exc:
                        raise TargetLockError("target_lock_busy") from exc
                else:
                    import fcntl
                    try:
                        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    except (OSError, BlockingIOError) as exc:
                        raise TargetLockError("target_lock_busy") from exc
                if _root(root) != root or self.path.is_symlink():
                    raise TargetLockError("lock_path_changed_during_acquisition")
                self._fd = fd
                _REGISTRY.add(name)
                return self
            except BaseException:
                os.close(fd)
                raise

    def release(self) -> None:
        fd = self._fd
        if fd is None:
            return
        with _REGISTRY_LOCK:
            # Keep the kernel lock until after we remove the process registry
            # entry, both operations serialized by the same local mutex.
            try:
                if os.name == "nt":
                    import msvcrt
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(fd, fcntl.LOCK_UN)
            finally:
                os.close(fd)
                self._fd = None
                _REGISTRY.discard(str(self.path))

    def __enter__(self) -> "StudioTargetLock":
        return self.acquire()

    def __exit__(self, exc_type, exc, tb) -> None:
        self.release()
