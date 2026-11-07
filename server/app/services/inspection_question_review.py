# ============================================================================
# ROBLOXAI | OPERATOR QUESTION ANSWER INPUT
# File: server/app/services/inspection_question_review.py
# Purpose: Read bounded explicit answers without interpreting them as authority.
# ============================================================================

import json
from pathlib import Path

from app.storage.inspection_checkpoint_store import InspectionCheckpointError


def read_operator_answers(path: str) -> dict[str, str]:
    """Read exactly a Q-number to bounded text mapping from a local JSON file."""
    def unique_pairs(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Duplicate question ID.')
            result[key] = value
        return result

    try:
        with Path(path).open('rb') as stream:
            raw = stream.read(16385)
        if len(raw) > 16384:
            raise ValueError('Answer file exceeds its bound.')
        answers = json.loads(raw.decode('utf-8-sig'), object_pairs_hook=unique_pairs)
        if (type(answers) is not dict or not 1 <= len(answers) <= 12
                or any(key not in {f'Q{i}' for i in range(1, 13)} for key in answers)
                or any(type(value) is not str or not 1 <= len(value.strip()) <= 500 for value in answers.values())):
            raise ValueError('Invalid answer mapping.')
        return answers
    except (OSError, UnicodeError, ValueError, RecursionError) as exc:
        raise InspectionCheckpointError('Provide a bounded JSON object mapping saved question IDs to answers.') from exc
