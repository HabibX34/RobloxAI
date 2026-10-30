# -----------------============================-----------------
# ROBLOXAI | STEP 17 LIVE SAFE-WRITE PREPARATION DEMO
# File: server/try_change_preview.py
# Version: 0.1.0
# Purpose: Read a real Studio script and preview one inert source edit.
# Security: NO Studio writes, no arbitrary Luau, no Ollama tool actions.
#           Optional backup creation requires explicit --backup-dir AND
#           an explicit 'backup' command; it refuses Git checkouts.
# -----------------============================-----------------

from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.assistant.orchestrator import Orchestrator
from app.assistant.planner import DevelopmentPlan, PlanStep
from app.services.action_service import ActionService, ActionValidationError, ActionStateError
from app.services.backup_vault import BackupError, BackupVault
from app.services.change_preview_service import (
    ChangeConflictError, ChangePreviewService, PreviewError,
)
from app.tools.studio_bridge import LocalStudioBridgeServer, StudioBridge, StudioBridgeError
from app.tools.studio_contract import StudioProtocolError
from app.tools.studio_inspection import StudioInspector

COMMENT = "-- RobloxAI Step 17 PREVIEW ONLY; not applied to Studio\n"


class DemoPlanner:
    """One known two-step plan, created by trusted developer code, not a model."""

    def create_plan(self, request: str, **_: object) -> DevelopmentPlan:
        return DevelopmentPlan(
            schema_version=1,
            goal="Demonstrate a hash-guarded, inert Luau source edit preview",
            assumptions=(), open_questions=(),
            steps=(
                PlanStep("S1", "Inspect current script", "Read via the existing paired plugin", "inspect", ()),
                PlanStep("S2", "Preview Luau change", "Design a change; never apply it", "implement", ("S1",)),
            ),
        )


def _build_draft(actions: ActionService, proposal_id: str, target: tuple[str, ...],
                 new_source: str, expected_sha256: str):
    """Use the actual ActionService validator; source is inert TEXT."""
    packet = {
        "schema_version": 1,
        "proposal_id": proposal_id,
        "step_id": "S2",
        "actions": [{
            "id": "A1", "kind": "studio.replace_script_source",
            "target": list(target),
            "parameters": {"source": new_source, "expected_sha256": expected_sha256},
        }],
    }
    return actions.propose_actions(
        json.dumps(packet, ensure_ascii=False),
        proposal_id=proposal_id, step_id="S2",
    )


def main() -> None:
    """Run an intentionally narrow, read-only paired Studio preview console."""
    parser = argparse.ArgumentParser(description="RobloxAI Step 17 inert Studio source previews")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--project", default="Neon Arena", help="Project label, NOT independent Studio identity")
    parser.add_argument("--target", default="ServerScriptService/CheckpointTest",
                        help="Existing script path (service/child); never a file path")
    parser.add_argument("--backup-dir", default=None,
                        help="Existing backup directory outside any Git checkout; opt-in local writes")
    args = parser.parse_args()

    target = tuple(args.target.split("/"))
    # Validate path before contacting the paired plugin or starting HTTP.
    from app.tools import studio_contract as c
    c.make_request("studio.read_script", target)

    vault = BackupVault(Path(args.backup_dir)) if args.backup_dir is not None else None
    orchestrator = Orchestrator(DemoPlanner())
    proposal = orchestrator.propose("Preview a harmless script comment", project_name=args.project)
    actions = ActionService(orchestrator)
    previews = ChangePreviewService(actions, orchestrator)
    bridge = StudioBridge()
    server = LocalStudioBridgeServer(bridge, port=args.port)
    inspector = StudioInspector(bridge)
    current = None

    try:
        server.start()
        print("RobloxAI | STEP 17 SAFE WRITE PREVIEW (READ-ONLY STUDIO)")
        print("Listening at:", f"http://127.0.0.1:{server.port}")
        print("Project label:", args.project, "| script:", "/".join(target))
        print("Pair the existing Step 14 RobloxAI plugin with this PRIVATE token:")
        print("PAIRING TOKEN:", bridge.pairing_token)
        print("Do not share the token or script source in chat/GitHub.")
        print("Writes to Roblox Studio are NOT implemented or enabled.")
        print("Local backups:", "opt-in only" if vault else "disabled")
        print("Commands: status | preview | verify | diff | backup | exit")
        while True:
            try:
                command = input("write-preview> ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                print()
                break
            if command in {"exit", "quit", "stop"}:
                break
            if command == "status":
                print("Studio plugin paired:", "YES" if bridge.connected else "NO")
                print("Change preview ready:", current is not None)
                print("Studio writes enabled: False")
                continue
            try:
                if command == "preview":
                    snapshot = inspector.read_script(target)
                    if not snapshot.success or snapshot.script is None:
                        print("Read failed:", snapshot.error)
                        continue
                    # The preview is intentionally generated by this demo,
                    # NOT by the model and NOT used as an execution command.
                    new_source = snapshot.script.source
                    if new_source and not new_source.endswith("\n"):
                        new_source += "\n"
                    new_source += COMMENT
                    batch = _build_draft(actions, proposal.proposal_id, target,
                                         new_source, snapshot.script.sha256)
                    current = previews.prepare(batch.batch_id, "A1", snapshot)
                    print("PREVIEW ONLY — cannot execute:", current.can_execute)
                    print("Script class:", current.script_class)
                    print("Baseline SHA-256:", current.expected_sha256)
                    print("Proposed SHA-256:", current.proposed_sha256)
                    print("Old/New UTF-8 bytes:", current.original_bytes, current.proposed_bytes)
                    print("Diff truncated:", current.diff_truncated)
                    print("Source/diff hidden by default. Type 'diff' to reveal privately.")
                elif command == "verify":
                    if current is None:
                        print("Run 'preview' first.")
                        continue
                    check = previews.dry_run_check(current.preview_id, inspector.read_script(target))
                    print("Fresh matching source:", check.current_source_matches)
                    print("New correlated request:", check.checked_request_id)
                    print("Can execute from this result:", check.can_execute)
                    print("A future Studio-side atomic hash compare is still required before any write.")
                elif command == "diff":
                    if current is None:
                        print("Run 'preview' first.")
                    else:
                        # Deliberately opt-in display: source may contain tokens.
                        print("SENSITIVE SOURCE DIFF (never post publicly):")
                        print(current.unified_diff)
                        if current.diff_truncated:
                            print("WARNING: diff is truncated; review complete source before authorization.")
                elif command == "backup":
                    if current is None:
                        print("Run 'preview' first.")
                    elif vault is None:
                        print("Backups disabled; restart with an explicit --backup-dir outside Git.")
                    else:
                        # Requires both explicit CLI destination and explicit
                        # interactive backup action. No writes to Studio.
                        record = vault.save(previews.get(current.preview_id))
                        print("Local backup ID:", record.backup_id)
                        print("Original source digest:", record.expected_sha256)
                        print("Sensitive source saved locally; do not commit to GitHub.")
                elif command:
                    print("Commands: status | preview | verify | diff | backup | exit")
            except (StudioBridgeError, StudioProtocolError, PreviewError,
                    ChangeConflictError, BackupError, ActionStateError, ActionValidationError,
                    ValueError, OSError) as exc:
                print("Operation blocked:", type(exc).__name__, str(exc))
    finally:
        server.close()
        print("Step 17 ended. No Studio modifications were performed.")


if __name__ == "__main__":
    main()
