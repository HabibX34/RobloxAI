# ============================================================================
# ROBLOXAI | STEP 18.5D TRUSTED SCOPED DISPATCH CLI
# File: server/try_trusted_scoped_dispatch.py
# Version: 0.1.0
# Purpose: Demonstrate a registry-bound write dispatch in disposable Studio.
# Security: Explicit local opt-in, full human plan/action/dispatch/Studio review.
#           NO model, production writer, HTTP write/queue endpoint or auto retry.
# ============================================================================
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone

from app.services.change_preview_service import ChangePreviewService, validate_script_receipt
from app.services.trusted_write_dispatcher import TrustedWriteDispatcher
from app.services.trusted_scoped_dispatch_adapter import TrustedScopedDispatchAdapter
from app.tools.scoped_cas_transport import ScopedCASIntent
from try_policy_scoped_cas import _environment
from try_scoped_cas_lab import _source


def main():
    parser = argparse.ArgumentParser(
        description="STEP 18.5D: trusted registered action dispatch to two disposable ModuleScripts")
    parser.add_argument("--target", required=True, choices=["A", "B"])
    parser.add_argument("--proposed-file", required=True,
                        help="Local UTF-8 source used ONLY to create the reviewed registered action")
    parser.add_argument("--backup-dir", required=True)
    parser.add_argument("--journal-dir", required=True)
    parser.add_argument("--policy-dir", required=True)
    parser.add_argument("--lock-dir", required=True)
    parser.add_argument("--enable-disposable-trusted-dispatch", action="store_true")
    parser.add_argument("--read-port", type=int, default=8765)
    parser.add_argument("--scoped-port", type=int, default=8767)
    args = parser.parse_args()
    if args.scoped_port != 8767:
        parser.error("scoped_test_plugin_requires_port_8767")
    if not args.enable_disposable_trusted_dispatch:
        print("DISPATCH POLICY: BLOCKED (missing --enable-disposable-trusted-dispatch)")
        print("General/model Studio writes DISABLED; no listeners, backups or transactions opened.")
        return
    source = _source(args.proposed_file)
    ctx = _environment(args)
    # Phase 2's default preview TTL is 120s. The trusted human review flow
    # needs a bounded 15-minute window; source/policy still revalidated before
    # journal preparation and Studio delivery, and never silently renewed.
    ctx["previews"] = ChangePreviewService(ctx["actions"], ctx["orch"], ttl_seconds=900)
    ctx["gate"] = TrustedWriteDispatcher(ctx["previews"], ctx["actions"], ctx["orch"],
                                         ctx["policy"], ctx["auth"], ctx["backup"])
    reader, studio = ctx["reader"], ctx["studio"]
    dispatcher = TrustedScopedDispatchAdapter(
        gate=ctx["gate"], previews=ctx["previews"],
        inspector=ctx["inspector"], coordinator=studio.coordinator,
        backup=ctx["backup"], journal=ctx["journal"],
        receipts=ctx["policy_receipts"], lock_dir=args.lock_dir,
        enable_disposable_lab=True,
    )
    batch = preview = plan_request = action_request = binding = None
    try:
        reader.start()
        studio.start()
        print("RobloxAI | STEP 18.5D TRUSTED SCOPED DISPATCH — DISPOSABLE PLACE ONLY")
        print("Target:", "/".join(ctx["target"]))
        print("General/model Studio writes: DISABLED")
        print("READ-ONLY Bridge port:", reader.port, "TOKEN:", ctx["bridge"].pairing_token)
        print("Scoped Studio Lab port:", studio.port,
              "TOKEN:", studio.coordinator.pairing_token_for_local_console_only)
        print("Tokens are PRIVATE. Never paste them into chats or GitHub.")
        print("Commands: status | preview | plan_review | approve_plan | action_review | authorize_action")
        print("          gate | bind | prepare | queue | result | history | exit")
        while True:
            try:
                cmd = input("trusted-dispatch> ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                print("\nClosing; any unfinished transaction requires read-only reconciliation.")
                break
            if cmd in {"exit", "quit"}:
                break
            try:
                if cmd == "status":
                    print("Read paired:", ctx["bridge"].connected)
                    print("Scoped paired:", studio.coordinator.status().paired)
                    print("Target lock held:", dispatcher.lock_held)
                    print("Registered dispatch:", binding.dispatch_id if binding else "none")
                    print("General/model Studio writes enabled: False")
                elif cmd == "preview":
                    if preview is not None:
                        print("One exact registered action per trusted dispatch session.")
                        continue
                    read = ctx["inspector"].read_script(ctx["target"], timeout=20)
                    old, digest, script_class, _ = validate_script_receipt(
                        read, ctx["target"], clock=lambda: datetime.now(timezone.utc), max_age_seconds=60)
                    if script_class != "ModuleScript":
                        raise ValueError("disposable_target_must_be_ModuleScript")
                    ScopedCASIntent.for_disposable_test(ctx["target"], old, source)
                    payload = {"schema_version": 1, "proposal_id": ctx["proposal"].proposal_id,
                               "step_id": "S2", "actions": [{"id": "A1",
                               "kind": "studio.replace_script_source",
                               "target": list(ctx["target"]), "parameters": {
                                   "source": source, "expected_sha256": digest}}]}
                    batch = ctx["actions"].propose_actions(json.dumps(payload),
                        proposal_id=ctx["proposal"].proposal_id, step_id="S2")
                    preview = ctx["previews"].prepare(batch.batch_id, "A1", read)
                    print("Trusted registered preview:", preview.preview_id)
                    print("Exact target:", "/".join(preview.target))
                    print("Baseline SHA-256:", preview.expected_sha256)
                    print("Proposed SHA-256:", preview.proposed_sha256)
                    print("Next: human plan_review + approve_plan + action_review + authorize_action.")
                elif cmd == "plan_review":
                    if preview is None:
                        print("Run preview first."); continue
                    if plan_request is not None:
                        print("Plan review already requested; use approve_plan."); continue
                    plan_request = ctx["orch"].request_review(ctx["proposal"].proposal_id, step_id="S2")
                    shown = ctx["orch"].preview_review(ctx["proposal"].proposal_id, plan_request.request_id)
                    print("PLAN:", shown.goal)
                    for step in shown.steps: print("STEP:", step)
                    print("Plan fingerprint:", shown.request.fingerprint)
                    print("Use approve_plan; type:", shown.approve_phrase)
                elif cmd == "approve_plan":
                    if plan_request is None:
                        print("Run plan_review first."); continue
                    typed = input("Type exact APPROVE request phrase: ")
                    ctx["orch"].approve_review(ctx["proposal"].proposal_id, plan_request.request_id,
                                                confirmation=typed, reviewed_fingerprint=plan_request.fingerprint)
                    print("Trusted plan decision recorded; no write authority granted.")
                elif cmd == "action_review":
                    if batch is None:
                        print("Run preview and plan_review first."); continue
                    if action_request is not None:
                        print("Action review already requested; use authorize_action."); continue
                    action_request = ctx["auth"].request_action(batch.batch_id, "A1")
                    shown = ctx["auth"].preview(action_request.request_id)
                    print("EXACT ACTION:", shown.kind)
                    print("EXACT TARGET:", "/".join(shown.target))
                    print("EXPECTED SHA-256:", shown.expected_sha256)
                    print("=== FULL ACTION SOURCE FOR HUMAN REVIEW ===")
                    print(shown.source)
                    print("=== END SOURCE ===")
                    print("Plan fingerprint:", shown.request.plan_fingerprint)
                    print("Action fingerprint:", shown.request.action_fingerprint)
                    print("Use authorize_action; type:", shown.authorize_phrase)
                elif cmd == "authorize_action":
                    if action_request is None:
                        print("Run action_review first."); continue
                    typed = input("Type exact AUTHORIZE request phrase: ")
                    ctx["auth"].authorize(action_request.request_id, confirmation=typed,
                        reviewed_action_fingerprint=action_request.action_fingerprint,
                        reviewed_plan_fingerprint=action_request.plan_fingerprint)
                    print("Exact registered action authorized for review only.")
                elif cmd == "gate":
                    if preview is None:
                        print("Run preview and both reviews first."); continue
                    s = ctx["gate"].preflight(preview.preview_id, scope_id=None)
                    print("Trusted policy:", s.outcome)
                    print("Human action status:", s.review_status)
                    print("General Studio writes: False")
                elif cmd == "bind":
                    if preview is None:
                        print("Run preview and both human reviews first."); continue
                    if binding is not None:
                        print("One dispatch binding per session; cannot rebind."); continue
                    binding = dispatcher.bind(preview_id=preview.preview_id,
                                               batch_id=batch.batch_id, action_id="A1")
                    print("Bound exact trusted action:", binding.dispatch_id)
                    print("Target:", "/".join(binding.target))
                    print("Baseline SHA-256:", binding.expected_sha256)
                    print("Proposed SHA-256:", binding.proposed_sha256)
                    print("Expires:", binding.expires_at.isoformat())
                    print("No Studio mutation or backup has occurred. Next: prepare.")
                elif cmd == "prepare":
                    if binding is None:
                        print("Use bind after both human authorizations."); continue
                    typed = input("Type " + binding.confirmation_phrase + " to PREPARE reviewed dispatch: ")
                    state = dispatcher.prepare(binding.dispatch_id, confirmation=typed)
                    print("Private backup + durable journal prepared:", state.transaction_id)
                    print("TARGET LOCK HELD:", state.lock_held)
                    print("Policy receipt saved outside Git. No Studio command queued.")
                elif cmd == "queue":
                    if binding is None:
                        print("Run prepare first."); continue
                    phrase = "QUEUE " + binding.proposed_sha256[:12].upper()
                    typed = input("Type " + phrase + " to queue ONE bound action: ")
                    rid = dispatcher.queue(binding.dispatch_id, confirmation=typed)
                    print("Queued one-shot Studio CAS request:", rid)
                    print("INSIDE Studio, review FULL source and type:",
                          "WRITE " + binding.proposed_sha256[:12].upper())
                    print("Click Approve pending source change. Never auto-executes.")
                elif cmd == "result":
                    if binding is None:
                        print("No binding prepared."); continue
                    state = dispatcher.progress(binding.dispatch_id)
                    print("Durable status:", state.state)
                    print("Observed hash:", state.observed_sha256)
                    print("TARGET LOCK HELD:", state.lock_held)
                    print("Independent Studio attestation:", state.independently_attested)
                    if state.state == "unknown":
                        print("UNKNOWN: never retry; use scoped journal offline audit and read-only recovery.")
                elif cmd == "history":
                    if binding is None or dispatcher.transaction_id is None:
                        print("No transaction history."); continue
                    for seq, state in dispatcher.history(binding.dispatch_id):
                        print(seq, state)
                else:
                    print("Unknown command. Use the listed trusted human review sequence.")
            except Exception as exc:
                detail = str(exc)
                safe_detail = detail if len(detail) <= 100 and detail.replace("_", "").isalnum() else "details_hidden"
                print("BLOCKED/UNCERTAIN:", type(exc).__name__, safe_detail)
                print("No automatic retry. Audit and reconcile unknown transactions read-only.")
    finally:
        try:
            dispatcher.close()
        except Exception:
            print("WARNING: durable closure unknown. Audit before any retry.")
        studio.stop()
        reader.close()
        print("Trusted scoped dispatch lab closed. General/model Studio writes DISABLED.")


if __name__ == "__main__":
    main()
