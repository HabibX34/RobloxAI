# ============================================================================
# ROBLOXAI | TRUSTED LOCAL STUDIO WORKFLOW PANEL CONTROLLER
# File: server/app/services/workflow_panel.py
# Purpose: Bind user requests/reviews to the genuine bounded module workflow.
# Security: Fixed operator scope; model prose cannot call this control plane.
# ============================================================================
from copy import deepcopy
from dataclasses import asdict
from datetime import datetime
import hmac
import json
import secrets
from threading import RLock, Thread
import time
from uuid import UUID

from app.services.autonomy_policy import policy_from_config
from app.services.job_runtime import JobRuntimeLimits
from app.services.local_editor_session import LocalEditorSession
from app.services.module_workflow import ModuleWorkflow, workflow_plan
from app.services.workflow_review_inbox import WorkflowReviewInbox
from app.storage.workflow_job_store import digest
from app.tools.local_editor_contract import EditorError


class PanelError(ValueError):
    """A stable source-free panel refusal."""


def wire(value):
    """Detached JSON, with dates from genuine review records made explicit."""
    return json.loads(json.dumps(value, allow_nan=False,
        default=lambda v: v.isoformat() if isinstance(v, datetime) else (_ for _ in ()).throw(TypeError())))


def exact(value, fields):
    if type(value) is not dict or set(value) != set(fields):
        raise PanelError('panel_packet_fields_rejected')


