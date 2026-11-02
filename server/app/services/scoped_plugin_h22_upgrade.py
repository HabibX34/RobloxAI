# ============================================================================
# ROBLOXAI | STEP 18.5H2.2 SOURCE-FREE TIMING EVIDENCE GENERATOR
# File: server/app/services/scoped_plugin_h22_upgrade.py
# Version: 0.1.0
# Purpose: Create a separate, auditable diagnostic Luau candidate from H2.1.
# Security: Offline-only; never alters existing H2.1, connects to Studio,
#           queues CAS, writes Studio sources, reconciles or retries commands.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path


class H22UpgradeError(ValueError):
    """The reviewed H2.1 source or output path did not match expectations."""


H21_NAME = "RobloxAI_Scoped_CAS_Lab_H21.lua"
H22_NAME = "RobloxAI_Scoped_CAS_Lab_H22.lua"
# Canonical LF SHA-256 reported in the user's Windows generation and hash check.
PINNED_H21_SHA256 = "6028ddd6002f61499af6b2b3b2dcd1cab11e444752edaaa1b7965817fb41a7ca"
H21_MARKER = "ROBLOXAI H2.1 DEADLINE FENCE"
H22_MARKER = "ROBLOXAI H2.2 SOURCE-FREE WATCHDOG TIMING"


def _once(text: str, previous: str, replacement: str, code: str) -> str:
    if text.count(previous) != 1:
        raise H22UpgradeError("h21_anchor_mismatch_" + code)
    return text.replace(previous, replacement, 1)


# Static event allowlist: no source text, names, hashes, request identifiers,
# token, pairing session, source length or network payload enter trace output.
# The timestamps are event *observations* by the Studio plugin, not an
# independently attested clock nor proof of Python worker failure by itself.
TRACE_BLOCK = '''-- ROBLOXAI H2.2 SOURCE-FREE WATCHDOG TIMING: Studio Output only.
-- No source, hash, target, token, session or request ID is logged.
local TIMING_EVENTS = {
    pending_received = true,
    expired_before_probe = true,
    expired_during_probe = true,
    pending_session_invalid = true,
    pending_probe_failed = true,
}
local function watchdogTiming(event)
    if TIMING_EVENTS[event] ~= true then return end
    -- Evidence generation must never interfere with revocation or source CAS.
    pcall(function()
        local now = os.clock()
        local ageMs = -1
        local remainingMs = -1
        if pendingDeadline ~= nil and pendingAt ~= nil then
            ageMs = math.floor(math.max(0, now - pendingAt) * 1000)
            remainingMs = math.floor(math.max(0, pendingDeadline - now) * 1000)
        end
        local utc = DateTime.now():ToIsoDate()
        warn(string.format(
            "ROBLOXAI_H22_TIMING event=%s utc=%s pending_age_ms=%d remaining_ms=%d",
            event, utc, ageMs, remainingMs))
    end)
end
'''


