# -----------------============================-----------------
# ROBLOXAI | AUTONOMY POLICY UNIT TESTS
# File: server/tests/test_autonomy_policy.py
# Version: 0.1.0
# Description: Tests strict settings, approval-mode behavior, risk
#              classification, project/target boundaries, and stop budgets.
# All tests run locally without contacting Ollama or Roblox Studio.
# -----------------============================-----------------

from __future__ import annotations
# Enables simple type annotations for optional values and callbacks.

from dataclasses import FrozenInstanceError, replace
# Confirms immutable public records and makes controlled test variants.

from datetime import datetime, timedelta, timezone
# Provides deterministic expiration timestamps for trusted work scopes.

from concurrent.futures import ThreadPoolExecutor
# Tests action-budget atomicity when multiple callers race.

import pytest
# Parametrizes edge cases and verifies expected failure types.

from app.services.autonomy_policy import (
    AutonomyBudgetError, AutonomyPolicy, AutonomyPolicyError,
    AutonomyRunBudget, BOUNDED_WRITE_OPERATIONS, DEFAULT_ENABLED_OPERATIONS,
    HARD_BLOCKED_OPERATIONS, MAJOR_DECISION_OPERATIONS, PolicyRequest,
    TrustedWorkScope, policy_from_config,
)
# Uses the actual production policy implementation, no mock scoring.


# ============================================================
# Test settings and trusted scope builders
# ============================================================

def config(*, approval=True, autonomy=None, max_actions=10):
    """Mimic the structure returned by the existing load_config()."""
    return {"assistant": {
        "require_approval": approval,
        "max_actions_per_response": max_actions,
        **({"autonomy": autonomy} if autonomy is not None else {}),
    }}


def enabled_config(*, approval=True, projects=("Neon Arena",), additions=()):
    """Explicitly enable operations, including writes if requested."""
    return config(approval=approval, autonomy={
        "enabled_operations": sorted(DEFAULT_ENABLED_OPERATIONS | set(additions)),
        "writable_projects": list(projects),
        "max_actions_per_run": 20,
        "max_retries_per_step": 2,
        "max_run_seconds": 120,
    })


def request(operation="studio.inspect_hierarchy", target=("ServerScriptService",), **kwargs):
    """Generate a Studio-scoped request without executing the operation."""
    return PolicyRequest(operation=operation, project_name="Neon Arena", target=target, **kwargs)


def scope(now, *, operation="studio.replace_script_source", project="Neon Arena",
          path=("ServerScriptService", "Checkpoint"), id="trusted-scope-1", expires=60):
    """Return a scope injected by the trusted controller, not a model."""
    return TrustedWorkScope(
        scope_id=id, project_name=project, operation=operation,
        target_prefix=path, expires_at=now + timedelta(seconds=expires),
    )


# ============================================================
# Settings parsing and fail-closed validation
# ============================================================

def test_default_config_is_approval_on_and_has_safe_operations():
    settings = policy_from_config({"assistant": {}})
    assert settings.require_approval is True
    assert "studio.inspect_hierarchy" in settings.enabled_operations
    assert "studio.replace_script_source" not in settings.enabled_operations
    assert settings.writable_projects == frozenset()
    assert settings.max_actions_per_response == 10


def test_existing_project_settings_are_read_without_migration():
    settings = policy_from_config(config(approval=False, max_actions=6))
    assert settings.require_approval is False
    assert settings.max_actions_per_response == 6
    assert settings.max_actions_per_run == 40


@pytest.mark.parametrize("bad", [None, 0, 1, "false", "true", {}, []])
def test_require_approval_requires_real_toml_boolean(bad):
    with pytest.raises(AutonomyPolicyError, match="require_approval"):
        policy_from_config(config(approval=bad))


@pytest.mark.parametrize("bad", [False, True, 0, -1, 101, 10000, 1.0, "10", None])
def test_invalid_per_response_action_count_is_rejected(bad):
    with pytest.raises(AutonomyPolicyError, match="max_actions_per_response"):
        policy_from_config(config(max_actions=bad))


@pytest.mark.parametrize("bad", [None, [], "auto", True, 0])
def test_assistant_section_must_be_table(bad):
    with pytest.raises(AutonomyPolicyError, match="assistant"):
        policy_from_config({"assistant": bad})


def test_root_config_must_be_mapping():
    with pytest.raises(AutonomyPolicyError, match="config"):
        policy_from_config(None)


