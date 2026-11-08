# ============================================================================
# ROBLOXAI | INTERRUPTIBLE BRIDGE WAIT ADAPTER
# File: server/app/tools/interruptible_bridge_wait.py
# Purpose: Withdraw current read tickets on host stop/deadline without a wire change.
# Notes: The accepted legacy Bridge source remains byte-for-byte unchanged.
# ============================================================================

import time

from app.tools.studio_bridge import StudioBridge, BridgeStateError, BridgeTimeoutError


def wait_result(bridge: StudioBridge, request_id: str, *, timeout: float, check_live):
    """Own one host wait against the pinned Bridge's existing ticket registry.

    No alternate queue, listener, session or command protocol is introduced.
    Storage callbacks run outside the Bridge lock. This narrowly coupled
    adapter is shipped with pins for the exact legacy Bridge implementation.
    """
    if not isinstance(bridge, StudioBridge) or not callable(check_live):
        raise TypeError('A real Bridge and trusted control callback are required')
    if type(timeout) not in (int, float) or not 0 < timeout <= 300:
        raise ValueError('timeout must be between 0 and 300 seconds')
    with bridge._lock:
        ticket = bridge._tickets.get(request_id)
        if ticket is None:
            raise BridgeStateError('Unknown or previously consumed request ID')
    # Checks may touch durable storage: never invoke them under the Bridge
    # lock. Removing the ticket also fences a result already in flight.
    def discard():
        # Caller holds the Bridge lock. Success consumes atomically with
        # result selection, so a second waiter cannot receive the receipt.
        if bridge._tickets.get(request_id) is ticket:
            del bridge._tickets[request_id]
            if bridge._inflight == request_id:
                bridge._inflight = None
            try:
                bridge._pending.remove(request_id)
            except ValueError:
                pass
    try:
        deadline = time.monotonic() + timeout
        while True:
            check_live()
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                signaled = False
                break
            if ticket.event.wait(min(0.1, remaining)):
                signaled = True
                break
        check_live()
        with bridge._lock:
            if bridge._tickets.get(request_id) is not ticket:
                raise BridgeStateError("Request was already consumed")
            if not signaled or ticket.observation is None:
                raise BridgeTimeoutError("Studio read timed out or bridge stopped")
            observation = ticket.observation
            discard()
            return observation
    finally:
        # Runs on timeout, cancellation, deadline, callback error and
        # Ctrl+C, as well as success. No queued tombstones accumulate.
        with bridge._lock:
            discard()
