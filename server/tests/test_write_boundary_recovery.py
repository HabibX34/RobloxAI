# ============================================================================
# ROBLOXAI | STEP 18.5A READ-ONLY CONDITIONAL ROLLBACK TESTS
# File: server/tests/test_write_boundary_recovery.py
# Version: 0.1.0
# Purpose: No automatic rollback; identify conflicted/stale source only.
# ============================================================================

from dataclasses import replace
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from uuid import uuid4

import pytest

from app.services.change_preview_service import RollbackDraft
from app.services.write_boundary_recovery import assess_conditional_rollback
from app.services.write_boundary_scope import ExactWriteScope, WriteBoundaryError
from app.tools import studio_contract
from app.tools.studio_inspection import InspectionReceipt

PROJECT='DISPOSABLE_SANDBOX_LAB_ONLY'
TARGET=('ServerStorage','RobloxAI_CAS_Sandbox')
ORIGINAL='return {value=1}'
PROPOSED='return {value=2}'
A=sha256(ORIGINAL.encode()).hexdigest()
B=sha256(PROPOSED.encode()).hexdigest()


def read(source, *, cls='ModuleScript', target=TARGET, when=None):
    req=studio_contract.make_request('studio.read_script',target)
    response=studio_contract.decode_response(json.dumps({
        'type':'response','version':1,'request_id':req.request_id,
        'operation':'studio.read_script','status':'ok','error':None,
        'result':{'target':list(target),'class_name':cls,'source':source,
                  'sha256':sha256(source.encode()).hexdigest()}
    }),expected_request=req)
    return InspectionReceipt(req,response,when or datetime.now(timezone.utc))


@pytest.fixture
def scenario():
    scope=ExactWriteScope(PROJECT,TARGET,'ModuleScript')
    draft=RollbackDraft(target=TARGET,script_class='ModuleScript',original_source=ORIGINAL,
                       expected_current_sha256=B,restore_sha256=A,
                       backup_reference=str(uuid4()),observed_request_id=str(uuid4()))
    return scope,draft


def test_expected_current_sha_is_only_a_candidate(scenario):
    scope,draft=scenario
    result=assess_conditional_rollback(draft=draft,current=read(PROPOSED),scope=scope)
    assert result.state == 'candidate_only'
    assert result.observed_sha256 == B and result.restore_sha256 == A
    assert not result.grants_execution
    assert not hasattr(result,'execute')


def test_conflict_fails_to_authorize(scenario):
    scope,draft=scenario
    result=assess_conditional_rollback(draft=draft,current=read('return {value=999}'),scope=scope)
    assert result.state == 'source_conflict' and not result.grants_execution


def test_restore_source_hash_mismatch_blocks(scenario):
    scope,draft=scenario
    with pytest.raises(WriteBoundaryError,match='hash_bound'):
        assess_conditional_rollback(draft=replace(draft,original_source='tampered'),
                                    current=read(PROPOSED),scope=scope)


def test_wrong_target_scope_blocks(scenario):
    scope,draft=scenario
    other=ExactWriteScope(PROJECT,('ServerStorage','Other'),'ModuleScript')
    with pytest.raises(WriteBoundaryError,match='outside_scope'):
        assess_conditional_rollback(draft=draft,current=read(PROPOSED),scope=other)


def test_wrong_live_target_blocks(scenario):
    scope,draft=scenario
    with pytest.raises(Exception):
        assess_conditional_rollback(draft=draft,current=read(PROPOSED,target=('ServerStorage','Other')),scope=scope)


def test_wrong_class_blocks(scenario):
    scope,draft=scenario
    with pytest.raises(WriteBoundaryError,match='class_changed'):
        assess_conditional_rollback(draft=draft,current=read(PROPOSED,cls='Script'),scope=scope)


def test_stale_receipt_fails(scenario):
    scope,draft=scenario
    with pytest.raises(Exception):
        assess_conditional_rollback(draft=draft,current=read(PROPOSED,when=datetime.now(timezone.utc)-timedelta(hours=1)),scope=scope)


def test_max_source_bytes_enforced(scenario):
    scope,draft=scenario
    tiny=ExactWriteScope(PROJECT,TARGET,'ModuleScript',max_source_bytes=2)
    with pytest.raises(WriteBoundaryError,match='too_large'):
        assess_conditional_rollback(draft=draft,current=read(PROPOSED),scope=tiny)


def test_invalid_digest_rejected(scenario):
    scope,draft=scenario
    with pytest.raises(WriteBoundaryError,match='invalid_rollback'):
        assess_conditional_rollback(draft=replace(draft,expected_current_sha256='xyz'),
                                    current=read(PROPOSED),scope=scope)


def test_read_request_replay_refused(scenario):
    scope,draft=scenario
    observation=read(PROPOSED)
    with pytest.raises(WriteBoundaryError,match='new_read'):
        assess_conditional_rollback(draft=replace(draft,observed_request_id=observation.request.request_id),
                                    current=observation,scope=scope)


def test_no_write_or_backup_methods_in_recovery(scenario):
    scope,draft=scenario
    result=assess_conditional_rollback(draft=draft,current=read(PROPOSED),scope=scope)
    assert all(not hasattr(result, method) for method in ('apply','rollback','enqueue','restore','write_source'))
