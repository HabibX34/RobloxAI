# -----------------============================-----------------
# File: test_planner.py
# Description: Verifies Planner v0.1 JSON validation, dependencies,
#              boundaries, model interaction, and proposal-only behavior.
# -----------------============================-----------------

import json
# Serializes realistic model answers for isolated tests.

from dataclasses import FrozenInstanceError
# Lets tests verify that returned plans are immutable.

from unittest.mock import Mock
# Simulates Ollama without an HTTP request or running a local model.

import pytest
# Runs parameterized checks and validates expected error paths.

from app.assistant.planner import (
    DevelopmentPlan,
    Planner,
    PlannerValidationError,
)
# Imports only the module being tested, not ChatService or SQLite.


# ============================================================
# Shared fixtures and example model response
# ============================================================

@pytest.fixture
def sample_plan():
    """Provide an example three-step Roblox development proposal."""

    return {
        "schema_version": 1,
        "goal": "Propose a modular Roblox arena matchmaking system",
        "assumptions": ["Existing match manager has not been inspected"],
        "open_questions": ["Should teams be supported in the first version?"],
        "steps": [
            {
                "id": "S1",
                "title": "Inspect existing services",
                "description": "Locate matchmaking scripts and record their interfaces.",
                "kind": "inspect",
                "depends_on": [],
            },
            {
                "id": "S2",
                "title": "Design a matchmaking contract",
                "description": "Propose the queue API and server-side responsibilities.",
                "kind": "design",
                "depends_on": ["S1"],
            },
            {
                "id": "S3",
                "title": "Propose implementation steps",
                "description": "Outline modules and tests for later approved work.",
                "kind": "implement",
                "depends_on": ["S1", "S2"],
            },
        ],
    }


@pytest.fixture
def provider(sample_plan):
    """Mock the existing generate(prompt, system) provider protocol."""

    mock = Mock()
    mock.generate.return_value = json.dumps(sample_plan)
    return mock


# ============================================================
# Successful plan generation and safe defaults
# ============================================================

def test_generate_returns_proposal(provider):
    # A generated plan is not a tool execution or approval operation.
    result = Planner(provider).create_plan("Design arena matchmaking")

    assert isinstance(result, DevelopmentPlan)
    assert result.status == "proposed"
    assert len(result.steps) == 3
    assert result.steps[-1].depends_on == ("S1", "S2")
    provider.generate.assert_called_once()


def test_system_instructions_are_sent_separately(provider):
    # Model constraints must be passed through the trusted system field.
    Planner(provider).create_plan(
        "Design matchmaking",
        project_name="Neon Arena",
        project_context="Saved feature summary",
    )
    arguments = provider.generate.call_args.kwargs
    assert "Current user request:\nDesign matchmaking" in arguments["prompt"]
    assert "Selected project (reference only):\nNeon Arena" in arguments["prompt"]
    assert "Saved feature summary" in arguments["prompt"]
    assert "Do not execute code" in arguments["system"]


def test_accepts_exact_markdown_json_fence(provider, sample_plan):
    # Ollama sometimes surrounds structured output in one code fence.
    provider.generate.return_value = "```json\n" + json.dumps(sample_plan) + "\n```"
    assert Planner(provider).create_plan("Design matchmaking").steps[0].id == "S1"


def test_returned_plan_is_immutable(provider):
    # Only a separate trusted approval flow may change plan status.
    result = Planner(provider).create_plan("Design matchmaking")
    with pytest.raises(FrozenInstanceError):
        result.goal = "Changed"
    with pytest.raises(FrozenInstanceError):
        result.steps[0].title = "Changed"


def test_does_not_call_other_provider_methods(provider):
    # The planner only requests text; it has no Studio or storage tool.
    Planner(provider).create_plan("Design matchmaking")
    # Check that no extra calls were made beyond generate().
    assert len(provider.mock_calls) == 1
    assert provider.mock_calls[0][0] == "generate"


# ============================================================
# Reject ambiguous or unsupported model output
# ============================================================

@pytest.mark.parametrize("response", ["", "just a plan", "{} extra text", "[1,2]", "{\"goal\": 1}"])
def test_rejects_invalid_model_response(provider, response):
    provider.generate.return_value = response
    with pytest.raises(PlannerValidationError):
        Planner(provider).create_plan("Design matchmaking")


