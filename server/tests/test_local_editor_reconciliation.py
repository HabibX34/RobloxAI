# ============================================================================
# ROBLOXAI | UNCERTAIN EDIT RECONCILIATION ACCEPTANCE
# File: server/tests/test_local_editor_reconciliation.py
# Purpose: Real journal/socket/backup boundaries, explicitly synthetic peer.
# Security: No native Studio execution or human approval is simulated as real.
# ============================================================================
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from hashlib import sha256
import sqlite3
from unittest.mock import patch

import pytest

from app.services.autonomy_policy import DEFAULT_ENABLED_OPERATIONS
from app.services.local_editor_reconciliation import LocalEditorReconciler
from app.services.local_editor_session import LocalEditorSession
from app.services.local_editor_workspace import LocalEditorWorkspace
from app.storage.local_editor_journal import LocalEditorJournal
from app.tools.local_editor_contract import EditorError
from tests.test_trusted_local_editor import (
    setup_editor, SyntheticPeer, TARGET, OLD, NEW, READ_TOKEN, EDITOR_TOKEN, post,
)


def config(approval=False, *, reads=True):
    operations = DEFAULT_ENABLED_OPERATIONS | {"studio.replace_script_source"}
    if not reads:
        operations = operations - {"studio.read_script"}
    return {"assistant": {"require_approval": approval, "autonomy": {
        "enabled_operations": sorted(operations), "writable_projects": ["DisposableEditor"],
        "max_run_seconds": 1000, "max_actions_per_run": 40}}}


@pytest.fixture
def recovery(setup_editor):
    original, peer, workspace = setup_editor()
    peer.drop_result = True
    preview = workspace.propose(TARGET, NEW)
    result = workspace.editor.finish(workspace.editor.prepare(preview.preview_id), timeout=.15)
    assert result.outcome == "unknown" and peer.sources[TARGET] == NEW
    peer.close()
    original.close()
    # Same root and original unknown; no fresh-directory bypass.
    session = LocalEditorSession(original.scope, original.root, enabled=True, reconcile_only=True,
        read_port=0, editor_port=0, read_token=READ_TOKEN, editor_token=EDITOR_TOKEN)
    new_peer = SyntheticPeer(session)
    new_peer.sources[TARGET] = NEW
    try:
        yield session, new_peer, result.transaction_id
    finally:
        new_peer.close()
        session.close()


@pytest.mark.parametrize("approval", [True, False])
@pytest.mark.parametrize("source,classification", [(OLD,"baseline_observed"), (NEW,"proposal_observed"),
    ("return {external=99}\n", "diverged_observed")])
def test_reviewed_observation_preserves_unknown_and_never_replays(recovery, approval, source, classification):
    session, peer, transaction = recovery
    peer.sources[TARGET] = source
    original_rows = session.journal.rows()
    reconciler = LocalEditorReconciler(session, config(approval))
    preview = reconciler.inspect(transaction)
    assert preview.classification == classification and preview.current_source == source
    assert not preview.can_execute and source not in repr(preview)
    assert session.journal.unresolved() and not session.journal.resolutions()
    result = reconciler.confirm(preview.review_id, confirmation=preview.confirmation)
    assert result.classification == classification and not result.original_command_verified and not result.can_execute
    assert session.journal.rows() == original_rows and original_rows[0]["state"] == "unknown"
    assert not session.journal.unresolved() and len(session.journal.resolutions()) == 1
    assert peer.sources[TARGET] == source and not peer.commands
    assert reconciler.budget.snapshot().actions_reserved == 2
    with pytest.raises(EditorError, match="current_owned"):
        reconciler.confirm(preview.review_id, confirmation=preview.confirmation)
    # A normal editor can reopen only after the read-only owner closes. It
    # starts a new plan/action/baseline/backup, never replaying the old UUID.
    peer.close()
    session.close()
    with LocalEditorSession(session.scope, session.root, enabled=True, read_port=0, editor_port=0,
            read_token=READ_TOKEN, editor_token=EDITOR_TOKEN) as reopened:
        fresh_peer = SyntheticPeer(reopened)
        fresh_peer.sources[TARGET] = source
        try:
            fresh_work = LocalEditorWorkspace(reopened, config(False))
            proposed = fresh_work.propose(TARGET, "return {new_action=4}\n")
            edited = fresh_work.editor.finish(fresh_work.editor.prepare(proposed.preview_id))
            assert edited.outcome == "verified" and edited.transaction_id != transaction
            assert len(fresh_peer.commands) == 1 and len(reopened.journal.rows()) == 2
            assert reopened.journal.rows()[0] == original_rows[0]
        finally:
            fresh_peer.close()


