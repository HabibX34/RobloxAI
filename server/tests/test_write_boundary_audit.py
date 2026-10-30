# ============================================================================
# ROBLOXAI | STEP 18.5A INERT AUDIT TESTS
# File: server/tests/test_write_boundary_audit.py
# Version: 0.1.0
# Purpose: One-shot source-free durable preflight, tamper checks, lock binding.
# ============================================================================

from dataclasses import replace
from datetime import datetime, timezone
from hashlib import sha256
import json
from uuid import uuid4

import pytest

from app.services.write_boundary_audit import WriteBoundaryAudit, BoundaryAuditError
from app.services.write_boundary_scope import ScopedWriteEvidence
from app.services.write_target_lock import StudioTargetLock

PROJECT = 'DISPOSABLE_SANDBOX_LAB_ONLY'
TARGET = ('ServerStorage', 'RobloxAI_CAS_Sandbox')
A = sha256(b'return 1').hexdigest()
B = sha256(b'return 2').hexdigest()


@pytest.fixture
def env(tmp_path):
    audit_dir = tmp_path / 'audit'; audit_dir.mkdir()
    locks_dir = tmp_path / 'locks'; locks_dir.mkdir()
    item = ScopedWriteEvidence(
        evidence_id=str(uuid4()), preview_id=str(uuid4()), project=PROJECT,
        target=TARGET, script_class='ModuleScript',
        expected_sha256=A, proposed_sha256=B, original_bytes=8, proposed_bytes=8,
        plan_fingerprint=sha256(b'plan').hexdigest(),
        action_fingerprint=sha256(b'action').hexdigest(),
        policy_fingerprint=sha256(b'policy').hexdigest(),
        observation_request_id=str(uuid4()), recorded_at=datetime.now(timezone.utc).isoformat(),
    )
    return WriteBoundaryAudit(audit_dir), StudioTargetLock(locks_dir, project=PROJECT, target=TARGET), item


def test_inert_receipt_round_trip(env):
    audit, lock, item = env
    with lock:
        result = audit.save(item, lock=lock)
        assert result.evidence == item
        assert not result.grants_execution and result.state == 'inert_preflight_only'
    assert audit.load(item.preview_id) == result
    data = (audit.root / (item.preview_id + '.json')).read_text()
    assert 'return 1' not in data and 'return 2' not in data
    assert 'receipt_sha256' in data


def test_must_hold_exact_matching_lock(env):
    audit, lock, item = env
    with pytest.raises(BoundaryAuditError, match='matching'):
        audit.save(item, lock=lock)
    with lock:
        with pytest.raises(BoundaryAuditError, match='matching'):
            audit.save(replace(item, target=('ServerStorage','Another')), lock=lock)


def test_replay_refused_by_durable_exclusive_file(env):
    audit, lock, item = env
    with lock:
        audit.save(item, lock=lock)
        with pytest.raises(BoundaryAuditError, match='already_exists'):
            audit.save(replace(item, evidence_id=str(uuid4())), lock=lock)
    assert len(list(audit.root.iterdir())) == 1


def test_invalid_receipt_is_rejected_before_write(env):
    audit, lock, item = env
    with lock:
        with pytest.raises(BoundaryAuditError):
            audit.save(replace(item, expected_sha256='not-a-hash'), lock=lock)
    assert list(audit.root.iterdir()) == []


def test_same_folder_as_lock_blocked(env):
    _, lock, item = env
    with lock:
        with pytest.raises(BoundaryAuditError, match='must_differ'):
            WriteBoundaryAudit(lock.root).save(item, lock=lock)


def test_corrupt_json_fails_closed(env):
    audit, lock, item = env
    with lock:
        audit.save(item, lock=lock)
    path = audit.root / (item.preview_id + '.json')
    path.write_bytes(b'{broken')
    with pytest.raises(BoundaryAuditError, match='invalid_preflight'):
        audit.load(item.preview_id)


def test_corrupt_hash_fails_closed(env):
    audit, lock, item = env
    with lock:
        audit.save(item, lock=lock)
    path = audit.root / (item.preview_id + '.json')
    data = json.loads(path.read_text())
    data['policy_fingerprint'] = A
    path.write_text(json.dumps(data))
    with pytest.raises(BoundaryAuditError, match='digest_mismatch'):
        audit.load(item.preview_id)


def test_duplicate_json_keys_fail_closed(env):
    audit, lock, item = env
    with lock:
        audit.save(item, lock=lock)
    path = audit.root / (item.preview_id + '.json')
    raw = path.read_text().replace('"schema_version":1', '"schema_version":1,"schema_version":1')
    path.write_text(raw)
    with pytest.raises(BoundaryAuditError, match='duplicate'):
        audit.load(item.preview_id)


def test_no_symlink_receipt_load(env):
    audit, lock, item = env
    with lock:
        audit.save(item, lock=lock)
    p = audit.root / (item.preview_id + '.json')
    other = audit.root / 'temp.json'
    p.rename(other)
    try:
        p.symlink_to(other)
    except (OSError, NotImplementedError):
        pytest.skip('Windows symlink privilege unavailable')
    with pytest.raises(BoundaryAuditError, match='symlink'):
        audit.load(item.preview_id)


def test_no_git_repo_for_audit(env):
    audit, lock, item = env
    (audit.root / '.git').mkdir()
    with lock:
        with pytest.raises(BoundaryAuditError, match='outside_git'):
            audit.save(item, lock=lock)


def test_unrecognized_uuid_rejected_on_load(env):
    audit, _, _ = env
    with pytest.raises(BoundaryAuditError, match='identifier'):
        audit.load('../other')


def test_bad_state_not_accepted_even_if_rehashed(env):
    audit, lock, item = env
    with lock:
        audit.save(item, lock=lock)
    path = audit.root / (item.preview_id + '.json')
    doc = json.loads(path.read_text())
    doc['state'] = 'studio_write_authorized'
    signature = doc.pop('receipt_sha256')
    doc['receipt_sha256'] = sha256(json.dumps(doc,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    path.write_text(json.dumps(doc))
    with pytest.raises(BoundaryAuditError, match='schema'):
        audit.load(item.preview_id)


def test_receipt_does_not_expose_studio_writer(env):
    audit, lock, item = env
    with lock:
        archived = audit.save(item, lock=lock)
    assert not hasattr(audit, 'enqueue_write')
    assert not hasattr(archived, 'execute')
    assert not hasattr(archived, 'rollback')
