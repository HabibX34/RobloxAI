# ============================================================================
# ROBLOXAI | H2 SCOPED CAS STUDIO PLUGIN SESSION GUARD UPGRADE
# File: server/app/services/scoped_plugin_h2_upgrade.py
# Version: 0.1.0
# Purpose: Produce an opt-in hardened Luau plugin from exact reviewed V1
#          source; never modify V1 or open a Studio/network connection.
# Security: Contract-pinned one-off generator, no automatic approval/write.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path


class PluginUpgradeError(ValueError):
    """Reject unknown input / ambiguous patch anchors instead of guessing."""


HEADER = "-- ROBLOXAI | SCOPED SOURCE CAS STUDIO LAB - STEP 18.5C PHASE 1"
V1_NAME = "RobloxAI_Scoped_CAS_Lab.lua"
V2_NAME = "RobloxAI_Scoped_CAS_Lab_H2.lua"


def _once(source: str, before: str, after: str, *, label: str) -> str:
    if source.count(before) != 1:
        raise PluginUpgradeError("unrecognized_plugin_source_" + label)
    return source.replace(before, after, 1)


def generate_h2_plugin(source: str) -> str:
    """Upgrade only known V1 structure; a different upstream version is denied.

    Legacy /poll is already session-authenticated, monotonic-sequenced and
    expires on coordinator shutdown. H2 reuses it *only* as a liveness probe.
    This is not instantaneous crash revocation or independent Studio identity.
    """
    if type(source) is not str or not source.startswith("-- ============================================================================\n" + HEADER):
        raise PluginUpgradeError("unexpected_v1_plugin_header")
    if "ROBLOXAI H2 LEASE WATCHDOG" in source:
        raise PluginUpgradeError("already_upgraded")
    if "\x00" in source or len(source.encode("utf-8")) > 100_000:
        raise PluginUpgradeError("invalid_plugin_source_size")
    text = source
    text = _once(text, "-- Version: 0.1.0\n", "-- Version: 0.2.0 (Step 18.5H2, legacy HTTP protocol)\n", label="version")
    text = _once(text, "local LOCAL_TIMEOUT = 150\n", "local LOCAL_TIMEOUT = 150\n-- ROBLOXAI H2 LEASE WATCHDOG: bounded freshness, not platform attestation\nlocal APPROVAL_LEASE_SECONDS = 2.0\n", label="timeout")
    text = _once(text, 'local toggle = toolbar:CreateButton("Scoped CAS Lab", "Show separate disposable scoped source lab", "")',
                 'local toggle = toolbar:CreateButton("Scoped CAS Lab H2", "Show revised disposable scoped source lab", "")', label="toolbar")
    text = _once(text, '"RobloxAIScopedCASLabV1",', '"RobloxAIScopedCASLabH2",', label="widget_identity")
    text = _once(text, 'widget.Title = "RobloxAI | Scoped CAS Lab (TEST ONLY)"',
                 'widget.Title = "RobloxAI | Scoped CAS Lab H2 (TEST ONLY)"', label="widget_title")
    text = _once(text, "local completedSession = false\n", """local completedSession = false
local pendingSession = nil
local lastLeaseAt = 0
""", label="session_fields")
    text = _once(text, """    pending = nil
    renderSource("(no pending source)")
""", """    pending = nil
    pendingSession = nil
    lastLeaseAt = 0
    info.Text = "No pending command. Disconnect invalidated prior approval."
    renderSource("(no pending source)")
""", label="clear_pending")
    after_seq = """local function nextSeq()
    seq += 1
    return seq
end
"""
    new_after_seq = after_seq + """
-- The legacy V1 coordinator already authenticates and orders /poll requests.
-- H2 uses one fresh response while pending as an ephemeral liveness check.
-- No HTTP write, queue, cancel or automatic retry endpoint is added.
local function validatePendingLease()
    if not running or connectedSession == nil or pending == nil
        or pendingSession ~= connectedSession then
        disconnect("STALE: no matching live pending session. Approval invalidated.")
        return false
    end
    if os.clock() - pendingAt > LOCAL_TIMEOUT then
        disconnect("EXPIRED: old pending command invalidated.")
        return false
    end
    local sessionBefore = connectedSession
    local value = post("/poll", { seq = nextSeq() }, false)
    if connectedSession ~= sessionBefore or pendingSession ~= sessionBefore
        or value == nil or value.type ~= "idle" then
        disconnect("STALE: pending lease probe failed. Approval invalidated.")
        return false
    end
    lastLeaseAt = os.clock()
    return true
end
"""
    text = _once(text, after_seq, new_after_seq, label="lease_probe")
    text = _once(text, "local function guardedUpdate(cmd)\n", """local function guardedUpdate(cmd, boundSession)
    if not running or boundSession == nil or connectedSession ~= boundSession
        or os.clock() - lastLeaseAt > APPROVAL_LEASE_SECONDS then
        return "blocked", "rejected", nil
    end
""", label="guarded_update_entry")
    text = _once(text, """            if not safeMode() or findTarget(cmd.target) ~= target
""", """            if not running or boundSession == nil or connectedSession ~= boundSession
                or os.clock() - lastLeaseAt > APPROVAL_LEASE_SECONDS
                or not safeMode() or findTarget(cmd.target) ~= target
""", label="callback_recheck")
    start = "approve.MouseButton1Click:Connect(function()\n"
    end = "\ntoggle.Click:Connect(function()\n"
    if text.count(start) != 1 or text.count(end) != 1:
        raise PluginUpgradeError("unrecognized_plugin_source_approval_block")
    left, tail = text.split(start, 1)
    original_approve, right = tail.split(end, 1)
    # Do not silently discard an upstream-reviewed change to the approve
    # handler. The specific legacy handler body must still be exact.
    approved_v1_handler = """    if busy or pending == nil then return end
    local cmd = pending
    if confirm.Text ~= cmd.studio_confirmation then
        status("BLOCKED: type exact WRITE fingerprint shown above.", true)
        return
    end
    confirm.Text = ""
    pending = nil
    renderSource("(consumed; no pending source)")
    busy = true
    local outcome, code, digest
    if os.clock() - pendingAt > LOCAL_TIMEOUT then
        outcome, code, digest = "blocked", "timeout", nil
    elseif not validCommand(cmd) then
        outcome, code, digest = "blocked", "rejected", nil
    else
        outcome, code, digest = guardedUpdate(cmd)
    end
    report(cmd, outcome, code, digest)
    busy = false
end)
"""
    if original_approve != approved_v1_handler:
        raise PluginUpgradeError("unrecognized_plugin_source_approval_body")
    approve = """approve.MouseButton1Click:Connect(function()
    if busy or pending == nil then return end
    -- Set busy BEFORE yielding to the live session probe: a double click
    -- must not initiate concurrent approvals while HTTP is in flight.
    busy = true
    local cmd = pending
    if confirm.Text ~= cmd.studio_confirmation then
        busy = false
        status("BLOCKED: type exact WRITE fingerprint shown above.", true)
        return
    end
    if not validatePendingLease() or pending ~= cmd then
        busy = false
        return
    end
    local boundSession = connectedSession
    confirm.Text = ""
    pending = nil
    pendingSession = nil
    renderSource("(consumed; no pending source)")
    local outcome, code, digest
    if os.clock() - pendingAt > LOCAL_TIMEOUT then
        outcome, code, digest = "blocked", "timeout", nil
    elseif not validCommand(cmd) then
        outcome, code, digest = "blocked", "rejected", nil
    else
        -- The editor callback checks the same short-lived lease again.
        -- This cannot rule out a crash during the final lease interval.
        outcome, code, digest = guardedUpdate(cmd, boundSession)
    end
    report(cmd, outcome, code, digest)
    busy = false
end)
"""
    text = left + approve + end + right
    text = _once(text, """                    pending = value
                    pendingAt = os.clock()
""", """                    pending = value
                    pendingSession = connectedSession
                    pendingAt = os.clock()
                    lastLeaseAt = 0
""", label="pending_session_binding")
    text = _once(text, """        task.wait(0.75)
        if connectedSession and pending == nil and not busy and not everReceived then
""", """        task.wait(0.75)
        if connectedSession and pending ~= nil and not busy then
            busy = true
            -- Any failed probe destroys old approval before user can click.
            validatePendingLease()
            busy = false
        end
        if connectedSession and pending == nil and not busy and not everReceived then
""", label="pending_watchdog")
    text = _once(text, """status("PENDING — NO WRITE YET. Read full source then explicitly approve.", true)""",
                 """status("PENDING — NO WRITE YET. Session lease required before approval.", true)""", label="status_message")
    if "ScriptEditorService:UpdateSourceAsync(target, function(currentSource)" not in text:
        raise PluginUpgradeError("required_studio_callback_missing")
    if "local PROTOCOL = \"robloxai-scoped-cas-lab-v1\"" not in text:
        raise PluginUpgradeError("unexpected_legacy_protocol")
    if "local PORT = 8767" not in text or "MAX_SOURCE_BYTES = 4096" not in text:
        raise PluginUpgradeError("wrong_scoped_target_policy")
    return text


