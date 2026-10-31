# ============================================================================
# ROBLOXAI | STEP 18.5E2 DETERMINISTIC CRASH/ACK LOSS FAULT MATRIX TESTS
# File: server/tests/test_scoped_failure_matrix.py
# Version: 0.1.0
# Purpose: Simulated interruptions never issue retries or rollback permissions.
# ============================================================================
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.services.scoped_failure_matrix import FailurePoint, assess_injected_failure
from app.services.scoped_transaction_audit import ScopedTransactionAuditor, BoundaryAuditError

PROJECT = "DISPOSABLE_SCOPED_LAB_ONLY"
OLD_SOURCE = "-- ROBLOXAI SCOPED LAB TEST ONLY\nreturn { value = 1 }"
OLD = sha256(OLD_SOURCE.encode()).hexdigest()
NEW = sha256(b"-- ROBLOXAI SCOPED LAB TEST ONLY\nreturn { value = 8 }").hexdigest()
STAGES = ["prepared", "queue_intent", "queued", "delivered", "plugin_succeeded", "verified"]


class Journal:
    def __init__(self, rows):self.rows = rows
    def history(self, txid):
        if not self.rows or self.rows[0]["txid"] != txid:raise RuntimeError("journal_missing")
        return [dict(r) for r in self.rows]


class Store:
    def __init__(self, row):self.row = row
    def load(self, key):
        if isinstance(self.row, Exception):raise self.row
        return self.row


@pytest.fixture(params=["ServerStorage/RobloxAI_Scoped_Test_A", "ServerStorage/RobloxAI_Scoped_Test_B"])
def env(request):
    txid, backup_id, request_id = str(uuid4()), str(uuid4()), str(uuid4())
    target = request.param
    now = datetime.now(timezone.utc) - timedelta(seconds=300)
    rows = [dict(txid=txid,seq=i,project=PROJECT,target=target,expected=OLD,proposed=NEW,
                 backup_id=backup_id,request_id=request_id if st in {"queued","delivered","plugin_succeeded"} else "",
                 state=st,time=now.isoformat()) for i,st in enumerate(STAGES)]
    j = Journal(rows)
    b = Store(SimpleNamespace(backup_id=backup_id,target=tuple(target.split("/")),project_name=PROJECT,
                              script_class="ModuleScript",expected_sha256=OLD,proposed_sha256=NEW,
                              original_source=OLD_SOURCE))
    p = Store(SimpleNamespace(transaction_id=txid,backup_id=backup_id,project=PROJECT,
                              target=tuple(target.split("/")),script_class="ModuleScript",review_status="authorized",
                              expected_sha256=OLD,proposed_sha256=NEW,plan_fingerprint=OLD,
                              action_fingerprint=NEW,policy_fingerprint=sha256(b"policy").hexdigest()))
    a=ScopedTransactionAuditor(journal=j,backup=b,policy_receipts=p)
    return SimpleNamespace(txid=txid,target=target,rows=rows,j=j,b=b,p=p,a=a)


def trim(e,state,*,recent=False):
    if state in STAGES:
        e.j.rows=e.rows[:STAGES.index(state)+1]
    elif state == "plugin_failed":
        e.j.rows=e.rows[:4]+[dict(e.rows[4],seq=4,state="plugin_failed")]
    elif state == "unknown":
        e.j.rows=e.rows[:3]+[dict(e.rows[3],seq=3,state="unknown",request_id="")]
    elif state == "observed_other":
        e.j.rows=e.rows[:3]+[dict(e.rows[3],seq=3,state="unknown",request_id=""),
                             dict(e.rows[4],seq=4,state="observed_other",request_id="")]
    if recent:
        e.j.rows[-1]["time"]=datetime.now(timezone.utc).isoformat()