class WorkflowPanel:
    """One operator-configured project and registered test suite per host.

    Only authenticated current UI requests can create jobs. Each new request
    gets a new execution graph; stopped/retired graphs and saved decisions are
    never reusable capabilities. The UI may change future resource limits
    within fixed caps, but cannot change review policy or operation enablement.
    """
    def __init__(self, session, config, tester, provider_factory, *, directory,
                 target, suite_id, trusted_scopes=(), write_scope_id=None,
                 test_scope_id=None, caps=JobRuntimeLimits(), enabled=False,
                 pairing_token=None, clock=time.monotonic):
        if (enabled is not True or type(session) is not LocalEditorSession
                or type(caps) is not JobRuntimeLimits
                or not session.scope.permits(session.scope.project_name, tuple(target), 'ModuleScript')):
            raise PanelError('explicit_fixed_panel_scope_required')
        self.session, self.config = session, deepcopy(config)
        self.tester, self.provider_factory = tester, provider_factory
        self.directory, self.target, self.suite_id = directory, tuple(target), suite_id
        self.scopes, self.write_scope_id, self.test_scope_id = trusted_scopes, write_scope_id, test_scope_id
        settings = policy_from_config(config)
        bounded = asdict(caps)
        bounded['actions'] = min(bounded['actions'], settings.max_actions_per_run)
        bounded['seconds'] = min(bounded['seconds'], settings.max_run_seconds)
        bounded['retries_per_step'] = min(bounded['retries_per_step'], settings.max_retries_per_step)
        self.caps = asdict(JobRuntimeLimits(**bounded))
        self.limits, self.revision = dict(self.caps), 1
        self._token = pairing_token or secrets.token_urlsafe(32)
        if type(self._token) is not str or not 32 <= len(self._token) <= 128:
            raise PanelError('panel_pairing_material_required')
        self._lock, self._clock = RLock(), clock
        self._secret = self._context = self._last_seen = None
        self._paired = self._closed = False
        self._sequence, self._jobs = 0, 0
        self._thread = self.runner = self.job_id = self.result = None
        self._progress = []

    def __repr__(self):
        return 'WorkflowPanel(<private operator control plane>)'

    @property
    def local_pairing_token(self):
        return self._token

    @property
    def active(self):
        return self._thread is not None and self._thread.is_alive()

    def pair(self, body, token):
        exact(body, ('protocol', 'nonce', 'place'))
        with self._lock:
            if (self._paired or self._closed or body['protocol'] != 1 or type(body['protocol']) is not int
                    or type(token) is not str or not token.isascii() or not hmac.compare_digest(token, self._token)
                    or digest(body['place']) != digest(self.session.scope.place_claims)):
                raise PanelError('panel_pairing_refused')
            try:
                if type(body['nonce']) is not str or str(UUID(body['nonce'])) != body['nonce']:
                    raise ValueError
                context = self.session.channel.binding()
            except (ValueError, EditorError):
                raise PanelError('current_editor_binding_required') from None
            self._paired, self._context, self._last_seen = True, context, self._clock()
            self._secret, self._token = secrets.token_urlsafe(32), ''
            return {'protocol': 1, 'session': self._secret, 'context': context, 'state': self.snapshot()}

    def _authenticate(self, body, secret, fields):
        exact(body, ('protocol', 'context', 'sequence', *fields))
        self.check_heartbeat()
        if (self._closed or not self._paired or type(secret) is not str or not secret.isascii()
                or not hmac.compare_digest(secret, self._secret or '')
                or type(body['protocol']) is not int or body['protocol'] != 1
                or body['context'] != self._context
                or type(body['sequence']) is not int or body['sequence'] != self._sequence + 1
                or body['sequence'] > 100000):
            raise PanelError('current_panel_session_required')
        self._sequence, self._last_seen = body['sequence'], self._clock()

    def _progress_event(self, value):
        with self._lock:
            self._progress.append(wire(value))
            self._progress = self._progress[-64:]

    def _execute(self):
        runner, job = self.runner, self.job_id
        try:
            result = runner.run(job, progress=self._progress_event)
        except Exception as exc:
            # Never expose exception text: it can contain source/private paths.
            result = {'outcome': 'interrupted', 'reason': 'panel_workflow_interrupted',
                      'failure_type': type(exc).__name__, 'can_authorize_execution': False}
        finally:
            if runner.workspace is not None:
                try:
                    self.session.retire_dispatcher(runner.workspace.editor)
                except Exception as exc:
                    # An uncertain/pending graph stays fenced for reconciliation.
                    # Starting another job below refuses this occupied slot.
                    result['requires_reconnection'] = True
                    result['retirement_failure_type'] = type(exc).__name__
        with self._lock:
            self.result = wire(result)

    def _start(self, request):
        if self.active or self.session.editor is not None or self._jobs >= 10:
            raise PanelError('idle_resolved_panel_required')
        runner = ModuleWorkflow(self.session, self.config, self.tester, self.provider_factory,
            directory=self.directory, trusted_scopes=self.scopes, write_scope_id=self.write_scope_id,
            test_scope_id=self.test_scope_id, inbox=WorkflowReviewInbox(), enabled=True)
        job = runner.create(request, self.target, self.suite_id, limits=JobRuntimeLimits(**self.limits))
        self.runner, self.job_id, self.result = runner, job, None
        self._progress, self._jobs = [], self._jobs + 1
        self._thread = Thread(target=self._execute, daemon=True)
        self._thread.start()

    def _stop(self):
        if self.active and self.runner and self.job_id:
            return self.runner.store.stop(self.job_id)
        return {'requested': False, 'quiescence_confirmed': True, 'can_authorize_execution': False}

    def check_heartbeat(self):
        """Called independently of requests, so a vanished UI cannot run on."""
        with self._lock:
            if not self._paired or self._closed:
                return
            try:
                live = self.session.channel.binding() == self._context
            except EditorError:
                live = False
            if not live or self._clock() - self._last_seen > 10:
                self._closed, self._secret = True, None
                self._stop()

    def dispatch(self, route, body, secret):
        routes = {'poll': (), 'request': ('request', 'settings_revision'),
            'review': ('request_id', 'review_sha256', 'decision', 'answers'),
            'stop': ('job_id',), 'settings': ('settings_revision', 'limits'), 'disconnect': ()}
        if route not in routes:
            raise PanelError('panel_route_not_found')
        with self._lock:
            self._authenticate(body, secret, routes[route])
            if route == 'request':
                if body['settings_revision'] != self.revision or type(body['settings_revision']) is not int:
                    raise PanelError('panel_settings_changed')
                if type(body['request']) is not str or not 1 <= len(body['request'].strip()) <= 400:
                    raise PanelError('bounded_user_request_required')
                self._start(body['request'])
            elif route == 'review':
                if not self.active or body['decision'] not in ('approve', 'reject'):
                    raise PanelError('current_operator_review_required')
                prompts = self.runner.inbox.pending()
                shown = next((p for p in prompts if p['request_id'] == body['request_id']), None)
                if shown is None or digest(wire(shown)) != body['review_sha256']:
                    raise PanelError('current_exact_review_required')
                answers = body['answers']
                if answers is False:
                    answers = None  # Lua's explicit no-answers marker; never a grant.
                if shown['subject'] == 'question' and body['decision'] == 'approve':
                    if (type(answers) is not dict or not 1 <= len(answers) <= 12
                            or any(type(k) is not str or not 1 <= len(k) <= 64
                                or type(v) is not str or not 1 <= len(v) <= 2000 for k, v in answers.items())):
                        raise PanelError('bounded_question_answers_required')
                elif answers is not None:
                    raise PanelError('unexpected_review_answers')
                phrase = shown['approve_phrase'] if body['decision'] == 'approve' else shown['reject_phrase']
                self.runner.inbox.submit(shown['request_id'], phrase, answers=answers)
            elif route == 'settings':
                if self.active or body['settings_revision'] != self.revision or type(body['settings_revision']) is not int:
                    raise PanelError('idle_current_settings_required')
                exact(body['limits'], self.caps)
                changed = asdict(JobRuntimeLimits(**body['limits']))
                if any(changed[k] > self.caps[k] for k in changed):
                    raise PanelError('operator_resource_cap_exceeded')
                self.limits, self.revision = changed, self.revision + 1
            elif route == 'stop':
                if body['job_id'] != self.job_id or self.job_id is None:
                    raise PanelError('current_panel_job_required')
                self._stop()
            elif route == 'disconnect':
                self._stop()
                self._closed, self._secret = True, None
            return {'protocol': 1, 'state': self.snapshot()}

    def snapshot(self):
        with self._lock:
            pending, history = [], None
            if self.runner is not None:
                history = self.runner.store.get(self.job_id)
                for prompt in self.runner.inbox.pending():
                    pending.append({'request_id': prompt['request_id'], 'subject': prompt['subject'],
                        'review_sha256': digest(wire(prompt)), 'context': wire(prompt['context'])})
            return wire({'project': self.session.scope.project_name, 'place': self.session.scope.place_claims,
                'target': self.target, 'suite_id': self.suite_id,
                'policy': {'require_approval': policy_from_config(self.config).require_approval,
                    'enabled_operations': sorted(policy_from_config(self.config).enabled_operations)},
                'limits': self.limits, 'caps': self.caps, 'settings_revision': self.revision,
                'active': self.active, 'connected': self._paired and not self._closed,
                'can_start_job':not self.active and self.session.editor is None and not self._closed and self._jobs < 10,
                'job_id': self.job_id, 'request': history['definition']['request'] if history else '',
                'plan': asdict(workflow_plan(history['definition']['request'])) if history else None,
                'progress': self._progress, 'runtime': history['runtime'] if history else None,
                'last_edit': next((e['payload'] for e in reversed(history['events']) if e['kind'] == 'edit_result'), None) if history else None,
                'last_test': next((e['payload'] for e in reversed(history['events']) if e['kind'] == 'test_result'), None) if history else None,
                'reviews': pending, 'preview': self.runner.visible_preview if self.runner else None,
                'result': self.result, 'can_authorize_execution': False})

    def close(self):
        with self._lock:
            self._closed, self._secret, self._token = True, None, ''
            self._stop()
        if self._thread is not None:
            self._thread.join(timeout=15)
            if self._thread.is_alive():
                raise PanelError('workflow_cleanup_incomplete_preserve_private_history')
