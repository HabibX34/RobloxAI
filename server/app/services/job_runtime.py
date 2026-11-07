# ============================================================================
# ROBLOXAI | SHARED DURABLE JOB RUNTIME
# File: server/app/services/job_runtime.py
# Purpose: Bound cumulative work independently of inspection plans or providers.
# ============================================================================

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Protocol

from app.services.autonomy_policy import AutonomyBudgetError


class JobRuntimeBudgetError(AutonomyBudgetError):
    """A stable source-free reason for refusing additional job work."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class JobRuntimeLimits:
    """Trusted limits, never permissions or exact provider token measurements.

    Input is counted in Unicode characters across prompt and system strings.
    Output is reserved before dispatch and never refunded after a failed call.
    The wall deadline includes pauses and time between owned attempts.
    """

    actions: int = 40
    model_calls: int = 32
    output_tokens: int = 8192
    input_characters: int = 262144
    retries_per_step: int = 2
    seconds: int = 900

    def __post_init__(self):
        bounds = {'actions': (1, 500), 'model_calls': (1, 64),
                  'output_tokens': (1, 65536), 'input_characters': (1, 4194304),
                  'retries_per_step': (0, 20), 'seconds': (1, 86400)}
        for key, (low, high) in bounds.items():
            value = getattr(self, key)
            if type(value) is not int or not low <= value <= high:
                raise ValueError(f'Invalid cumulative job limit: {key}')


class JobRuntimeBackend(Protocol):
    """Storage adapter seam for future executors; it grants no capability."""

    def runtime_begin(self, attempt_id: str, limits: dict) -> dict: ...
    def runtime_update(self, attempt_id: str, kind: str, **values) -> dict: ...


class DurableJobRuntime:
    """Bind one owned attempt to an atomic, cumulative reservation ledger."""

    def __init__(self, backend: JobRuntimeBackend, attempt_id: str, limits: JobRuntimeLimits):
        if not isinstance(limits, JobRuntimeLimits):
            raise TypeError('limits must be JobRuntimeLimits')
        self.backend, self.attempt_id = backend, attempt_id
        self._snapshot = backend.runtime_begin(attempt_id, asdict(limits))

    def _update(self, kind: str, **values) -> dict:
        self._snapshot = self.backend.runtime_update(self.attempt_id, kind, **values)
        return self.snapshot()

    def remaining_seconds(self) -> float:
        return self._update('check')['remaining_seconds']

    def reserve_actions(self, count: int) -> dict:
        return self._update('actions', count=count)

    def reserve_model(self, prompt: str, system: str | None, output_tokens: int) -> dict:
        if type(prompt) is not str or system is not None and type(system) is not str:
            raise ValueError('Model input must be text')
        # Only the count is handed to storage. Prompt/source contents are not.
        return self._update('model', count=len(prompt) + len(system or ''), output_tokens=output_tokens)

    def record_retry(self, step_id: str) -> dict:
        return self._update('retry', step_id=step_id)

    def transition(self, phase: str) -> dict:
        return self._update('phase', phase=phase)

    def snapshot(self) -> dict:
        # Return a detached value; caller edits cannot change stored limits.
        import copy
        return copy.deepcopy(self._snapshot)
