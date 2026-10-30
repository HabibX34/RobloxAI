# -----------------============================-----------------
# ROBLOXAI | STEP 17 SAFE WRITE PREVIEW TESTS
# File: server/tests/test_change_preview_service.py
# Version: 0.1.0
# Purpose: Confirm stale source/plan/action, fake receipts and concurrent
#          changes fail closed. No Studio I/O or edits in this suite.
# -----------------============================-----------------

from __future__ import annotations

import hashlib
import json
from dataclasses import FrozenInstanceError, replace
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.assistant.orchestrator import Orchestrator
from app.assistant.planner import DevelopmentPlan, PlanStep
from app.services.action_service import ActionService
from app.services.approval_service import ApprovalService
from app.services.change_preview_service import (
    ChangeConflictError, ChangePreviewService, ObjectChangeDesign, PreviewError,
    PreviewExpiredError, ScriptChangePreview, design_bounded_property_change,
    validate_script_receipt,
)
from app.tools import studio_contract as c
from app.tools.studio_inspection import InspectionReceipt

OLD = "local module = {}\n\nreturn module\n"
NEW = "local module = {Enabled = true}\n\nreturn module\n"
TARGET = ("ServerScriptService", "CheckpointTest")
BASE_HASH = hashlib.sha256(OLD.encode()).hexdigest()


def make_receipt(target=TARGET, *, source=OLD, kind="studio.read_script", class_name="ModuleScript",
                 when=None, missing=False, nodes=None):
    """Use strict Step 11 decoding even for fake test-only plugin packets."""
    req = c.make_request(kind, target, max_depth=2 if kind == "studio.inspect_hierarchy" else None)
    packet = {
        "type": "response", "version": 1, "request_id": req.request_id,
        "operation": kind, "status": "error" if missing else "ok",
        "error": {"code": "target_not_found", "message": "Target missing"} if missing else None,
        "result": None,
    }
    if not missing:
        if kind == "studio.read_script":
            packet["result"] = {
                "target": list(target), "class_name": class_name,
                "source": source, "sha256": hashlib.sha256(source.encode()).hexdigest(),
            }
        else:
            if nodes is None:
                nodes = [(target, "ServerScriptService", 1), (target + ("PartA",), "Part", 0)]
            packet["result"] = {
                "root": list(target), "truncated": False,
                "nodes": [{"path": list(p), "class_name": cls, "child_count": count} for p, cls, count in nodes],
            }
    response = c.decode_response(json.dumps(packet, ensure_ascii=False), expected_request=req)
    return InspectionReceipt(req, response, when or datetime.now(timezone.utc))


@pytest.fixture
def ctx():
    """Use real Orchestrator + ActionService, with inert fake Planner only."""
    plan = DevelopmentPlan(
        schema_version=1, goal="Prepare a safe checkpoint source edit",
        assumptions=(), open_questions=(), steps=(
            PlanStep("S1", "Inspect checkpoint", "Read source first", "inspect", ()),
            PlanStep("S2", "Implement checkpoint", "Propose source", "implement", ("S1",)),
        ),
    )
    planner = Mock()
    planner.create_plan.return_value = plan
    orchestrator = Orchestrator(planner)
    approvals = ApprovalService(orchestrator)
    orchestrator.attach_approval_service(approvals)
    proposal = orchestrator.propose("Prepare checkpoint", project_name="Neon Arena")
    actions = ActionService(orchestrator)
    service = ChangePreviewService(actions, orchestrator)
    packet = {
        "schema_version": 1, "proposal_id": proposal.proposal_id, "step_id": "S2",
        "actions": [{
            "id": "A1", "kind": "studio.replace_script_source",
            "target": list(TARGET),
            "parameters": {"source": NEW, "expected_sha256": BASE_HASH},
        }],
    }
    batch = actions.propose_actions(json.dumps(packet), proposal_id=proposal.proposal_id, step_id="S2")
    return SimpleNamespace(service=service, actions=actions, orch=orchestrator,
                           proposal=proposal, batch=batch)


_MISSING = object()


def prepared(ctx, receipt=_MISSING):
    if receipt is _MISSING:
        receipt = make_receipt()
    return ctx.service.prepare(ctx.batch.batch_id, "A1", receipt)


def test_preview_is_never_executable(ctx):
    p = prepared(ctx)
    assert isinstance(p, ScriptChangePreview)
    assert p.can_execute is False
    assert p.has_change is True
    assert p.target == TARGET
    assert p.script_class == "ModuleScript"
    assert p.proposed_sha256 == hashlib.sha256(NEW.encode()).hexdigest()
    assert p.expected_sha256 == BASE_HASH
    assert p.original_source == OLD and p.proposed_source == NEW
    assert p.original_bytes == len(OLD.encode())
    assert p.proposed_bytes == len(NEW.encode())
    assert "independently" not in p.provenance
    assert "not Studio attestation" in p.provenance


