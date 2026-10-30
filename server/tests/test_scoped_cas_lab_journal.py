# ============================================================================
# ROBLOXAI | STEP 18.5C SCOPED SOURCE JOURNAL TESTS
# File: server/tests/test_scoped_cas_lab_journal.py
# Version: 0.1.0
# ============================================================================
from hashlib import sha256
from pathlib import Path
import json
import pytest
from uuid import uuid4
from app.services.scoped_cas_lab_journal import ScopedLabJournal, ScopedJournalError
from app.tools.scoped_cas_transport import ALLOWED_TARGET_STRINGS

A='a'*64
B='b'*64

def journal(tmp_path):
    p=tmp_path/'journal';p.mkdir();return ScopedLabJournal(p)

def create(j, target='ServerStorage/RobloxAI_Scoped_Test_A'):
    return j.create(target=target,expected=A,proposed=B,backup_id=str(uuid4()))

def test_prepared_is_valid_and_source_free(tmp_path):
    j=journal(tmp_path); tx=create(j)
    rows=j.history(tx)
    assert len(rows)==1 and rows[0]['state']=='prepared'
    assert rows[0]['expected']==A and rows[0]['proposed']==B
    data=(j.root/(tx+'.jsonl')).read_text()
    assert 'original_source' not in data and 'proposed_source' not in data
    assert 'pairing' not in data and 'token' not in data


def test_full_success_chain_and_target_lockout(tmp_path):
    j=journal(tmp_path);tx=create(j)
    for state in ['queue_intent','queued','delivered','plugin_succeeded','verified']:
        j.append(tx,state)
    assert j.history(tx)[-1]['state']=='verified'
    j.assert_clear('ServerStorage/RobloxAI_Scoped_Test_A')
    assert len(j.audit())==1
    assert create(j)!=tx

@pytest.mark.parametrize('state', ['prepared','queue_intent','queued','delivered','plugin_succeeded','unknown'])
def test_unresolved_blocks_new_same_target(tmp_path,state):
    j=journal(tmp_path);tx=create(j)
    for event in ['queue_intent','queued','delivered','plugin_succeeded']:
        if state in {'prepared'}:break
        if state=='unknown' and event=='queue_intent':break
        j.append(tx,event)
        if event==state:break
    if state=='unknown':j.append(tx,'unknown')
    with pytest.raises(ScopedJournalError): create(j)
    assert j.audit()[0]['state']==state


def test_independent_target_does_not_share_lockout(tmp_path):
    j=journal(tmp_path);create(j)
    tx=create(j,'ServerStorage/RobloxAI_Scoped_Test_B')
    assert j.history(tx)[0]['target'].endswith('_B')


def test_failed_source_reconciliation_prepared(tmp_path):
    j=journal(tmp_path);tx=create(j)
    row=j.reconcile(tx,A,old_session_stopped=True)
    assert row['state']=='observed_expected'
    j.assert_clear('ServerStorage/RobloxAI_Scoped_Test_A')


def test_other_observation_is_quarantined(tmp_path):
    j=journal(tmp_path);tx=create(j)
    assert j.reconcile(tx,'c'*64,old_session_stopped=True)['state']=='observed_other'
    with pytest.raises(ScopedJournalError):create(j)


def test_no_reconciliation_without_old_session_stop(tmp_path):
    j=journal(tmp_path);tx=create(j)
    with pytest.raises(ScopedJournalError):j.reconcile(tx,A,old_session_stopped=False)
    assert j.history(tx)[-1]['state']=='prepared'


def test_delivered_safety_interval(tmp_path):
    j=journal(tmp_path);tx=create(j)
    j.append(tx,'queue_intent');j.append(tx,'queued');j.append(tx,'delivered');j.append(tx,'unknown')
    with pytest.raises(ScopedJournalError,match='old_confirmation_window_not_expired'):
        j.reconcile(tx,A,old_session_stopped=True)

@pytest.mark.parametrize('transition', ['verified','plugin_succeeded','delivered','observed_expected'])
def test_invalid_direct_transition_rejected(tmp_path,transition):
    j=journal(tmp_path);tx=create(j)
    with pytest.raises(ScopedJournalError):j.append(tx,transition)


def test_tampered_record_fails_closed(tmp_path):
    j=journal(tmp_path);tx=create(j)
    path=j.root/(tx+'.jsonl')
    doc=json.loads(path.read_text())
    doc['expected']='f'*64
    path.write_text(json.dumps(doc)+'\n')
    with pytest.raises(ScopedJournalError):j.history(tx)
    with pytest.raises(ScopedJournalError):j.audit()
    with pytest.raises(ScopedJournalError):create(j)


def test_torn_record_fails_closed(tmp_path):
    j=journal(tmp_path);tx=create(j)
    p=j.root/(tx+'.jsonl');p.write_bytes(p.read_bytes()[:-1])
    with pytest.raises(ScopedJournalError,match='torn_journal_record'):j.history(tx)


def test_duplicate_json_field_fails_closed(tmp_path):
    j=journal(tmp_path);tx=create(j)
    p=j.root/(tx+'.jsonl')
    row=p.read_bytes().strip()
    p.write_bytes(row[:-1]+b',"seq":0}\n')
    with pytest.raises(ScopedJournalError):j.history(tx)


def test_invalid_txid_rejected(tmp_path):
    j=journal(tmp_path)
    for tx in ['../bad','not-uuid','ABC','f'*500]:
        with pytest.raises(ScopedJournalError):j.history(tx)


def test_bad_roots_rejected(tmp_path):
    p=tmp_path/'missing'
    with pytest.raises(ScopedJournalError):ScopedLabJournal(p).audit()
    (tmp_path/'.git').mkdir()
    with pytest.raises(ScopedJournalError):journal(tmp_path).audit()


def test_symlinked_journal_refused_when_supported(tmp_path):
    j=journal(tmp_path);tx=create(j)
    p=j.root/(tx+'.jsonl')
    p.rename(j.root/'actual.txt')
    try:
        p.symlink_to(j.root/'actual.txt')
    except OSError:
        pytest.skip('symlink creation unavailable')
    with pytest.raises(ScopedJournalError):j.history(tx)


def test_cannot_create_wrong_target_or_hash(tmp_path):
    j=journal(tmp_path)
    for target in ['ServerScriptService/Important', 'ServerStorage/Other']:
        with pytest.raises(ScopedJournalError):j.create(target=target,expected=A,proposed=B,backup_id=str(uuid4()))
    for expected,proposed in [(A,A),('bad',B),(A,'bad')]:
        with pytest.raises(ScopedJournalError):j.create(target='ServerStorage/RobloxAI_Scoped_Test_A',expected=expected,proposed=proposed,backup_id=str(uuid4()))


def test_no_overwrite_final(tmp_path):
    j=journal(tmp_path);tx=create(j)
    j.append(tx,'queue_intent');j.append(tx,'queued');j.append(tx,'delivered')
    j.append(tx,'plugin_succeeded');j.append(tx,'verified')
    with pytest.raises(ScopedJournalError):j.append(tx,'verified')
    with pytest.raises(ScopedJournalError):j.reconcile(tx,A,old_session_stopped=True)
