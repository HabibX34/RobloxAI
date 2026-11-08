# -----------------============================-----------------
# ROBLOXAI | LIVE READ-ONLY STUDIO INSPECTION
# File: server/app/tools/studio_inspection.py
# Version: 0.1.0  (development Step 14)
# Description: Coordinates strictly validated, authenticated plugin-
#              REPORTED hierarchy and edit-time Luau source snapshots.
#              NEVER edits, executes, authorizes, or persists Studio data.
# -----------------============================-----------------

from __future__ import annotations
# Modern type annotations without circular imports.

from dataclasses import dataclass
# Immutable request receipts prevent UI code from altering evidence.

from datetime import datetime, timezone
# Capture the receipt timestamp in UTC, separate from plugin timestamps.

from app.tools import studio_contract as contract
# The existing Step 11 parser validates the exact response format, request
# identity, instance paths, depth, class names, byte limits and source hash.

from app.tools.studio_bridge import StudioBridge, StudioBridgeError
# The existing Step 13 bridge authenticates a local plugin session, protects
# sequencing, and correlates at most one delivered request at a time.


@dataclass(frozen=True)
class InspectionReceipt:
    """An immutable, observed-via-bridge read response with honest provenance.

    A paired session is NOT a cryptographic attestation that the peer is
    genuine Roblox Studio: local software with the token can impersonate it.
    The result MUST stay tagged as "plugin-reported" rather than independent
    verification of the game's current state.
    """

    request: contract.StudioToolRequest
    # Exact request created by trusted Python code, not a model-controlled ID.

    response: contract.StudioToolResponse
    # Authenticated-session return with strict request/target correlation.

    received_at: datetime
    # Local clock timestamp; this is not a source-version/commit identifier.

    transport_authenticated: bool = True
    # The bridge accepted the message using its current pairing session.

    independently_verified: bool = False
    # This remains False: Python did not inspect the Roblox DataModel itself.

    @property
    def success(self) -> bool:
        """Only a strict, authenticated-session protocol 'ok' is success."""
        return self.response.status == "ok"

    @property
    def source_sha256_validated(self) -> bool:
        """True only if Python recomputed the exact returned script digest."""
        return self.success and isinstance(self.response.result, contract.StudioScriptResult)

    @property
    def hierarchy(self) -> contract.StudioHierarchyResult | None:
        """Expose only validated hierarchy data for hierarchy requests."""
        if self.success and isinstance(self.response.result, contract.StudioHierarchyResult):
            return self.response.result
        return None

    @property
    def script(self) -> contract.StudioScriptResult | None:
        """Expose only validated source text for script-read requests."""
        if self.source_sha256_validated:
            return self.response.result
        return None

    @property
    def error(self) -> contract.StudioToolError | None:
        """A remote plugin's reported failure; never a Python command."""
        return self.response.error


class StudioInspector:
    """Trusted-controller read facade over an already paired StudioBridge.

    It submits only Step 11 read operations. Nothing in this class grants
    approval, submits write actions, manipulates Studio Instances, calls
    Ollama, or changes the assistant configuration.

    In Step 14 this is a direct, trusted human/developer-facing API. The
    fully autonomous execution/policy loop belongs to Steps 15–19.
    """

    def __init__(self, bridge: StudioBridge) -> None:
        """Accept ONLY the real local bridge instance, not an arbitrary LLM tool."""
        if not isinstance(bridge, StudioBridge):
            raise TypeError("bridge must be a StudioBridge")
        self._bridge = bridge

    def inspect(
        self, target: tuple[str, ...] | list[str], *, max_depth: int = 2,
        timeout: float = 15.0, check_live=None,
    ) -> InspectionReceipt:
        """Inspect a bounded subtree without writing any Studio properties."""
        request = contract.make_request(
            "studio.inspect_hierarchy", target, max_depth=max_depth,
        )
        return self._read(request, timeout=timeout, check_live=check_live)

    def read_script(
        self, target: tuple[str, ...] | list[str], *, timeout: float = 15.0, check_live=None,
    ) -> InspectionReceipt:
        """Request editor-source text and verify its returned SHA-256."""
        request = contract.make_request("studio.read_script", target)
        return self._read(request, timeout=timeout, check_live=check_live)

    def _read(self, request: contract.StudioToolRequest, *, timeout: float, check_live=None) -> InspectionReceipt:
        """Send and await one read; let explicit transport errors propagate."""
        # Reject wrong timeout BEFORE enqueueing; avoid an indefinitely
        # orphaned queued operation if the caller passed bad configuration.
        if type(timeout) not in (int, float) or not 0 < timeout <= 300:
            raise ValueError("timeout must be a number between 0 and 300 seconds")
        if check_live is not None:
            if not callable(check_live):
                raise TypeError('check_live must be callable')
            check_live()
        request_id = self._bridge.enqueue_read(request)
        if check_live is None:
            observation = self._bridge.wait_result(request_id, timeout=timeout)
        else:
            from app.tools.interruptible_bridge_wait import wait_result
            observation = wait_result(self._bridge, request_id, timeout=timeout, check_live=check_live)
        # The bridge received the reply through its authenticated local
        # HTTP session. It also calls contract.decode_response(...,
        # expected_request=...) so mismatched or forged data is rejected.
        response = observation.response
        if response.request_id != request.request_id or response.operation != request.operation:
            # Defense in depth: normally unreachable due to Step 11 guard.
            raise StudioBridgeError("Mismatched Studio inspection result")
        return InspectionReceipt(
            request=request, response=response, received_at=datetime.now(timezone.utc),
        )
