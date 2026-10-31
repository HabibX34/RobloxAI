# ============================================================================
# ROBLOXAI | STEP 18.5C PHASE 2 POLICY RECEIPT TESTS
# File: server/tests/test_scoped_policy_receipts.py
# Version: 0.1.0
# Purpose: Strict source-free evidence, private file identity and tamper checks.
# ============================================================================
from __future__ import annotations

from dataclasses import replace
from hashlib import sha256
from uuid import uuid4
import json

import pytest

from app.services.scoped_policy_receipts import ScopedPolicyReceiptStore, ScopedPolicyReceiptError
from app.tools.scoped_cas_transport import ALLOWED_TARGETS, PROJECT

DIGEST_A = sha256(b'original').hexdigest()
DIGEST_B = sha256(b'proposed').hexdigest()

@pytest.fixture
def store(tmp_path):
    root=tmp_path/'private_policy';root.mkdir()
    return ScopedPolicyReceiptStore(root)


def fields(target=ALLOWED_TARGETS[0]):
    return dict(transaction_id=str(uuid4()), backup_id=str(uuid4()), preview_id=str(uuid4()),
                target=target, expected_sha256=DIGEST_A, proposed_sha256=DIGEST_B,
                plan_fingerprint=DIGEST_A, action_fingerprint=DIGEST_B,
                policy_fingerprint=sha256(b'policy').hexdigest())


def test_roundtrip_source_free_only(store):
    props=fields()
    got=store.save(**props)
    assert got.transaction_id==props['transaction_id']
    assert got.target==ALLOWED_TARGETS[0]
    assert got.project==PROJECT
    assert got.review_status=='authorized'
    assert not got.grants_execution
    text=(store.root/(got.transaction_id+'.json')).read_text()
    assert 'source' not in json.loads(text) and 'token' not in text


def test_target_b_supported(store):
    row=store.save(**fields(ALLOWED_TARGETS[1]))
    assert store.load(row.transaction_id).target==ALLOWED_TARGETS[1]


def test_duplicate_transaction_id_refused(store):
    props=fields();store.save(**props)
    with pytest.raises(ScopedPolicyReceiptError):store.save(**props)


@pytest.mark.parametrize('target', [('Workspace','Anything'),('ServerStorage','Production'),('ServerStorage',),('ServerStorage','RobloxAI_Scoped_Test_A','Nested')])
def test_other_targets_rejected(store,target):
    with pytest.raises(ScopedPolicyReceiptError):store.save(**fields(target))


@pytest.mark.parametrize('name', ['expected_sha256','proposed_sha256','plan_fingerprint','action_fingerprint','policy_fingerprint'])
def test_wrong_fingerprint_rejected(store,name):
    props=fields();props[name]='broken'
    with pytest.raises(ScopedPolicyReceiptError):store.save(**props)


def test_source_hashes_must_differ(store):
    props=fields();props['proposed_sha256']=props['expected_sha256']
    with pytest.raises(ScopedPolicyReceiptError):store.save(**props)


def test_invalid_uuid_rejected(store):
    props=fields();props['transaction_id']='not-a-uuid'
    with pytest.raises(ScopedPolicyReceiptError):store.save(**props)


def test_missing_receipt_rejected(store):
    with pytest.raises(ScopedPolicyReceiptError):store.load(str(uuid4()))


def test_receipt_content_tamper_rejected(store):
    props=fields();r=store.save(**props)
    path=store.root/(r.transaction_id+'.json')
    doc=json.loads(path.read_text())
    doc['action_fingerprint']=sha256(b'malicious').hexdigest()
    path.write_text(json.dumps(doc))
    with pytest.raises(ScopedPolicyReceiptError,match='integrity'):store.load(r.transaction_id)


def test_duplicate_json_keys_rejected(store):
    props=fields();r=store.save(**props)
    path=store.root/(r.transaction_id+'.json')
    text=path.read_text().replace('"review_status":', '"review_status":"authorized","review_status":')
    path.write_text(text)
    with pytest.raises(ScopedPolicyReceiptError,match='duplicate'):store.load(r.transaction_id)


def test_torn_record_rejected(store):
    props=fields();r=store.save(**props)
    path=store.root/(r.transaction_id+'.json')
    path.write_bytes(b'{}')
    with pytest.raises(ScopedPolicyReceiptError):store.load(r.transaction_id)


def test_outside_git_only(tmp_path):
    project=tmp_path/'project';project.mkdir(); (project/'.git').mkdir()
    private=project/'policy';private.mkdir()
    p=ScopedPolicyReceiptStore(private)
    with pytest.raises(ScopedPolicyReceiptError):p.save(**fields())


def test_missing_directory_rejected(tmp_path):
    p=ScopedPolicyReceiptStore(tmp_path/'missing')
    with pytest.raises(ScopedPolicyReceiptError):p.save(**fields())


def test_symlink_directory_rejected_when_supported(tmp_path):
    other=tmp_path/'real';other.mkdir()
    link=tmp_path/'link'
    try:link.symlink_to(other,target_is_directory=True)
    except OSError:pytest.skip('Windows symlink privileges unavailable')
    p=ScopedPolicyReceiptStore(link)
    with pytest.raises(ScopedPolicyReceiptError):p.save(**fields())


def test_hardlink_to_receipt_refused(tmp_path,store):
    props=fields();r=store.save(**props)
    path=store.root/(r.transaction_id+'.json')
    import os
    duplicate=tmp_path/'alternate.json'
    try:os.link(path,duplicate)
    except OSError:pytest.skip('hardlink unsupported')
    with pytest.raises(ScopedPolicyReceiptError,match='file_identity'):store.load(r.transaction_id)