@pytest.mark.parametrize("bad", [None, [], "allow all", 1, False])
def test_autonomy_subtable_type_is_enforced(bad):
    with pytest.raises(AutonomyPolicyError, match="assistant.autonomy"):
        policy_from_config({"assistant": {"autonomy": bad}})


def test_unknown_config_key_is_rejected_instead_of_ignored():
    with pytest.raises(AutonomyPolicyError, match="Unknown"):
        policy_from_config(config(autonomy={"enable_writes": True}))


@pytest.mark.parametrize("bad", [None, "studio.read_script", True, {}, ("studio.read_script",)])
def test_enabled_operations_must_be_toml_list(bad):
    with pytest.raises(AutonomyPolicyError, match="enabled_operations"):
        policy_from_config(config(autonomy={"enabled_operations": bad}))


def test_duplicate_enabled_operation_is_rejected():
    with pytest.raises(AutonomyPolicyError, match="duplicate"):
        policy_from_config(config(autonomy={"enabled_operations": ["workflow.plan", "workflow.plan"]}))


@pytest.mark.parametrize("operation", ["studio.eval", "studio.read_script ", "", "studio.run_arbitrary_luau"])
def test_unsupported_or_permanently_blocked_setting_is_rejected(operation):
    with pytest.raises(AutonomyPolicyError):
        policy_from_config(config(autonomy={"enabled_operations": [operation]}))


@pytest.mark.parametrize("bad", ["Neon Arena", None, ("Neon Arena",), ["Neon Arena", "Neon Arena"], [3], [" Neon Arena"]])
def test_writable_projects_must_be_unique_valid_list(bad):
    with pytest.raises(AutonomyPolicyError):
        policy_from_config(config(autonomy={"writable_projects": bad}))


@pytest.mark.parametrize("field,bad", [
    ("max_actions_per_run", 0), ("max_actions_per_run", True),
    ("max_actions_per_run", 501), ("max_actions_per_run", "10"),
    ("max_retries_per_step", -1), ("max_retries_per_step", 21),
    ("max_retries_per_step", False), ("max_run_seconds", 0),
    ("max_run_seconds", 86401), ("max_run_seconds", 0.5),
])
def test_invalid_budget_configuration_fails_closed(field, bad):
    with pytest.raises(AutonomyPolicyError, match=field):
        policy_from_config(config(autonomy={field: bad}))


def test_policy_settings_record_is_immutable():
    settings = policy_from_config(config())
    with pytest.raises(FrozenInstanceError):
        settings.require_approval = False


# ============================================================
# Routine, important and explicitly prohibited work
# ============================================================

@pytest.mark.parametrize("approval", [True, False])
@pytest.mark.parametrize("operation,target", [
    ("studio.inspect_hierarchy", ("ServerScriptService",)),
    ("studio.read_script", ("ServerScriptService", "Checkpoint")),
])
def test_routine_studio_reads_do_not_request_human_review(approval, operation, target):
    engine = AutonomyPolicy(policy_from_config(config(approval=approval)))
    verdict = engine.evaluate(request(operation, target))
    assert verdict.outcome == "unattended"
    assert verdict.may_continue_without_prompt
    assert not verdict.needs_human_review
    assert verdict.can_execute is False


@pytest.mark.parametrize("approval", [True, False])
@pytest.mark.parametrize("operation", ["workflow.plan", "workflow.run_static_checks"])
def test_local_routine_work_needs_no_human_prompt(approval, operation):
    engine = AutonomyPolicy(policy_from_config(config(approval=approval)))
    verdict = engine.evaluate(PolicyRequest(operation=operation))
    assert verdict.outcome == "unattended"
    assert verdict.risk == "routine"
    assert not verdict.can_execute


@pytest.mark.parametrize("operation", sorted(MAJOR_DECISION_OPERATIONS))
def test_major_decisions_escalate_only_when_required(operation):
    affirmative = AutonomyPolicy(policy_from_config(config(approval=True)))
    autonomous = AutonomyPolicy(policy_from_config(config(approval=False)))
    action = PolicyRequest(operation=operation, project_name="Neon Arena")
    assert affirmative.evaluate(action).outcome == "review_required"
    assert autonomous.evaluate(action).outcome == "unattended"
    assert not autonomous.evaluate(action).can_execute


