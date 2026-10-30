# ============================================================================
# ROBLOXAI | STEP 18.4 DURABLE SANDBOX POLICY EVIDENCE TESTS
# File: server/tests/test_sandbox_policy_receipts.py
# Version: 0.1.0
# Purpose: Source-free atomic policy receipt persistence, corruption checks,
#          exact transaction identities, path safety, no signatures claimed.
# ============================================================================
from __future__ import annotations

import json
from dataclasses import FrozenInstanceError, replace
from uuid import uuid4

import pytest

from app.services.sandbox_policy_receipts import SandboxPolicyReceiptStore, PolicyReceiptError
from app.tools.studio_cas_lab_contract import ORIGINAL_SHA256, PROPOSED_SHA256, SANDBOX_TARGET


@pytest.fixture
def setup(tmp_path):
    root = tmp_path / 'policy'; root.mkdir()
    store = SandboxPolicyReceiptStore(root)
    fields = dict(transaction_id=str(uuid4()), operation='apply', backup_id=str(uuid4()),
                  preview_id=str(uuid4()), plan_fingerprint='a'*64,
                  action_fingerprint='b'*64, policy_fingerprint='c'*64)
    return store, fields


def test_save_and_load_exact_source_free_receipt(setup):
    store, fields = setup
    row = store.save(**fields)
    assert store.load(fields['transaction_id']) == row
    assert row.review_status == 'authorized'
    assert row.target == SANDBOX_TARGET
    assert row.expected_sha256 == ORIGINAL_SHA256
    assert row.proposed_sha256 == PROPOSED_SHA256
    assert row.grants_studio_execution is False
    raw = (store.root / (row.transaction_id+'.json')).read_text()
    assert 'return {' not in raw and 'PAIRING TOKEN' not in raw


def test_restore_is_reverse_source(setup):
    store, fields = setup
    row = store.save(**{**fields, 'operation':'restore'})
    assert row.expected_sha256 == PROPOSED_SHA256
    assert row.proposed_sha256 == ORIGINAL_SHA256


def test_one_file_per_transaction_no_replay(setup):
    store, fields = setup
    store.save(**fields)
    with pytest.raises(PolicyReceiptError, match='cannot_durably'):
        store.save(**fields)
    assert store.load(fields['transaction_id']).action_fingerprint == fields['action_fingerprint']


def test_missing_policy_dir_denied(tmp_path):
    with pytest.raises(PolicyReceiptError):
        SandboxPolicyReceiptStore(tmp_path/'missing')._root()


def test_git_directory_rejected(tmp_path):
    (tmp_path/'.git').mkdir()
    policy = tmp_path/'policy';policy.mkdir()
    with pytest.raises(PolicyReceiptError, match='outside_git'):
        SandboxPolicyReceiptStore(policy)._root()


def test_same_source_sha_fingerprints_not_permissions(setup):
    store, fields = setup
    assert store.save(**fields).grants_studio_execution is False


@pytest.mark.parametrize('key,value', [
    ('operation','delete'),('operation','Apply'),('transaction_id','not-a-uuid'),
    ('backup_id','bad'),('preview_id','bad'),('plan_fingerprint','0'*65),
    ('policy_fingerprint','z'*64),('action_fingerprint',''),
])
def test_invalid_inputs_fail_closed(setup, key, value):
    store, fields = setup
    with pytest.raises(PolicyReceiptError):
        store.save(**{**fields,key:value})


@pytest.mark.parametrize('key,value', [
    ('review_status','pending'),('operation','restore'),('project_name','Neon Arena'),
    ('target',['Workspace','evil']),('expected_sha256','0'*64),
    ('proposed_sha256','0'*64),('policy_fingerprint','0'*64),
    ('action_fingerprint','0'*64),('receipt_sha256','0'*64),
])
def test_document_mutation_detected(setup,key,value):
    store, fields = setup
    row = store.save(**fields)
    path = store.root/(row.transaction_id+'.json')
    doc = json.loads(path.read_text());doc[key] = value
    path.write_text(json.dumps(doc))
    with pytest.raises(PolicyReceiptError):
        store.load(row.transaction_id)


def test_duplicate_json_fields_detected(setup):
    store, fields = setup
    row = store.save(**fields)
    path = store.root/(row.transaction_id+'.json')
    raw = path.read_text().replace('"operation":"apply",','"operation":"apply","operation":"apply",')
    path.write_text(raw)
    with pytest.raises(PolicyReceiptError, match='duplicate'):
        store.load(row.transaction_id)


def test_truncated_document_detected(setup):
    store, fields = setup
    row=store.save(**fields)
    path=store.root/(row.transaction_id+'.json')
    path.write_text('{')
    with pytest.raises(PolicyReceiptError):
        store.load(row.transaction_id)


def test_file_swapping_detected(setup):
    store, fields = setup
    row = store.save(**fields)
    path = store.root/(row.transaction_id+'.json')
    other = str(uuid4())
    path.rename(store.root/(other+'.json'))
    with pytest.raises(PolicyReceiptError, match='identity_mismatch'):
        store.load(other)


def test_unsafe_symlink_receipt_rejected(setup,tmp_path):
    store, fields = setup
    row = store.save(**fields)
    alias = store.root/(str(uuid4())+'.json')
    try:
        alias.symlink_to(store.root/(row.transaction_id+'.json'))
    except OSError:
        pytest.skip('symlinks_not_available_on_this_platform')
    with pytest.raises(PolicyReceiptError, match='symlink'):
        store.load(alias.stem)


def test_oversized_receipt_denied(setup):
    store, fields = setup
    row = store.save(**fields)
    path=store.root/(row.transaction_id+'.json')
    path.write_bytes(b'a'*5000)
    with pytest.raises(PolicyReceiptError,match='size'):
        store.load(row.transaction_id)


def test_immutable_result(setup):
    store, fields = setup
    row = store.save(**fields)
    with pytest.raises(FrozenInstanceError):
        row.action_fingerprint = '0'*64


def test_no_file_before_full_validation(setup):
    store, fields = setup
    with pytest.raises(PolicyReceiptError):
        store.save(**{**fields,'policy_fingerprint':'INVALID'})
    assert list(store.root.iterdir()) == []


def test_invalid_uuid_load_denied(setup):
    store,_=setup
    with pytest.raises(PolicyReceiptError):
        store.load('../path')


def test_directory_symlink_denied(tmp_path):
    original=tmp_path/'original';original.mkdir()
    alias=tmp_path/'alias'
    try:
        alias.symlink_to(original,target_is_directory=True)
    except OSError:
        pytest.skip('symlinks_not_available_on_this_platform')
    with pytest.raises(PolicyReceiptError,match='symlink'):
        SandboxPolicyReceiptStore(alias)._root()
