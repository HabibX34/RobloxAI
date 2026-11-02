# ============================================================================
# ROBLOXAI | STEP 18.5H2.1 SCOPED PLUGIN DEADLINE HARDENING
# File: server/app/services/scoped_plugin_h21_upgrade.py
# Version: 0.1.0
# Purpose: Create a separate H2.1 Luau candidate from the known H2 plugin.
# Security: Offline pure transformation; preserves V1/H2; no Studio, CAS,
#           production writes, network connection, retry or reconciliation.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path


class H21UpgradeError(ValueError):
    """Unknown or modified source anchors are not safe to patch silently."""


H2_NAME = "RobloxAI_Scoped_CAS_Lab_H2.lua"
H21_NAME = "RobloxAI_Scoped_CAS_Lab_H21.lua"
H21_HEADER_MARKER = "ROBLOXAI H2.1 DEADLINE FENCE"
H2_HEADER_MARKER = "ROBLOXAI H2 LEASE WATCHDOG"
# Expected canonical LF output of the previously reviewed H2 generation.
# Source content/line-ending variations must be examined, not auto-accepted.
PINNED_H2_SHA256 = "6344c9dcfe5ce6cb2e58b96bf715f7d166d25747a0c2fe8633f18cd7cc7bb30a"


def _once(source: str, before: str, after: str, label: str) -> str:
    if source.count(before) != 1:
        raise H21UpgradeError("h2_anchor_mismatch_" + label)
    return source.replace(before, after, 1)


