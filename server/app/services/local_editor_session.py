# ============================================================================
# ROBLOXAI | EXPLICIT TRUSTED LOCAL EDITOR LIFECYCLE
# File: server/app/services/local_editor_session.py
# Purpose: Private ownership/quarantine checks before either listener exists.
# Security: No default startup, model-owned scope, journal reset or replay.
# ============================================================================
from pathlib import Path
from threading import RLock

from app.services.backup_vault import BackupVault
from app.services.trusted_local_editor import TrustedLocalEditor
from app.services.write_target_lock import StudioTargetLock
from app.storage.local_editor_journal import LocalEditorJournal
from app.tools.exclusive_studio_bridge import ExclusiveLocalStudioBridgeServer
from app.tools.local_editor_channel import LocalEditorChannel, LocalEditorServer
from app.tools.local_editor_contract import EditorError, EditorScope
from app.tools.studio_bridge import StudioBridge


def private_directory(value):
    """Validate an existing private root before creating child files."""
    root = Path(value).expanduser().absolute()
    if not root.is_dir():
        raise EditorError("private_directory_must_preexist")
    for part in (root, *root.parents):
        info = part.lstat()
        if part.is_symlink() or getattr(info, "st_file_attributes", 0) & 0x400 or (part / ".git").exists():
            raise EditorError("private_off_git_directory_required")
    return root


class LocalEditorSession:
    def __init__(self, scope, directory, *, enabled=False, read_port=8765, editor_port=8767,
                 read_token=None, editor_token=None, reconcile_only=False):
        if type(enabled) is not bool or not enabled or type(scope) is not EditorScope:
            raise EditorError("explicit_trusted_local_editor_opt_in_required")
        if type(reconcile_only) is not bool:
            raise EditorError("explicit_reconciliation_mode_required")
        self.reconcile_only = reconcile_only
        self.scope, self.root = scope, private_directory(directory)
        if read_port == editor_port and read_port != 0:
            raise EditorError("separate_read_and_editor_ports_required")
        for name in ("locks", "backups"):
            child = self.root / name
            child.mkdir(mode=0o700, exist_ok=True)
            private_directory(child)
        self.owner = StudioTargetLock(self.root / "locks", project="RobloxAI_LocalEditorHost",
                                      target=("ServerStorage", "RobloxAI_HostOwnership"))
        self.read_server = self.editor_server = self.editor = None
        self._graph_lock = RLock()
        self.bridge = self.channel = None
        self.owner.acquire()
        try:
            self.journal = LocalEditorJournal(self.root)
            if self.journal.unresolved() and not reconcile_only:
                raise EditorError("unresolved_editor_intent_blocks_restart_before_listeners")
            self.vault = BackupVault(self.root / "backups")
            self.bridge = StudioBridge(pairing_token=read_token)
            self.channel = LocalEditorChannel(self.bridge, scope, enabled=True, pairing_token=editor_token,
                                              allow_commands=not reconcile_only)
            self.read_server = ExclusiveLocalStudioBridgeServer(self.bridge, port=read_port)
            self.editor_server = LocalEditorServer(self.channel, port=editor_port)
            self.read_server.start()
            self.editor_server.start()
        except BaseException:
            self.close()
            raise

    def __repr__(self):
        return "LocalEditorSession(<private owned session>)"

    @property
    def local_pairing_code(self):
        # The caller may display this only in its private setup console.
        return self.bridge.pairing_token + "|" + self.channel.pairing_token_for_local_console_only

    def dispatcher(self, gate):
        with self._graph_lock:
            if self.reconcile_only:
                raise EditorError("reconciliation_session_has_no_editor_dispatcher")
            if self.editor is not None or gate._vault is not self.vault:
                raise EditorError("one_matching_backup_graph_required")
            self.editor = TrustedLocalEditor(gate, self.channel, self.journal, lock_dir=self.root / "locks")
            return self.editor

    def retire_dispatcher(self, editor):
        """Only the current idle graph can release this session's slot."""
        with self._graph_lock:
            if editor is not self.editor or editor is None:
                raise EditorError('current_editor_graph_required')
            editor.retire()
            self.editor = None

    def close(self):
        try:
            if self.editor is not None:
                self.editor.close()
        finally:
            try:
                if self.editor_server is not None:
                    self.editor_server.close()
            finally:
                try:
                    if self.read_server is not None:
                        self.read_server.close()
                    elif self.bridge is not None:
                        self.bridge.stop()
                finally:
                    self.owner.release()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
