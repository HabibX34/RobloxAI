# ============================================================================
# ROBLOXAI | STEP 18.5I OFFLINE WORKSTREAM ACCEPTANCE
# File: server/offline_checks/step18_5i_acceptance.py
# Version: 0.1.1 (explicit reviewed inventory revision)
# Purpose: Check reviewed files and combine distinct offline evidence layers.
# Notes: Read-only repository diagnostics; no journal, Studio, listener,
#        process controls, commands, approvals, recovery or write integration.
#        File digests identify bytes, not trustworthy runtime provenance.
# ============================================================================
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path, PurePosixPath

from offline_checks.step18_5i_manifest import (
    BASELINE_COMMIT, SOURCE_PINS, INVENTORY_REVISION, REVIEWED_SOURCE_DELTAS,
)

MAX_SOURCE_BYTES = 2 * 1024 * 1024
LIVE_GAPS = (
    'live_v2_command_protocol_not_implemented',
    'independent_studio_identity_not_established',
    'atomic_callback_crash_fence_not_established',
    'supervised_studio_acceptance_not_performed_by_this_tool',
)


def canonical(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=True, allow_nan=False)


def source_integrity(root: Path) -> list[dict[str, str]]:
    """Inspect exact public repository paths only; never follow symlinks.

    Pins are a checked-in review inventory, not a signed attestation. A local
    adversary who edits this tool or its manifest can forge a diagnostic.
    Missing and drifted files fail the acceptance check instead of skipping.
    """
    findings = []
    for name, expected in sorted(SOURCE_PINS.items()):
        relative = PurePosixPath(name)
        status = 'matched'
        if (not relative.parts or relative.is_absolute() or '\\' in name
                or '..' in relative.parts or ':' in name
                or str(relative) != name):
            status = 'invalid_inventory_path'
        else:
            path = root
            try:
                for component in relative.parts:
                    path = path / component
                    if path.is_symlink():
                        status = 'symlink_refused'
                        break
                if status == 'matched':
                    if not path.is_file():
                        status = 'missing_or_nonregular'
                    elif path.stat().st_size > MAX_SOURCE_BYTES:
                        status = 'oversize_source'
                    else:
                        data = path.read_bytes().replace(b'\r\n', b'\n')
                        if sha256(data).hexdigest() != expected:
                            status = 'source_drift'
            except (OSError, ValueError):
                status = 'source_unavailable'
        findings.append({'path': name, 'status': status})
    return findings


def build_acceptance(*, root: Path | None = None) -> dict[str, object]:
    """Default root is derived from this file, not the current directory.

    The optional root supports isolated tests. It never selects journal or
    source payload inputs. There is no caller-supplied pass/approval field.
    A green report still requires separate Windows regression acceptance.
    """
    checkout = Path(__file__).resolve().parents[2] if root is None else Path(root)
    integrity = source_integrity(checkout)
    report: dict[str, object] = {
        'schema': 'robloxai-step18.5-i-offline-acceptance-v1',
        'baseline_commit': BASELINE_COMMIT,
        # A fixture-only review must change the report identity instead of
        # silently looking identical to the historical baseline acceptance.
        'source_inventory_revision': INVENTORY_REVISION,
        'reviewed_source_deltas': {name: dict(row) for name, row in REVIEWED_SOURCE_DELTAS.items()},
        'scope': 'complete_offline_workstream_candidate',
        'source_inventory': integrity,
        'source_inventory_count': len(integrity),
        'source_inventory_matched': bool(integrity) and all(
            row['status'] == 'matched' for row in integrity),
        'runtime_checkout_matched': checkout.resolve() == Path(__file__).resolve().parents[2],
        'offline_checks_passed': False,
        'candidate_status': 'blocked_source_integrity',
        'windows_candidate_regression': 'pending_user_run',
        'pytest_results_included': False,
        'step18_complete': False,
        'live_v2_ready': False,
        'live_gaps': list(LIVE_GAPS),
        'studio_connected': False, 'listener_started': False,
        'journal_modified': False, 'source_modified': False,
        'independently_attested': False, 'studio_identity_verified': False,
        'can_deliver_commands': False, 'permits_studio_mutation': False,
        'production_writes_enabled': False,
    }
    if report['source_inventory_matched'] and not report['runtime_checkout_matched']:
        report['candidate_status'] = 'blocked_runtime_checkout_mismatch'
    if report['source_inventory_matched'] and report['runtime_checkout_matched']:
        try:
            # Keep symbolic reporting and actual synthetic execution separate.
            # Neither path invokes pytest, a subprocess, or a network server.
            from app.services.scoped_v2_fault_coverage_report import (
                build_fault_coverage, canonical_fault_phase_matrix,
                exhaustive_three_event_matrix,
            )
            from offline_checks.scoped_v2_execution import build_execution_evidence
            matrix = build_fault_coverage(canonical_fault_phase_matrix()).to_dict()
            exhaustive = build_fault_coverage(exhaustive_three_event_matrix()).to_dict()
            execution = build_execution_evidence()
            if (matrix['scenario_count'] != 71 or matrix['missing_fault_phase_pairs']
                    or exhaustive['scenario_count'] != 4096
                    or execution['scenario_count'] != 76
                    or execution['fault_scenario_count'] != 61
                    or execution['baseline_scenario_count'] != 15
                    or execution['all_fixed_execution_cases_passed'] is not True):
                raise ValueError('unexpected_fixed_evidence')
            for evidence in (matrix, exhaustive, execution):
                if any(evidence[flag] is not False for flag in (
                    'independently_attested', 'studio_identity_verified',
                    'can_deliver_commands', 'permits_studio_mutation',
                    'production_writes_enabled', 'source_modified', 'journal_modified',
                )):
                    raise ValueError('evidence_attempted_authority_escalation')
            report.update({
                'symbolic_fault_phase_report': matrix,
                'symbolic_three_event_report': exhaustive,
                'executed_memory_report': execution,
                'offline_checks_passed': True,
                'candidate_status': 'offline_checks_passed_windows_regression_pending',
            })
        except Exception:
            # Do not print arbitrary exceptions that might contain fake tokens
            # or local paths. Fail closed; pytest provides debugging detail.
            report['candidate_status'] = 'blocked_offline_execution'
    report['report_content_sha256'] = sha256(canonical(report).encode('ascii')).hexdigest()
    return report