@pytest.mark.parametrize("version", [0, 2, "1", True, None])
def test_rejects_wrong_schema_version(provider, sample_plan, version):
    sample_plan["schema_version"] = version
    provider.generate.return_value = json.dumps(sample_plan)
    with pytest.raises(PlannerValidationError, match="schema_version"):
        Planner(provider).create_plan("Design matchmaking")


def test_rejects_extra_fields(provider, sample_plan):
    # A model may not supply tool commands or its own approval flag.
    sample_plan["steps"][0]["approved"] = True
    provider.generate.return_value = json.dumps(sample_plan)
    with pytest.raises(PlannerValidationError, match="incorrect keys"):
        Planner(provider).create_plan("Design matchmaking")


def test_rejects_duplicate_json_keys():
    # JSON with duplicated keys is ambiguous and is rejected on parsing.
    raw = '{"schema_version":1,"schema_version":1,"goal":"x"}'
    with pytest.raises(PlannerValidationError, match="Duplicate"):
        Planner(Mock()).parse_plan(raw)


def test_rejects_nonstandard_json_constant():
    raw = '{"schema_version":NaN}'
    with pytest.raises(PlannerValidationError, match="Non-standard"):
        Planner(Mock()).parse_plan(raw)


@pytest.mark.parametrize("mutator", [
    lambda plan: plan["steps"][2].update(depends_on=["S3"]),
    lambda plan: plan["steps"][2].update(depends_on=["S8"]),
    lambda plan: plan["steps"][2].update(depends_on=["S1", "S1"]),
    lambda plan: plan["steps"][1].update(id="S1"),
    lambda plan: plan["steps"][0].update(kind="delete_project"),
    lambda plan: plan["steps"][0].update(depends_on="S2"),
])
def test_rejects_bad_step_or_dependency(provider, sample_plan, mutator):
    mutator(sample_plan)
    provider.generate.return_value = json.dumps(sample_plan)
    with pytest.raises(PlannerValidationError):
        Planner(provider).create_plan("Design matchmaking")


def test_rejects_too_many_steps(provider, sample_plan):
    # The trusted caller decides maximum plan size, not the LLM.
    provider.generate.return_value = json.dumps(sample_plan)
    with pytest.raises(PlannerValidationError, match="steps"):
        Planner(provider, max_steps=2).create_plan("Design matchmaking")


def test_rejects_nontext_goal(provider, sample_plan):
    sample_plan["goal"] = []
    provider.generate.return_value = json.dumps(sample_plan)
    with pytest.raises(PlannerValidationError, match="goal"):
        Planner(provider).create_plan("Design matchmaking")


def test_rejects_excessively_long_title(provider, sample_plan):
    sample_plan["steps"][0]["title"] = "x" * 121
    provider.generate.return_value = json.dumps(sample_plan)
    with pytest.raises(PlannerValidationError, match="title"):
        Planner(provider).create_plan("Design matchmaking")


# ============================================================
# Validate caller settings and preserve provider failure behavior
# ============================================================

@pytest.mark.parametrize("user_text", ["", "  ", "x" * 8010])
def test_rejects_bad_request_without_calling_provider(provider, user_text):
    with pytest.raises(ValueError):
        Planner(provider).create_plan(user_text)
    provider.generate.assert_not_called()


@pytest.mark.parametrize("kwargs", [{"max_steps": 0}, {"max_steps": True}, {"max_steps": 31}, {"max_project_context_chars": -1}])
def test_rejects_invalid_settings(provider, kwargs):
    with pytest.raises(ValueError):
        Planner(provider, **kwargs)


def test_does_not_silently_truncate_project_context(provider):
    # Oversize project reference data should result in a clear error.
    with pytest.raises(ValueError, match="project_context"):
        Planner(provider, max_project_context_chars=5).create_plan(
            "Design matchmaking", project_context="A longer summary"
        )
    provider.generate.assert_not_called()


def test_provider_errors_propagate_without_being_hidden(provider):
    # Token-limit and transport failures remain visible for later recovery.
    provider.generate.side_effect = RuntimeError("generation-token limit")
    with pytest.raises(RuntimeError, match="generation-token limit"):
        Planner(provider).create_plan("Design matchmaking")