@pytest.mark.parametrize("operation", sorted(HARD_BLOCKED_OPERATIONS) + ["studio.unsupported", "exec_python", ""])
@pytest.mark.parametrize("approval", [True, False])
def test_untrusted_or_destructive_operations_stay_blocked(operation, approval):
    engine = AutonomyPolicy(policy_from_config(config(approval=approval)))
    action = PolicyRequest(operation=operation)
    if not operation:
        with pytest.raises(AutonomyPolicyError):
            engine.evaluate(action)
    else:
        assert engine.evaluate(action).outcome == "blocked"


def test_major_project_decisions_need_a_selected_project_even_if_approval_is_off():
    policy = AutonomyPolicy(policy_from_config(config(approval=False)))
    decision = policy.evaluate(PolicyRequest(operation="decision.release"))
    assert decision.outcome == "blocked"


def test_model_claimed_risk_does_not_exist_in_request_schema():
    # Caller cannot pass a 'risk=low' string and change classification.
    with pytest.raises(TypeError):
        PolicyRequest(operation="studio.delete_instance", risk="routine")


def test_unenabled_write_cannot_be_unlocked_just_by_turning_off_confirmation():
    engine = AutonomyPolicy(policy_from_config(config(approval=False)))
    verdict = engine.evaluate(request(
        "studio.replace_script_source", ("ServerScriptService", "Checkpoint")))
    assert verdict.outcome == "blocked"
    assert "not enabled" in verdict.reasons[0]


@pytest.mark.parametrize("approval,expected", [(True, "review_required"), (False, "unattended")])
def test_write_policy_changes_review_ux_only_when_write_is_enabled(approval, expected):
    engine = AutonomyPolicy(policy_from_config(enabled_config(
        approval=approval, additions={"studio.replace_script_source"})))
    verdict = engine.evaluate(request(
        "studio.replace_script_source", ("ServerScriptService", "Checkpoint")))
    assert verdict.outcome == expected
    assert verdict.can_execute is False


def test_write_to_other_project_is_blocked_even_when_approval_off():
    engine = AutonomyPolicy(policy_from_config(enabled_config(
        approval=False, additions={"studio.replace_script_source"})))
    verdict = engine.evaluate(PolicyRequest(
        operation="studio.replace_script_source", project_name="Other Game",
        target=("ServerScriptService", "Checkpoint")))
    assert verdict.outcome == "blocked"


@pytest.mark.parametrize("approval", [True, False])
def test_unenabled_major_decision_blocked_when_explicitly_removed(approval):
    settings = policy_from_config(config(approval=approval, autonomy={
        "enabled_operations": ["workflow.plan"],
    }))
    assert AutonomyPolicy(settings).evaluate(PolicyRequest(operation="decision.release")).outcome == "blocked"


# ============================================================
# Exact project/target/amount checks cannot be disabled
# ============================================================

@pytest.mark.parametrize("target", [
    (), ("game", "Workspace"), ("NotAService",),
    ("ServerScriptService", ".."), ("ServerScriptService", "a/b"),
    ("ServerScriptService", "a\\b"), ("ServerScriptService", "\x00"),
    ("ServerScriptService", "   "), ("ServerScriptService", " name "),
    ("ServerScriptService", "x" * 101), ("ServerScriptService",) + ("x",) * 12,
    ["ServerScriptService"], "ServerScriptService", None,
    ([],), ({},), (True,), (2,),
])
def test_invalid_studio_paths_are_always_blocked(target):
    engine = AutonomyPolicy(policy_from_config(config(approval=False)))
    verdict = engine.evaluate(request("studio.inspect_hierarchy", target=target))
    assert verdict.outcome == "blocked"


def test_studio_requests_require_selected_project():
    engine = AutonomyPolicy(policy_from_config(config(approval=False)))
    result = engine.evaluate(PolicyRequest(
        operation="studio.read_script", project_name=None,
        target=("ServerScriptService", "Checkpoint")))
    assert result.outcome == "blocked"


@pytest.mark.parametrize("bad", ["", " Neon Arena", "Neon Arena ", 2, True, "N" * 121])
def test_project_identifiers_are_strict(bad):
    engine = AutonomyPolicy(policy_from_config(config()))
    result = engine.evaluate(PolicyRequest(operation="workflow.plan", project_name=bad))
    if bad == "":
        # A blank project name is invalid, even though a missing project
        # (None) is allowed for purely local planning.
        assert result.outcome == "blocked"
    else:
        assert result.outcome == "blocked"


