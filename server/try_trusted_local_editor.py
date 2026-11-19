# ============================================================================
# ROBLOXAI | OPT-IN TRUSTED LOCAL EDITOR CONSOLE
# File: server/try_trusted_local_editor.py
# Purpose: Private paired scope, exact previews and existing review controls.
# Security: Default disabled; no arbitrary Luau execution/save/publish command.
# ============================================================================
from pathlib import Path
import argparse
from datetime import datetime, timedelta, timezone
import json
from uuid import uuid4

from app.core.config import load_config
from app.services.autonomy_policy import DEFAULT_ENABLED_OPERATIONS, PolicyRequest, TrustedWorkScope
from app.services.local_editor_session import LocalEditorSession
from app.services.local_editor_workspace import LocalEditorWorkspace
from app.services.local_editor_reconciliation import LocalEditorReconciler
from app.tools.local_editor_contract import EditorScope, MAX_SOURCE_BYTES, source_digest


def review(workspace, preview, *, scope_id=None, input_fn=input):
    """Exact existing plan/action review, only when policy requires it."""
    decision = workspace.policy.evaluate(PolicyRequest("studio.replace_script_source",
        preview.project_name, preview.target, 1, scope_id))
    if decision.outcome == "blocked":
        raise RuntimeError("Current trusted policy blocks this edit.")
    step = next(r for r in workspace.orchestrator.review(preview.proposal_id).steps if r.step_id==preview.step_id)
    action_status = workspace.authorizations.action_status(preview.batch_id, preview.action_id)
    if step.review_status in {"rejected", "stale", "expired"} or action_status in {"denied", "stale", "expired"}:
        raise RuntimeError("Current review blocks this edit; prepare a new reviewed proposal.")
    if step.review_status == "pending" or (step.review_status != "approved" and decision.outcome == "review_required"):
        requests = [r for r in workspace.approvals.list_requests() if r.proposal_id==preview.proposal_id
                    and r.step_id in {None,preview.step_id} and workspace.approvals.get_status(r.request_id)=="pending"]
        if not requests:
            requests = [workspace.orchestrator.request_review(preview.proposal_id, step_id=preview.step_id)]
        for request in requests:
            shown = workspace.orchestrator.preview_review(preview.proposal_id, request.request_id)
            print("Plan review:", shown.approve_phrase)
            workspace.orchestrator.approve_review(preview.proposal_id, request.request_id,
                confirmation=input_fn("> "), reviewed_fingerprint=shown.request.fingerprint)
    if action_status == "pending" or (action_status != "authorized" and decision.outcome == "review_required"):
        requests = [r for r in workspace.authorizations.list_requests()
                    if r.batch_id==preview.batch_id and r.action_id==preview.action_id
                    and workspace.authorizations.get_status(r.request_id)=="pending"]
        request = requests[0] if requests else workspace.authorizations.request_action(preview.batch_id, preview.action_id)
        shown = workspace.authorizations.preview(request.request_id)
        print("Exact action review:", shown.authorize_phrase)
        workspace.authorizations.authorize(request.request_id, confirmation=input_fn("> "),
            reviewed_action_fingerprint=shown.request.action_fingerprint,
            reviewed_plan_fingerprint=shown.request.plan_fingerprint)
    if workspace.gate.preflight(preview.preview_id, scope_id=scope_id).outcome != "eligible":
        raise RuntimeError("Current review is not eligible.")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Explicit trusted-local editor; default disabled.")
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--reconcile-only", action="store_true",
                        help="Observe/review unresolved edits; this host cannot deliver source edits")
    parser.add_argument("--data-dir", type=Path)
    parser.add_argument("--project")
    parser.add_argument("--place-name")
    parser.add_argument("--place-id", type=int, default=0)
    parser.add_argument("--universe-id", type=int, default=0)
    parser.add_argument("--allow-unpublished", action="store_true")
    parser.add_argument("--target", action="append", default=[], help="Exact path=class, repeat at most eight times")
    parser.add_argument("--read-port", type=int, default=8765)
    parser.add_argument("--editor-port", type=int, default=8767)
    parser.add_argument("--no-discretionary-review", action="store_true")
    parser.add_argument("--approved-work-scope", action="store_true",
                        help="Explicitly approve bounded source edits within selected exact targets for ten minutes")
    args = parser.parse_args(argv)
    if not args.run:
        print("Trusted local editor DISABLED; no listeners, files or Studio operations.")
        return 0
    if not args.data_dir or not args.data_dir.is_absolute() or not args.project or not args.place_name:
        parser.error("--run requires an existing absolute private --data-dir, --project and --place-name")
    targets = []
    for selected in args.target:
        path, sep, kind = selected.rpartition("=")
        if not sep:
            parser.error("Each --target requires path=class")
        targets.append((tuple(path.split("/")), kind))
    scope = EditorScope(args.project, tuple(targets), args.place_id, args.universe_id,
                        args.place_name, args.allow_unpublished)
    configured = load_config().get("assistant", {})
    autonomy = dict(configured.get("autonomy", {}))
    autonomy.update(enabled_operations=sorted(set(autonomy.get("enabled_operations", DEFAULT_ENABLED_OPERATIONS)) | {"studio.replace_script_source"}),
                    writable_projects=[scope.project_name])
    policy = {"assistant": {"require_approval": configured.get("require_approval", True)
                           and not args.no_discretionary_review, "autonomy": autonomy}}
    scopes = tuple(TrustedWorkScope(str(uuid4()), scope.project_name, "studio.replace_script_source", path,
        datetime.now(timezone.utc)+timedelta(minutes=10)) for path,_ in scope.targets) if args.approved_work_scope else ()
    scope_ids = {s.target_prefix:s.scope_id for s in scopes}
    with LocalEditorSession(scope, args.data_dir, enabled=True, read_port=args.read_port, editor_port=args.editor_port,
                            reconcile_only=args.reconcile_only) as session:
        if args.reconcile_only:
            reconciliation_console(session, policy)
            return 0
        workspace = LocalEditorWorkspace(session, policy, trusted_scopes=scopes)
        print("Read/editor ports:", session.read_server.port, session.editor_server.port)
        print("Temporary pairing code (keep local):", session.local_pairing_code)
        print("Pair the new Local Editor plugin, then arm only the displayed scope.")
        print("Commands: status, preview PATH FILE, restore BACKUP_ID, apply PREVIEW_ID, stop")
        while True:
            try:
                parts = input("editor> ").strip().split(maxsplit=2)
                if not parts:
                    continue
                if parts[0] in {"stop", "exit"}:
                    break
                if parts[0] == "status":
                    print(json.dumps({"project": scope.project_name,
                        "unresolved": len(session.journal.unresolved()), "records": len(session.journal.rows())}))
                    continue
                if parts[0] == "preview" and len(parts) == 3:
                    path = Path(parts[2])
                    with path.open("rb") as stream:
                        raw = stream.read(MAX_SOURCE_BYTES + 1)
                    text = raw.decode("utf-8")
                    source_digest(text)
                    preview = workspace.propose(tuple(parts[1].split("/")), text)
                elif parts[0] == "restore" and len(parts) == 2:
                    preview = workspace.propose_restore(parts[1])
                elif parts[0] == "apply" and len(parts) == 2:
                    preview = workspace.previews.get(parts[1])
                    print(preview.unified_diff)
                    scope_id = scope_ids.get(preview.target)
                    review(workspace, preview, scope_id=scope_id)
                    pending = workspace.editor.prepare(preview.preview_id, scope_id=scope_id)
                    result = workspace.editor.finish(pending)
                    print(json.dumps(result.__dict__))
                    continue
                else:
                    print("Unknown or incomplete command.")
                    continue
                print("Preview ID:", preview.preview_id)
                print(preview.unified_diff)
            except (EOFError, KeyboardInterrupt):
                break
            except Exception as exc:
                # Print only the exception type: source/credentials may be in
                # third-party/provider exceptions. Detailed private review is
                # available through exact source-free journal rows.
                print("Operation refused:", type(exc).__name__)
    return 0


