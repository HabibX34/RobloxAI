
# -----------------============================-----------------
# ROBLOXAI | CONTEXT MANAGER TESTS
# File: server/tests/test_context_manager.py
# Version: 0.1.0
# Description: Tests context selection, token budgeting,
#              history ordering, omission, and input validation.
# -----------------============================-----------------

# pytest provides utilities for writing tests and checking
# that particular operations raise expected exceptions.
import pytest

# ContextManager assembles bounded prompts for the LLM.
#
# ContextBudgetError is raised when required context cannot fit
# inside the estimated input-token budget.
from app.assistant.context_manager import ContextBudgetError, ContextManager


# ---------------------------------------------------------------------------
# Test 1: Mandatory user request and separate system prompt
# ---------------------------------------------------------------------------

def test_preserves_current_request_and_separate_system_budget():
    # Create a manager using its default configuration:
    # context_window=8192
    # max_output_tokens=4096
    # safety_margin=384
    # chars_per_token=3
    manager = ContextManager()

    # Build a prompt using a system instruction and a user request.
    result = manager.build(system_prompt="Follow safety rules", message="Make a new arena")

    # The current user request must appear in the generated prompt.
    assert "Current user request:\nMake a new arena" in result.prompt

    # The system prompt must NOT be duplicated in result.prompt.
    #
    # ContextManager counts it for budgeting, but OllamaProvider
    # receives it separately through the system argument.
    assert "Follow safety rules" not in result.prompt

    # Estimated input usage plus reserved output and safety capacity
    # must not exceed the configured context window.
    assert result.estimated_total_tokens <= manager.context_window


# ---------------------------------------------------------------------------
# Test 2: Project name and persistent project memory
# ---------------------------------------------------------------------------

def test_includes_project_and_memory():
    # Build a prompt containing an active project and its saved summary.
    result = ContextManager().build(
        system_prompt="Roblox assistant",
        message="What's next?",
        project_name="Neon Arena",
        project_memory="Confirmed: team mode",
    )

    # The selected project's name must appear in the prompt.
    assert "Neon Arena" in result.prompt

    # The saved project summary must also appear.
    assert "Confirmed: team mode" in result.prompt

    # Every provided optional section should fit under default settings.
    # Therefore, nothing should be omitted.
    assert result.omitted_sections == ()


# ---------------------------------------------------------------------------
# Test 3: Conversation history is rendered chronologically
# ---------------------------------------------------------------------------

def test_recent_history_is_chronological():
    # Supply three messages in chronological order.
    result = ContextManager().build(
        system_prompt="Roblox assistant",
        message="Continue",
        history=[
            {"role": "user", "content": "First question"},
            {"role": "assistant", "content": "First answer"},
            {"role": "user", "content": "Second question"},
        ],
    )

    # The first question must appear before the first answer.
    assert result.prompt.index("First question") < result.prompt.index("First answer")

    # The first answer must appear before the second question.
    assert result.prompt.index("First answer") < result.prompt.index("Second question")


# ---------------------------------------------------------------------------
# Test 4: Large optional script context is omitted
# ---------------------------------------------------------------------------

def test_omits_large_optional_context_without_truncating_request():
    # Configure a relatively small context window to force omission.
    #
    # Input budget:
    # 1200 - 500 - 100 = 600 estimated tokens.
    manager = ContextManager(context_window=1200, max_output_tokens=500, safety_margin=100)

    # Supply a normal user request and an oversized script.
    result = manager.build(
        system_prompt="Roblox assistant",
        message="Fix the map spawning issue",
        script_context="x" * 10000,
    )

    # The script should be reported as omitted because it cannot fit.
    assert "scripts" in result.omitted_sections

    # The current user request must remain intact.
    assert "Fix the map spawning issue" in result.prompt

    # The oversized script must not be included in the prompt.
    assert "x" * 10000 not in result.prompt


# ---------------------------------------------------------------------------
# Test 5: Prefer newest conversation history
# ---------------------------------------------------------------------------

def test_drops_old_history_first_and_keeps_newest():
    # Available input budget:
    # 700 - 300 - 100 = 300 estimated tokens.
    manager = ContextManager(context_window=700, max_output_tokens=300, safety_margin=100)

    # Provide one extremely large old message and one short new message.
    result = manager.build(
        system_prompt="Roblox assistant",
        message="Continue",
        history=[
            {"role": "user", "content": "old-" + "a" * 1200},
            {"role": "assistant", "content": "new reply"},
        ],
    )

    # The newest message should fit and remain available.
    assert "new reply" in result.prompt

    # The oversized older message should not appear.
    assert "old-" not in result.prompt

    # The manager must report that older history was omitted.
    assert "older_history" in result.omitted_sections


# ---------------------------------------------------------------------------
# Test 6: Reject required content that exceeds the input budget
# ---------------------------------------------------------------------------

def test_rejects_overlarge_required_content():
    # Create a manager with only 300 estimated input tokens.
    manager = ContextManager(context_window=700, max_output_tokens=300, safety_margin=100)

    # The system prompt and current request are mandatory.
    #
    # If they cannot fit, ContextManager must raise ContextBudgetError
    # rather than silently truncating the request.
    with pytest.raises(ContextBudgetError):
        manager.build(system_prompt="Rules", message="z" * 3000)


# ---------------------------------------------------------------------------
# Test 7: Reject invalid context-manager configuration
# ---------------------------------------------------------------------------

def test_rejects_invalid_configuration():
    # Reserving the entire context window for output leaves
    # no room for input and must be rejected.
    with pytest.raises(ValueError):
        ContextManager(context_window=1000, max_output_tokens=1000)

    # A negative safety margin is invalid.
    with pytest.raises(ValueError):
        ContextManager(safety_margin=-1)


# ---------------------------------------------------------------------------
# Test 8: Reject unsupported history roles
# ---------------------------------------------------------------------------

def test_rejects_invalid_history():
    # The current ContextManager supports only "user" and "assistant"
    # roles inside its history collection.
    #
    # A "tool" role is therefore invalid and must raise ValueError.
    with pytest.raises(ValueError):
        ContextManager().build(
            system_prompt="Rules", message="Hello", history=[{"role": "tool", "content": "x"}]
        )


# ---------------------------------------------------------------------------
# Test 9: Empty optional sections are ignored
# ---------------------------------------------------------------------------

def test_optional_empty_sections_are_not_reported_as_omitted():
    # Provide empty optional context values.
    #
    # Empty strings and whitespace-only values do not consume
    # prompt capacity and should not be treated as budget omissions.
    result = ContextManager().build(
        system_prompt="Rules", message="Hello", project_memory="  ", script_context=""
    )

    # No optional section was rejected because of budget limits.
    assert result.omitted_sections == ()
