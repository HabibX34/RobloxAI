# ============================================================================
# ROBLOXAI | STEP 18.5B TRANSACTION-LIFETIME-LOCKED POLICY SANDBOX LAB
# File: server/try_locked_policy_sandbox.py
# Version: 0.1.0
# Purpose: Explicit plan/action review plus real Step 18 policy and Step 18.3
#          durable private backup + one-shot fixed Studio CAS laboratory.
#          Step 18.5B holds an exact-target kernel lock through readback.
# Security: HUMAN-OPERATED CLI. DISPOSABLE PLACE ONLY. No dynamic script path,
#           no dynamic source, no LLM bridge, no arbitrary or production writes.
# ============================================================================

from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.assistant.orchestrator import Orchestrator
from app.assistant.planner import DevelopmentPlan, PlanStep
from app.services.action_service import ActionService
from app.services.action_authorization_service import ActionAuthorizationService
from app.services.approval_service import ApprovalService
from app.services.autonomy_policy import AutonomyPolicy, DEFAULT_ENABLED_OPERATIONS, policy_from_config
from app.services.backup_vault import BackupVault
from app.services.change_preview_service import ChangePreviewService, PreviewExpiredError
from app.services.policy_bound_sandbox import PolicyBoundSandboxSession
from app.services.locked_sandbox_transaction import LockedSandboxTransaction
from app.services.write_target_lock import StudioTargetLock, _root
from app.services.sandbox_policy_receipts import SandboxPolicyReceiptStore
from app.services.sandbox_transaction_journal import SandboxTransactionJournal
from app.services.sandbox_write_session import SandboxWriteSession
from app.services.trusted_write_dispatcher import TrustedWriteDispatcher
from app.tools.studio_bridge import StudioBridge, LocalStudioBridgeServer
from app.tools.studio_cas_lab_contract import (
    ORIGINAL_SOURCE, PROPOSED_SOURCE, ORIGINAL_SHA256, PROPOSED_SHA256,
    SANDBOX_TARGET, APPLY_CONFIRMATION, RESTORE_CONFIRMATION,
)
from app.tools.studio_inspection import StudioInspector
from app.tools.studio_sandbox_cas_transport import LocalSandboxCASTransport


# Longer than the Step 17 default (120 s): this CLI needs time for TWO human
# reviews. Still bounded; every execution step requires a new <=60-s Studio
# read, the policy gate, and a Studio-side atomic source CAS.
HUMAN_REVIEW_PREVIEW_TTL_SECONDS = 900

PROJECT = "DISPOSABLE_SANDBOX_LAB_ONLY"


class LocalFixturePlanner:
    """Hardcoded plan for a fixed sandbox fixture; never calls Ollama."""

    def create_plan(self, request: str, **kwargs) -> DevelopmentPlan:
        return DevelopmentPlan(1, "Review fixed sandbox source CAS", (), (), (
            PlanStep("S1", "Design", "Use exactly one known sandbox fixture", "design", ()),
            PlanStep("S2", "Implement", "Human-approved fixed sandbox CAS", "implement", ()),
        ))


