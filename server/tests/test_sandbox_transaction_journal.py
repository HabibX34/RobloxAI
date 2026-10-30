# ============================================================================
# ROBLOXAI | STEP 18.3 APPEND-ONLY SANDBOX JOURNAL TESTS
# File: server/tests/test_sandbox_transaction_journal.py
# Version: 0.1.0
# Purpose: File durability, strict event sequence, tamper detection, guarded
#          crash recovery and no implicit Studio writes or automatic retry.
# ============================================================================

from __future__ import annotations

import json
from dataclasses import FrozenInstanceError
from uuid import uuid4

import pytest

from app.services.sandbox_transaction_journal import JournalError, SandboxTransactionJournal
from app.tools.studio_cas_lab_contract import ORIGINAL_SHA256, PROPOSED_SHA256


@pytest.fixture
def env(tmp_path):
    root = tmp_path / 'audit'; root.mkdir()
    return SandboxTransactionJournal(root)


def started(env, op='apply'):
    return env.create(operation=op, backup_id=str(uuid4()))


def queue_and_deliver(env, tx):
    env.append(tx.transaction_id, 'queue_intent')
    request_id = str(uuid4())
    env.append(tx.transaction_id, 'queued', request_id=request_id)
    env.append(tx.transaction_id, 'delivered', request_id=request_id)
    return request_id


def test_cannot_automatically_retry(env):
    t = started(env)
    assert t.may_retry_automatically is False
    assert env.needs_human_reconciliation(t.transaction_id)


def test_preparation_writes_one_source_free_event(env):
    t = started(env)
    assert t.seq == 0 and t.state == 'prepared'
    assert t.expected_sha256 == ORIGINAL_SHA256
    assert t.proposed_sha256 == PROPOSED_SHA256
    assert len(env.history(t.transaction_id)) == 1
    raw = (env.root/t.transaction_id/'0000.json').read_text()
    assert 'return {' not in raw and 'PAIRING TOKEN' not in raw
    assert t.backup_id in raw


def test_restore_hashes_reversed(env):
    t = started(env, 'restore')
    assert (t.expected_sha256, t.proposed_sha256) == (PROPOSED_SHA256, ORIGINAL_SHA256)


def test_success_requires_post_plugin_readback(env):
    t = started(env)
    queue_and_deliver(env, t)
    env.append(t.transaction_id, 'plugin_succeeded', observed_sha256=PROPOSED_SHA256)
    assert env.load(t.transaction_id).state == 'plugin_succeeded'
    env.append(t.transaction_id, 'verified', observed_sha256=PROPOSED_SHA256)
    assert not env.needs_human_reconciliation(t.transaction_id)
    assert [e.seq for e in env.history(t.transaction_id)] == list(range(6))


def test_failed_plugin_is_terminal(env):
    t = started(env)
    queue_and_deliver(env, t)
    env.append(t.transaction_id, 'plugin_failed', reason='plugin_report_not_success')
    assert env.load(t.transaction_id).state == 'plugin_failed'
    with pytest.raises(JournalError, match='illegal'):
        env.append(t.transaction_id, 'verified')


@pytest.mark.parametrize('operation', ['', 'write', 'delete', 'APPLY', None, 0, False, {}, []],
                         ids=['empty','write','delete','upper','none','zero','false','dict','list'])
def test_invalid_operations_never_create_files(env, operation):
    with pytest.raises(JournalError):
        env.create(operation=operation, backup_id=str(uuid4()))
    assert env.list_ids() == ()


@pytest.mark.parametrize('bad', ['', 'not-uuid', 'A'*36, None, False, 123],
                         ids=['empty','text','wrong-chars','none','boolean','int'])
def test_invalid_backup_id_rejected(env, bad):
    with pytest.raises(JournalError):
        env.create(operation='apply', backup_id=bad)


def test_existing_git_checkout_rejected(tmp_path):
    (tmp_path/'.git').mkdir()
    sub = tmp_path/'archive';sub.mkdir()
    j = SandboxTransactionJournal(sub)
    with pytest.raises(JournalError, match='outside_git'):
        j.create(operation='apply', backup_id=str(uuid4()))


def test_missing_directory_never_auto_created(tmp_path):
    j = SandboxTransactionJournal(tmp_path/'missing')
    with pytest.raises(JournalError, match='missing'):
        j.list_ids()
    assert not j.root.exists()


def test_existing_file_not_a_journal_directory(tmp_path):
    path=tmp_path/'file';path.write_text('x')
    with pytest.raises(JournalError):
        SandboxTransactionJournal(path).list_ids()


def test_unresolved_prepared_blocks_new_transaction(env):
    started(env)
    with pytest.raises(JournalError, match='unresolved'):
        started(env)


def test_unresolved_delivered_blocks_new_transaction(env):
    tx=started(env)
    queue_and_deliver(env,tx)
    with pytest.raises(JournalError, match='unresolved'):
        started(env)


def test_verified_record_allows_new_lab_transaction(env):
    t = started(env)
    queue_and_deliver(env,t)
    env.append(t.transaction_id,'plugin_succeeded',observed_sha256=PROPOSED_SHA256)
    env.append(t.transaction_id,'verified',observed_sha256=PROPOSED_SHA256)
    another=started(env,'restore')
    assert another.transaction_id != t.transaction_id


