# -----------------============================-----------------
# ROBLOXAI | REFERENCE DATA REDACTION
# File: source_redaction.py
# Description: Remove recognized credential forms before retrieval
#              excerpts or newly generated summaries retain them.
# -----------------============================-----------------

from dataclasses import dataclass
import re


@dataclass(frozen=True)
class RedactedText:
    text: str
    redactions: int


# These deterministic patterns are a conservative filter, not a claim to
# recognize every possible secret. Explicit file selection stays necessary.
_PRIVATE_KEY = re.compile(r"-----BEGIN (?:[A-Z ]+ )?PRIVATE KEY-----.*?-----END (?:[A-Z ]+ )?PRIVATE KEY-----", re.DOTALL)
_ASSIGNMENT = re.compile(
    r"(?im)(\b(?:api[_-]?key|secret(?:[_-]?(?:key|token))?|access[_-]?token|refresh[_-]?token|"
    r"pairing[_-]?token|session[_-]?token|password|passwd|authorization|cookie|"
    r"X-RobloxAI-(?:Token|Session))[\"']?\s*[:=]\s*)[^\r\n]+"
)
_SPOKEN = re.compile(r"(?i)(\b(?:password|api key|access token)\s+is\s+)\S+")
_BEARER = re.compile(r"(?i)(\bBearer\s+)[A-Za-z0-9._~+/-]{16,}={0,2}")
_TOKEN = re.compile(r"\b(?:sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{16,}|github_pat_[A-Za-z0-9_]{16,}|AKIA[A-Z0-9]{16})\b")


def redact_reference(text: str) -> RedactedText:
    """Preserve line numbering while removing common credential values."""
    if not isinstance(text, str):
        raise ValueError("Reference content must be text.")
    count = 0

    def private_key(match):
        nonlocal count
        count += 1
        return "[REDACTED PRIVATE KEY]" + "\n" * match.group().count("\n")

    value = _PRIVATE_KEY.sub(private_key, text)
    for pattern in (_ASSIGNMENT, _SPOKEN, _BEARER, _TOKEN):
        def replace(match):
            nonlocal count
            count += 1
            return (match.group(1) if match.lastindex else "") + "[REDACTED]"
        value = pattern.sub(replace, value)
    return RedactedText(value, count)
