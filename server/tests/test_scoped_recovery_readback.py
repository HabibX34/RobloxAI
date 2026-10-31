# ============================================================================
# ROBLOXAI | STEP 18.5E2 FRESH READ-ONLY RECOVERY TESTS
# File: server/tests/test_scoped_recovery_readback.py
# Version: 0.1.1
# Purpose: Correlated source read, CAS-state classification and inert rollback.
# ============================================================================
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.services.scoped_recovery_readback import ScopedRecoveryReadback, RecoveryReadbackError
from app.services.scoped_transaction_audit import ScopedTransactionAuditor
from app.services.write_target_lock import StudioTargetLock
from app.tools.studio_bridge import StudioBridge
from app.tools.studio_inspection import StudioInspector, InspectionReceipt
from app.tools import studio_contract

# Keep test fixtures self-contained: pytest on Windows does not necessarily put
# the tests/ directory on sys.path. Importing a sibling test by bare name can
# fail at collection when pytest uses importlib import mode.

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



def make_receipt(target,source,*,script_class="ModuleScript",age=0,verified=False,auth=True):
    request = studio_contract.make_request("studio.read_script", target)
    result = {"type":"response","version":1,"request_id":request.request_id,
              "operation":"studio.read_script","status":"ok","error":None,
              "result":{"target":list(target),"class_name":script_class,"source":source,
                        "sha256":sha256(source.encode()).hexdigest()}}
    response = studio_contract.decode_response(json.dumps(result), expected_request=request)
    return InspectionReceipt(request,response,datetime.now(timezone.utc)-timedelta(seconds=age),
                             transport_authenticated=auth,independently_verified=verified)


@pytest.fixture
def reader(env,tmp_path):
    lock_root=tmp_path/'locks';lock_root.mkdir()
    lock=StudioTargetLock(lock_root,project="DISPOSABLE_SCOPED_LAB_ONLY",target=tuple(env.target.split('/')))
    inspector=StudioInspector(StudioBridge())
    current={"source":OLD_SOURCE,"klass":"ModuleScript","receipt":None,"reads":0}
    def read(target,*,timeout=20):
        current["reads"]+=1
        return current["receipt"] or make_receipt(target,current["source"],script_class=current["klass"])
    inspector.read_script=read
    observer=ScopedRecoveryReadback(auditor=env.a,inspector=inspector,lock=lock)
    return SimpleNamespace(env=env,lock=lock,inspector=inspector,current=current,observer=observer)


@pytest.mark.parametrize("state",["prepared","queue_intent","queued","delivered","plugin_succeeded","unknown","plugin_failed"])
def test_uncertain_readback_observed_original(reader,state):
    trim(reader.env,state)
    before=list(reader.env.j.rows)
    with reader.lock:
        r=reader.observer.observe_uncertain(reader.env.txid,old_session_stopped=True)
    assert r.observation=="observed_expected"
    assert r.observed_sha256==OLD
    assert r.permits_mutation is False and r.journal_modified is False and not r.grants_execution
    assert r.independently_attested is False
    assert reader.env.j.rows==before
    assert reader.current["reads"]==1


def test_uncertain_readback_observed_desired(reader):
    trim(reader.env,"unknown")
    reader.current["source"]="-- ROBLOXAI SCOPED LAB TEST ONLY\nreturn { value = 8 }"
    with reader.lock:
        r=reader.observer.observe_uncertain(reader.env.txid,old_session_stopped=True)
    assert r.observation=="observed_desired" and r.observed_sha256==NEW
    assert not r.permits_mutation


def test_conflicting_source_is_quarantined(reader):
    trim(reader.env,"unknown")
    reader.current["source"]="-- ROBLOXAI SCOPED LAB TEST ONLY\nreturn { value = 100 }"
    with reader.lock:
        r=reader.observer.observe_uncertain(reader.env.txid,old_session_stopped=True)
    assert r.observation=="observed_other" and "quarantine" in r.suggested_next_step
    assert reader.env.j.rows[-1]["state"]=="unknown"


def test_real_lock_required(reader):
    with pytest.raises(TypeError):
        ScopedRecoveryReadback(auditor=reader.env.a,inspector=reader.inspector,
                               lock=SimpleNamespace(held=True,target=reader.lock.target))


def test_lock_must_be_acquired(reader):
    trim(reader.env,"unknown")
    with pytest.raises(RecoveryReadbackError,match="not_held"):
        reader.observer.observe_uncertain(reader.env.txid,old_session_stopped=True)
    assert reader.current["reads"]==0


def test_lock_must_match_target(reader,tmp_path):
    trim(reader.env,"unknown")
    wrong=reader.lock.target[:-1]+("wrong",)
    lock=StudioTargetLock(tmp_path/'locks2',project="DISPOSABLE_SCOPED_LAB_ONLY",target=wrong)
    (tmp_path/'locks2').mkdir()
    observer=ScopedRecoveryReadback(auditor=reader.env.a,inspector=reader.inspector,lock=lock)
    with lock,pytest.raises(RecoveryReadbackError,match="target_lock_does_not_match"):
        observer.observe_uncertain(reader.env.txid,old_session_stopped=True)


