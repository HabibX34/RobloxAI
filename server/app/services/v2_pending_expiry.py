# ============================================================================
# ROBLOXAI | CONNECTION-ONLY PENDING EXPIRY FAULT
# File: server/app/services/v2_pending_expiry.py
# Purpose: Delay one authenticated IDLE reply across the existing host window.
# Notes: Socket delivery diagnostics require separate native UI observations.
# ============================================================================

from hashlib import sha256
import threading
import time

from app.services.v2_connection_evidence import (
    ConnectionEvidenceError, ConnectionEvidenceSession, ROOT, digest,
)


class PendingExpirySession(ConnectionEvidenceSession):
    """Opt-in response delay for the unchanged, pinned connection-only host.

    The per-server handler subclass intercepts send_json after the existing
    handler has authenticated and validated the request. It holds sequence 2
    only. No coordinator, journal, timer or peer code is replaced. Pairing and
    the first IDLE reply retain their normal path.
    """

    def __init__(self, directory, scenario, *, notify=None, read_port=8765,
                 peer_port=8769, run_seconds=20):
        if scenario != 'pending_expiry':
            raise ConnectionEvidenceError('pending_expiry_scenario_required')
        super().__init__(directory, scenario, read_port=read_port,
                         peer_port=peer_port, run_seconds=run_seconds)
        self._notify = notify
        self._claim_lock = threading.Lock()
        self._delay_started = threading.Event()
        self._delay_done = threading.Event()
        self._cancel_delay = threading.Event()
        self._hold_seconds = run_seconds + 0.25
        self._held_at = None
        self._released_at = None
        self._socket_result = 'not_triggered'

    def arm(self):
        material = super().arm()
        # The pinned server has a distinct Handler class for each instance.
        # Install before returning credentials to the operator.
        server = self.lab.peer._server
        normal_handler = server.RequestHandlerClass
        owner = self

        class DelayedHandler(normal_handler):
            def send_json(self, status, data, session=None):
                selected = False
                if (status == 200 and self.path in ('/v2/poll', '/v2/probe')
                        and data.get('kind') == 'idle' and data.get('seq') == 2):
                    with owner._claim_lock:
                        if not owner._delay_started.is_set():
                            owner._held_at = time.monotonic()
                            owner._delay_started.set()
                            selected = True
                if not selected:
                    return super().send_json(status, data, session)
                try:
                    if owner._notify is not None:
                        owner._notify('PENDING: authenticated IDLE sequence 2 held. '
                                      'Keep both widgets paired and observe expiry.')
                    if owner._cancel_delay.wait(owner._hold_seconds):
                        owner._socket_result = 'cancelled'
                        self.close_connection = True
                        return
                    owner._released_at = time.monotonic()
                    # The normal watchdog owns revocation. Never release early.
                    if owner._released_at < owner.lab.deadline:
                        owner._socket_result = 'expiry_not_reached'
                        self.close_connection = True
                        return
                    try:
                        super().send_json(status, data, session)
                        owner._socket_result = 'write_completed'
                    except OSError:
                        owner._socket_result = 'socket_closed'
                        self.close_connection = True
                finally:
                    owner._delay_done.set()

        server.RequestHandlerClass = DelayedHandler
        return material

    def complete_delay(self, receipt):
        """Wait with the listeners closed, then return source-free diagnostics.

        The host receipt and quarantine audit are already final. A successful
        socket write does not establish that Studio received or rejected it.
        """
        if receipt is not self.finished_receipt:
            raise ConnectionEvidenceError('finished_host_receipt_required')
        normal_expiry = (receipt['end_reason'] == 'window_expired'
                         and receipt['host_closed_observed'])
        if not normal_expiry:
            self._cancel_delay.set()
        if self._delay_started.is_set():
            try:
                if not self._delay_done.wait(self._hold_seconds + 2):
                    raise ConnectionEvidenceError('delayed_reply_cleanup_timeout')
            except BaseException:
                self._cancel_delay.set()
                self._delay_done.wait(2)
                raise
        held_across_expiry = (
            self._held_at is not None and self._released_at is not None
            and self._held_at < self.lab.deadline <= self._released_at
            and normal_expiry
        )
        paths = ('server/app/services/v2_pending_expiry.py',
                 'server/try_v2_connection_evidence.py')
        sources = {name: sha256((ROOT / name).read_bytes().replace(b'\r\n', b'\n')).hexdigest()
                   for name in paths}
        return {
            'schema': 'robloxai-step18-pending-delay-v1',
            'experiment_id': self.id,
            'host_receipt_sha256': digest(receipt),
            'profile': 'hold_second_idle_past_peer_window',
            'delay_triggered': self._delay_started.is_set(),
            'delayed_sequence': 2 if self._delay_started.is_set() else 0,
            'hold_milliseconds': int(self._hold_seconds * 1000),
            'held_across_host_expiry': held_across_expiry,
            'socket_result': self._socket_result,
            'sources': sources,
            'native_reply_receipt_confirmed': False,
            'can_authorize_execution': False,
            'native_gate_accepted': False,
        }

    def close(self):
        self._cancel_delay.set()
        try:
            super().close()
        finally:
            if self._delay_started.is_set():
                self._delay_done.wait(2)