def _environment(operation: str, enabled: bool, backup_dir: str,
                 journal_dir: str, policy_dir: str, read_port: int, lab_port: int):
    """Build one ephemeral *trusted local CLI* registry graph."""
    vault = BackupVault(Path(backup_dir))
    journal = SandboxTransactionJournal(Path(journal_dir))
    receipts = SandboxPolicyReceiptStore(Path(policy_dir))
    vault._directory()
    journal._root()
    receipts._root()
    if len({vault.root, journal.root, receipts.root}) != 3:
        raise ValueError("backup, journal and policy receipt directories must be distinct")

    orch = Orchestrator(LocalFixturePlanner())
    approvals = ApprovalService(orch)
    orch.attach_approval_service(approvals)
    proposal = orch.propose("Fixed disposable sandbox fixture", project_name=PROJECT)
    actions = ActionService(orch)
    previews = ChangePreviewService(actions, orch, ttl_seconds=HUMAN_REVIEW_PREVIEW_TTL_SECONDS)
    auth = ActionAuthorizationService(actions, orch)

    # Defaults to policy BLOCKED unless the human explicitly chooses the
    # lab-only runtime flag. This NEVER updates config/settings.toml and
    # NEVER changes general write permissions in the normal app.
    cfg = {"assistant": {"require_approval": True, "autonomy": {
        "enabled_operations": sorted(DEFAULT_ENABLED_OPERATIONS | (
            {"studio.replace_script_source"} if enabled else set())),
        "writable_projects": [PROJECT] if enabled else [],
    }}}
    policy = AutonomyPolicy(policy_from_config(cfg))
    gate = TrustedWriteDispatcher(previews, actions, orch, policy, auth, vault)

    read_bridge = StudioBridge()
    read_listener = LocalStudioBridgeServer(read_bridge, port=read_port)
    inspector = StudioInspector(read_bridge)
    cas_listener = LocalSandboxCASTransport(port=lab_port)
    lab = SandboxWriteSession(inspector, cas_listener.coordinator, vault, journal)
    return locals()


