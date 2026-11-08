# ============================================================================
# ROBLOXAI | OWNED INTERRUPTIBLE OLLAMA REQUEST
# File: server/app/llm/interruptible_ollama.py
# Purpose: Supervise one fixed HTTP worker while enforcing host stop/deadline.
# Notes: Reaping a local worker does not prove remote model quiescence.
# ============================================================================

from __future__ import annotations

import json
from math import isfinite
from pathlib import Path
import subprocess
import sys
from threading import Event, Lock, Thread
import time

from app.llm.ollama_provider import OllamaFailureCode, OllamaProviderError


MAX_WIRE_BYTES = 8 * 1024 * 1024


class InterruptibleOllamaProvider:
    """Single-use child running only the existing Ollama HTTP provider.

    Prompts, source and configuration travel through private pipes, never the
    command line. Only the fixed application worker can be launched. The host
    polls its trusted run control during communicate(), then checks again
    before accepting the reply. Failed/abandoned requests are never retried.
    """

    def __init__(self, base_url, model, timeout_seconds=300, generation=None, *, json_mode=False):
        if type(timeout_seconds) not in (int, float) or not isfinite(timeout_seconds) or timeout_seconds <= 0:
            raise ValueError('Expected a finite positive model timeout')
        self._configuration = dict(base_url=base_url, model=model, timeout_seconds=timeout_seconds,
                                   generation=generation or {}, json_mode=json_mode)
        self._timeout = timeout_seconds
        self._child = None
        self._io_thread = None
        self._used = False
        self._lock = Lock()
        self._report = {'status': 'not_started', 'local_worker_reaped': False,
                        'remote_quiescence_confirmed': False, 'can_authorize_execution': False}

    @property
    def transport_report(self):
        return dict(self._report)

    def generate(self, prompt, system=None, *, check_live):
        if not callable(check_live):
            raise TypeError('A trusted run-control callback is required')
        if type(prompt) is not str or not prompt.strip() or system is not None and type(system) is not str:
            raise ValueError('Expected bounded model input text')
        raw = json.dumps({'configuration': self._configuration, 'prompt': prompt, 'system': system},
                         allow_nan=False).encode('utf-8')
        if len(raw) > MAX_WIRE_BYTES:
            raise ValueError('Model worker input limit exceeded')
        with self._lock:
            if self._used:
                raise ValueError('A model worker is single-use')
            self._used = True
        check_live()
        self._report['status'] = 'abandoned'
        try:
            self._child = subprocess.Popen(
                [sys.executable, '-m', 'app.llm.ollama_worker'],
                cwd=Path(__file__).resolve().parents[2],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                shell=False,
            )
            deadline = time.monotonic() + self._timeout
            finished = Event()
            outcome = {}
            def exchange():
                try:
                    outcome['output'], _ = self._child.communicate(input=raw)
                except Exception:
                    outcome['failed'] = True
                finally:
                    finished.set()
            # Windows communicate() writes stdin synchronously. Keep ALL pipe
            # I/O off the supervisor so large input or slow process startup
            # cannot prevent host cancellation checks.
            self._io_thread = Thread(target=exchange, daemon=True)
            self._io_thread.start()
            while True:
                check_live()
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise OllamaProviderError('Model request deadline expired.', code=OllamaFailureCode.TIMEOUT)
                if finished.wait(min(0.1, remaining)):
                    break
            if outcome.get('failed'):
                raise OllamaProviderError('Model worker pipe failed.', code=OllamaFailureCode.TRANSPORT)
            output = outcome['output']
            check_live()
            if self._child.returncode != 0 or len(output) > MAX_WIRE_BYTES:
                raise OllamaProviderError('Model worker failed.', code=OllamaFailureCode.TRANSPORT)
            try:
                result = json.loads(output)
                if type(result) is not dict:
                    raise ValueError('Invalid worker envelope')
                if set(result) == {'failure'}:
                    failure = OllamaFailureCode(result['failure'])
                    raise OllamaProviderError('Model request failed.', code=failure)
                if set(result) != {'response'} or type(result['response']) is not str or not result['response'].strip():
                    raise ValueError('Invalid worker response')
            except (ValueError, TypeError, UnicodeError) as exc:
                raise OllamaProviderError('Invalid model worker reply.', code=OllamaFailureCode.INVALID_RESPONSE) from exc
            check_live()
            self._report['status'] = 'completed'
            return result['response']
        except OllamaProviderError:
            self._report['status'] = 'failed'
            raise
        finally:
            self.close()

    def close(self):
        child = self._child
        if child is not None:
            try:
                if child.poll() is None:
                    child.kill()
                child.wait(timeout=5)
                self._report['local_worker_reaped'] = True
            finally:
                if self._io_thread is not None:
                    self._io_thread.join(timeout=5)
                    if self._io_thread.is_alive():
                        raise OllamaProviderError('Model pipe cleanup is unresolved.', code=OllamaFailureCode.TRANSPORT)
                for pipe in (child.stdin, child.stdout):
                    if pipe is not None:
                        pipe.close()
