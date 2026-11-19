# ============================================================================
# ROBLOXAI | NATIVE WORKER CONTRACT REGRESSION
# File: server/tests/test_native_studio_tests.py
# Purpose: Adversarial result/source boundaries; native runs are separate evidence.
# Security: Fake owners here never count as native Studio acceptance.
# ============================================================================
from hashlib import sha256
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import pytest

from app.services import native_studio_tests as native


@pytest.fixture
def suite():
    return native.NativeTestSuite('Arithmetic', (
        native.NativeTestCase('Add', 'check(module.add(2, 3) == 5)'),
        native.NativeTestCase('Zero', 'check(module.add(0, 0) == 0)'),
    ))


def result_row(suite):
    return {'schema': native.SCHEMA, 'request_id': 'current-request', 'proof': 'private-proof',
            'module_sha256': 'a' * 64, 'suite_sha256': suite.fingerprint, 'load_ok': True,
            'cases': [{'id': c.id, 'status': 'passed', 'assertions': 1, 'reason': 'checks_passed'} for c in suite.cases]}


def parse(row, suite):
    return native.parse_result((native.PREFIX + json.dumps(row)).encode('utf-8'), suite=suite,
        request_id='current-request', proof='private-proof', module_hash='a' * 64)


def test_only_correlated_meaningful_cases_pass(suite):
    row = result_row(suite)
    assert len(parse(row, suite)) == 2
    row['cases'][0].update(status='failed', reason='case_failed')
    assert parse(row, suite)[0]['status'] == 'failed'
    row['load_ok'] = False
    for case in row['cases']:
        case.update(status='failed', assertions=0, reason='module_load_failed')
    assert all(c['status'] == 'failed' for c in parse(row, suite))


@pytest.mark.parametrize('key,value', [
    ('proof', 'stolen-old-proof'), ('request_id', 'old-request'), ('module_sha256', 'b' * 64),
    ('suite_sha256', 'b' * 64), ('schema', 'invented-schema'), ('load_ok', 1),
    ('cases', []), ('cases', {}), ('cases', None),
])
def test_stale_incomplete_or_coerced_results_fail(suite, key, value):
    row = result_row(suite)
    row[key] = value
    with pytest.raises(native.NativeTestError): parse(row, suite)


@pytest.mark.parametrize('mutation', [
    {'assertions': 0}, {'assertions': True}, {'assertions': 1001}, {'assertions': -1},
    {'id': 'Invented'}, {'status': 'success'}, {'reason': 'no_assertions'},
    {'reason': 'model says success'}, {'unregistered': True},
])
def test_model_claims_and_zero_assertion_passes_are_not_success(suite, mutation):
    row = result_row(suite)
    row['cases'][0].update(mutation)
    with pytest.raises(native.NativeTestError): parse(row, suite)


def test_case_order_duplicates_extra_fields_and_early_end_test_fail(suite):
    row = result_row(suite)
    for changed in ({}, None, 'Success!', {'error': 'native_test_launch_failed'},
                    dict(row, unexpected=True), dict(row, cases=list(reversed(row['cases']))),
                    dict(row, cases=[row['cases'][0], row['cases'][0]])):
        with pytest.raises(native.NativeTestError): parse(changed, suite)


@pytest.mark.parametrize('raw', [b'', b'ordinary model print: PASS', b'\xff',
    b'ROBLOXAI_NATIVE_TEST_RESULT={"proof":1,"proof":2}',
    b'ROBLOXAI_NATIVE_TEST_RESULT={"proof":NaN}',
    b'ROBLOXAI_NATIVE_TEST_RESULT=' + b'[' * 1100,
])
def test_malformed_or_ambiguous_output_fails(suite, raw):
    with pytest.raises(native.NativeTestError):
        native.parse_result(raw, suite=suite, request_id='current-request', proof='private-proof', module_hash='a' * 64)


def test_cli_source_echo_is_ignored_and_second_marker_is_rejected(suite):
    real = (native.PREFIX + json.dumps(result_row(suite))).encode('utf-8')
    echo = b'print("ROBLOXAI_NATIVE_TEST_RESULT=" .. h:JSONEncode(result))\n'
    kwargs = dict(suite=suite, request_id='current-request', proof='private-proof', module_hash='a' * 64)
    assert len(native.parse_result(echo + real, **kwargs)) == 2
    with pytest.raises(native.NativeTestError): native.parse_result(real + b'\n' + real, **kwargs)
    with pytest.raises(native.NativeTestError): native.parse_result(b'x' * (native.MAX_LOG_BYTES + 1), **kwargs)