def test_wrong_confirmation_is_nonmutating_and_can_be_corrected(recovery):
    session, peer, transaction = recovery
    reconciler = LocalEditorReconciler(session, config())
    preview = reconciler.inspect(transaction)
    before = sha256(session.journal.path.read_bytes()).hexdigest()
    with pytest.raises(EditorError, match="exact_reconciliation_confirmation"):
        reconciler.confirm(preview.review_id, confirmation="approve")
    assert sha256(session.journal.path.read_bytes()).hexdigest() == before
    assert not peer.commands and session.journal.unresolved()
    assert reconciler.confirm(preview.review_id, confirmation=preview.confirmation).operator_acknowledged


def test_changed_source_after_review_keeps_quarantine(recovery):
    session, peer, transaction = recovery
    reconciler = LocalEditorReconciler(session, config())
    preview = reconciler.inspect(transaction)
    peer.sources[TARGET] = "return {operator_changed=42}\n"
    before = session.journal.rows()
    with pytest.raises(EditorError, match="source_changed_since_reconciliation_review"):
        reconciler.confirm(preview.review_id, confirmation=preview.confirmation)
    assert session.journal.rows() == before and not session.journal.resolutions()
    assert session.journal.unresolved() and not peer.commands


def test_context_loss_cannot_acknowledge_stale_observation(recovery):
    session, peer, transaction = recovery
    reconciler = LocalEditorReconciler(session, config())
    preview = reconciler.inspect(transaction)
    session.channel.close()
    with pytest.raises(EditorError):
        reconciler.confirm(preview.review_id, confirmation=preview.confirmation)
    assert session.journal.unresolved() and not session.journal.resolutions() and not peer.commands


def test_expired_review_requires_new_observation(recovery):
    session, peer, transaction = recovery
    elapsed = [0.0]
    reconciler = LocalEditorReconciler(session, config(), clock=lambda: elapsed[0])
    preview = reconciler.inspect(transaction)
    elapsed[0] = 121.0
    with pytest.raises(EditorError, match="review_expired"):
        reconciler.confirm(preview.review_id, confirmation=preview.confirmation)
    assert session.journal.unresolved() and not peer.commands


def test_cancelled_review_cannot_be_resurrected(recovery):
    session, peer, transaction = recovery
    reconciler = LocalEditorReconciler(session, config())
    preview = reconciler.inspect(transaction)
    reconciler.cancel()
    with pytest.raises(EditorError, match="current_owned"):
        reconciler.confirm(preview.review_id, confirmation=preview.confirmation)
    assert session.journal.unresolved() and not peer.commands


def test_two_confirmers_create_only_one_acknowledgement(recovery):
    session, peer, transaction = recovery
    reconciler = LocalEditorReconciler(session, config())
    preview = reconciler.inspect(transaction)
    def confirm():
        try:
            return reconciler.confirm(preview.review_id, confirmation=preview.confirmation)
        except EditorError:
            return None
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: confirm(), range(2)))
    assert sum(result is not None for result in results) == 1
    assert len(session.journal.resolutions()) == 1 and not peer.commands


def test_readonly_host_cannot_construct_dispatcher_or_offer_command(recovery):
    session, peer, _ = recovery
    with pytest.raises(EditorError, match="no_editor_dispatcher"):
        LocalEditorWorkspace(session, config())
    with pytest.raises(EditorError, match="cannot_deliver"):
        session.channel.offer({}, deadline=999999, guard=lambda:None, before_delivery=lambda:None)
    with pytest.raises(AttributeError):
        session.channel.allow_commands = True
    assert not peer.commands and session.journal.unresolved()


def test_changed_intent_cannot_use_previous_review(recovery):
    session, peer, transaction = recovery
    reconciler = LocalEditorReconciler(session, config())
    preview = reconciler.inspect(transaction)
    with session.journal._connect() as db:
        db.execute("UPDATE edits SET state='delivered' WHERE transaction_id=?", (transaction,))
    with pytest.raises(EditorError, match="review_context_changed"):
        reconciler.confirm(preview.review_id, confirmation=preview.confirmation)
    assert session.journal.unresolved() and not session.journal.resolutions() and not peer.commands