def generate_h21_plugin(source: str) -> str:
    """Pure, exact-anchor transformation of the H2 Luau source.

    The deadline captured at delivery is carried independently through
    approval to every UpdateSourceAsync callback. An authenticated heartbeat
    is *not* an atomic crash fence; H2.1 does not claim that property.
    """
    if type(source) is not str or "\x00" in source or len(source.encode("utf-8")) > 100_000:
        raise H21UpgradeError("invalid_h2_source")
    if not source.startswith("-- ============================================================================\n-- ROBLOXAI | SCOPED SOURCE CAS STUDIO LAB - STEP 18.5C PHASE 1\n"):
        raise H21UpgradeError("unexpected_h2_header")
    if H2_HEADER_MARKER not in source or H21_HEADER_MARKER in source:
        raise H21UpgradeError("requires_unmodified_h2_candidate")

    text = source
    text = _once(text,
        "-- Version: 0.2.0 (Step 18.5H2, legacy HTTP protocol)\n",
        "-- Version: 0.2.1 (Step 18.5H2.1 offline candidate, legacy HTTP protocol)\n",
        "version")
    text = _once(text,
        "-- File: studio_plugin/RobloxAI_Scoped_CAS_Lab.lua\n",
        "-- File: studio_plugin/RobloxAI_Scoped_CAS_Lab_H21.lua\n",
        "file_header")
    text = _once(text,
        "local APPROVAL_LEASE_SECONDS = 2.0\n",
        "local APPROVAL_LEASE_SECONDS = 2.0\n"
        "-- ROBLOXAI H2.1 DEADLINE FENCE: expire AT the original delivery deadline.\n",
        "marker")
    text = _once(text,
        'local toggle = toolbar:CreateButton("Scoped CAS Lab H2", "Show revised disposable scoped source lab", "")',
        'local toggle = toolbar:CreateButton("Scoped CAS Lab H2.1", "Show deadline-fenced disposable scoped source lab", "")',
        "toolbar")
    text = _once(text, '"RobloxAIScopedCASLabH2",', '"RobloxAIScopedCASLabH21",', "widget_id")
    text = _once(text,
        'widget.Title = "RobloxAI | Scoped CAS Lab H2 (TEST ONLY)"',
        'widget.Title = "RobloxAI | Scoped CAS Lab H2.1 (TEST ONLY)"',
        "widget_title")
    text = _once(text,
        "local pendingSession = nil\nlocal lastLeaseAt = 0\n",
        "local pendingSession = nil\nlocal lastLeaseAt = 0\nlocal pendingDeadline = nil\n",
        "deadline_field")
    text = _once(text,
        '    pendingSession = nil\n    lastLeaseAt = 0\n    info.Text = "No pending command. Disconnect invalidated prior approval."',
        '    pendingSession = nil\n    lastLeaseAt = 0\n    pendingDeadline = nil\n    info.Text = "No pending command. Disconnect invalidated prior approval."',
        "disconnect_clears_deadline")

    # Validate before network, and AGAIN after RequestAsync returns. A probe
    # finishing at/after expiry cannot renew the lease or preserve approval.
    text = _once(text,
        "    if os.clock() - pendingAt > LOCAL_TIMEOUT then\n"
        '        disconnect("EXPIRED: old pending command invalidated.")\n'
        "        return false\n    end\n    local sessionBefore = connectedSession\n",
        "    if pendingDeadline == nil or os.clock() >= pendingDeadline then\n"
        '        disconnect("EXPIRED: old pending command invalidated.")\n'
        "        return false\n    end\n    local sessionBefore = connectedSession\n",
        "pre_probe_deadline")
    text = _once(text,
        '        disconnect("STALE: pending lease probe failed. Approval invalidated.")\n'
        "        return false\n    end\n    lastLeaseAt = os.clock()\n",
        '        disconnect("STALE: pending lease probe failed. Approval invalidated.")\n'
        "        return false\n    end\n"
        "    if pendingDeadline == nil or os.clock() >= pendingDeadline then\n"
        '        disconnect("EXPIRED: pending deadline reached during lease probe.")\n'
        "        return false\n    end\n    lastLeaseAt = os.clock()\n",
        "post_probe_deadline")

    # Capture immutable per-command deadline independently of pending state.
    # Once Approve consumes pending, pendingDeadline is cleared, while boundDeadline
    # is retained strictly for the current synchronous update attempt.
    text = _once(text,
        "local function guardedUpdate(cmd, boundSession)\n"
        "    if not running or boundSession == nil or connectedSession ~= boundSession\n"
        "        or os.clock() - lastLeaseAt > APPROVAL_LEASE_SECONDS then\n"
        '        return "blocked", "rejected", nil\n'
        "    end\n",
        "local function guardedUpdate(cmd, boundSession, boundDeadline)\n"
        "    if type(boundDeadline) ~= \"number\" or os.clock() >= boundDeadline then\n"
        '        return "blocked", "timeout", nil\n'
        "    end\n"
        "    if not running or boundSession == nil or connectedSession ~= boundSession\n"
        "        or os.clock() - lastLeaseAt > APPROVAL_LEASE_SECONDS then\n"
        '        return "blocked", "rejected", nil\n'
        "    end\n",
        "update_entry")
    text = _once(text,
        "    local conflict = false\n",
        "    local conflict = false\n    local expiredDuringUpdate = false\n",
        "expiry_outcome_flag")
    text = _once(text,
        "            if not running or boundSession == nil or connectedSession ~= boundSession\n"
        "                or os.clock() - lastLeaseAt > APPROVAL_LEASE_SECONDS\n"
        "                or not safeMode() or findTarget(cmd.target) ~= target\n",
        "            if type(boundDeadline) ~= \"number\" or os.clock() >= boundDeadline then\n"
        "                expiredDuringUpdate = true\n"
        "                conflict = true\n"
        "                return nil\n"
        "            end\n"
        "            if not running or boundSession == nil or connectedSession ~= boundSession\n"
        "                or os.clock() - lastLeaseAt > APPROVAL_LEASE_SECONDS\n"
        "                or not safeMode() or findTarget(cmd.target) ~= target\n",
        "each_editor_callback")
    text = _once(text,
        "    local digest = sha256(after)\n    if not conflict and after == cmd.proposed_source",
        "    local digest = sha256(after)\n"
        "    if expiredDuringUpdate and after == cmd.expected_source\n"
        "        and digest == cmd.expected_sha256 then\n"
        "        return \"blocked\", \"timeout\", digest\n"
        "    end\n"
        "    if not conflict and after == cmd.proposed_source",
        "timeout_observed_baseline_result")
    text = _once(text,
        "    local boundSession = connectedSession\n"
        '    confirm.Text = ""\n'
        "    pending = nil\n"
        "    pendingSession = nil\n"
        '    renderSource("(consumed; no pending source)")\n'
        "    local outcome, code, digest\n"
        "    if os.clock() - pendingAt > LOCAL_TIMEOUT then\n",
        "    local boundSession = connectedSession\n"
        "    local boundDeadline = pendingDeadline\n"
        '    confirm.Text = ""\n'
        "    pending = nil\n"
        "    pendingSession = nil\n"
        "    pendingDeadline = nil\n"
        '    renderSource("(consumed; no pending source)")\n'
        "    local outcome, code, digest\n"
        "    if type(boundDeadline) ~= \"number\" or os.clock() >= boundDeadline then\n",
        "approval_capture")
    text = _once(text,
        "        outcome, code, digest = guardedUpdate(cmd, boundSession)\n",
        "        outcome, code, digest = guardedUpdate(cmd, boundSession, boundDeadline)\n",
        "approval_bound_call")
    text = _once(text,
        "                    pendingSession = connectedSession\n"
        "                    pendingAt = os.clock()\n"
        "                    lastLeaseAt = 0\n",
        "                    pendingSession = connectedSession\n"
        "                    pendingAt = os.clock()\n"
        "                    pendingDeadline = pendingAt + LOCAL_TIMEOUT\n"
        "                    lastLeaseAt = 0\n",
        "receive_deadline")
    if text.count("ScriptEditorService:UpdateSourceAsync(target, function(currentSource)") != 1:
        raise H21UpgradeError("unexpected_editor_callback_count")
    if text.count('local PROTOCOL = "robloxai-scoped-cas-lab-v1"') != 1:
        raise H21UpgradeError("unexpected_legacy_protocol")
    if text.count("local PORT = 8767") != 1:
        raise H21UpgradeError("unexpected_scoped_port")
    if text.count("local LOCAL_TIMEOUT = 150") != 1:
        raise H21UpgradeError("unexpected_timeout")
    if text.count("local APPROVAL_LEASE_SECONDS = 2.0") != 1:
        raise H21UpgradeError("unexpected_lease")
    return text