def test_unified_diff_is_meaningful_and_bounded(ctx):
    p = prepared(ctx)
    assert "--- original" in p.unified_diff
    assert "+++ proposed" in p.unified_diff
    assert "-local module = {}" in p.unified_diff
    assert "+local module = {Enabled = true}" in p.unified_diff
    assert not p.diff_truncated
    assert p.original_line_count == p.proposed_line_count == 3
    assert "local module" not in repr(p)


def test_preview_does_not_modify_studio_or_write_files(ctx, monkeypatch):
    monkeypatch.setattr(__import__("builtins"), "open", Mock(side_effect=AssertionError("no files")))
    p = prepared(ctx)
    assert p.can_execute is False
    for name in ("execute", "apply", "replace", "write", "dispatch", "rollback"):
        assert not hasattr(ctx.service, name)


def test_exact_expected_hash_is_mandatory(ctx):
    with pytest.raises(ChangeConflictError, match="Expected source hash"):
        prepared(ctx, make_receipt(source="return {other=true}"))


@pytest.mark.parametrize(
    "source", ["", "a", "return {}", "hello 🧪", "\n" * 200, "x" * 32700],
    ids=["empty", "single-char", "luau-text", "unicode-text", "blank-lines", "large-32700-chars"],
)
def test_changed_script_is_detected_even_for_empty_unicode_or_large_source(ctx, source):
    with pytest.raises(ChangeConflictError):
        prepared(ctx, make_receipt(source=source))


@pytest.mark.parametrize("target", [
    ("ServerScriptService", "Other"), ("Workspace", "CheckpointTest"),
    ("ServerScriptService", "CheckpointTest", "Nested"),
])
def test_cross_target_receipts_are_rejected(ctx, target):
    with pytest.raises(PreviewError, match="exact script"):
        prepared(ctx, make_receipt(target=target))


@pytest.mark.parametrize("class_name", ["Script", "LocalScript"])
def test_script_and_localscript_classes_supported(ctx, class_name):
    p = prepared(ctx, make_receipt(class_name=class_name))
    assert p.script_class == class_name


def test_missing_plugin_target_is_not_a_source_snapshot(ctx):
    with pytest.raises(PreviewError):
        prepared(ctx, make_receipt(missing=True))


def test_hierarchy_evidence_cannot_substitute_for_script_source(ctx):
    with pytest.raises(PreviewError):
        prepared(ctx, make_receipt(target=("ServerScriptService",), kind="studio.inspect_hierarchy"))


def test_failed_transport_authentication_rejected(ctx):
    with pytest.raises(PreviewError):
        prepared(ctx, replace(make_receipt(), transport_authenticated=False))


def test_random_untrusted_model_data_cannot_be_a_receipt(ctx):
    for value in (None, True, "return {}", {}, [], object(), Mock()):
        with pytest.raises(PreviewError):
            prepared(ctx, value)


def test_modified_digest_inside_direct_dataclass_rejected(ctx):
    good = make_receipt()
    damaged_result = replace(good.response.result, source="return hacked")
    damaged_response = replace(good.response, result=damaged_result)
    with pytest.raises(PreviewError, match="SHA-256"):
        prepared(ctx, replace(good, response=damaged_response))


def test_direct_dataclass_request_id_mismatch_rejected(ctx):
    good = make_receipt()
    bad_response = replace(good.response, request_id="00000000-0000-4000-8000-000000000000")
    with pytest.raises(PreviewError):
        prepared(ctx, replace(good, response=bad_response))


def test_future_receipt_rejected(ctx):
    future = datetime.now(timezone.utc) + timedelta(minutes=5)
    with pytest.raises(PreviewError, match="future-dated"):
        prepared(ctx, make_receipt(when=future))


def test_expired_receipt_rejected(ctx):
    old = datetime.now(timezone.utc) - timedelta(minutes=5)
    with pytest.raises(PreviewExpiredError):
        prepared(ctx, make_receipt(when=old))


@pytest.mark.parametrize("bad", [None, True, 0, 1.5, -1, 3601, "120"])
def test_invalid_ttl_fails_closed(ctx, bad):
    with pytest.raises(ValueError):
        ChangePreviewService(ctx.actions, ctx.orch, ttl_seconds=bad)