def test_registered_tests_and_model_source_never_enter_privileged_bootstrap(suite):
    source = 'return {text = "</ProtectedString><Item class=\\"Script\\"> & source"}\n'
    runner = native.runner_source('a' * 64, suite, 'current-request', 'private-proof')
    assert 'private-proof' not in native.BOOTSTRAP
    assert source not in native.BOOTSTRAP
    assert all(case.body not in native.BOOTSTRAP for case in suite.cases)
    tree = ET.fromstring(native.place_xml(source, runner))
    scripts = tree.findall(".//Item[@class='Script']")
    modules = tree.findall(".//Item[@class='ModuleScript']")
    assert len(scripts) == len(modules) == 1
    assert modules[0].find("Properties/ProtectedString[@name='Source']").text == source
    assert scripts[0].find("Properties/ProtectedString[@name='Source']").text == runner
    # The proof is inaccessible through GetTestArgs or public attributes.
    assert 'SetAttribute' not in runner and 'GetTestArgs' not in runner
    assert 'ExecuteRunModeAsync({})' in native.BOOTSTRAP


@pytest.mark.parametrize('cases', [(), [], (native.NativeTestCase('A', 'check(true)'),) * 2,
                                  ({'id': 'ModelSupplied', 'body': 'check(true)'},)])
def test_registration_requires_bounded_operator_objects(cases):
    with pytest.raises(native.NativeTestError): native.NativeTestSuite('Suite', cases)


def test_suite_hash_binds_exact_operator_cases(suite):
    changed = native.NativeTestSuite(suite.id, (native.NativeTestCase('Add', 'check(false)'), suite.cases[1]))
    assert changed.fingerprint != suite.fingerprint


def make_worker(tmp_path, suite, *, enabled=True):
    binary = tmp_path / 'RobloxStudioBeta.exe'
    binary.write_bytes(b'fake executable never actually launched')
    return native.NativeStudioTester(binary, sha256(binary.read_bytes()).hexdigest(), (suite,),
                                     directory=tmp_path, enabled=enabled)


def test_disabled_worker_and_changed_executable_create_no_worker_artifacts(tmp_path, suite):
    worker = make_worker(tmp_path, suite, enabled=False)
    with pytest.raises(native.NativeTestError, match='disabled'): worker.run('return {}', suite.id)
    worker.enabled = True
    worker.executable.write_bytes(b'changed executable')
    with pytest.raises(native.NativeTestError, match='executable_changed'): worker.run('return {}', suite.id)
    assert not list(tmp_path.glob('RobloxAI_OwnedTest_*'))


class FakeOwner:
    """Lifecycle fixture only: intentionally not native Studio evidence."""
    created = []
    status = None
    cleanup = True

    def __init__(self, executable, args, *, directory, limits):
        self.root, self.args = Path(directory), args
        self.process_id, self.cleanup_confirmed = 123456, False
        self.created.append(self)

    def start(self): return self
    def poll(self): return self.status
    def close(self): self.cleanup_confirmed = self.cleanup


def test_cancel_owns_cleanup_and_never_promotes_a_partial_result(tmp_path, suite, monkeypatch):
    FakeOwner.created.clear()
    monkeypatch.setattr(native, 'OwnedWindowsProcess', FakeOwner)
    worker = make_worker(tmp_path, suite)
    calls = []
    def cancelled():
        calls.append(1)
        return len(calls) > 1
    receipt = worker.run('return {}', suite.id, cancelled=cancelled)
    assert receipt['outcome'] == 'cancelled' and receipt['cleanup_confirmed']
    owner = FakeOwner.created[-1]
    assert '--localPlaceFile' in owner.args and '--quitAfterExecution' in owner.args
    saved = json.loads((owner.root / 'receipt.json').read_text(encoding='utf-8'))
    assert saved == receipt and 'proof' not in saved


def test_unconfirmed_cleanup_and_nonzero_exit_never_pass(tmp_path, suite, monkeypatch):
    monkeypatch.setattr(native, 'OwnedWindowsProcess', FakeOwner)
    monkeypatch.setattr(FakeOwner, 'status', 7)
    monkeypatch.setattr(FakeOwner, 'cleanup', False)
    receipt = make_worker(tmp_path, suite).run('return {}', suite.id)
    assert receipt['outcome'] == 'unknown' and receipt['reason'] == 'native_cleanup_unconfirmed'


def test_callback_failure_still_closes_owned_worker_and_hides_exception(tmp_path, suite, monkeypatch):
    monkeypatch.setattr(native, 'OwnedWindowsProcess', FakeOwner)
    calls = []
    def check():
        calls.append(1)
        if len(calls) > 1: raise RuntimeError('sensitive provider/source exception')
        return False
    receipt = make_worker(tmp_path, suite).run('return {}', suite.id, cancelled=check)
    assert receipt['outcome'] == 'unknown' and receipt['cleanup_confirmed']
    assert 'sensitive' not in json.dumps(receipt)
