# ============================================================================
# ROBLOXAI | TRUSTED INSPECTION REVIEW WORKFLOWS
# File: server/app/services/inspection_review_workflow.py
# Purpose: Validate supported read/report-review shapes across execution/recovery.
# Notes: A review prerequisite is never a Studio capability or action grant.
# ============================================================================

from app.assistant.planner import DevelopmentPlan


def supported_review_plan(plan: DevelopmentPlan, *, followup_only=False) -> bool:
    """Recognize the existing terminal preset or one scoped follow-up read.

    Keep execution and recovery on exactly the same explicit ordered chain.
    Unsupported model kinds or extra branches cannot acquire review semantics.
    """
    shapes = (('inspect', 'inspect', 'review', 'inspect'),)
    if not followup_only:
        shapes += (('inspect', 'inspect', 'review'),)
    return (isinstance(plan, DevelopmentPlan) and not plan.open_questions
            and tuple(step.kind for step in plan.steps) in shapes
            and all(step.id == f'S{index}' and step.depends_on == (() if index == 1 else (f'S{index-1}',))
                    for index, step in enumerate(plan.steps, 1)))
