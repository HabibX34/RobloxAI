# ============================================================================
# ROBLOXAI | STEP 18.5I3G OFFLINE COVERAGE REPORT CLI TESTS
# File: server/tests/test_scoped_v2_fault_coverage_cli.py
# Version: 0.1.0
# Purpose: Ensure stdout-only deterministic symbolic coverage, never Studio IO.
# ============================================================================
from __future__ import annotations

import json
import pytest
from try_scoped_v2_fault_coverage import main


def test_default_cli_source_free_and_71_symbolic_scenarios(capsys):
    assert main([])==0
    data=json.loads(capsys.readouterr().out)
    assert data['scenario_count']==71
    assert data['evidence_kind']=='offline_symbolic_oracle_only'
    assert data['execution_test_results_included'] is False
    assert data['missing_fault_phase_pairs']==[]
    assert data['permits_studio_mutation'] is False


def test_exhaustive_cli_4096_symbolic_scenarios(capsys):
    assert main(['--suite','three-event-exhaustive'])==0
    data=json.loads(capsys.readouterr().out)
    assert data['scenario_count']==4096
    assert data['execution_test_results_included'] is False
    assert data['missing_fault_phase_pairs']


def test_pretty_cli_has_identical_data(capsys):
    assert main(['--pretty'])==0
    pretty=capsys.readouterr().out
    assert '\n  "schema": ' in pretty
    assert main([])==0
    compact=capsys.readouterr().out
    assert json.loads(pretty)==json.loads(compact)


def test_no_custom_file_path_or_external_log_ingestion():
    with pytest.raises(SystemExit) as ex:
        main(['--input','C:/Users/Admin/private-journal'])
    assert ex.value.code==2


def test_cli_repeated_calls_deterministic(capsys):
    main([]);first=capsys.readouterr().out
    main([]);second=capsys.readouterr().out
    assert first==second
