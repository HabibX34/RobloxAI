# ============================================================================
# ROBLOXAI | STEP 18.5C PHASE 2 TRUSTED POLICY SCOPED CAS DEMO
# File: server/try_policy_scoped_cas.py
# Version: 0.1.0
# Purpose: Human-approved dynamic-source CAS of TWO disposable ModuleScripts
#          via real Step 18 plan/action reviews and durable scoped lab lock.
# Security: LOCAL CLI ONLY. No LLM/modeled command path; not production writing.
# ============================================================================
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from app.assistant.orchestrator import Orchestrator
from app.assistant.planner import DevelopmentPlan, PlanStep
from app.services.action_service import ActionService
from app.services.action_authorization_service import ActionAuthorizationService
from app.services.approval_service import ApprovalService
from app.services.autonomy_policy import AutonomyPolicy, DEFAULT_ENABLED_OPERATIONS, policy_from_config
from app.services.backup_vault import BackupVault
from app.services.change_preview_service import ChangePreviewService, validate_script_receipt
from app.services.policy_bound_scoped_cas import PolicyBoundScopedCASSession
from app.services.scoped_policy_receipts import ScopedPolicyReceiptStore
from app.services.scoped_cas_lab_journal import ScopedLabJournal
from app.services.scoped_cas_lab_session import ScopedCASLabSession
from app.services.trusted_write_dispatcher import TrustedWriteDispatcher
from app.services.write_target_lock import StudioTargetLock, _root
from app.tools.scoped_cas_transport import ALLOWED_TARGETS, PROJECT, LocalScopedCASTransport, ScopedCASIntent
from app.tools.studio_bridge import StudioBridge, LocalStudioBridgeServer
from app.tools.studio_inspection import StudioInspector
from try_scoped_cas_lab import _source


class ScopedHumanTestPlanner:
    """Local non-model planner for the two disposable test modules."""

    def create_plan(self, request: str, **kwargs) -> DevelopmentPlan:
        return DevelopmentPlan(1, "Review one explicit disposable scoped CAS change", (), (), (
            PlanStep("S1", "Design", "Inspect exact source and reject untrusted targets", "design", ()),
            PlanStep("S2", "Implement", "Human-approved scoped CAS in disposable place", "implement", ()),
        ))


def _environment(args):
    """Create genuine trusted registries; opt-in affects only THIS process."""
    backup = BackupVault(args.backup_dir)
    journal = ScopedLabJournal(args.journal_dir)
    policy_receipts = ScopedPolicyReceiptStore(args.policy_dir)
    lock_root = Path(args.lock_dir).expanduser().absolute()
    backup._directory()
    journal._root()
    policy_receipts._root()
    _root(lock_root)
    if len({backup.root, journal.root, policy_receipts.root, lock_root}) != 4:
        raise ValueError("four_separate_private_directories_required")
    orch = Orchestrator(ScopedHumanTestPlanner())
    approvals = ApprovalService(orch)
    orch.attach_approval_service(approvals)
    proposal = orch.propose("Human-selected disposable scoped source", project_name=PROJECT)
    actions = ActionService(orch)
    previews = ChangePreviewService(actions, orch)
    auth = ActionAuthorizationService(actions, orch)
    cfg = {"assistant": {"require_approval": True, "autonomy": {
        "enabled_operations": sorted(DEFAULT_ENABLED_OPERATIONS | {"studio.replace_script_source"}),
        "writable_projects": [PROJECT],
    }}}
    policy = AutonomyPolicy(policy_from_config(cfg))
    gate = TrustedWriteDispatcher(previews, actions, orch, policy, auth, backup)
    bridge = StudioBridge()
    reader = LocalStudioBridgeServer(bridge, port=args.read_port)
    studio = LocalScopedCASTransport(port=args.scoped_port)
    inspector = StudioInspector(bridge)
    target = ALLOWED_TARGETS[0 if args.target == "A" else 1]
    lock = StudioTargetLock(lock_root, project=PROJECT, target=target)
    return locals()


