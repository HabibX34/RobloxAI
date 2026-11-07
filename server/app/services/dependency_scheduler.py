# ============================================================================
# ROBLOXAI | DEPENDENCY SCHEDULER
# File: server/app/services/dependency_scheduler.py
# Purpose: Select bounded ready work using current external evidence.
# Notes: Scheduling state neither executes an operation nor grants permission.
# ============================================================================

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Callable

from app.assistant.planner import DevelopmentPlan, SUPPORTED_KINDS


class ScheduleError(RuntimeError):
    """A stable stop reason, independent of model/provider error text."""

    def __init__(self, reason: str, step_id: str | None = None):
        super().__init__(reason)
        self.reason, self.step_id = reason, step_id


@dataclass(frozen=True)
class ScheduledStep:
    id: str
    kind: str
    depends_on: tuple[str, ...]


def checked_steps(rows) -> tuple[ScheduledStep, ...]:
    """Validate the same bounded, ordered DAG shape used by current plans."""
    if type(rows) is not tuple or not 1 <= len(rows) <= 30:
        raise ValueError('A schedule needs one to thirty steps')
    seen = set()
    for index, step in enumerate(rows, 1):
        if (type(step) is not ScheduledStep or step.id != f'S{index}'
                or type(step.kind) is not str or step.kind not in SUPPORTED_KINDS
                or type(step.depends_on) is not tuple
                or any(type(dep) is not str or dep not in seen for dep in step.depends_on)
                or len(set(step.depends_on)) != len(step.depends_on)):
            raise ValueError('Invalid schedule dependency graph')
        seen.add(step.id)
    return rows


def is_digest(value) -> bool:
    return type(value) is str and re.fullmatch(r'[0-9a-f]{64}', value) is not None


class DependencyScheduler:
    """Serial selection with an explicit external evidence adapter.

    The generic graph understands every planner kind. A concrete executor
    supplies its own supported subset and verifier; no handler is discovered
    from model text. The inspection adapter currently supports inspect only.
    A new scheduler always starts empty, including after process recovery.
    """

    def __init__(self, plan: DevelopmentPlan, *, supported_kinds: frozenset[str],
                 evidence: Callable[[str], str | None]):
        if not isinstance(plan, DevelopmentPlan):
            raise TypeError('Expected a validated development plan')
        if (type(supported_kinds) is not frozenset or not supported_kinds
                or any(type(kind) is not str or kind not in SUPPORTED_KINDS for kind in supported_kinds)):
            raise ValueError('Expected an explicit supported-kind set')
        if not callable(evidence):
            raise TypeError('A trusted evidence adapter is required')
        self.steps = checked_steps(tuple(ScheduledStep(s.id, s.kind, s.depends_on) for s in plan.steps))
        self._supported = supported_kinds
        self._evidence = evidence
        self._verified: dict[str, str] = {}
        self._active: str | None = None
        self._questions = bool(plan.open_questions)

    def _check_current(self):
        for step_id, digest in self._verified.items():
            if self._evidence(step_id) != digest:
                raise ScheduleError('evidence_changed', step_id)

    def ready_steps(self) -> tuple[str, ...]:
        self._check_current()
        if self._questions or self._active is not None:
            return ()
        return tuple(step.id for step in self.steps if step.id not in self._verified
                     and step.kind in self._supported
                     and all(dep in self._verified for dep in step.depends_on))

    def next_step(self) -> ScheduledStep | None:
        self._check_current()
        if self._questions:
            raise ScheduleError('open_questions')
        if self._active is not None:
            raise ScheduleError('step_in_progress', self._active)
        # Stable plan order preserves current CLI behavior. Independent ready
        # branches are visible, but an unsupported earlier step is not skipped.
        step = next((step for step in self.steps if step.id not in self._verified), None)
        if step is not None:
            if step.kind not in self._supported:
                raise ScheduleError('unsupported_step', step.id)
            if step.id not in self.ready_steps():
                raise ScheduleError('prerequisite_incomplete', step.id)
        return step

    def start(self, step_id: str):
        step = self.next_step()
        if step is None or step.id != step_id:
            raise ScheduleError('step_not_ready', step_id)
        self._active = step_id

    def verify(self, step_id: str) -> str:
        self._check_current()
        if self._active != step_id:
            raise ScheduleError('step_not_running', step_id)
        digest = self._evidence(step_id)
        if not is_digest(digest):
            raise ScheduleError('step_evidence_unavailable', step_id)
        self._verified[step_id] = digest
        self._active = None
        return digest

    def definition(self, plan_fingerprint: str) -> dict:
        if not is_digest(plan_fingerprint):
            raise ValueError('Invalid plan fingerprint')
        return {'schema': 1, 'plan_fingerprint': plan_fingerprint,
                'steps': [{'id': s.id, 'kind': s.kind, 'depends_on': list(s.depends_on)} for s in self.steps]}

    def snapshot(self) -> dict:
        return {'steps': [{'id': s.id, 'kind': s.kind, 'depends_on': list(s.depends_on),
                          'state': 'running' if s.id == self._active else
                                   ('verified' if self._evidence(s.id) == self._verified[s.id] else 'stale')
                                   if s.id in self._verified else 'pending'} for s in self.steps],
                'can_authorize_execution': False}
