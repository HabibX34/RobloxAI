# -----------------============================-----------------
# ROBLOXAI | STEP 17 LOCAL BACKUP AND RECOVERY TESTS
# File: server/tests/test_backup_vault.py
# Version: 0.1.0
# Purpose: Verify explicit durable snapshots, integrity checks, atomic
#          file layout and no-overwrite recovery proposals. NO Studio edits.
# -----------------============================-----------------

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import FrozenInstanceError, replace
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock
from uuid import UUID

import pytest

from app.assistant.orchestrator import Orchestrator
from app.assistant.planner import DevelopmentPlan, PlanStep
from app.services.action_service import ActionService
from app.services.approval_service import ApprovalService
from app.services.backup_vault import BackupError, BackupRecord, BackupVault
from app.services.change_preview_service import (
    ChangeConflictError, ChangePreviewService, PreviewError, ScriptChangePreview,
)
from app.tools import studio_contract as c
from app.tools.studio_inspection import InspectionReceipt

OLD = "local module = {}\nreturn module\n"
NEW = "local module = {Enabled = true}\nreturn module\n"
TARGET = ("ServerScriptService", "CheckpointTest")


def receipt(source=OLD):
    req = c.make_request("studio.read_script", TARGET)
    reply = {"type":"response","version":1,"request_id":req.request_id,
             "operation":"studio.read_script","status":"ok","error":None,
             "result":{"target":list(TARGET),"class_name":"ModuleScript","source":source,
                       "sha256":hashlib.sha256(source.encode()).hexdigest()}}
    return InspectionReceipt(req,c.decode_response(json.dumps(reply),expected_request=req),datetime.now(timezone.utc))


@pytest.fixture
def preview():
    fake = Mock()
    fake.create_plan.return_value = DevelopmentPlan(1,"Preview checkpoints",(),(),(
        PlanStep("S1","Inspect","Read first","inspect",()),
        PlanStep("S2","Change","Prepare write","implement",("S1",)),
    ))
    orch = Orchestrator(fake)
    approvals = ApprovalService(orch)
    orch.attach_approval_service(approvals)
    plan = orch.propose("Checkpoint",project_name="Neon Arena")
    actions = ActionService(orch)
    packet = {"schema_version":1,"proposal_id":plan.proposal_id,"step_id":"S2","actions":[
        {"id":"A1","kind":"studio.replace_script_source","target":list(TARGET),
         "parameters":{"source":NEW,"expected_sha256":hashlib.sha256(OLD.encode()).hexdigest()}}
    ]}
    batch = actions.propose_actions(json.dumps(packet),proposal_id=plan.proposal_id,step_id="S2")
    return ChangePreviewService(actions,orch).prepare(batch.batch_id,"A1",receipt())


@pytest.fixture
def vault(tmp_path):
    root = tmp_path / "outside-git-backups"
    root.mkdir(mode=0o700)
    return BackupVault(root)


def test_backup_is_explicit_and_no_file_written_on_init(tmp_path):
    root = tmp_path / "some-backup-root"
    vault = BackupVault(root)
    assert not root.exists()
    with pytest.raises(BackupError):
        vault.list_ids()


def test_save_produces_single_verified_json_backup(vault, preview):
    assert vault.list_ids() == ()
    record = vault.save(preview)
    assert isinstance(record, BackupRecord)
    assert UUID(record.backup_id).version == 4
    assert record.original_source == OLD
    assert record.expected_sha256 == hashlib.sha256(OLD.encode()).hexdigest()
    assert record.proposed_sha256 == hashlib.sha256(NEW.encode()).hexdigest()
    assert record.target == TARGET
    assert record.project_name == "Neon Arena"
    assert record.script_class == "ModuleScript"
    assert record.can_execute is False
    assert record.backup_id in vault.list_ids()
    assert len(list(vault.root.glob("*.json"))) == 1
    assert not list(vault.root.glob("*.pending"))
    assert "local module" not in repr(record)


def test_saved_archive_is_utf8_and_contains_original_not_only_a_hash(vault, preview):
    record = vault.save(preview)
    archive = json.loads((vault.root / f"{record.backup_id}.json").read_text(encoding="utf-8"))
    assert archive["original_source"] == OLD
    assert archive["source_bytes"] == len(OLD.encode("utf-8"))
    assert archive["format_version"] == 1
    assert archive["proposed_sha256"] == record.proposed_sha256
    assert archive["preview_id"] == preview.preview_id
    assert len(archive["content_sha256"]) == 64


def test_save_returns_immutable_metadata_record(vault, preview):
    record = vault.save(preview)
    with pytest.raises(FrozenInstanceError):
        record.original_source = "changed"


