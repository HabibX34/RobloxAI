# ============================================================================
# ROBLOXAI | REVIEWED OFFLINE INVENTORY REGRESSION
# File: server/tests/test_offline_inventory_review.py
# Purpose: Keep reviewed deltas visible and reject subsequent source drift.
# ============================================================================
"""Reviewed fixture revisions stay visible and do not excuse later source drift."""
from hashlib import sha256
from pathlib import Path
import shutil

import pytest
from offline_checks import scoped_v2_execution as execution
from offline_checks import step18_5i_acceptance as acceptance
from offline_checks.step18_5i_manifest import (
    BASELINE_COMMIT, INVENTORY_REVISION, REVIEWED_SOURCE_DELTAS, SOURCE_PINS,
)

ROOT = Path(__file__).resolve().parents[2]


def test_reviewed_revision_is_explicit_in_report_and_digest():
    report = acceptance.build_acceptance()
    assert report['offline_checks_passed'] is True
    assert report['baseline_commit'] == BASELINE_COMMIT == 'f4803b3708eb5174becbc2be88eccffc15b5b6f3'
    assert report['source_inventory_revision'] == INVENTORY_REVISION
    assert report['reviewed_source_deltas'] == REVIEWED_SOURCE_DELTAS
    assert len(REVIEWED_SOURCE_DELTAS) == 2
    for name, delta in REVIEWED_SOURCE_DELTAS.items():
        data = (ROOT / name).read_bytes().replace(b'\r\n', b'\n')
        assert sha256(data).hexdigest() == delta['current_sha256'] == SOURCE_PINS[name]
        assert delta['previous_sha256'] != delta['current_sha256']
    revised_digest = report.pop('report_content_sha256')
    assert sha256(acceptance.canonical(report).encode('ascii')).hexdigest() == revised_digest
    report.pop('source_inventory_revision')
    report.pop('reviewed_source_deltas')
    assert sha256(acceptance.canonical(report).encode('ascii')).hexdigest() != revised_digest


@pytest.mark.parametrize('name', REVIEWED_SOURCE_DELTAS)
def test_reviewed_file_still_refuses_subsequent_drift(tmp_path, monkeypatch, name):
    for source in SOURCE_PINS:
        target = tmp_path / source
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / source, target)
    with (tmp_path / name).open('ab') as stream:
        stream.write(b'\n# unreviewed later change\n')

    def forbidden():
        pytest.fail('source drift must block before offline execution')

    monkeypatch.setattr(execution, 'build_execution_evidence', forbidden)
    report = acceptance.build_acceptance(root=tmp_path)
    assert report['candidate_status'] == 'blocked_source_integrity'
    assert report['offline_checks_passed'] is False
    assert {'path': name, 'status': 'source_drift'} in report['source_inventory']
    assert 'executed_memory_report' not in report