@pytest.mark.parametrize("field_name, bad", [
    ("max_previews", 0), ("max_previews", True), ("max_previews", 101),
    ("max_diff_chars", 1), ("max_diff_chars", 100001),
    ("max_diff_lines", 1), ("max_diff_lines", 2001),
])
def test_invalid_resource_limits_rejected(ctx, field_name, bad):
    with pytest.raises(ValueError):
        ChangePreviewService(ctx.actions, ctx.orch, **{field_name: bad})


def test_registry_limit_and_discard(ctx):
    service = ChangePreviewService(ctx.actions, ctx.orch, max_previews=1)
    p = service.prepare(ctx.batch.batch_id, "A1", make_receipt())
    assert service.get(p.preview_id) == p
    with pytest.raises(PreviewError, match="limit"):
        service.prepare(ctx.batch.batch_id, "A1", make_receipt())
    service.discard(p.preview_id)
    with pytest.raises(PreviewError):
        service.get(p.preview_id)
    assert service.prepare(ctx.batch.batch_id, "A1", make_receipt()).can_execute is False


def test_missing_action_and_batch_rejected(ctx):
    with pytest.raises(PreviewError):
        ctx.service.prepare(ctx.batch.batch_id, "A2", make_receipt())
    with pytest.raises(PreviewError):
        ctx.service.prepare("not-a-batch", "A1", make_receipt())


def test_discards_of_action_and_parent_invalidate_preview(ctx):
    p = prepared(ctx)
    ctx.actions.discard_batch(ctx.batch.batch_id)
    with pytest.raises(PreviewError):
        ctx.service.get(p.preview_id)


def test_discarded_parent_invalidates_preview(ctx):
    p = prepared(ctx)
    ctx.orch.discard_proposal(ctx.proposal.proposal_id)
    with pytest.raises(PreviewError):
        ctx.service.get(p.preview_id)


def test_immutable_preview(ctx):
    p = prepared(ctx)
    with pytest.raises(FrozenInstanceError):
        p.original_source = "evil"


def test_expired_preview_not_reused(ctx):
    p = prepared(ctx)
    ctx.service._clock = lambda: p.expires_at + timedelta(seconds=1)
    with pytest.raises(PreviewExpiredError):
        ctx.service.get(p.preview_id)


def test_dry_run_requires_fresh_observation_after_preview(ctx):
    p = prepared(ctx)
    with pytest.raises(PreviewError, match="fresh read"):
        ctx.service.dry_run_check(p.preview_id, make_receipt(when=p.prepared_at - timedelta(seconds=1)))


def test_dry_run_rejects_replayed_same_request(ctx):
    original_receipt = make_receipt()
    p = prepared(ctx, original_receipt)
    with pytest.raises(PreviewError, match="fresh read"):
        ctx.service.dry_run_check(p.preview_id, replace(original_receipt, received_at=p.prepared_at))


def test_dry_run_detects_concurrent_source_change(ctx):
    p = prepared(ctx)
    with pytest.raises(ChangeConflictError, match="source changed"):
        ctx.service.dry_run_check(p.preview_id, make_receipt(source="return {edited=true}"))


def test_dry_run_success_still_not_write_permission(ctx):
    p = prepared(ctx)
    check = ctx.service.dry_run_check(p.preview_id, make_receipt())
    assert check.can_execute is False
    assert check.current_source_matches is True
    assert check.observed_sha256 == p.expected_sha256


def test_dry_run_script_class_change_conflicts(ctx):
    p = prepared(ctx)
    with pytest.raises(ChangeConflictError, match="class changed"):
        ctx.service.dry_run_check(p.preview_id, make_receipt(class_name="Script"))


def test_rollback_requires_observed_post_change_digest(ctx):
    p = prepared(ctx)
    with pytest.raises(ChangeConflictError):
        ctx.service.rollback_proposal(p.preview_id, make_receipt(source=OLD))
    rb = ctx.service.rollback_proposal(p.preview_id, make_receipt(source=NEW))
    assert rb.can_execute is False
    assert rb.target == TARGET
    assert rb.expected_current_sha256 == p.proposed_sha256
    assert rb.restore_sha256 == p.expected_sha256
    assert rb.original_source == OLD
    assert OLD not in repr(rb)


def test_rollback_fails_when_script_diverges_again(ctx):
    p = prepared(ctx)
    with pytest.raises(ChangeConflictError):
        ctx.service.rollback_proposal(p.preview_id, make_receipt(source="return 'some other edit'"))


def test_rollback_needs_new_request(ctx):
    r = make_receipt()
    p = prepared(ctx, r)
    same = replace(r, received_at=p.prepared_at)
    with pytest.raises(PreviewError, match="new, post-preview"):
        ctx.service.rollback_proposal(p.preview_id, same)