@dataclass(frozen=True)
class UpgradeReport:
    original_sha256: str
    generated_sha256: str
    output_path: str
    wrote_file: bool
    modifies_v1: bool = False
    independently_attested: bool = False
    production_writes_enabled: bool = False


def run_upgrade(*, repository_root: Path, generate: bool = False) -> UpgradeReport:
    """Generate a NEW Luau file. No existing plugin is ever overwritten."""
    if not isinstance(repository_root, Path) or not repository_root.is_dir() or repository_root.is_symlink():
        raise PluginUpgradeError("repository_root_required")
    base = repository_root / "studio_plugin"
    original = base / V1_NAME
    target = base / V2_NAME
    if not base.is_dir() or base.is_symlink() or not original.is_file() or original.is_symlink():
        raise PluginUpgradeError("original_plugin_missing_or_symlinked")
    if target.is_symlink() or (target.exists() and not target.is_file()):
        raise PluginUpgradeError("invalid_output_file")
    raw = original.read_bytes()
    if len(raw) > 100_000:
        raise PluginUpgradeError("original_plugin_size_limit")
    try:
        src = raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise PluginUpgradeError("source_must_be_utf8") from exc
    # Windows Git checkouts may use CRLF. Accept only consistent CRLF or LF.
    if "\r" in src and "\r\n" not in src:
        raise PluginUpgradeError("invalid_source_line_endings")
    if "\r" in src:
        if "\r" in src.replace("\r\n", ""):
            raise PluginUpgradeError("mixed_invalid_source_line_endings")
        src = src.replace("\r\n", "\n")
    upgraded = generate_h2_plugin(src).encode("utf-8")
    if target.exists() and target.read_bytes() != upgraded:
        raise PluginUpgradeError("generated_plugin_conflict_do_not_overwrite")
    written = False
    if generate and not target.exists():
        # Exclusive create, preserving old plugin and refusing an existing file.
        with target.open("xb") as fp:
            fp.write(upgraded)
            fp.flush()
        written = True
    return UpgradeReport(sha256(raw).hexdigest(), sha256(upgraded).hexdigest(),
                         str(target), written)
