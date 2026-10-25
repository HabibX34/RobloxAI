# -----------------============================-----------------
# File: test_orchestrator_planner_integration.py
# Description: Tests real Planner and ContextManager integration with
#              Orchestrator using only fake in-process model responses.
# -----------------============================-----------------

import json
# Builds complete, valid model JSON responses for deterministic tests.

import pytest
# Supports expected-exception assertions.

from app.assistant.context_manager import ContextBudgetError, ContextManager
# Assembles bounded prompt context for the existing Planner.

from app.assistant.orchestrator import Orchestrator
# Coordinates the validated plan and produces a review-only snapshot.

from app.assistant.planner import Planner, PlannerValidationError
# Parses and validates untrusted model JSON before orchestration.


# ============================================================
# Fake local model and valid response fixture
# ============================================================

class FakeProvider:
    """Return predetermined model text without any network requests."""

    def __init__(self, text: str):
        # Capture calls for asserting that review does not regenerate.
        self.text = text
        self.calls = []

    def generate(self, prompt: str, system: str | None = None) -> str:
        """Capture the prompt and reply with the configured fake JSON."""
        self.calls.append((prompt, system))
        return self.text


def valid_json_response() -> str:
    """Produce one complete proposal matching the Planner v0.2 schema."""

    # Schema fields and step kinds match the actual production Planner.
    return json.dumps({
        "schema_version": 1,
        "goal": "Plan checkpoint system",
        "assumptions": ["Checkpoint scripts are not yet verified"],
        "open_questions": ["Per-player or global checkpoints?"],
        "steps": [
            {
                "id": "S1",
                "title": "Inspect project",
                "description": "Check existing scripts",
                "kind": "inspect",
                "depends_on": [],
            },
            {
                "id": "S2",
                "title": "Design checkpoint system",
                "description": "Draft components for review",
                "kind": "design",
                "depends_on": ["S1"],
            },
        ],
    })


def make_integrated_orchestrator(model_text: str | None = None):
    """Create the real integration without Ollama, CLI, or databases."""

    provider = FakeProvider(model_text if model_text is not None else valid_json_response())
    manager = ContextManager(context_window=8192, max_output_tokens=4096)
    planner = Planner(provider, context_manager=manager, max_steps=5)
    return Orchestrator(planner), planner, provider


# ============================================================
# End-to-end read-only planning tests
# ============================================================

def test_real_planner_context_orchestrator_pipeline():
    """Generate validated steps using the production pipeline."""
    orchestrator, planner, provider = make_integrated_orchestrator()
    proposal = orchestrator.propose(
        "Plan modular checkpoints",
        project_name="Neon Arena",
        project_memory="Neon visuals are a design requirement.",
        history=[{"role": "user", "content": "Prefer modular Luau code"}],
    )
    review = orchestrator.review(proposal.proposal_id)

    # All current context sources reach the model as reference data.
    prompt, system = provider.calls[0]
    assert "Current user request:\nPlan modular checkpoints" in prompt
    assert "Active project:\nNeon Arena" in prompt
    assert "Neon visuals are a design requirement." in prompt
    assert "Prefer modular Luau code" in prompt
    assert "planning component" in system

    # Planner validates the JSON and orchestrator keeps it proposed.
    assert proposal.plan.steps[1].depends_on == ("S1",)
    assert proposal.status == "proposed"
    assert review.requires_approval
    assert all(not step.can_execute for step in review.steps)
    assert planner.last_context_result is not None
    assert len(provider.calls) == 1


def test_invalid_generated_json_is_never_stored():
    """Partial output fails at Planner before the orchestrator stores it."""
    orchestrator, _, _ = make_integrated_orchestrator('{"schema_version": 1')
    with pytest.raises(PlannerValidationError):
        orchestrator.propose("Plan modular checkpoints")
    assert orchestrator.list_proposals() == ()


def test_model_produced_approval_field_is_rejected():
    """An untrusted model cannot smuggle a status=approved instruction."""
    payload = json.loads(valid_json_response())
    payload["status"] = "approved"
    orchestrator, _, _ = make_integrated_orchestrator(json.dumps(payload))
    with pytest.raises(PlannerValidationError):
        orchestrator.propose("Plan modular checkpoints")
    assert orchestrator.list_proposals() == ()


def test_oversized_request_never_reaches_model():
    """A mandatory request larger than configured bounds is rejected."""
    orchestrator, _, provider = make_integrated_orchestrator()
    with pytest.raises((ValueError, ContextBudgetError)):
        orchestrator.propose("Plan " + "many objects " * 1000)
    assert provider.calls == []
    assert orchestrator.list_proposals() == ()


def test_review_and_discard_do_not_make_model_requests():
    """Only propose() calls the model; local operations remain offline."""
    orchestrator, _, provider = make_integrated_orchestrator()
    proposal = orchestrator.propose("Plan modular checkpoints")
    orchestrator.review(proposal.proposal_id)
    orchestrator.get_proposal(proposal.proposal_id)
    orchestrator.list_proposals()
    orchestrator.discard_proposal(proposal.proposal_id)
    assert len(provider.calls) == 1