def test_old_studio_session_must_be_stopped(reader):
    trim(reader.env,"unknown")
    with reader.lock,pytest.raises(RecoveryReadbackError,match="shutdown"):
        reader.observer.observe_uncertain(reader.env.txid,old_session_stopped=False)


def test_confirmation_window_must_expire_before_read(reader):
    trim(reader.env,"queued",recent=True)
    with reader.lock,pytest.raises(RecoveryReadbackError,match="window_not_expired"):
        reader.observer.observe_uncertain(reader.env.txid,old_session_stopped=True)
    assert reader.current["reads"]==0


def test_settled_transaction_is_not_uncertain_readback(reader):
    with reader.lock,pytest.raises(RecoveryReadbackError,match="no_reconciliation_needed"):
        reader.observer.observe_uncertain(reader.env.txid,old_session_stopped=True)


def test_repeated_receipt_request_id_rejected(reader):
    trim(reader.env,"unknown")
    reader.current["receipt"]=make_receipt(reader.lock.target,OLD_SOURCE)
    with reader.lock:
        reader.observer.observe_uncertain(reader.env.txid,old_session_stopped=True)
        with pytest.raises(RecoveryReadbackError,match="reused_studio_read_request_id"):
            reader.observer.observe_uncertain(reader.env.txid,old_session_stopped=True)


def test_wrong_script_class_rejected(reader):
    trim(reader.env,"unknown")
    reader.current["klass"]="Script"
    with reader.lock,pytest.raises(RecoveryReadbackError,match="class_changed"):
        reader.observer.observe_uncertain(reader.env.txid,old_session_stopped=True)


@pytest.mark.parametrize("bad",["verified","unauthenticated","too_old"])
def test_noncompliant_read_receipt_rejected(reader,bad):
    trim(reader.env,"unknown")
    receipt=make_receipt(reader.lock.target,OLD_SOURCE,
                         verified=bad=="verified",auth=bad!="unauthenticated",
                         age=121 if bad=="too_old" else 0)
    reader.current["receipt"]=receipt
    with reader.lock,pytest.raises(RecoveryReadbackError):
        reader.observer.observe_uncertain(reader.env.txid,old_session_stopped=True)


def test_evidence_change_during_network_read_is_rejected(reader):
    trim(reader.env,"unknown")
    old_read=reader.inspector.read_script
    def alter(target,*,timeout=20):
        receipt=old_read(target,timeout=timeout)
        reader.env.j.rows[-1]["state"]="observed_other"
        return receipt
    reader.inspector.read_script=alter
    with reader.lock,pytest.raises(RecoveryReadbackError,match="changed_during_read"):
        reader.observer.observe_uncertain(reader.env.txid,old_session_stopped=True)


def test_verified_rollback_only_candidate_with_exact_new_source(reader):
    reader.current["source"]="-- ROBLOXAI SCOPED LAB TEST ONLY\nreturn { value = 8 }"
    with reader.lock:
        result=reader.observer.assess_verified_rollback(
            reader.env.txid,old_session_stopped=True,confirmation="ASSESS "+NEW[:12].upper())
    assert result.status=="candidate_only" and result.restore_sha256==OLD
    assert result.permits_mutation is False and not result.grants_execution
    assert not result.independently_attested


def test_verified_rollback_must_not_revert_later_changes(reader):
    reader.current["source"]=OLD_SOURCE
    with reader.lock:
        result=reader.observer.assess_verified_rollback(
            reader.env.txid,old_session_stopped=True,confirmation="ASSESS "+NEW[:12].upper())
    assert result.status=="blocked" and "source_has_diverged" in result.reason


def test_verified_rollback_requires_explicit_phrase(reader):
    reader.current["source"]="-- ROBLOXAI SCOPED LAB TEST ONLY\nreturn { value = 8 }"
    with reader.lock,pytest.raises(RecoveryReadbackError,match="phrase_invalid"):
        reader.observer.assess_verified_rollback(reader.env.txid,
                                                 old_session_stopped=True,confirmation="YES")
    assert reader.current["reads"] == 0


def test_rollback_without_policy_receipt_denied(reader):
    reader.env.p.row=RuntimeError("missing_or_linked_policy_receipt")
    with reader.lock,pytest.raises(RecoveryReadbackError,match="verified_policy_transaction"):
        reader.observer.assess_verified_rollback(reader.env.txid,
                                                 old_session_stopped=True,
                                                 confirmation="ASSESS "+NEW[:12].upper())


def test_rollback_of_interrupted_transaction_denied(reader):
    trim(reader.env,"delivered")
    with reader.lock,pytest.raises(RecoveryReadbackError,match="verified_policy_transaction"):
        reader.observer.assess_verified_rollback(reader.env.txid,
                                                 old_session_stopped=True,
                                                 confirmation="ASSESS "+NEW[:12].upper())


def test_observer_never_exposes_raw_source(reader):
    trim(reader.env,"unknown")
    with reader.lock:
        r=reader.observer.observe_uncertain(reader.env.txid,old_session_stopped=True)
    assert "source" not in vars(r)
    assert OLD_SOURCE not in str(r)
    assert "reconcile" not in ScopedRecoveryReadback.__dict__
    assert "queue" not in ScopedRecoveryReadback.__dict__