def main() -> None:
    parser = argparse.ArgumentParser(description="FIXED STUDIO SANDBOX ONLY — two independent human review steps")
    parser.add_argument("--operation", choices=("apply", "restore"), required=True)
    parser.add_argument("--backup-dir", required=True, help="existing off-Git private backup directory")
    parser.add_argument("--journal-dir", required=True, help="existing off-Git journal directory")
    parser.add_argument("--policy-dir", required=True, help="existing off-Git policy evidence directory")
    parser.add_argument("--lock-dir", required=True, help="existing off-Git shared OS target-lock directory")
    parser.add_argument("--read-port", type=int, default=8765)
    parser.add_argument("--lab-port", type=int, default=8766)
    parser.add_argument("--enable-sandbox-policy", action="store_true",
                        help="explicitly enable fixed disposable sandbox in THIS process; still requires plan/action review")
    args = parser.parse_args()
    # Required exact-target lock for this dedicated Step 18.5B CLI; no
    # alternate target/project or dynamic source is exposed.
    target_lock = StudioTargetLock(args.lock_dir, project=PROJECT, target=SANDBOX_TARGET)
    _root(target_lock.root)  # validate BEFORE creating listeners or tokens
    if target_lock.root in {Path(args.backup_dir).expanduser().absolute(), Path(args.journal_dir).expanduser().absolute(), Path(args.policy_dir).expanduser().absolute()}:
        parser.error("lock directory must differ from all other private stores")
    ctx = _environment(args.operation, args.enable_sandbox_policy, args.backup_dir,
                       args.journal_dir, args.policy_dir, args.read_port, args.lab_port)
    old, new, digest, new_digest, phrase = (
        (ORIGINAL_SOURCE, PROPOSED_SOURCE, ORIGINAL_SHA256, PROPOSED_SHA256, APPLY_CONFIRMATION)
        if args.operation == "apply" else
        (PROPOSED_SOURCE, ORIGINAL_SOURCE, PROPOSED_SHA256, ORIGINAL_SHA256, RESTORE_CONFIRMATION)
    )
    read_listener, cas_listener = ctx['read_listener'], ctx['cas_listener']
    preview = None
    batch = None
    ctrl = None
    plan_req = None
    action_req = None
    try:
        read_listener.start()
        cas_listener.start()
        print("RobloxAI | STEP 18.5B LOCKED POLICY SANDBOX CAS — TEST PLACE ONLY")
        print("Exact-target lock held from prepare through durable final readback.")
        print("Target: ServerStorage/RobloxAI_CAS_Sandbox | Operation:", args.operation)
        print("LAB POLICY: ENABLED" if args.enable_sandbox_policy else "LAB POLICY: BLOCKED (omit --enable-sandbox-policy)")
        print("Normal RobloxAI writes: DISABLED. No arbitrary source, paths or model calls.")
        print("Pair READ-ONLY Bridge at 127.0.0.1:%d (temporary PRIVATE token):" % read_listener.port)
        print("READ-ONLY TOKEN:", ctx['read_bridge'].pairing_token)
        print("Pair separate CAS Transport Lab at 127.0.0.1:%d (different PRIVATE token):" % cas_listener.port)
        print("CAS LAB TOKEN:", cas_listener.coordinator.pairing_token_for_local_console_only)
        print("Never disclose these tokens. No plugin source or project data is uploaded.")
        print("Commands: status | preview | plan_review | approve_plan | action_review | authorize_action")
        print("          gate | prepare | queue | result | history | exit")
        while True:
            try:
                cmd = input("policy-cas> ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                print("\nClosing. Any unfinished Studio command must be treated as unknown.")
                break
            if cmd in ("exit", "quit"):
                break
            try:
                if cmd == "status":
                    print("Read Bridge paired:", ctx['read_bridge'].connected)
                    print("Exact-target OS lock held:", target_lock.held)
                    print("CAS Lab paired:", cas_listener.coordinator.status().paired)
                    print("Lab policy opt-in:", args.enable_sandbox_policy)
                    print("All general Studio write permissions: False")
                elif cmd == "preview":
                    if preview is not None:
                        print("One exact action per process; start a new session for another preview.")
                        continue
                    receipt = ctx['inspector'].read_script(SANDBOX_TARGET)
                    payload = {"schema_version": 1, "proposal_id": ctx['proposal'].proposal_id,
                               "step_id": "S2", "actions": [{"id": "A1", "kind": "studio.replace_script_source",
                               "target": list(SANDBOX_TARGET), "parameters": {
                                   "source": new, "expected_sha256": digest}}]}
                    batch = ctx['actions'].propose_actions(json.dumps(payload),
                                                           proposal_id=ctx['proposal'].proposal_id, step_id="S2")
                    preview = ctx['previews'].prepare(batch.batch_id, "A1", receipt)
                    policy_ctrl = PolicyBoundSandboxSession(ctx['gate'], ctx['previews'], ctx['lab'], ctx['receipts'],
                                                            preview.preview_id, args.operation)
                    ctrl = LockedSandboxTransaction(policy_ctrl, target_lock, ctx['journal'])
                    print("Preview registered:", preview.preview_id)
                    print("Exact target:", "/".join(preview.target))
                    print("ModuleScript baseline:", preview.expected_sha256)
                    print("Proposed SHA-256:", preview.proposed_sha256)
                    print("Source/diff must be explicitly human-reviewed in action_review.")
                    print("Preview valid for up to 15 minutes; fresh Studio checks required before queue.")
                elif cmd == "plan_review":
                    if preview is None:
                        print("Run preview first.")
                        continue
                    plan_req = ctx['orch'].request_review(ctx['proposal'].proposal_id, step_id="S2")
                    shown = ctx['orch'].preview_review(ctx['proposal'].proposal_id, plan_req.request_id)
                    print("PLAN: ", shown.goal)
                    for step in shown.steps:
                        print("STEP:", step)
                    print("Plan fingerprint:", shown.request.fingerprint)
                    print("To approve, use approve_plan and type:", shown.approve_phrase)
                elif cmd == "approve_plan":
                    if plan_req is None:
                        print("Run plan_review first.")
                        continue
                    phrase_text = input("Type the exact APPROVE request phrase: ")
                    ctx['orch'].approve_review(ctx['proposal'].proposal_id, plan_req.request_id,
                                               confirmation=phrase_text,
                                               reviewed_fingerprint=plan_req.fingerprint)
                    print("Trusted plan review recorded. No Studio write authority granted.")
                elif cmd == "action_review":
                    if batch is None:
                        print("Run preview and approve_plan first.")
                        continue
                    action_req = ctx['auth'].request_action(batch.batch_id, "A1")
                    shown = ctx['auth'].preview(action_req.request_id)
                    print("EXACT ACTION:", shown.kind)
                    print("EXACT TARGET:", "/".join(shown.target))
                    print("EXPECTED SHA-256:", shown.expected_sha256)
                    print("ACTION SOURCE (fixed public sandbox test fixture):")
                    print(shown.source)
                    print("PLAN FINGERPRINT:", shown.request.plan_fingerprint)
                    print("ACTION FINGERPRINT:", shown.request.action_fingerprint)
                    print("To authorize, use authorize_action and type:", shown.authorize_phrase)
                elif cmd == "authorize_action":
                    if action_req is None:
                        print("Run action_review first.")
                        continue
                    phrase_text = input("Type exact AUTHORIZE request phrase: ")
                    ctx['auth'].authorize(action_req.request_id, confirmation=phrase_text,
                                          reviewed_action_fingerprint=action_req.action_fingerprint,
                                          reviewed_plan_fingerprint=action_req.plan_fingerprint)
                    print("Exact action review recorded. Recheck policy before preparing.")
                elif cmd == "gate":
                    if ctrl is None:
                        print("Run preview first.")
                        continue
                    decision = ctx['gate'].preflight(preview.preview_id)
                    print("Trusted gate outcome:", decision.outcome)
                    print("Action review status:", decision.review_status)
                    print("Sandbox-only controller eligible:",
                          decision.outcome == "eligible" and decision.review_status == "authorized")
                    print("General Studio writes enabled: False")
                elif cmd == "prepare":
                    if ctrl is None:
                        print("Run preview and both reviews first.")
                        continue
                    result = ctrl.prepare()
                    print("Private backup + durable prepared event:", result.transaction_id)
                    print("TARGET LOCK HELD:", ctrl.locked)
                    print("Backup ID:", result.backup_id)
                    print("Pending in Studio: False")
                elif cmd == "queue":
                    if ctrl is None:
                        print("Run preview/approve/prepare first.")
                        continue
                    typed = input(f"Type {phrase} to queue ONE fixed sandbox command: ")
                    request_id = ctrl.queue(typed)
                    print("Exact request queued:", request_id)
                    print("Now enter SAME confirmation in Studio CAS Transport Lab and click Approve pending.")
                elif cmd == "result":
                    if ctrl is None:
                        print("No prepared transaction.")
                        continue
                    result = ctrl.progress()
                    print("Durable status:", result.state)
                    print("Observed SHA-256:", result.observed_sha256)
                    print("Independent Studio attestation:", result.independently_attested)
                    print("TARGET LOCK HELD:", ctrl.locked)
                    if result.state == "unknown":
                        print("UNKNOWN — stop, inspect via read-only --audit/--recover; NEVER auto retry")
                elif cmd == "history":
                    if ctrl is None or ctx['lab']._transaction_id is None:
                        print("No transaction prepared.")
                        continue
                    for item in ctx['journal'].history(ctx['lab']._transaction_id):
                        print("#%d %s reason=%s" % (item.seq, item.state, item.reason))
                elif cmd:
                    print("Unknown command; use preview, plan_review, approve_plan, action_review, authorize_action, gate, prepare, queue, result, history, exit")
            except Exception as exc:
                if isinstance(exc, PreviewExpiredError):
                    # Do not auto-renew an expired preview or reuse approvals
                    # invisibly. The next session must reread and re-review.
                    print("PREVIEW EXPIRED: No Studio command was sent by this step.")
                    print("Exit and start a fresh session; repeat preview and both human reviews.")
                    print("If a command was previously delivered, audit/recover it before another attempt.")
                    continue
                # Never print exception data containing Luau source or tokens.
                detail = str(exc)
                safe_code = detail if len(detail) < 100 and detail.replace("_", "").isalnum() else "details_hidden"
                print("BLOCKED/UNCERTAIN:", type(exc).__name__, safe_code)
                print("Do not repeat a delivered or unknown command. See Step 18.4 protocol.")
    finally:
        if ctrl is not None:
            try:
                pending = ctrl.close()
                if pending is not None and pending.state == "unknown":
                    print("Journal state UNKNOWN — preserve transaction ID:", pending.transaction_id)
            except Exception:
                print("WARNING: failed to finalize journal; treat any prior delivery as UNKNOWN")
        cas_listener.stop()
        read_listener.close()
        print("Step 18.5B sandbox-only CLI closed. General RobloxAI Studio writes remain disabled.")


if __name__ == "__main__":
    main()