@pytest.mark.parametrize("bad", [0, -1, 11, 1.5, False, True, "2", None])
def test_per_response_limit_is_always_enforced(bad):
    engine = AutonomyPolicy(policy_from_config(config(approval=False)))
    result = engine.evaluate(PolicyRequest(operation="workflow.plan", actions_in_batch=bad))
    assert result.outcome == "blocked"


def test_non_studio_operation_rejects_injected_studio_target():
    engine = AutonomyPolicy(policy_from_config(config()))
    result = engine.evaluate(PolicyRequest(
        operation="decision.architecture", target=("Workspace",)))
    assert result.outcome == "blocked"


def test_script_reads_require_a_script_instance_target():
    engine = AutonomyPolicy(policy_from_config(config()))
    assert engine.evaluate(request("studio.read_script", ("ServerScriptService",))).outcome == "blocked"


def test_policy_only_returns_nonexecuting_immutable_decisions():
    engine = AutonomyPolicy(policy_from_config(config()))
    verdict = engine.evaluate(PolicyRequest(operation="workflow.plan"))
    with pytest.raises(FrozenInstanceError):
        verdict.outcome = "allowed"
    assert not any(hasattr(engine, action) for action in (
        "execute", "dispatch", "run_studio_action", "write_script", "grant_token",
    ))


# ============================================================
# Previously reviewed scopes: narrow, owned, expiring
# ============================================================

def test_current_matching_scope_skips_redundant_review_for_small_write():
    now = datetime(2026, 10, 27, 0, 0, tzinfo=timezone.utc)
    engine = AutonomyPolicy(
        policy_from_config(enabled_config(additions={"studio.replace_script_source"})),
        trusted_scopes=(scope(now),), clock=lambda: now,
    )
    verdict = engine.evaluate(request(
        "studio.replace_script_source", ("ServerScriptService", "Checkpoint", "Component"),
        scope_id="trusted-scope-1"))
    assert verdict.outcome == "unattended"
    assert not verdict.can_execute


@pytest.mark.parametrize("override", [
    {"project_name": "Other Game"},
    {"scope_id": "someone-invented-this"},
    {"target": ("ServerScriptService", "Elsewhere", "Checkpoint")},
    {"operation": "studio.read_script"},
])
def test_scope_does_not_authorize_other_operations_or_projects(override):
    now = datetime(2026, 10, 27, 0, 0, tzinfo=timezone.utc)
    engine = AutonomyPolicy(
        policy_from_config(enabled_config(additions={"studio.replace_script_source"})),
        trusted_scopes=(scope(now),), clock=lambda: now,
    )
    payload = {
        "operation": "studio.replace_script_source", "project_name": "Neon Arena",
        "target": ("ServerScriptService", "Checkpoint"), "scope_id": "trusted-scope-1",
    }
    payload.update(override)
    verdict = engine.evaluate(PolicyRequest(**payload))
    assert verdict.outcome != "unattended" or payload["operation"] == "studio.read_script"


def test_expired_scope_requires_fresh_human_review():
    now = datetime(2026, 10, 27, 0, 0, tzinfo=timezone.utc)
    engine = AutonomyPolicy(
        policy_from_config(enabled_config(additions={"studio.replace_script_source"})),
        trusted_scopes=(scope(now, expires=0),), clock=lambda: now,
    )
    result = engine.evaluate(request("studio.replace_script_source", ("ServerScriptService", "Checkpoint"), scope_id="trusted-scope-1"))
    assert result.outcome == "review_required"


@pytest.mark.parametrize("bad", [
    {"scope_id": ""},
    {"project_name": ""},
    {"operation": "workflow.plan"},
    {"operation": []},
    {"target_prefix": ("game",)},
    {"expires_at": datetime(2026, 10, 27)},
])
def test_scope_input_is_strictly_checked(bad):
    now = datetime(2026, 10, 27, 0, 0, tzinfo=timezone.utc)
    candidate = replace(scope(now), **bad)
    with pytest.raises(AutonomyPolicyError):
        AutonomyPolicy(policy_from_config(config()), trusted_scopes=(candidate,))


def test_duplicate_scopes_are_rejected():
    now = datetime(2026, 10, 27, 0, 0, tzinfo=timezone.utc)
    obj = scope(now)
    with pytest.raises(AutonomyPolicyError, match="unique"):
        AutonomyPolicy(policy_from_config(config()), trusted_scopes=(obj, obj))


