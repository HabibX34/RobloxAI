# ============================================================================
# ROBLOXAI | OPT-IN MODULE WORKFLOW CONSOLE
# File: server/try_module_workflow.py
# Purpose: Operator-owned setup, review, bounded native testing and job recovery.
# Security: Disabled by default; no model-owned targets, tests, paths or grants.
# ============================================================================
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from threading import Thread
import time
from urllib.parse import urlsplit

from app.core.config import load_config
from app.llm.interruptible_ollama import InterruptibleOllamaProvider
from app.services.autonomy_policy import DEFAULT_ENABLED_OPERATIONS, TrustedWorkScope
from app.services.job_runtime import JobRuntimeLimits
from app.services.local_editor_session import LocalEditorSession, private_directory
from app.services.module_workflow import ModuleWorkflow
from app.services.native_studio_tests import NativeStudioTester, NativeTestCase, NativeTestSuite
from app.services.workflow_review_inbox import WorkflowReviewInbox
from app.services.operator_console_input import OperatorConsoleInput,ConsoleInputError
from app.storage.workflow_job_store import WorkflowJobStore
from app.tools.local_editor_contract import EditorScope


def load_suites(path):
    """Explicit operator file, never generated/registered through a model reply."""
    path = Path(path)
    if not path.is_absolute() or not path.is_file() or path.is_symlink():
        raise ValueError('Existing absolute operator suite file required')
    with path.open('rb') as handle:
        raw = handle.read(65537)
    if len(raw) > 65536:
        raise ValueError('Operator suite file exceeds 64 KiB')
    def unique(pairs):
        row = {}
        for key, value in pairs:
            if key in row: raise ValueError('Duplicate suite key')
            row[key] = value
        return row
    value = json.loads(raw.decode('utf-8'), object_pairs_hook=unique)
    if (type(value) is not dict or set(value) != {'schema', 'suites'} or value['schema'] != 'robloxai-operator-module-tests-v1'
            or type(value['suites']) is not list or not 1 <= len(value['suites']) <= 32):
        raise ValueError('Expected bounded operator suite registry')
    suites = []
    for row in value['suites']:
        if type(row) is not dict or set(row) != {'id', 'cases'} or type(row['cases']) is not list:
            raise ValueError('Invalid registered suite')
        cases = []
        for case in row['cases']:
            if type(case) is not dict or set(case) != {'id', 'body'}:
                raise ValueError('Invalid registered case')
            cases.append(NativeTestCase(**case))
        suites.append(NativeTestSuite(row['id'], tuple(cases)))
    if len({suite.id for suite in suites}) != len(suites):
        raise ValueError('Duplicate registered suite')
    return tuple(suites)


def local_provider_factory(config):
    llm = config['llm']
    url = urlsplit(llm['base_url'])
    if (llm['provider'] != 'ollama' or url.scheme != 'http' or url.hostname not in {'127.0.0.1', 'localhost', '::1'}
            or url.username or url.password or url.query or url.fragment or url.path not in ('', '/')):
        raise ValueError('Module workflow requires the configured local Ollama endpoint')
    def factory(tokens, seconds):
        generation = dict(config.get('generation', {}))
        generation['num_predict'] = tokens
        return InterruptibleOllamaProvider(llm['base_url'], llm['model'],
            min(seconds, llm.get('timeout_seconds', 300)), generation=generation, json_mode=True)
    return factory