def test_backup_corruption_refuses_before_observation(recovery):
    session, peer, transaction = recovery
    archive = next(session.vault.root.glob("*.json"))
    archive.write_text("{}", encoding="utf-8")
    reconciler = LocalEditorReconciler(session, config())
    with pytest.raises(Exception):
        reconciler.inspect(transaction)
    assert reconciler.budget.snapshot().actions_reserved == 0
    assert session.journal.unresolved() and not peer.commands


def test_read_policy_cannot_be_bypassed_for_recovery(recovery):
    session, peer, transaction = recovery
    reconciler = LocalEditorReconciler(session, config(reads=False))
    with pytest.raises(EditorError, match="policy_blocks"):
        reconciler.inspect(transaction)
    assert reconciler.budget.snapshot().actions_reserved == 0
    assert session.journal.unresolved() and not peer.commands


def test_no_http_route_can_reconcile_or_submit_confirmation(recovery):
    session, peer, transaction = recovery
    status, _ = post(session.editor_server.port, "/editor/reconcile",
        {"transaction_id": transaction, "confirmation": "approve"}, peer.secret,
        header="X-RobloxAI-Editor-Session")
    assert status == 404 and not session.journal.resolutions() and not peer.commands


def test_schema_one_upgrade_and_empty_downgrade_preserve_intents(recovery):
    session, peer, _ = recovery
    rows = session.journal.rows()
    peer.close()
    session.close()
    session.journal.downgrade_empty_reconciliation_schema()
    with closing(sqlite3.connect(session.journal.path)) as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 1
        assert {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")} == {"edits"}
    upgraded = LocalEditorJournal(session.root)
    assert upgraded.rows() == rows and upgraded.unresolved() == rows
    with closing(sqlite3.connect(upgraded.path)) as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 2


def test_used_resolution_history_refuses_downgrade_without_change(recovery):
    session, peer, transaction = recovery
    reconciler = LocalEditorReconciler(session, config())
    preview = reconciler.inspect(transaction)
    reconciler.confirm(preview.review_id, confirmation=preview.confirmation)
    peer.close()
    session.close()
    before = sha256(session.journal.path.read_bytes()).hexdigest()
    with pytest.raises(EditorError, match="used_reconciliation_history"):
        session.journal.downgrade_empty_reconciliation_schema()
    assert sha256(session.journal.path.read_bytes()).hexdigest() == before
    assert len(session.journal.resolutions()) == 1


def test_corrupt_resolution_fails_before_reopening_listeners(recovery):
    session, peer, transaction = recovery
    reconciler = LocalEditorReconciler(session, config())
    preview = reconciler.inspect(transaction)
    reconciler.confirm(preview.review_id, confirmation=preview.confirmation)
    peer.close()
    session.close()
    with session.journal._connect() as db:
        db.execute("UPDATE reconciliations SET observed_sha256=?", ("0"*64,))
    before = sha256(session.journal.path.read_bytes()).hexdigest()
    with patch('app.services.local_editor_session.ExclusiveLocalStudioBridgeServer') as listener:
        with pytest.raises(EditorError, match="reconciliation_record_changed"):
            LocalEditorSession(session.scope, session.root, enabled=True, read_port=0, editor_port=0)
        listener.assert_not_called()
    assert sha256(session.journal.path.read_bytes()).hexdigest() == before


def test_failed_schema_upgrade_is_transactional(tmp_path):
    path = tmp_path / 'trusted_local_editor.sqlite3'
    with closing(sqlite3.connect(path)) as db:
        db.execute('CREATE TABLE edits (wrong TEXT)')
        db.execute('PRAGMA user_version=1')
        db.commit()
    before = sha256(path.read_bytes()).hexdigest()
    with pytest.raises(EditorError, match="journal_schema_refused"):
        LocalEditorJournal(tmp_path)
    assert sha256(path.read_bytes()).hexdigest() == before
    with closing(sqlite3.connect(path)) as db:
        assert db.execute('PRAGMA user_version').fetchone()[0] == 1
        assert db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall() == [('edits',)]


def test_cli_reconciliation_is_disabled_without_explicit_run(capsys):
    from try_trusted_local_editor import main
    assert main(['--reconcile-only']) == 0
    assert 'DISABLED' in capsys.readouterr().out