def reconciliation_console(session, policy, *, input_fn=input):
    reconciler = LocalEditorReconciler(session, policy)
    print("READ-ONLY RECONCILIATION: no edit dispatch; arming cannot enable writes.")
    print("Read/editor ports:", session.read_server.port, session.editor_server.port)
    print("Temporary pairing code (keep local):", session.local_pairing_code)
    print("Commands: pending, inspect TRANSACTION_ID, ack REVIEW_ID, stop")
    try:
        while True:
            try:
                parts = input_fn("reconcile> ").strip().split()
                if not parts:
                    continue
                if parts[0] in {"stop", "exit"}:
                    break
                if parts == ["pending"]:
                    print(json.dumps([{k: row[k] for k in ("transaction_id", "project", "target", "state")}
                        for row in session.journal.unresolved()]))
                elif len(parts) == 2 and parts[0] == "inspect":
                    shown = reconciler.inspect(parts[1])
                    print("Current observed source (untrusted content):")
                    print(shown.current_source)
                    print("Project/target:", shown.project, "/".join(shown.target))
                    print("Original outcome:", shown.original_state, "Current observation:", shown.classification)
                    print("Observed SHA-256:", shown.observed_sha256)
                    print("Review ID:", shown.review_id)
                    print("Exact acknowledgement:", shown.confirmation)
                    print("Acknowledgement does not prove who edited the source or approve a new edit.")
                elif len(parts) == 2 and parts[0] == "ack":
                    result = reconciler.confirm(parts[1], confirmation=input_fn("Exact acknowledgement> "))
                    print(json.dumps(result.__dict__))
                    print("This host stays read-only. Stop and start a normal host for any new reviewed edit.")
                else:
                    print("Unknown or incomplete command.")
            except (EOFError, KeyboardInterrupt):
                break
            except Exception as exc:
                print("Reconciliation refused:", type(exc).__name__)
    finally:
        reconciler.cancel()


if __name__ == "__main__":
    raise SystemExit(main())