def test_policy_fingerprint_tracks_config_and_scopes():
    one = AutonomyPolicy(policy_from_config(config(approval=True)))
    two = AutonomyPolicy(policy_from_config(config(approval=False)))
    again = AutonomyPolicy(policy_from_config(config(approval=True)))
    assert one.policy_fingerprint != two.policy_fingerprint
    assert one.policy_fingerprint == again.policy_fingerprint


def test_policy_fingerprint_includes_work_scopes():
    now = datetime(2026, 10, 27, 0, 0, tzinfo=timezone.utc)
    settings = policy_from_config(config())
    a = AutonomyPolicy(settings)
    b = AutonomyPolicy(settings, trusted_scopes=(scope(now),))
    assert a.policy_fingerprint != b.policy_fingerprint


# ============================================================
# Cancellation, retry limits, deadlines and atomic reservations
# ============================================================

def test_run_budget_counts_and_reports_reserved_actions():
    budget = AutonomyRunBudget(policy_from_config(config(autonomy={"max_actions_per_run": 3})))
    view = budget.reserve_actions(2)
    assert view.actions_reserved == 2
    assert view.actions_remaining == 1
    assert budget.reserve_actions().actions_reserved == 3
    with pytest.raises(AutonomyBudgetError, match="action limit"):
        budget.reserve_actions()
    assert budget.snapshot().actions_reserved == 3


@pytest.mark.parametrize("count", [True, False, 0, 11, 1.0, "1", None])
def test_budget_rejects_invalid_reservation_count(count):
    budget = AutonomyRunBudget(policy_from_config(config()))
    with pytest.raises(AutonomyBudgetError):
        budget.reserve_actions(count)


def test_budget_caps_per_step_retry_count():
    budget = AutonomyRunBudget(policy_from_config(config(autonomy={"max_retries_per_step": 2})))
    budget.record_retry("S1")
    snapshot = budget.record_retry("S1")
    assert snapshot.retries == (("S1", 2),)
    with pytest.raises(AutonomyBudgetError, match="Retry limit"):
        budget.record_retry("S1")
    assert budget.record_retry("S2").retries == (("S1", 2), ("S2", 1))


@pytest.mark.parametrize("step", ["", "S0", "s1", "S-1", "S1 ", "INVALID", None, 1])
def test_retry_step_id_must_be_canonical(step):
    budget = AutonomyRunBudget(policy_from_config(config()))
    with pytest.raises(AutonomyBudgetError, match="step ID"):
        budget.record_retry(step)


def test_cancellation_is_irreversible_and_prevents_new_reservations():
    budget = AutonomyRunBudget(policy_from_config(config()))
    budget.reserve_actions()
    budget.cancel()
    assert budget.snapshot().cancelled
    with pytest.raises(AutonomyBudgetError, match="cancelled"):
        budget.reserve_actions()
    with pytest.raises(AutonomyBudgetError, match="cancelled"):
        budget.record_retry("S1")


def test_run_deadline_cannot_be_bypassed_after_time_expiration():
    ticks = [100.0]
    budget = AutonomyRunBudget(policy_from_config(config(autonomy={"max_run_seconds": 5})), clock=lambda: ticks[0])
    ticks[0] += 4.9
    budget.reserve_actions()
    ticks[0] += 0.1
    with pytest.raises(AutonomyBudgetError, match="time budget"):
        budget.reserve_actions()


def test_budget_detects_monotonic_clock_regression():
    ticks = [100.0]
    budget = AutonomyRunBudget(policy_from_config(config()), clock=lambda: ticks[0])
    ticks[0] = 99.0
    with pytest.raises(AutonomyBudgetError, match="time budget"):
        budget.reserve_actions()


def test_budget_cannot_overreserve_in_race():
    budget = AutonomyRunBudget(policy_from_config(config(autonomy={"max_actions_per_run": 10})))

    def reserve_one(_):
        try:
            budget.reserve_actions()
            return True
        except AutonomyBudgetError:
            return False

    with ThreadPoolExecutor(max_workers=12) as pool:
        success = list(pool.map(reserve_one, range(40)))
    assert sum(success) == 10
    assert budget.snapshot().actions_reserved == 10


def test_budget_snapshot_is_immutable():
    budget = AutonomyRunBudget(policy_from_config(config()))
    snap = budget.snapshot()
    with pytest.raises(FrozenInstanceError):
        snap.actions_reserved = 99