def generate_h22_plugin(source: str) -> str:
    """Pure exact-anchor H2.1 -> H2.2 transformation, no mutation or I/O."""
    if type(source) is not str or "\x00" in source or len(source.encode("utf-8")) > 100_000:
        raise H22UpgradeError("invalid_h21_source")
    if not source.startswith("-- ============================================================================\n-- ROBLOXAI | SCOPED SOURCE CAS STUDIO LAB - STEP 18.5C PHASE 1\n"):
        raise H22UpgradeError("unexpected_h21_header")
    if H21_MARKER not in source or H22_MARKER in source:
        raise H22UpgradeError("requires_unmodified_h21_candidate")
    result = source
    result = _once(result,
        "-- File: studio_plugin/RobloxAI_Scoped_CAS_Lab_H21.lua\n",
        "-- File: studio_plugin/RobloxAI_Scoped_CAS_Lab_H22.lua\n", "header")
    result = _once(result,
        "-- Version: 0.2.1 (Step 18.5H2.1 offline candidate, legacy HTTP protocol)\n",
        "-- Version: 0.2.2 (Step 18.5H2.2 offline timing candidate, legacy HTTP protocol)\n", "version")
    result = _once(result,
        "-- ROBLOXAI H2.1 DEADLINE FENCE: expire AT the original delivery deadline.\n",
        "-- ROBLOXAI H2.1 DEADLINE FENCE: expire AT the original delivery deadline.\n"
        "-- ROBLOXAI H2.2 SOURCE-FREE WATCHDOG TIMING: offline reviewed diagnostic.\n", "marker")
    result = _once(result,
        'local toggle = toolbar:CreateButton("Scoped CAS Lab H2.1", "Show deadline-fenced disposable scoped source lab", "")',
        'local toggle = toolbar:CreateButton("Scoped CAS Lab H2.2", "Show timed diagnostic disposable scoped source lab", "")', "button")
    result = _once(result,
        '"RobloxAIScopedCASLabH21",', '"RobloxAIScopedCASLabH22",', "widget_id")
    result = _once(result,
        'widget.Title = "RobloxAI | Scoped CAS Lab H2.1 (TEST ONLY)"',
        'widget.Title = "RobloxAI | Scoped CAS Lab H2.2 (TEST ONLY)"', "widget_title")
    # Place the timing helper after all of its state declarations, but before
    # disconnect() and validatePendingLease(). Do not write files or send HTTP.
    result = _once(result, "local pendingDeadline = nil\n",
        "local pendingDeadline = nil\n" + TRACE_BLOCK + "\n", "trace_declaration")
    result = _once(result,
        '        disconnect("STALE: no matching live pending session. Approval invalidated.")',
        '        watchdogTiming("pending_session_invalid")\n'
        '        disconnect("STALE: no matching live pending session. Approval invalidated.")', "invalid_session")
    result = _once(result,
        '        disconnect("EXPIRED: old pending command invalidated.")',
        '        watchdogTiming("expired_before_probe")\n'
        '        disconnect("EXPIRED: old pending command invalidated.")', "preprobe_expiry")
    result = _once(result,
        '        disconnect("STALE: pending lease probe failed. Approval invalidated.")',
        '        watchdogTiming("pending_probe_failed")\n'
        '        disconnect("STALE: pending lease probe failed. Approval invalidated.")', "probe_failure")
    result = _once(result,
        '        disconnect("EXPIRED: pending deadline reached during lease probe.")',
        '        watchdogTiming("expired_during_probe")\n'
        '        disconnect("EXPIRED: pending deadline reached during lease probe.")', "inprobe_expiry")
    result = _once(result,
        "                    pendingDeadline = pendingAt + LOCAL_TIMEOUT\n",
        '                    pendingDeadline = pendingAt + LOCAL_TIMEOUT\n'
        '                    watchdogTiming("pending_received")\n', "receipt")
    # Critical invariants: guard behavior and transport do not change.
    for label, marker in {
        "legacy_protocol": 'local PROTOCOL = "robloxai-scoped-cas-lab-v1"',
        "port": 'local PORT = 8767',
        "deadline": 'local LOCAL_TIMEOUT = 150',
        "short_lease": 'local APPROVAL_LEASE_SECONDS = 2.0',
        "bound_guard": 'local function guardedUpdate(cmd, boundSession, boundDeadline)',
        "callback_deadline": 'if type(boundDeadline) ~= "number" or os.clock() >= boundDeadline then',
        "callback": 'ScriptEditorService:UpdateSourceAsync(target, function(currentSource)',
        "poll": 'post("/poll", { seq = nextSeq() }, false)',
    }.items():
        if marker not in result:
            raise H22UpgradeError("required_safety_marker_missing_" + label)
    if result.count('ScriptEditorService:UpdateSourceAsync(target, function(currentSource)') != 1:
        raise H22UpgradeError("unexpected_editor_callback_count")
    if result.count('post("/poll", { seq = nextSeq() }, false)') != source.count('post("/poll", { seq = nextSeq() }, false)'):
        raise H22UpgradeError("poll_structure_changed")
    for route in ('post("/write"', 'post("/queue"', 'post("/apply"', 'post("/cancel"'):
        if route in result:
            raise H22UpgradeError("forbidden_http_mutation_route")
    return result


@dataclass(frozen=True)
class H22Report:
    input_sha256: str
    output_sha256: str
    output_path: str
    created: bool
    h21_modified: bool = False
    studio_connected: bool = False
    writes_enabled: bool = False


def run_h22_upgrade(*, repository_root: Path, generate: bool = False,
                    enforce_known_hash: bool = True) -> H22Report:
    """Read pinned H2.1 and exclusively create a separate H2.2 candidate."""
    if not isinstance(repository_root, Path) or not repository_root.is_dir() or repository_root.is_symlink():
        raise H22UpgradeError("repository_root_required")
    folder = repository_root / "studio_plugin"
    if not folder.is_dir() or folder.is_symlink():
        raise H22UpgradeError("studio_plugin_directory_required")
    inp, out = folder / H21_NAME, folder / H22_NAME
    if not inp.is_file() or inp.is_symlink():
        raise H22UpgradeError("h21_plugin_missing_or_symlinked")
    if out.is_symlink() or (out.exists() and not out.is_file()):
        raise H22UpgradeError("unsafe_h22_output_path")
    data = inp.read_bytes()
    if len(data) > 100_000:
        raise H22UpgradeError("h21_file_too_large")
    try:
        source = data.decode("utf-8", errors="strict")
    except UnicodeError as e:
        raise H22UpgradeError("h21_not_utf8") from e
    if "\r" in source:
        if "\r" in source.replace("\r\n", ""):
            raise H22UpgradeError("h21_mixed_line_endings")
        source = source.replace("\r\n", "\n")
    canonical_hash = sha256(source.encode("utf-8")).hexdigest()
    if enforce_known_hash and canonical_hash != PINNED_H21_SHA256:
        raise H22UpgradeError("h21_unreviewed_hash_refused")
    result = generate_h22_plugin(source).encode("utf-8")
    if out.exists() and out.read_bytes() != result:
        raise H22UpgradeError("existing_h22_conflict_refused")
    created = False
    if generate and not out.exists():
        with out.open("xb") as f:
            f.write(result)
            f.flush()
        created = True
    return H22Report(sha256(data).hexdigest(), sha256(result).hexdigest(), str(out), created)
