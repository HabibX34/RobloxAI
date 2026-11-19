# ============================================================================
# ROBLOXAI | INTERRUPTIBLE OPERATOR REVIEW INBOX
# File: server/app/services/workflow_review_inbox.py
# Purpose: Keep UI input outside the bounded execution thread.
# Security: Model output cannot submit a decision; closed requests reject input.
# ============================================================================
from copy import deepcopy
from threading import Condition
import time


class WorkflowReviewInbox:
    """A trusted local UI seam, not a provider callback or saved grant store."""
    def __init__(self):
        self._condition = Condition()
        self._pending, self._answers = {}, {}

    def pending(self):
        with self._condition:
            return deepcopy(tuple(self._pending.values()))

    def submit(self, request_id, confirmation, *, answers=None):
        if type(confirmation) is not str or not 1 <= len(confirmation) <= 500:
            raise ValueError('Exact operator confirmation required')
        with self._condition:
            if request_id not in self._pending or request_id in self._answers:
                raise ValueError('Review is no longer awaiting input')
            self._answers[request_id] = (confirmation, deepcopy(answers))
            self._condition.notify_all()

    def wait(self, prompt, *, check_live, seconds=120):
        request_id = prompt['request_id']
        with self._condition:
            if request_id in self._pending or len(self._pending) >= 32:
                raise ValueError('Review inbox limit')
            self._pending[request_id] = deepcopy(prompt)
        deadline = time.monotonic() + seconds
        try:
            while True:
                check_live()
                if time.monotonic() >= deadline:
                    return None
                with self._condition:
                    if request_id in self._answers:
                        return self._answers.pop(request_id)
                    self._condition.wait(min(.1, max(0, deadline - time.monotonic())))
        finally:
            with self._condition:
                self._pending.pop(request_id, None)
                self._answers.pop(request_id, None)