def test_bounded_diff_truncated_when_line_count_too_high(ctx):
    old = "a\n" * 800
    new = "b\n" * 800
    sha = hashlib.sha256(old.encode()).hexdigest()
    # Construct a separate validated draft with correct expected source.
    plan_id = ctx.proposal.proposal_id
    packet = {"schema_version":1, "proposal_id":plan_id, "step_id":"S2", "actions":[
        {"id":"A1","kind":"studio.replace_script_source","target":list(TARGET),
         "parameters":{"source":new,"expected_sha256":sha}},
    ]}
    batch = ctx.actions.propose_actions(json.dumps(packet),proposal_id=plan_id,step_id="S2")
    p = ctx.service.prepare(batch.batch_id,"A1",make_receipt(source=old))
    assert p.diff_truncated
    assert "DIFF OMITTED" in p.unified_diff
    assert len(p.unified_diff) <= ctx.service.max_diff_chars


def test_diff_output_character_budget(ctx):
    service = ChangePreviewService(ctx.actions,ctx.orch,max_diff_chars=100)
    p = service.prepare(ctx.batch.batch_id,"A1",make_receipt())
    assert len(p.unified_diff) <= 100
    assert p.diff_truncated is True


def test_objects_are_design_only_not_verified_property_edits():
    receipt = make_receipt(("Workspace",),kind="studio.inspect_hierarchy")
    design = design_bounded_property_change(receipt,("Workspace","PartA"),{"Anchored":True,"Transparency":0.5})
    assert isinstance(design,ObjectChangeDesign)
    assert design.can_execute is False
    assert design.status == "blocked_unverified_live_properties"
    assert design.class_name == "Part"
    assert design.proposed_values == (("Anchored",True),("Transparency",0.5))


@pytest.mark.parametrize("property_value", ["true", 1, 0, None, [], {}, 0.5])
def test_part_boolean_property_requires_real_bool(property_value):
    receipt = make_receipt(("Workspace",),kind="studio.inspect_hierarchy")
    with pytest.raises(PreviewError):
        design_bounded_property_change(receipt,("Workspace","PartA"),{"Anchored":property_value})


@pytest.mark.parametrize("property_value", [float("nan"),float("inf"),-0.1,1.1,"0.5",None,True])
def test_part_scalar_property_limits(property_value):
    receipt = make_receipt(("Workspace",),kind="studio.inspect_hierarchy")
    with pytest.raises(PreviewError):
        design_bounded_property_change(receipt,("Workspace","PartA"),{"Transparency":property_value})


@pytest.mark.parametrize("property_name", ["Source", "Parent", "Name", "Destroy", "ClassName", "Archivable", "Position"])
def test_part_property_allowlist_rejects_sensitive_or_unsupported_ops(property_name):
    receipt = make_receipt(("Workspace",),kind="studio.inspect_hierarchy")
    with pytest.raises(PreviewError):
        design_bounded_property_change(receipt,("Workspace","PartA"),{property_name:True})


def test_unobserved_part_is_not_a_preview_target():
    receipt = make_receipt(("Workspace",),kind="studio.inspect_hierarchy")
    with pytest.raises(PreviewError):
        design_bounded_property_change(receipt,("Workspace","Other"),{"Anchored":True})


def test_hierarchy_is_required_for_part_design():
    with pytest.raises(PreviewError):
        design_bounded_property_change(make_receipt(),("Workspace","PartA"),{"Anchored":True})


def test_unpaired_hierarchy_does_not_support_part_design():
    r = make_receipt(("Workspace",),kind="studio.inspect_hierarchy")
    with pytest.raises(PreviewError):
        design_bounded_property_change(replace(r,transport_authenticated=False),("Workspace","PartA"),{"Anchored":True})


def test_property_design_must_refer_to_a_part_class():
    r = make_receipt(("Workspace",),kind="studio.inspect_hierarchy",nodes=[
        (("Workspace",),"Workspace",1), (("Workspace","Folder"),"Folder",0)])
    with pytest.raises(PreviewError):
        design_bounded_property_change(r,("Workspace","Folder"),{"Anchored":True})


def test_property_changes_are_bounded_to_six():
    r = make_receipt(("Workspace",),kind="studio.inspect_hierarchy")
    with pytest.raises(PreviewError):
        design_bounded_property_change(r,("Workspace","PartA"),{})
    with pytest.raises(PreviewError):
        design_bounded_property_change(r,("Workspace","PartA"),{f"Unknown{i}": True for i in range(7)})


def test_receipt_mismatch_in_property_design_rejected():
    r = make_receipt(("Workspace",),kind="studio.inspect_hierarchy")
    with pytest.raises(PreviewError):
        design_bounded_property_change(replace(r,response=replace(r.response,request_id="different")),
                                       ("Workspace","PartA"),{"Anchored":True})