def main():
    parser = argparse.ArgumentParser(description="TWO disposable ModuleScripts only: trusted policy-bound scoped CAS")
    parser.add_argument("--target", required=True, choices=["A", "B"])
    parser.add_argument("--proposed-file", required=True, help="UTF-8 source file outside Git; human reviewed")
    parser.add_argument("--backup-dir", required=True)
    parser.add_argument("--journal-dir", required=True)
    parser.add_argument("--policy-dir", required=True)
    parser.add_argument("--lock-dir", required=True)
    parser.add_argument("--enable-disposable-scoped-policy", action="store_true")
    parser.add_argument("--read-port", type=int, default=8765)
    parser.add_argument("--scoped-port", type=int, default=8767)
    args = parser.parse_args()
    if args.scoped_port != 8767:
        parser.error("scoped_test_plugin_requires_port_8767")
    if not args.enable_disposable_scoped_policy:
        print("LAB POLICY: BLOCKED (missing --enable-disposable-scoped-policy)")
        print("General/model Studio writes DISABLED; no servers, backups or transactions opened.")
        return
    source = _source(args.proposed_file)
    ctx = _environment(args)
    reader, studio = ctx["reader"], ctx["studio"]
    batch = preview = active = controller = plan_request = action_request = None
    try:
        reader.start()
        studio.start()
        print("RobloxAI | STEP 18.5C2 TRUSTED POLICY SCOPED CAS — DISPOSABLE PLACE ONLY")
        print("Target:", "/".join(ctx["target"]))
        print("LAB POLICY: ENABLED for this human-operated process only")
        print("General/model Studio writes: DISABLED")
        print("Read-only Bridge port:", reader.port, "TOKEN:", ctx["bridge"].pairing_token)
        print("Scoped Studio CAS port:", studio.port, "TOKEN:", studio.coordinator.pairing_token_for_local_console_only)
        print("Treat tokens as private and never paste them into chat or GitHub.")
        print("Commands: status | preview | plan_review | approve_plan | action_review | authorize_action")
        print("          gate | prepare | queue | result | history | exit")
        while True:
            try:
                cmd = input("policy-scoped> ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                print("\nEnding local session; in-flight commands remain uncertain until reconciled.")
                break
            if cmd in {"exit", "quit"}:
                break
            try:
                if cmd == "status":
                    print("Read paired:", ctx["bridge"].connected)
                    print("Scoped paired:", studio.coordinator.status().paired)
                    print("Exact target lock held:", ctx["lock"].held)
                    print("General/model Studio writes: False")
                elif cmd == "preview":
                    if preview is not None:
                        print("One scoped proposal per session; no replacement preview.")
                        continue
                    read = ctx["inspector"].read_script(ctx["target"], timeout=20)
                    old, digest, script_class, _ = validate_script_receipt(
                        read, ctx["target"], clock=lambda: datetime.now(timezone.utc), max_age_seconds=60)
                    if script_class != "ModuleScript":
                        raise ValueError("disposable_target_must_be_ModuleScript")
                    # Validate BEFORE submitting to ActionService. The trusted
                    # preview's source (not this variable) drives CAS execution.
                    ScopedCASIntent.for_disposable_test(ctx["target"], old, source)
                    payload = {"schema_version": 1, "proposal_id": ctx["proposal"].proposal_id,
                               "step_id": "S2", "actions": [{"id": "A1", "kind": "studio.replace_script_source",
                               "target": list(ctx["target"]), "parameters": {
                                   "source": source, "expected_sha256": digest}}]}
                    batch = ctx["actions"].propose_actions(json.dumps(payload),
                                                            proposal_id=ctx["proposal"].proposal_id, step_id="S2")
                    preview = ctx["previews"].prepare(batch.batch_id, "A1", read)
                    approved_intent = ScopedCASIntent.for_disposable_test(
                        preview.target, preview.original_source, preview.proposed_source)
                    active = ScopedCASLabSession(inspector=ctx["inspector"], coordinator=studio.coordinator,
                                                 backup=ctx["backup"], journal=ctx["journal"],
                                                 lock=ctx["lock"], intent=approved_intent)
                    controller = PolicyBoundScopedCASSession(
                        ctx["gate"], ctx["previews"], active, ctx["policy_receipts"], preview.preview_id)
                    print("Trusted preview:", controller.preview_id)
                    print("Exact target:", "/".join(preview.target))
                    print("Original SHA-256:", preview.expected_sha256)
                    print("Proposed SHA-256:", preview.proposed_sha256)
                    print("Full source/diff requires action_review before authorization.")
                elif cmd == "plan_review":
                    if preview is None:
                        print("Run preview first."); continue
                    plan_request = ctx["orch"].request_review(ctx["proposal"].proposal_id, step_id="S2")
                    shown = ctx["orch"].preview_review(ctx["proposal"].proposal_id, plan_request.request_id)
                    print("PLAN:", shown.goal)
                    for step in shown.steps: print("STEP:", step)
                    print("Plan fingerprint:", shown.request.fingerprint)
                    print("To approve, type in approve_plan:", shown.approve_phrase)
                elif cmd == "approve_plan":
                    if plan_request is None:
                        print("Run plan_review first."); continue
                    typed = input("Type exact APPROVE request phrase: ")
                    ctx["orch"].approve_review(ctx["proposal"].proposal_id, plan_request.request_id,
                                                confirmation=typed, reviewed_fingerprint=plan_request.fingerprint)
                    print("Trusted plan review recorded; no write permission granted.")
                elif cmd == "action_review":
                    if batch is None:
                        print("Run preview and plan review first."); continue
                    action_request = ctx["auth"].request_action(batch.batch_id, "A1")
                    shown = ctx["auth"].preview(action_request.request_id)
                    print("EXACT ACTION:", shown.kind)
                    print("EXACT TARGET:", "/".join(shown.target))
                    print("EXPECTED SHA-256:", shown.expected_sha256)
                    print("=== FULL REVIEWED SOURCE ===")
                    print(shown.source)
                    print("=== END SOURCE ===")
                    print("PLAN FINGERPRINT:", shown.request.plan_fingerprint)
                    print("ACTION FINGERPRINT:", shown.request.action_fingerprint)
                    print("To authorize, type in authorize_action:", shown.authorize_phrase)
                elif cmd == "authorize_action":
                    if action_request is None:
                        print("Run action_review first."); continue
                    typed = input("Type exact AUTHORIZE request phrase: ")
                    ctx["auth"].authorize(action_request.request_id, confirmation=typed,
                                          reviewed_action_fingerprint=action_request.action_fingerprint,
                                          reviewed_plan_fingerprint=action_request.plan_fingerprint)
                    print("Exact human action authorization recorded.")
                elif cmd == "gate":
                    if controller is None:
                        print("Run preview and reviews first."); continue
                    if controller.ensure_fresh_preview():
                        preview = ctx["previews"].get(controller.preview_id)
                        print("Expired reviewed preview renewed ONLY after identical authenticated source read.")
                    s = controller.status()
                    print("Trusted policy:", s.outcome)
                    print("Exact target:", "/".join(s.target))
                    print("General Studio writes: False")
                elif cmd == "prepare":
                    if controller is None:
                        print("Run preview and two human reviews first."); continue
                    state = controller.prepare()
                    print("Private backup + journal prepared:", state.transaction_id)
                    print("TARGET LOCK HELD:", state.lock_held)
                    print("Policy receipt saved outside Git; no Studio mutation queued.")
                elif cmd == "queue":
                    if controller is None:
                        print("Run preview and prepare first."); continue
                    phrase = active.intent.console_confirmation
                    typed = input("Type " + phrase + " to queue ONE reviewed action: ")
                    request_id = controller.queue(typed)
                    print("Queued exact request:", request_id)
                    print("Inside Studio, review full source and type:", active.intent.studio_confirmation)
                    print("Then click Approve pending source change.")
                elif cmd == "result":
                    if controller is None:
                        print("No trusted scoped transaction prepared."); continue
                    state = controller.progress()
                    print("Durable status:", state.state)
                    print("Observed hash:", state.observed_sha256)
                    print("TARGET LOCK HELD:", state.lock_held)
                    print("Independent Studio attestation:", state.independently_attested)
                    if state.state == "unknown":
                        print("UNKNOWN: no retry; use Phase 1 scoped offline audit/read-only recovery.")
                elif cmd == "history":
                    if active is None or active.txid is None:
                        print("No journal transaction yet."); continue
                    for row in ctx["journal"].history(active.txid):
                        print(row["seq"], row["state"])
                else:
                    print("Unknown command. Review plan and action before prepare and queue.")
            except Exception as exc:
                detail = str(exc)
                safe_detail = detail if len(detail) <= 100 and detail.replace("_", "").isalnum() else "details_hidden"
                print("BLOCKED/UNCERTAIN:", type(exc).__name__, safe_detail)
                print("Never retry delivered or unknown requests. Audit and reconcile read-only.")
    finally:
        if controller is not None:
            try:
                controller.close()
            except Exception:
                print("WARNING: journal finalization could not be confirmed; treat pending as UNKNOWN")
        studio.stop()
        reader.close()
        print("Scoped policy lab closed; production Studio writes remain DISABLED.")

if __name__ == "__main__":
    main()
