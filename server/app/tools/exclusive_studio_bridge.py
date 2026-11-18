# -----------------============================-----------------
# ROBLOXAI | EXCLUSIVE LOCAL READER LISTENER
# File: exclusive_studio_bridge.py
# Description: Reuse the reviewed read-only HTTP handler with an
#              exclusively bound socket; leave legacy source pinned.
# -----------------============================-----------------

from http.server import ThreadingHTTPServer
import os
import socket

from app.tools.studio_bridge import LocalStudioBridgeServer


class _ExclusiveHTTPServer(ThreadingHTTPServer):
    # On Linux address reuse permits restart across closed-connection
    # TIME_WAIT, but still rejects an active listening socket. Windows
    # uses the distinct exclusive option below instead. Never enable
    # SO_REUSEPORT, which could share delivery between active listeners.
    # https://man7.org/linux/man-pages/man7/socket.7.html
    allow_reuse_address = os.name != "nt"
    allow_reuse_port = False
    daemon_threads = True

    def server_bind(self):
        # Windows SO_REUSEADDR can allow two live listeners on one port.
        # Set exclusive use before bind; never fall back to shared binding.
        # https://learn.microsoft.com/en-us/windows/win32/winsock/so-exclusiveaddruse
        if os.name == "nt":
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


class ExclusiveLocalStudioBridgeServer(LocalStudioBridgeServer):
    """A socket-policy adapter over the unchanged, reviewed handler.

    The legacy constructor exposes no HTTP-server factory. Construct its
    per-instance handler using an ephemeral loopback socket, immediately
    close that unserved socket, then install the exclusive listener before
    start() can accept requests. No handler/authentication/route is copied
    or patched globally. This adapter depends on the reviewed _httpd layout;
    its route and port-ownership tests must pass after future base changes.
    """

    def __init__(self, bridge, *, port=8765):
        if type(port) is not int or not 0 <= port <= 65535:
            raise ValueError("Invalid local reader port.")
        super().__init__(bridge, port=0)
        template = self._httpd
        try:
            handler = template.RequestHandlerClass
        finally:
            template.server_close()
        self._httpd = _ExclusiveHTTPServer(("127.0.0.1", port), handler)
