# ============================================================================
# ROBLOXAI | DURABLE INSPECTION STOP CHECKS
# File: server/app/services/inspection_job_control.py
# Purpose: Observe persisted operator stops at existing bounded run boundaries.
# ============================================================================

from typing import Callable

from app.services.autonomy_policy import AutonomyRunBudget, PolicySettings


class InspectionJobBudget(AutonomyRunBudget):
    """Latch an external stop without claiming in-flight transports are aborted."""

    def __init__(self, settings: PolicySettings, *, cancel_check: Callable[[], bool] | None = None):
        if cancel_check is not None and not callable(cancel_check):
            raise TypeError('cancel_check must be callable')
        super().__init__(settings)
        self._cancel_check = cancel_check
        self._durable_cancel_check = None
        self._durable_stop_observed = False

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
        return super()._check_live()
