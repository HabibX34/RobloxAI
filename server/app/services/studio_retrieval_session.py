# -----------------============================-----------------
# ROBLOXAI | EXPLICIT READ-ONLY RETRIEVAL SESSION
# File: studio_retrieval_session.py
# Description: Own a loopback Bridge only after a user command;
#              bind selected read targets to one project/session.
# -----------------============================-----------------

import threading

from app.services.project_retrieval import RetrievalError, StudioReadSources, StudioTarget
from app.storage.conversation_records import project_key
from app.tools.studio_bridge import StudioBridge
from app.tools.exclusive_studio_bridge import ExclusiveLocalStudioBridgeServer
from app.tools.studio_contract import make_request


class StudioRetrievalSession:
    def __init__(self):
        self._lock = threading.RLock()
        self.bridge = self.server = self.reader = None
        self.project_name = None
        self.targets = ()

    def start(self, project_name, *, port=8765):
        scope = project_key(project_name)
        if not scope:
            raise RetrievalError("Select a project before starting its Studio reader.")
        if type(port) is not int or not 0 <= port <= 65535:
            raise ValueError("Invalid local reader port.")
        with self._lock:
            if self.bridge is not None:
                raise RetrievalError("Stop the current Studio reader before starting another session.")
            bridge, server = StudioBridge(), None
            try:
                server = ExclusiveLocalStudioBridgeServer(bridge, port=port)
                server.start()
            except BaseException as exc:
                if server is not None:
                    server.close()
                bridge.stop()
                if isinstance(exc, OSError):
                    raise RetrievalError("Local reader port is unavailable; existing listeners were preserved.") from exc
                raise
            self.bridge, self.server = bridge, server
            self.project_name = project_name.strip()
            self.targets, self.reader = (), None
            return server.port

    @property
    def local_pairing_token(self):
        # Expose only to the explicit local startup console, never status,
        # retrieval results, source manifests, SQLite or provider prompts.
        with self._lock:
            if self.bridge is None:
                raise RetrievalError("Studio reader is stopped.")
            return self.bridge.pairing_token

    def add_target(self, project_name, operation, target, *, max_depth=None):
        make_request(operation, tuple(target), max_depth=max_depth)
        with self._lock:
            if self.bridge is None or project_key(project_name) != project_key(self.project_name):
                raise RetrievalError("The Studio reader belongs to another project or is stopped.")
            selected = StudioTarget(operation, tuple(target), max_depth)
            targets = tuple(t for t in self.targets if (t.operation, t.target) != (operation, tuple(target)))
            targets = (*targets, selected)
            if len(targets) > 3:
                raise RetrievalError("A reader supports at most three explicit targets; stop to reset them.")
            self.reader = StudioReadSources(self.bridge, self.project_name, targets)
            self.targets = targets

    def read(self, project_name):
        with self._lock:
            reader = self.reader
        return reader.read(project_name) if reader is not None else ([], [])

    def status(self):
        with self._lock:
            return {"running": self.bridge is not None,
                    "connected": self.bridge.connected if self.bridge is not None else False,
                    "project": self.project_name,
                    "port": self.server.port if self.server is not None else None,
                    "targets": [(t.operation, "/".join(t.target), t.max_depth) for t in self.targets]}

    def close(self):
        with self._lock:
            server = self.server
            self.bridge = self.server = self.reader = None
            self.project_name, self.targets = None, ()
        if server is not None:
            server.close()