def console(runner, job_id):
    """Nonblocking input leaves the caller free to observe bounded execution.

    Late input is refused by the closed review inbox. EOF/stop records a
    durable cancellation, while inspection of saved jobs uses another command.
    No stdin thread survives interpreter shutdown. Input cannot authorize
    anything without current inbox membership and exact fingerprint-bound
    phrases checked by the genuine services.
    """
    result, reader = {}, OperatorConsoleInput()
    def execute():
        try:
            result['value'] = runner.run(job_id, progress=lambda row: print(json.dumps(row), flush=True))
        except Exception as exc:
            result['failure_type'] = type(exc).__name__
    worker = Thread(target=execute, daemon=True)
    worker.start()
    print('workflow> ',end='',flush=True)
    shown = set()
    input_closed = False
    try:
        while worker.is_alive():
            pending = runner.inbox.pending()
            for prompt in pending:
                if prompt['request_id'] not in shown:
                    # This is the private operator console, including the full
                    # exact source/action preview. Never copy this to Git logs.
                    print(json.dumps(prompt, default=lambda value: value.isoformat(), indent=2), flush=True)
                    print('Enter the exact approval/rejection phrase. For questions use: answer REQUEST_ID JSON_OBJECT', flush=True)
                    shown.add(prompt['request_id'])
            if input_closed:
                import time
                time.sleep(.05)
                continue
            try:
                line = reader.read_line(.1)
                if line is None: continue
                command = line.strip()
            except EOFError:
                command = 'stop'
                input_closed = True
            if command in ('stop', 'exit'):
                runner.store.stop(job_id)
                continue
            if command == 'status':
                print(json.dumps(runner.store.get(job_id)['runtime']), flush=True)
                continue
            try:
                if command.startswith('answer '):
                    _, selected, answers = command.split(maxsplit=2)
                    prompt = next(p for p in pending if p['request_id'] == selected and p['subject'] == 'question')
                    runner.inbox.submit(selected, prompt['approve_phrase'], answers=json.loads(answers))
                else:
                    prompt = next(p for p in pending if command in (p['approve_phrase'], p['reject_phrase']))
                    runner.inbox.submit(prompt['request_id'], command)
            except (ValueError, StopIteration):
                print('Input does not match a current review. No decision recorded.', flush=True)
    except (KeyboardInterrupt,ConsoleInputError):
        runner.store.stop(job_id)
    finally:
        if worker.is_alive(): runner.store.stop(job_id)
        worker.join(timeout=15)
        if worker.is_alive(): raise RuntimeError('Workflow cleanup is incomplete; preserve its journal for recovery')
    print(json.dumps(result.get('value', result), indent=2), flush=True)
    return 0 if result.get('value', {}).get('outcome') == 'completed' else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description='Bounded local ModuleScript development; default disabled.')
    parser.add_argument('--run', action='store_true')
    parser.add_argument('--data-dir', type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--request')
    group.add_argument('--resume')
    group.add_argument('--show-job')
    group.add_argument('--cancel-job')
    parser.add_argument('--project')
    parser.add_argument('--target', help='One exact existing ModuleScript path')
    parser.add_argument('--place-name')
    parser.add_argument('--place-id', type=int, default=0)
    parser.add_argument('--universe-id', type=int, default=0)
    parser.add_argument('--allow-unpublished', action='store_true')
    parser.add_argument('--studio-exe', type=Path)
    parser.add_argument('--studio-sha256')
    parser.add_argument('--suite-file', type=Path)
    parser.add_argument('--suite-id')
    parser.add_argument('--read-port', type=int, default=8765)
    parser.add_argument('--editor-port', type=int, default=8767)
    parser.add_argument('--panel', action='store_true', help='Use the separate Studio workflow panel instead of terminal reviews')
    parser.add_argument('--panel-port', type=int, default=8769)
    parser.add_argument('--approved-work-scope', action='store_true')
    parser.add_argument('--scope-expires-utc', help='Exact timezone-aware expiry; reuse unchanged when resuming')
    args = parser.parse_args(argv)
    if args.show_job or args.cancel_job:
        if not args.data_dir or not args.data_dir.is_absolute():
            parser.error('Job history requires the existing absolute private --data-dir')
        store = WorkflowJobStore(private_directory(args.data_dir) / 'jobs')
        value = store.get(args.show_job) if args.show_job else store.stop(args.cancel_job)
        # History includes private task/question text, but never code artifacts.
        print(json.dumps(value, indent=2))
        return 0
    if not args.run:
        print('Module workflow DISABLED; no files, listeners, model calls or Studio operations.')
        return 0
    if args.panel and (args.request or args.resume):
        parser.error('Panel requests start in Studio; console request/resume arguments cannot be mixed with --panel')
    if (not args.data_dir or not args.data_dir.is_absolute() or not (args.panel or args.request or args.resume)
            or not all((args.project, args.target, args.place_name, args.studio_exe, args.studio_sha256,
                        args.suite_file, args.suite_id))):
        parser.error('Explicit private directory, request/resume, scope, pinned Studio executable and operator suite are required')
    root = private_directory(args.data_dir)
    for name in ('editor', 'jobs', 'tests'):
        (root / name).mkdir(mode=0o700, exist_ok=True)
        private_directory(root / name)
    target = tuple(args.target.split('/'))
    scope = EditorScope(args.project, ((target, 'ModuleScript'),), args.place_id, args.universe_id,
                         args.place_name, args.allow_unpublished)
    config = load_config()
    assistant = config.setdefault('assistant', {})
    autonomy = assistant.setdefault('autonomy', {})
    # --run explicitly enables this fixed module/test workflow in the named
    # project. It does not change model permissions or global Studio settings.
    autonomy['enabled_operations'] = sorted(set(autonomy.get('enabled_operations', DEFAULT_ENABLED_OPERATIONS))
        | {'studio.replace_script_source', 'workflow.run_native_module_tests'})
    autonomy['writable_projects'] = [scope.project_name]
    scopes = ()
    if args.approved_work_scope:
        if not args.scope_expires_utc:
            parser.error('A reviewed work scope needs an explicit expiry; preserve it for restart')
        expiry = datetime.fromisoformat(args.scope_expires_utc)
        now = datetime.now(timezone.utc)
        if expiry.tzinfo is None or not 0 < (expiry - now).total_seconds() <= 1800:
            parser.error('Work-scope expiry must be timezone-aware and within 30 minutes')
        scopes = tuple(TrustedWorkScope(sha256(json.dumps([scope.project_name, target, operation]).encode()).hexdigest()[:32],
            scope.project_name, operation, target, expiry) for operation in
            ('studio.replace_script_source', 'workflow.run_native_module_tests'))
    suite_registry = load_suites(args.suite_file)
    tester = NativeStudioTester(args.studio_exe, args.studio_sha256, suite_registry, directory=root / 'tests', enabled=True)
    inbox = WorkflowReviewInbox()
    with LocalEditorSession(scope, root / 'editor', enabled=True, read_port=args.read_port, editor_port=args.editor_port) as session:
        if args.panel:
            from app.services.workflow_panel import WorkflowPanel
            from app.tools.workflow_panel_server import WorkflowPanelServer
            panel = WorkflowPanel(session, config, tester, local_provider_factory(config), directory=root / 'jobs',
                target=target, suite_id=args.suite_id, trusted_scopes=scopes,
                write_scope_id=scopes[0].scope_id if scopes else None,
                test_scope_id=scopes[1].scope_id if scopes else None, enabled=True)
            server = WorkflowPanelServer(panel, port=args.panel_port)
            try:
                server.start()
                print('Read/editor ports:', session.read_server.port, session.editor_server.port)
                print('Local Editor temporary pairing code:', session.local_pairing_code)
                print('Workflow Panel port:', server.port)
                print('Workflow Panel temporary pairing code:', panel.local_pairing_token)
                print('Connect/arm the Local Editor first, then connect the separate Workflow panel. Keep codes local.')
                print('Press Enter here to stop this host; the Studio panel has a separate job Stop button.')
                input('panel host> ')
                return 0
            except (EOFError, KeyboardInterrupt):
                return 1
            finally:
                server.close()
        runner = ModuleWorkflow(session, config, tester, local_provider_factory(config), directory=root / 'jobs',
            trusted_scopes=scopes, write_scope_id=scopes[0].scope_id if scopes else None,
            test_scope_id=scopes[1].scope_id if scopes else None, inbox=inbox, enabled=True)
        job = args.resume or runner.create(args.request, target, args.suite_id, limits=JobRuntimeLimits())
        print('Job:', job)
        print('Read/editor ports:', session.read_server.port, session.editor_server.port)
        print('Temporary pairing code (keep local):', session.local_pairing_code)
        print('Pair the Local Editor plugin and visibly review/arm the selected scope. Type ready, or stop.')
        if input('setup> ').strip() != 'ready': return 1
        return console(runner, job)


if __name__ == '__main__':
    raise SystemExit(main())