@dataclass(frozen=True)
class H21UpgradeReport:
    h2_sha256: str
    h21_sha256: str
    new_path: str
    created: bool
    h2_modified: bool = False
    studio_connected: bool = False
    production_writes_enabled: bool = False


def _read_h2(path: Path) -> tuple[bytes, str]:
    data = path.read_bytes()
    if len(data) > 100_000:
        raise H21UpgradeError("h2_file_too_large")
    try:
        source = data.decode("utf-8", errors="strict")
    except UnicodeError as exc:
        raise H21UpgradeError("h2_file_invalid_utf8") from exc
    if "\r" in source:
        if "\r" in source.replace("\r\n", ""):
            raise H21UpgradeError("bad_or_mixed_line_endings")
        source = source.replace("\r\n", "\n")
    return data, source


def run_h21_upgrade(*, repository_root: Path, generate: bool = False,
                    enforce_known_h2_hash: bool = True) -> H21UpgradeReport:
    """Never modify V1/H2. Create only a new, exclusive H2.1 plugin file."""
    if not isinstance(repository_root, Path) or not repository_root.is_dir() or repository_root.is_symlink():
        raise H21UpgradeError("repository_root_required")
    base = repository_root / "studio_plugin"
    if not base.is_dir() or base.is_symlink():
        raise H21UpgradeError("studio_plugin_directory_required")
    input_path = base / H2_NAME
    output_path = base / H21_NAME
    if not input_path.is_file() or input_path.is_symlink():
        raise H21UpgradeError("h2_plugin_missing_or_symlinked")
    if output_path.is_symlink() or (output_path.exists() and not output_path.is_file()):
        raise H21UpgradeError("unsafe_h21_output_path")
    input_bytes, source = _read_h2(input_path)
    original_hash = sha256(input_bytes).hexdigest()
    if enforce_known_h2_hash and sha256(source.encode("utf-8")).hexdigest() != PINNED_H2_SHA256:
        raise H21UpgradeError("unreviewed_h2_source_hash_do_not_patch")
    upgraded = generate_h21_plugin(source).encode("utf-8")
    if output_path.exists() and output_path.read_bytes() != upgraded:
        raise H21UpgradeError("h21_output_conflict_do_not_overwrite")
    created = False
    if generate and not output_path.exists():
        with output_path.open("xb") as file:
            file.write(upgraded)
            file.flush()
        created = True
    return H21UpgradeReport(original_hash, sha256(upgraded).hexdigest(), str(output_path), created)
