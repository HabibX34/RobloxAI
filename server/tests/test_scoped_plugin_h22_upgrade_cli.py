# ============================================================================
# ROBLOXAI | STEP 18.5H2.2 DEFAULT-DENY CLI SECURITY TESTS
# File: server/tests/test_scoped_plugin_h22_upgrade_cli.py
# Version: 0.1.0
# Purpose: CLI must not grant Studio, CAS or journal mutation.
# ============================================================================
from __future__ import annotations
import pytest
from try_scoped_plugin_h22_upgrade import main as upgrade
from try_watchdog_timing_evidence import main as analyze


@pytest.mark.parametrize('flag',['--production-write','--queue','--apply','--reconcile','--rollback','--install-plugin','--start-dispatcher'])
def test_generator_denies_mutating_flags(flag,tmp_path,capsys):
    assert upgrade([flag,'--repository-root',str(tmp_path)])==2
    assert 'BLOCKED' in capsys.readouterr().out
    assert list(tmp_path.iterdir())==[]


@pytest.mark.parametrize('flag',['--queue','--write','--reconcile','--retry','--rollback','--install-plugin'])
def test_analyzer_denies_mutating_flags(flag,tmp_path,capsys):
    assert analyze(['--trace-file',str(tmp_path/'missing.txt'),
       '--stop-before','2026-11-02T18:00:00Z','--stop-after','2026-11-02T18:00:01Z',flag])==2
    assert 'BLOCKED' in capsys.readouterr().out


def test_no_source_files_created_by_check(tmp_path,capsys):
    assert upgrade(['--check','--repository-root',str(tmp_path)])==2
    assert 'BLOCKED' in capsys.readouterr().out


def test_analyzer_requires_existing_file(tmp_path,capsys):
    assert analyze(['--trace-file',str(tmp_path/'missing.txt'),
       '--stop-before','2026-11-02T18:00:00Z','--stop-after','2026-11-02T18:00:01Z'])==2
    assert 'trace_must_be_regular_file_outside_git' in capsys.readouterr().out


def test_analyzer_summarizes_sanitized_trace_only(tmp_path,capsys):
    trace=tmp_path/'trace.txt'
    trace.write_text('ROBLOXAI_H22_TIMING event=pending_received utc=2026-11-02T18:00:00Z pending_age_ms=0 remaining_ms=150000\n'
                     'ROBLOXAI_H22_TIMING event=pending_probe_failed utc=2026-11-02T18:00:10Z pending_age_ms=10000 remaining_ms=140000\n')
    assert analyze(['--trace-file',str(trace),
        '--stop-before','2026-11-02T18:00:06Z','--stop-after','2026-11-02T18:00:08Z'])==0
    output=capsys.readouterr().out
    assert 'correlated_early_probe_failure' in output
    assert 'STUDIO ATTESTED: False' in output