@pytest.mark.parametrize("point,state", [
    (FailurePoint.PREPARE_INTERRUPTED,"prepared"),
    (FailurePoint.BEFORE_QUEUE_INTENT,"prepared"),
    (FailurePoint.AFTER_QUEUE_INTENT,"queue_intent"),
    (FailurePoint.QUEUED_ACK_LOST,"queued"),
    (FailurePoint.DELIVERED_RESULT_LOST,"delivered"),
    (FailurePoint.PLUGIN_FAILED,"plugin_failed"),
    (FailurePoint.PLUGIN_SUCCESS_READBACK_LOST,"plugin_succeeded"),
    (FailurePoint.SOURCE_CONFLICT,"observed_other"),
    (FailurePoint.STUDIO_DISCONNECTED,"queued"),
    (FailurePoint.STUDIO_DISCONNECTED,"unknown"),
])
def test_each_failure_point_never_mutates_or_retries(env,point,state):
    trim(env,state)
    before=[dict(r) for r in env.j.rows]
    assessment=assess_injected_failure(auditor=env.a,transaction_id=env.txid,
                                       failure_point=point,old_session_stopped=True)
    assert assessment.failure_point==point.value and assessment.journal_state==state
    assert assessment.decision in {"blocked","inspection_only"}
    assert assessment.permits_retry is False and assessment.permits_rollback is False
    assert assessment.permits_mutation is False and assessment.grants_execution is False
    assert assessment.independently_attested is False and env.j.rows==before


@pytest.mark.parametrize("point,state", [
    (FailurePoint.AFTER_QUEUE_INTENT,"queue_intent"),
    (FailurePoint.QUEUED_ACK_LOST,"queued"),
    (FailurePoint.DELIVERED_RESULT_LOST,"delivered"),
    (FailurePoint.PLUGIN_SUCCESS_READBACK_LOST,"plugin_succeeded"),
])
def test_confirmation_window_blocks_early_readback(env,point,state):
    trim(env,state,recent=True)
    x=assess_injected_failure(auditor=env.a,transaction_id=env.txid,
                              failure_point=point,old_session_stopped=True)
    assert x.decision=="blocked" and x.seconds_remaining>=190
    assert not x.requires_fresh_studio_read


@pytest.mark.parametrize("state", ["prepared","queued","delivered","plugin_succeeded","unknown","plugin_failed"])
def test_live_old_session_blocks_every_inflight_case(env,state):
    trim(env,state)
    x=assess_injected_failure(auditor=env.a,transaction_id=env.txid,
                              failure_point=FailurePoint.STUDIO_DISCONNECTED,
                              old_session_stopped=False)
    assert x.decision=="blocked" and "shutdown" in x.reason


def test_reopened_journal_is_still_quarantined(env):
    trim(env,"unknown")
    before=[dict(r) for r in env.j.rows]
    other=ScopedTransactionAuditor(journal=env.j,backup=env.b,policy_receipts=env.p)
    x=assess_injected_failure(auditor=other,transaction_id=env.txid,
                              failure_point=FailurePoint.STUDIO_DISCONNECTED,old_session_stopped=True)
    assert x.decision=="inspection_only" and env.j.rows==before


def test_corrupt_backup_is_never_interpreted_as_success(env):
    trim(env,"delivered")
    env.b.row.proposed_sha256="0"*64
    with pytest.raises(BoundaryAuditError):
        assess_injected_failure(auditor=env.a,transaction_id=env.txid,
                                failure_point=FailurePoint.DELIVERED_RESULT_LOST,old_session_stopped=True)


def test_missing_policy_does_not_enable_rollback(env):
    trim(env,"plugin_succeeded")
    env.p.row=RuntimeError("missing_or_linked_policy_receipt")
    x=assess_injected_failure(auditor=env.a,transaction_id=env.txid,
                              failure_point=FailurePoint.PLUGIN_SUCCESS_READBACK_LOST,old_session_stopped=True)
    assert x.permits_mutation is False


def test_invalid_failure_pair_is_rejected(env):
    trim(env,"verified")
    with pytest.raises(BoundaryAuditError,match="failure_scenario_not_compatible"):
        assess_injected_failure(auditor=env.a,transaction_id=env.txid,
                                failure_point=FailurePoint.PLUGIN_FAILED,old_session_stopped=True)


def test_cannot_supply_string_failure_point(env):
    with pytest.raises(TypeError):
        assess_injected_failure(auditor=env.a,transaction_id=env.txid,
                                failure_point="queued_ack_lost",old_session_stopped=True)


def test_classification_never_alters_existing_verified(env):
    assert env.a.audit(env.txid).last_state=="verified"
    with pytest.raises(BoundaryAuditError):
        assess_injected_failure(auditor=env.a,transaction_id=env.txid,
                                failure_point=FailurePoint.DELIVERED_RESULT_LOST,old_session_stopped=True)
    assert env.a.audit(env.txid).last_state=="verified"
