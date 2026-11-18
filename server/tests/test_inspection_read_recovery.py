# ============================================================================
# ROBLOXAI | INSPECTION READ CHECKPOINT RECOVERY
# File: server/tests/test_inspection_read_recovery.py
# Purpose: Verify later-step recovery with fresh HTTP receipts and guarded state.
# ============================================================================

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import sqlite3
import time
from unittest.mock import Mock

import pytest

from app.services.autonomy_policy import AutonomyPolicy, policy_from_config
from app.services.grounded_inspection_run import GroundedInspectionRun
from app.services.inspection_job import InspectionJobOwner, inspection_intent_fingerprint
from app.storage.inspection_checkpoint_store import InspectionCheckpointError
from app.tools.studio_bridge import LocalStudioBridgeServer, StudioBridge
from app.tools.studio_inspection import StudioInspector
from tests.test_read_only_executor_http import TOKEN, answer, pair, post


@pytest.mark.parametrize(("mode", "step_count", "pause_at"), [
    ("match", 4, 3), ("match", 8, 7), ("changed", 4, 3),
    ("tampered", 4, 3), ("gap", 4, 3), ("later_decision", 4, 3),
])
def test_resume_after_s3_revalidates_every_saved_read(tmp_path, mode, step_count, pause_at):
    path = tmp_path / "recovery.sqlite3"
    owner = InspectionJobOwner(path)
    # This fixture checks durable recovery, not an eight-second performance
    # target. Give the real SQLite/fsync/HTTP work an explicit bounded run
    # budget and keep its simulated peer alive through that same budget.
    # Production policy defaults and all checkpoint assertions stay intact.
    policy = AutonomyPolicy(policy_from_config({
        "assistant": {"autonomy": {"max_run_seconds": 30}},
    }))
    root = ("ServerScriptService",)
    goal = "Read three observed modules"
    fingerprint = inspection_intent_fingerprint(
        policy, goal=goal, project_name="Local", root=root, depth=2,
        discover_module=False, model_settings={"select_observed_modules": True},
    )
    calls = []

    class Interrupted(Exception):
        pass

    def stop():
        raise Interrupted

    def generate(prompt, system=None):
        if not calls:
            calls.append("plan")
            return json.dumps({
                "schema_version": 1, "goal": goal, "assumptions": [], "open_questions": [],
                "steps": [
                    {"id": f"S{index}", "title": f"Inspect {index}", "description": f"Read step {index}",
                     "kind": "inspect", "depends_on": [] if index == 1 else [f"S{index - 1}"]}
                    for index in range(1, step_count + 1)
                ],
            })
        choice = json.loads(prompt)
        calls.append(choice["step_description"])
        assert "source" not in choice
        assert choice["untrusted_observed_candidates"][0]["path"][-1] in set("ABCDEFG")
        return '{"candidate":1}'

    def run_attempt(attempt, *, first):
        bridge = StudioBridge(pairing_token=TOKEN)
        server = LocalStudioBridgeServer(bridge, port=0)
        server.start()
        try:
            code, session = pair(server)
            assert code == 200
            controller = GroundedInspectionRun(
                policy, StudioInspector(bridge), Mock(return_value=Mock(generate=generate)),
                total_output_tokens=step_count * 512, output_tokens_per_call=512,
            )
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(
                    controller.run, goal, project_name="Local", root=root,
                    checkpoint_store=owner.store, job_attempt_id=attempt.attempt_id,
                    resume_source=attempt.resume_source, select_observed_modules=True,
                    pause_step=f"S{pause_at}" if first and mode != "later_decision" else None,
                    pause_saved=stop if first and mode != "later_decision" else None,
                )
                sequence = 0
                operations = []
                deadline = time.monotonic() + policy.settings.max_run_seconds + 5
                while not future.done() and time.monotonic() < deadline:
                    sequence += 1
                    code, request = post(server, "/v1/poll", {
                        "type": "poll", "session_id": session["session_id"], "sequence": sequence,
                    })
                    assert code == 200
                    if request["type"] == "idle":
                        time.sleep(0.005)
                        continue
                    operations.append(request["operation"])
                    reply = answer(request)
                    if request["operation"] == "studio.inspect_hierarchy":
                        nodes = reply["result"]["nodes"]
                        nodes[0]["child_count"] = step_count - 1
                        nodes.extend({
                            "path": [*root, name], "class_name": "ModuleScript", "child_count": 0,
                        } for name in "ABCDEFG"[:step_count - 1])
                    else:
                        assert request["target"] == [*root, "ABCDEFG"[len(operations) - 2]]
                        if not first and mode == "changed" and request["target"][-1] == "B":
                            source = "return 'changed private source'"
                            reply["result"].update(source=source, sha256=hashlib.sha256(source.encode()).hexdigest())
                        if first and mode == "later_decision" and request["target"][-1] == "C":
                            reply = answer(request, error="target_not_found")
                    sequence += 1
                    assert post(server, "/v1/result", {
                        "type": "result", "session_id": session["session_id"],
                        "sequence": sequence, "response": reply,
                    })[0] == 200
                if not future.done():
                    # A failed fixture must stop its owned worker rather
                    # than abandon the peer while a read still waits.
                    controller.cancel()
                    bridge.stop()
                    pytest.fail("Synthetic peer exceeded the controller's bounded run deadline")
                if first and mode != "later_decision":
                    with pytest.raises(Interrupted):
                        future.result(timeout=3)
                    assert len(operations) == pause_at
                    return None, operations
                return future.result(timeout=3), operations
        finally:
            server.close()

    with owner.claim(fingerprint) as original:
        if mode == "later_decision":
            with pytest.MonkeyPatch.context() as patch:
                def refuse_finish(*_):
                    raise InspectionCheckpointError("Simulated host interruption.")
                patch.setattr(owner.store, "finish", refuse_finish)
                outcome, operations = run_attempt(original, first=True)
                assert outcome.reason == "checkpoint_unavailable" and len(operations) == 4
        else:
            run_attempt(original, first=True)
        owner.store.finish_job_attempt(original.attempt_id, "interrupted")
    old_id = owner.store.get_job(original.job_id)["attempts"][0]["run_id"]
    old = owner.store.get(old_id)
    assert old["status"] == "unfinished"
    assert [step["step_id"] for step in old["historical_steps"]] == [f"S{index}" for index in range(1, pause_at + 1)]
    assert set(old["read_checkpoint_sha256"]) == {f"S{index}" for index in range(3, pause_at + 1)}
    with pytest.raises(InspectionCheckpointError, match="later read checkpoints"):
        owner.store.migrate(6)

    if mode in {"tampered", "gap"}:
        with sqlite3.connect(path) as db:
            if mode == "tampered":
                db.execute("UPDATE inspection_read_checkpoints SET evidence_sha256 = 'changed'")
            else:
                db.execute("DELETE FROM inspection_s2_checkpoints")
        db.close()
    if mode in {"tampered", "gap", "later_decision"}:
        with pytest.raises(InspectionCheckpointError):
            with owner.claim(fingerprint, resume_job=original.job_id, model_planned_resume=True):
                pytest.fail("Invalid recovery state was accepted")
        assert len(owner.store.get_job(original.job_id)["attempts"]) == 1
        return

    with owner.claim(fingerprint, resume_job=original.job_id, model_planned_resume=True) as resumed:
        assert list(resumed.resume_source.read_checkpoints()) == [f"S{index}" for index in range(2, pause_at + 1)]
        outcome, operations = run_attempt(resumed, first=False)
        owner.store.finish_job_attempt(resumed.attempt_id, outcome.status, reason=outcome.reason)
    saved = owner.store.get(outcome.inspection.run_id)
    assert owner.store.get(old_id) == old
    assert saved["discovery_checkpoint"]["refreshed_from_run_id"] == old_id
    assert "private source" not in repr(saved)
    if mode == "changed":
        assert (outcome.status, outcome.reason) == ("blocked", "resume_evidence_changed")
        assert len(operations) == 3 and len(calls) == 3
        assert [step["step_id"] for step in saved["historical_steps"]] == ["S1", "S2"]
    else:
        assert outcome.status == "completed" and outcome.model_calls == step_count
        assert len(operations) == step_count and len(calls) == step_count
        assert [step["step_id"] for step in saved["historical_steps"]] == [f"S{index}" for index in range(1, step_count + 1)]
        assert saved["read_checkpoint_sha256"]["S3"] == old["read_checkpoint_sha256"]["S3"]
