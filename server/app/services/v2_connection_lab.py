# ============================================================================
# ROBLOXAI | V2 CONNECTION-ONLY STUDIO LAB HOST
# File: server/app/services/v2_connection_lab.py
# Version: 0.1.0
# Purpose: Own a read Bridge and one short bound connection-only peer window.
# Notes: Never enqueues reads/writes. Journals remain diagnostic and unresolved.
# ============================================================================
from contextlib import ExitStack
from pathlib import Path
import time
import threading
from app.tools.studio_bridge import StudioBridge,LocalStudioBridgeServer
from app.services.readonly_bridge_snapshot import ReadonlyBridgeSnapshotAdapter
from app.services.v2_host_binding import HostReadBinding,CorrelationJournal
from app.tools.v2_session_prototype import SessionPrototype,PrototypeJournal,LocalPrototypeServer


class ConnectionLabError(RuntimeError):
    """Fixed codes, no private paths/credentials/peer data."""


class ConnectionLab:
    def __init__(self,directory,*,read_port=8765,peer_port=8769,run_seconds=20):
        if type(run_seconds) is not int or not 1<=run_seconds<=20:
            raise ConnectionLabError('bounded_window_required')
        self.directory=Path(directory);self.read_port=read_port;self.peer_port=peer_port
        self.run_seconds=run_seconds;self._stack=None;self.coordinator=None;self.peer=None

    def __repr__(self):return 'ConnectionLab(<private setup redacted; no commands>)'

    def __enter__(self):
        if self._stack is not None:raise ConnectionLabError("already_entered")
        stack=ExitStack();self._stack=stack
        try:
            self.journal=PrototypeJournal(self.directory);stack.callback(self.journal.close)
            self.trace=CorrelationJournal(self.directory);stack.callback(self.trace.close)
            if self.journal.unresolved() or self.trace.unresolved():
                raise ConnectionLabError('journal_quarantined')
            self.bridge=StudioBridge();stack.callback(self.bridge.stop)
            self.read_server=LocalStudioBridgeServer(self.bridge,port=self.read_port)
            stack.callback(self.read_server.close);self.read_server.start()
            return self
        except Exception:
            stack.close();self._stack=None
            raise ConnectionLabError('lab_setup_failed_or_quarantined') from None

    def arm(self):
        if self._stack is None or self.coordinator is not None:
            raise ConnectionLabError('single_arm_only')
        if not self.bridge.connected:raise ConnectionLabError('read_bridge_not_paired')
        try:
            self.binding=HostReadBinding(ReadonlyBridgeSnapshotAdapter(bridge=self.bridge,
                ttl_ms=30000,max_activity_age_ms=5000))
            self.coordinator=SessionPrototype(enabled=True,journal=self.journal,
                host_binding=self.binding,correlation=self.trace)
            self._stack.callback(self.coordinator.close)
            self.peer=LocalPrototypeServer(self.coordinator,port=self.peer_port)
            self._stack.callback(self.peer.close);self.peer.start()
            self.deadline=time.monotonic()+self.run_seconds
            self.watchdog=threading.Timer(self.run_seconds,self.coordinator.close)
            self.watchdog.daemon=True
            self._stack.callback(self.watchdog.cancel)
            self.watchdog.start()
            return self.coordinator.local_pairing_material()
        except Exception:
            self.close()
            raise ConnectionLabError('arm_failed') from None

    def finished(self):
        if self.coordinator is None:raise ConnectionLabError('not_armed')
        if time.monotonic()>=self.deadline or not self.binding.current():
            self.coordinator.close()
        return self.coordinator.status()['closed']

    def finish(self):
        if self.coordinator is None:raise ConnectionLabError('not_armed')
        self.coordinator.close()
        return {**self.trace.summary(),'commands_enabled':False,'lease_granted':False,
                'independently_attested':False,'atomic_crash_fence_proven':False}

    def close(self):
        if self._stack is not None:
            stack,self._stack=self._stack,None
            stack.close()

    def __exit__(self,*args):self.close()