def test_queue_intent_crash_recovers_to_unknown_and_no_retry(env):
    t=started(env)
    env.append(t.transaction_id,'queue_intent')
    recovered=SandboxTransactionJournal(env.root)
    assert recovered.needs_human_reconciliation(t.transaction_id)
    x=recovered.mark_unknown_after_restart(t.transaction_id)
    assert x.state=='unknown' and x.may_retry_automatically is False
    with pytest.raises(JournalError):
        recovered.append(t.transaction_id,'queued')


def test_delivered_crash_recovers_to_unknown(env):
    t=started(env);queue_and_deliver(env,t)
    assert env.mark_unknown_after_restart(t.transaction_id).state=='unknown'
    assert env.mark_unknown_after_restart(t.transaction_id).state=='unknown'  # idempotent inspection


@pytest.mark.parametrize('observed,state', [(ORIGINAL_SHA256,'observed_expected'), (PROPOSED_SHA256,'observed_desired'), ('0'*64,'observed_other')])
def test_reconciliation_is_observation_not_an_executable_rollback(env,observed,state):
    tx=started(env)
    env.mark_unknown_after_restart(tx.transaction_id)
    result=env.record_observation(tx.transaction_id,observed)
    assert result.state==state and result.may_retry_automatically is False
    assert not env.needs_human_reconciliation(tx.transaction_id)
    with pytest.raises(JournalError):
        env.append(tx.transaction_id,'verified')


def test_cannot_record_observation_before_unknown(env):
    tx=started(env)
    with pytest.raises(JournalError):
        env.record_observation(tx.transaction_id,ORIGINAL_SHA256)


def test_cannot_recover_verified(env):
    tx=started(env);queue_and_deliver(env,tx)
    env.append(tx.transaction_id,'plugin_succeeded',observed_sha256=PROPOSED_SHA256)
    env.append(tx.transaction_id,'verified',observed_sha256=PROPOSED_SHA256)
    with pytest.raises(JournalError):
        env.mark_unknown_after_restart(tx.transaction_id)


def test_fake_request_cannot_change_identity(env):
    tx=started(env);env.append(tx.transaction_id,'queue_intent')
    rid=str(uuid4())
    env.append(tx.transaction_id,'queued',request_id=rid)
    with pytest.raises(JournalError):
        env.append(tx.transaction_id,'delivered',request_id=str(uuid4()))
    assert env.load(tx.transaction_id).request_id==rid


def test_illegal_direct_transition_rejected(env):
    tx=started(env)
    with pytest.raises(JournalError):
        env.append(tx.transaction_id,'verified')
    assert env.load(tx.transaction_id).state=='prepared'


def test_exact_identifiers_and_digests_only(env):
    tx=started(env)
    with pytest.raises(JournalError):
        env.append(tx.transaction_id,'unknown',observed_sha256='123')
    with pytest.raises(JournalError):
        env.append('evil/../../file','unknown')


def test_stale_source_cannot_be_stored_in_journal_fields(env):
    tx=started(env)
    with pytest.raises(JournalError):
        env.append(tx.transaction_id,'unknown',reason='return {private=true}'*20)


def test_corrupted_hash_is_detected(env):
    tx=started(env)
    path=env.root/tx.transaction_id/'0000.json'
    payload=json.loads(path.read_text())
    payload['reason']='forged'
    path.write_text(json.dumps(payload))
    with pytest.raises(JournalError,match='corrupt'):
        env.load(tx.transaction_id)


def test_duplicate_json_keys_are_rejected(env):
    tx=started(env)
    path=env.root/tx.transaction_id/'0000.json'
    raw=path.read_text()
    path.write_text(raw.replace('"version":1', '"version":1,"version":1'))
    with pytest.raises(JournalError,match='duplicate'):
        env.load(tx.transaction_id)


def test_missing_middle_event_detected(env):
    tx=started(env);env.append(tx.transaction_id,'queue_intent')
    (env.root/tx.transaction_id/'0000.json').unlink()
    with pytest.raises(JournalError,match='missing'):
        env.load(tx.transaction_id)


def test_unrecognized_file_in_transaction_detected(env):
    tx=started(env)
    (env.root/tx.transaction_id/'surprise').write_text('x')
    with pytest.raises(JournalError):
        env.load(tx.transaction_id)


def test_unexpected_journal_root_file_detected(env):
    (env.root/'mystery').write_text('x')
    with pytest.raises(JournalError):
        env.list_ids()


def test_event_is_frozen(env):
    tx=started(env)
    with pytest.raises(FrozenInstanceError):
        tx.state='verified'


def test_folder_symlink_rejected_when_supported(tmp_path):
    other=tmp_path/'other';other.mkdir()
    alias=tmp_path/'link'
    try:
        alias.symlink_to(other, target_is_directory=True)
    except (OSError,NotImplementedError):
        pytest.skip('Symlink creation is unavailable on this system')
    with pytest.raises(JournalError):
        SandboxTransactionJournal(alias).list_ids()


def test_history_does_not_claim_independent_studio_attestation(env):
    tx=started(env)
    assert not hasattr(tx, 'independently_attested')
    assert all(e.may_retry_automatically is False for e in env.history(tx.transaction_id))
