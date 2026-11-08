# ============================================================================
# ROBLOXAI | FIXED OLLAMA HTTP WORKER
# File: server/app/llm/ollama_worker.py
# Purpose: Run one existing provider call using only private parent pipes.
# Notes: No shell, arbitrary module dispatch, persistence or tool execution.
# ============================================================================

import json
import sys

from app.llm.ollama_provider import OllamaProvider, OllamaProviderError, OllamaFailureCode


LIMIT = 8 * 1024 * 1024


def main():
    provider = None
    try:
        raw = sys.stdin.buffer.read(LIMIT + 1)
        if len(raw) > LIMIT:
            raise ValueError('Input too large')
        data = json.loads(raw)
        if type(data) is not dict or set(data) != {'configuration', 'prompt', 'system'}:
            raise ValueError('Invalid input envelope')
        provider = OllamaProvider(**data['configuration'])
        response = provider.generate(data['prompt'], system=data['system'])
        output = json.dumps({'response': response}, ensure_ascii=True).encode('ascii')
        if len(output) > LIMIT:
            raise OllamaProviderError('Output too large', code=OllamaFailureCode.INVALID_RESPONSE)
    except Exception as exc:
        code = exc.code if isinstance(exc, OllamaProviderError) else OllamaFailureCode.INVALID_RESPONSE
        output = json.dumps({'failure': code.value if isinstance(code, OllamaFailureCode)
                             else OllamaFailureCode.TRANSPORT.value}).encode('ascii')
    finally:
        if provider is not None:
            provider.close()
    sys.stdout.buffer.write(output)
    sys.stdout.buffer.flush()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
