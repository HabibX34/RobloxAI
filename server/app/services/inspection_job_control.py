# ============================================================================
# ROBLOXAI | DURABLE INSPECTION STOP CHECKS
# File: server/app/services/inspection_job_control.py
# Purpose: Observe persisted operator stops at existing bounded run boundaries.
# ============================================================================

from typing import Callable

from app.services.autonomy_policy import AutonomyRunBudget, PolicySettings
from app.services.job_runtime import DurableJobRuntime


class InspectionJobBudget(AutonomyRunBudget):
    """Latch an external stop without claiming in-flight transports are aborted."""

    def __init__(self, settings: PolicySettings, *, cancel_check: Callable[[], bool] | None = None):
        if cancel_check is not None and not callable(cancel_check):
            raise TypeError('cancel_check must be callable')
        super().__init__(settings)
        self._cancel_check = cancel_check
        self._durable_cancel_check = None
        self._durable_stop_observed = False
        self._runtime = None

    def bind_runtime(self, runtime: DurableJobRuntime) -> None:
        """Keep per-attempt receipts while adding stricter cumulative limits."""
        if self._runtime is not None or not isinstance(runtime, DurableJobRuntime):
            raise ValueError('Bind one trusted runtime per attempt')
        self._runtime = runtime

    def remaining_seconds(self) -> float:
        remaining = super().remaining_seconds()
        return min(remaining, self._runtime.remaining_seconds()) if self._runtime else remaining

    def reserve_actions(self, count: int = 1):
        if self._runtime is None:
            return super().reserve_actions(count)
        with self._lock:
            self._check_live()
            if (type(count) is not int or not 1 <= count <= self.settings.max_actions_per_response
                    or self._used + count > self.settings.max_actions_per_run):
                from app.services.autonomy_policy import AutonomyBudgetError
                raise AutonomyBudgetError('Run action limit exceeded')
            self._runtime.reserve_actions(count)
            self._used += count
            return self.snapshot()

    def record_retry(self, step_id: str):
        if self._runtime is None:
            return super().record_retry(step_id)
        import re
        from app.services.autonomy_policy import AutonomyBudgetError
        with self._lock:
            self._check_live()
            if (type(step_id) is not str or not re.fullmatch(r'S[1-9][0-9]{0,3}', step_id)
                    or self._retries.get(step_id, 0) >= self.settings.max_retries_per_step):
                raise AutonomyBudgetError('Retry limit exceeded for step')
            self._runtime.record_retry(step_id)
            self._retries[step_id] = self._retries.get(step_id, 0) + 1
            return self.snapshot()

    @property
    def durable_stop_observed(self) -> bool:
        return self._durable_stop_observed

    def bind_durable_stop(self, check: Callable[[], bool]) -> None:
        if not callable(check):
            raise TypeError('Durable stop check must be callable')
        self._durable_cancel_check = check

    def _check_live(self) -> float:
        if self._cancelled:
            return super()._check_live()
        for check, durable in ((self._cancel_check, False), (self._durable_cancel_check, True)):
            if check is None:
                continue
            requested = check()
            if type(requested) is not bool:
                raise ValueError('Stop checks must return bool')
            if requested:
                if durable:
                    self._durable_stop_observed = True
                self.cancel()
        elapsed = super()._check_live()
        if self._runtime is not None:
            self._runtime.remaining_seconds()
        return elapsed