def test_save_refuses_model_provided_dict_instead_of_trusted_preview(vault):
    for value in (None, True, {}, [], "preview", Mock()):
        with pytest.raises(BackupError):
            vault.save(value)
    assert vault.list_ids() == ()


def test_modified_original_bytes_are_not_backed_up(vault, preview):
    with pytest.raises(BackupError, match="hashes"):
        vault.save(replace(preview,original_source="tampered"))


def test_modified_proposed_bytes_are_not_backed_up(vault, preview):
    with pytest.raises(BackupError, match="hashes"):
        vault.save(replace(preview,proposed_source="tampered"))


def test_backup_invalid_target_rejected(vault, preview):
    with pytest.raises(BackupError,match="target"):
        vault.save(replace(preview,target=("ServerScriptService","../bad")))


def test_backup_no_directory_not_created_implicitly(tmp_path, preview):
    vault = BackupVault(tmp_path / "nonexistent")
    with pytest.raises(BackupError, match="directory"):
        vault.save(preview)
    assert not vault.root.exists()


def test_backup_cannot_use_a_regular_file_as_root(tmp_path, preview):
    root = tmp_path / "file"
    root.write_text("hi")
    with pytest.raises(BackupError):
        BackupVault(root).save(preview)


def test_backup_directory_symlink_rejected(tmp_path, preview):
    actual = tmp_path / "real"
    actual.mkdir()
    link = tmp_path / "link"
    try:
        link.symlink_to(actual, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Symlink creation is unavailable on this system")
    with pytest.raises(BackupError, match="symlink"):
        BackupVault(link).save(preview)


def test_file_symlink_rejected(tmp_path, preview, vault):
    record = vault.save(preview)
    destination = vault.root / f"{record.backup_id}.json"
    other = tmp_path / "other.json"
    destination.rename(other)
    try:
        destination.symlink_to(other)
    except (OSError, NotImplementedError):
        pytest.skip("Symlink creation is unavailable on this system")
    with pytest.raises(BackupError):
        vault.load(record.backup_id)


def test_save_does_not_call_studio_plugin_methods(vault, preview, monkeypatch):
    from app.tools.studio_bridge import StudioBridge
    monkeypatch.setattr(StudioBridge,"enqueue_read",lambda *_: (_ for _ in ()).throw(AssertionError("studio")))
    assert vault.save(preview).can_execute is False
    for method in ("write_studio", "apply", "rollback", "execute"):
        assert not hasattr(vault,method)


def test_missing_archive_fails_closed(vault):
    with pytest.raises(BackupError):
        vault.load("77777777-7777-4777-8777-777777777777")


@pytest.mark.parametrize("identifier", [
    None, "", "../evil", "a/b", "a\\b", "NOT-UUID",
    "AAAAAAAA-AAAA-4AAA-8AAA-AAAAAAAAAAAA", "0" * 36,
])
def test_invalid_backup_filename_never_read(vault, identifier):
    with pytest.raises(BackupError):
        vault.load(identifier)


def test_manual_source_corruption_is_detected(vault, preview):
    record = vault.save(preview)
    path = vault.root / f"{record.backup_id}.json"
    path.write_bytes(path.read_bytes().replace(b"return module",b"return hacked"))
    with pytest.raises(BackupError, match="content hash mismatch"):
        vault.load(record.backup_id)


def test_missing_json_field_detected_even_if_content_hash_recomputed(vault, preview):
    record = vault.save(preview)
    path = vault.root / f"{record.backup_id}.json"
    payload = json.loads(path.read_text())
    del payload["script_class"]
    unsigned = dict(payload)
    del unsigned["content_sha256"]
    payload["content_sha256"] = hashlib.sha256(BackupVault._canonical(unsigned)).hexdigest()
    path.write_bytes(BackupVault._canonical(payload))
    with pytest.raises(BackupError,match="missing or extra"):
        vault.load(record.backup_id)


def test_invalid_source_hash_detected_even_if_content_hash_recomputed(vault, preview):
    record = vault.save(preview)
    path = vault.root / f"{record.backup_id}.json"
    payload = json.loads(path.read_text())
    payload["original_source"] = "MALICIOUS"
    unsigned = dict(payload)
    del unsigned["content_sha256"]
    payload["content_sha256"] = hashlib.sha256(BackupVault._canonical(unsigned)).hexdigest()
    path.write_bytes(BackupVault._canonical(payload))
    with pytest.raises(BackupError):
        vault.load(record.backup_id)


def test_duplicate_json_fields_rejected(vault, preview):
    record = vault.save(preview)
    path = vault.root / f"{record.backup_id}.json"
    data = path.read_text(encoding="utf-8")
    path.write_text(data.replace('"backup_id":', '"backup_id":"hijack","backup_id":', 1), encoding="utf-8")
    with pytest.raises(BackupError,match="Duplicate"):
        vault.load(record.backup_id)


def test_large_archive_rejected_before_json_parse(vault, preview):
    record = vault.save(preview)
    path = vault.root / f"{record.backup_id}.json"
    path.write_bytes(b"a" * 160001)
    with pytest.raises(BackupError,match="size limit"):
        vault.load(record.backup_id)


def test_pending_crash_file_is_not_treated_as_recoverable(vault):
    (vault.root / ".fake-crash.pending").write_text("incomplete")
    assert vault.list_ids() == ()


def test_incomplete_write_stage_not_left_on_failed_replace(vault, preview, monkeypatch):
    monkeypatch.setattr(os,"replace",lambda *_: (_ for _ in ()).throw(OSError("simulated storage failure")))
    with pytest.raises(OSError):
        vault.save(preview)
    assert not list(vault.root.iterdir())


def test_multiple_distinct_backups_are_immutable(vault, preview):
    a = vault.save(preview)
    b = vault.save(preview)
    assert a.backup_id != b.backup_id
    assert len(vault.list_ids()) == 2
    assert vault.load(a.backup_id).original_source == vault.load(b.backup_id).original_source


def test_archive_count_limit(vault, preview):
    limited = BackupVault(vault.root,max_records=1)
    limited.save(preview)
    with pytest.raises(BackupError,match="record limit"):
        limited.save(preview)


@pytest.mark.parametrize("name, bad", [
    ("max_records",0),("max_records",True),("max_records",10001),("max_records",1.5),
])
def test_invalid_vault_bounds_rejected(tmp_path, name, bad):
    with pytest.raises(ValueError):
        BackupVault(tmp_path, **{name:bad})


def test_recovery_requires_observed_post_change_state(vault, preview):
    record = vault.save(preview)
    with pytest.raises(ChangeConflictError):
        vault.propose_recovery(record.backup_id,receipt(OLD))
    planned = vault.propose_recovery(record.backup_id,receipt(NEW))
    assert planned.can_execute is False
    assert planned.target == TARGET
    assert planned.expected_current_sha256 == record.proposed_sha256
    assert planned.restore_sha256 == record.expected_sha256
    assert planned.original_source == OLD
    assert planned.backup_reference == record.backup_id


def test_recovery_conflicts_with_unrelated_concurrent_user_edits(vault, preview):
    record = vault.save(preview)
    with pytest.raises(ChangeConflictError,match="differs"):
        vault.propose_recovery(record.backup_id,receipt("return {edited_by_user=true}"))


def test_recovery_does_not_accept_fake_peer_identity(vault, preview):
    record = vault.save(preview)
    with pytest.raises(BackupError):
        vault.propose_recovery(record.backup_id,replace(receipt(NEW),transport_authenticated=False))


def test_recovery_requires_matching_script_class(vault, preview):
    record = vault.save(preview)
    r = receipt(NEW)
    altered = replace(r,response=replace(r.response,result=replace(r.response.result,class_name="Script")))
    with pytest.raises(ChangeConflictError):
        vault.propose_recovery(record.backup_id,altered)


def test_recovery_proposal_does_not_modify_studio_or_file(vault, preview):
    record = vault.save(preview)
    content_before = (vault.root / f"{record.backup_id}.json").read_bytes()
    recovery = vault.propose_recovery(record.backup_id,receipt(NEW))
    assert recovery.can_execute is False
    assert (vault.root / f"{record.backup_id}.json").read_bytes() == content_before


def test_corrupt_utf8_archive_rejected(vault, preview):
    record = vault.save(preview)
    path = vault.root / f"{record.backup_id}.json"
    path.write_bytes(b"\xff\xfe")
    with pytest.raises(BackupError):
        vault.load(record.backup_id)


def test_invalid_project_root_type(tmp_path):
    for invalid in (None, True, b"folder", 123, ""):
        with pytest.raises(ValueError):
            BackupVault(invalid)


def test_vault_refuses_sensitive_backups_inside_git_checkout(tmp_path, preview):
    repo = tmp_path / "RobloxAI"
    repo.mkdir()
    (repo / ".git").mkdir()
    nested = repo / "backups"
    nested.mkdir()
    with pytest.raises(BackupError,match="outside Git"):
        BackupVault(nested).save(preview)
    assert list(nested.iterdir()) == []


def test_vault_refuses_linked_git_worktree(tmp_path, preview):
    repo = tmp_path / "worktree"
    repo.mkdir()
    (repo / ".git").write_text("gitdir: /nowhere",encoding="utf-8")
    sub = repo / "backups"
    sub.mkdir()
    with pytest.raises(BackupError,match="outside Git"):
        BackupVault(sub).save(preview)
