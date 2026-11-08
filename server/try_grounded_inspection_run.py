# ============================================================================
# ROBLOXAI | GROUNDED INSPECTION RUN DEMO
# File: server/try_grounded_inspection_run.py
# Purpose: Exercise planning and evidence-grounded reads using the existing Bridge.
# ============================================================================

from __future__ import annotations

import argparse
from contextlib import ExitStack
import json

from app.core.config import load_config
from app.llm.ollama_provider import OllamaProvider
from app.services.autonomy_policy import AutonomyPolicy, policy_from_config
from app.services.grounded_inspection_run import GroundedInspectionRun
from app.services.inspection_job import InspectionJobOwner, inspection_intent_fingerprint
from app.services.inspection_question_review import read_operator_answers
from app.services.write_target_lock import TargetLockError
from app.storage.inspection_checkpoint_store import InspectionCheckpointError, InspectionCheckpointStore
from app.tools.studio_bridge import LocalStudioBridgeServer, StudioBridge
from app.tools.studio_contract import StudioProtocolError
from app.tools.studio_inspection import StudioInspector


def main() -> int:
    parser = argparse.ArgumentParser(description="Run one scoped, read-only Studio inspection.")
    intent = parser.add_mutually_exclusive_group(required=True)
    intent.add_argument("--goal", help="Describe the read-only objective for the model planner")
    intent.add_argument("--discover-module", action="store_true",
                        help="Inspect the selected hierarchy and read its first observed ModuleScript")
    parser.add_argument("--project", required=True, help="Operator-selected project label")
    parser.add_argument("--root", required=True, help="Exact Studio service or slash-separated subtree")
    parser.add_argument("--depth", type=int, default=2)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--checkpoint-db", help="Optional existing folder's inspection database path")
    jobs = parser.add_mutually_exclusive_group()
    jobs.add_argument("--durable-job", action="store_true", help="Create an exclusively owned read-only job")
    jobs.add_argument("--restart-job", metavar="JOB_ID", help="Restart an interrupted job from fresh evidence")
    jobs.add_argument("--resume-job", metavar="JOB_ID", help="Resume after revalidating saved read checkpoints")
    jobs.add_argument("--answer-questions", metavar="JOB_ID", help="Replan a blocked question job using explicit operator answers")
    parser.add_argument("--answers-file", help="UTF-8 JSON object mapping the saved Q1, Q2, ... IDs to answers")
    parser.add_argument('--review-module', metavar='PATH',
                        help='With question answers, explicitly continue S1/S2 using this freshly observed ModuleScript')
    pause = parser.add_mutually_exclusive_group()
    pause.add_argument("--pause-after-s1", "--pause-after-discovery", action="store_true",
                        help="Wait for operator input after saving S1 of a new durable read-only job")
    pause.add_argument("--pause-after-s2", action="store_true",
                       help="Wait after S2 of a new model-planned job with at least three inspection steps")
    pause.add_argument("--pause-after-step", choices=[f"S{index}" for index in range(1, 8)],
                       help="Wait after a saved intermediate read checkpoint")
    pause.add_argument('--pause-after-review', action='store_true',
                       help='Pause after committed S3 review of a NEW follow-up inspection job')
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--s3-select-module", action="store_true",
                        help="Use a model-selected observed unread ModuleScript for S3 of a three-step job")
    selection.add_argument("--select-observed-modules", action="store_true",
                           help="Select observed unread ModuleScripts by number for later inspection steps")
    parser.add_argument("--output-tokens", type=int, default=8192, help="Total reserved output tokens")
    parser.add_argument("--tokens-per-call", type=int, default=2048, help="Output cap for each model call")
    parser.add_argument('--cumulative-job-budget', action='store_true',
                        help='Persist job-wide reservations and a deadline including pauses/restarts')
    parser.add_argument('--job-input-chars', type=int, default=262144,
                        help='Cumulative prompt/system character limit with --cumulative-job-budget')
    parser.add_argument('--durable-step-state', action='store_true',
                        help='Persist dependency step starts and verified checkpoints; requires cumulative job budget')
    parser.add_argument('--review-inspection', action='store_true',
                        help='Add an explicit terminal review of observed discovery/read evidence')
    parser.add_argument('--review-followup', action='store_true',
                        help='After S3 report review, read one different observed module within the same scope')
    parser.add_argument('--interruptible-transports', action='store_true',
                        help='Withdraw pending reads and stop the owned model HTTP worker on stop/deadline')
    args = parser.parse_args()
    durable = args.durable_job or args.restart_job is not None or args.resume_job is not None or args.answer_questions is not None
    if (args.answer_questions is None) != (args.answers_file is None):
        parser.error('--answer-questions requires --answers-file, and vice versa')
    if args.answer_questions is not None and args.discover_module:
        parser.error('Question answers require --goal')
    if args.review_module is not None and (args.answer_questions is None or args.s3_select_module):
        parser.error('--review-module requires --answer-questions and cannot use --s3-select-module')
    if durable and not args.checkpoint_db:
        parser.error("durable jobs require --checkpoint-db")
    if args.cumulative_job_budget and not durable:
        parser.error('--cumulative-job-budget requires a durable job mode')
    if args.interruptible_transports and not args.cumulative_job_budget:
        parser.error('--interruptible-transports requires --cumulative-job-budget')
    if args.durable_step_state and not args.cumulative_job_budget:
        parser.error('--durable-step-state requires --cumulative-job-budget')
    if args.review_followup and not args.review_inspection:
        parser.error('--review-followup requires --review-inspection')
    if args.pause_after_review and (not args.durable_job or not args.review_followup):
        parser.error('--pause-after-review requires --durable-job and --review-followup')
    if args.review_inspection and (not args.discover_module or not args.durable_step_state):
        parser.error('--review-inspection requires --discover-module and --durable-step-state')
    if not args.cumulative_job_budget and args.job_input_chars != 262144:
        parser.error('--job-input-chars requires --cumulative-job-budget')
    if not 1 <= args.job_input_chars <= 4194304:
        parser.error('--job-input-chars must be between 1 and 4194304')
    if args.pause_after_s1 and not args.durable_job:
        parser.error("--pause-after-s1 requires --durable-job")
    if args.pause_after_s2 and (not args.durable_job or args.discover_module):
        parser.error("--pause-after-s2 requires --durable-job and --goal")
    if args.pause_after_step is not None and (not args.durable_job or args.discover_module):
        parser.error("--pause-after-step requires --durable-job and --goal")
    if (args.s3_select_module or args.select_observed_modules) and (not durable or args.discover_module):
        parser.error("Module selection requires a durable model-planned job")
    if not 1 <= args.tokens_per_call <= args.output_tokens <= 65536:
        parser.error("expected positive model token limits, per call <= total <= 65536")

    config = load_config()
    llm = config["llm"]
    policy = AutonomyPolicy(policy_from_config(config))
    from app.services.job_runtime import DurableJobRuntime, JobRuntimeBudgetError, JobRuntimeLimits
    runtime_limits = JobRuntimeLimits(
        actions=policy.settings.max_actions_per_run,
        model_calls=min(64, args.output_tokens // args.tokens_per_call),
        output_tokens=args.output_tokens, input_characters=args.job_input_chars,
        retries_per_step=policy.settings.max_retries_per_step, seconds=policy.settings.max_run_seconds,
    ) if args.cumulative_job_budget else None
    store = InspectionCheckpointStore(args.checkpoint_db) if args.checkpoint_db else None

    def make_model(limit: int, seconds: float) -> OllamaProvider:
        # This run owns each provider instance. The normal chat provider
        # keeps its configured generation settings and timeout.
        from app.llm.interruptible_ollama import InterruptibleOllamaProvider
        provider = InterruptibleOllamaProvider if args.interruptible_transports else OllamaProvider
        return provider(
            base_url=llm["base_url"], model=llm["model"],
            timeout_seconds=min(llm["timeout_seconds"], seconds),
            generation={**config["generation"], "num_predict": limit},
            json_mode=True,
        )

    goal = args.goal if not args.discover_module else "Inspect the hierarchy and read one observed ModuleScript."
    if args.review_followup:
        goal = 'Inspect the hierarchy, review the first read report, then read another observed ModuleScript.'
    root = tuple(args.root.split("/"))
    cleanup = ExitStack()
    attempt = None
    server = None
    run = None
    runtime = None

    def interrupt_attempt(reason: str) -> None:
        if attempt is not None and store is not None:
            try:
                if runtime is not None:
                    runtime.transition('interrupted')
                store.finish_job_attempt(attempt.attempt_id, "interrupted", reason=reason)
            except InspectionCheckpointError:
                print("Attempt status could not be finalized. Inspect job history before retrying.")

    def pause_after_s1() -> None:
        input("S1 checkpoint saved. Press Ctrl+C to interrupt for resume, or Enter to continue: ")

    def pause_after_review():
        input('S3 review checkpoint saved. Press Ctrl+C to interrupt for fresh review on resume, or Enter to continue: ')

    def review_report(preview):
        print('OBSERVED READ REPORT REVIEW — no action or write authorization.', flush=True)
        if args.review_followup:
            print('This report review is a prerequisite for one further scoped read; current policy and evidence checks still apply.', flush=True)
        print('Plan fingerprint:', preview.approval.request.fingerprint, flush=True)
        print('Observed report digest:', preview.subject_sha256, flush=True)
        for step, operation, target, digest in preview.observations:
            print(f'{step}: {operation} {"/".join(target)} | receipt {digest}', flush=True)
        for step_id, title, description, dependencies in preview.approval.steps:
            print(f'{step_id}: {title} | {description}', flush=True)
        print('Approve phrase:', preview.approval.approve_phrase, flush=True)
        print('Reject phrase:', preview.approval.reject_phrase, flush=True)
        return input('Paste one exact phrase, or press Ctrl+C to interrupt for fresh review on resume: ')

    def pause_after_s2() -> None:
        input("S2 checkpoint saved. Press Ctrl+C to interrupt for resume, or Enter to continue: ")

    def pause_after_step() -> None:
        input(f"{args.pause_after_step} checkpoint saved. Press Ctrl+C to interrupt for resume, or Enter to continue: ")

    try:
        answers = read_operator_answers(args.answers_file) if args.answers_file is not None else None
        module_choice = tuple(args.review_module.split('/')) if args.review_module is not None else None
        if module_choice is not None:
            from app.tools import studio_contract as contract
            module_choice = contract.make_request('studio.read_script', module_choice).target
            if module_choice[:len(root)] != root or len(module_choice) <= len(root):
                raise ValueError('The explicit module choice is outside the selected inspection scope.')
        if durable:
            owner = InspectionJobOwner(args.checkpoint_db)
            store = owner.store
            fingerprint = inspection_intent_fingerprint(
                policy, goal=goal, project_name=args.project, root=root, depth=args.depth,
                discover_module=args.discover_module,
                runtime_limits=runtime_limits.__dict__ if runtime_limits else None,
                durable_step_state=args.durable_step_state,
                review_inspection=args.review_inspection, review_followup=args.review_followup,
                interruptible_transports=args.interruptible_transports,
                model_settings=None if args.discover_module else {
                    "base_url": llm["base_url"], "model": llm["model"], "timeout": llm["timeout_seconds"],
                    "generation": {**config["generation"], "num_predict": args.tokens_per_call},
                    "output_budget": args.output_tokens,
                    **({"s3_select_module": True} if args.s3_select_module else {}),
                    **({"select_observed_modules": True} if args.select_observed_modules else {}),
                },
            )
            attempt = cleanup.enter_context(owner.claim(
                fingerprint, restart_job=args.restart_job, resume_job=args.resume_job,
                model_planned_resume=not args.discover_module or args.review_inspection,
                answer_job=args.answer_questions, answers=answers,
                module_choice=module_choice,
            ))
            print("Inspection job ID:", attempt.job_id, flush=True)
            print("Inspection attempt ID:", attempt.attempt_id, flush=True)
            if runtime_limits is not None:
                # Initialize before pairing: setup and operator pauses count
                # against the one persisted wall-clock deadline.
                runtime = DurableJobRuntime(store, attempt.attempt_id, runtime_limits)
        bridge = StudioBridge()
        server = LocalStudioBridgeServer(bridge, port=args.port)
        server.start()
        print(f"RobloxAI grounded inspection | http://127.0.0.1:{server.port}")
        print("Local pairing token:", bridge.pairing_token)
        input("Pair the read-only Bridge in Studio, then press Enter to start: ")
        if not bridge.connected:
            interrupt_attempt("bridge_unpaired")
            print("Pair the Studio Bridge before starting the inspection.")
            return 1
        run = GroundedInspectionRun(
            policy, StudioInspector(bridge), make_model,
            total_output_tokens=args.output_tokens, output_tokens_per_call=args.tokens_per_call,
            discover_module=args.discover_module,
            runtime=runtime,
            durable_step_state=args.durable_step_state,
            review_inspection=args.review_inspection, review_followup=args.review_followup,
            interruptible_transports=args.interruptible_transports,
            review_callback=review_report if args.review_inspection else None,
        )
        result = run.run(
            goal, project_name=args.project, root=root, depth=args.depth,
            checkpoint_store=store, job_attempt_id=attempt.attempt_id if attempt else None,
            resume_source=attempt.resume_source if attempt else None,
            question_review=attempt.question_review if attempt else None,
            discovery_saved=pause_after_s1 if args.pause_after_s1 else None,
            review_saved=pause_after_review if args.pause_after_review else None,
            s2_saved=pause_after_s2 if args.pause_after_s2 else None,
            select_s3_module=args.s3_select_module,
            select_observed_modules=args.select_observed_modules,
            pause_step=args.pause_after_step,
            pause_saved=pause_after_step if args.pause_after_step is not None else None,
        )
        inspection = result.inspection
        if attempt is not None and store is not None:
            status = "interrupted" if result.reason == "checkpoint_unavailable" else result.status
            store.finish_job_attempt(attempt.attempt_id, status, reason=result.reason)
        print(json.dumps({
            "inspection_status": result.status,
            "reason": result.reason,
            "planning_failure": result.planning_failure,
            "draft_failure": result.draft_failure,
            **({'model_transport_reports': run.model_transport_reports} if args.interruptible_transports else {}),
            **({'observed_reads': run.observed_reads} if args.review_followup else {}),
            "model_calls": result.model_calls,
            "model_output_tokens_reserved": result.model_output_tokens_reserved,
            "planned_steps": [
                {"id": step.id, "kind": step.kind, "depends_on": step.depends_on}
                for step in result.proposal.plan.steps
            ] if result.proposal else [],
            "open_questions": result.proposal.plan.open_questions if result.proposal else (),
            "job_id": attempt.job_id if attempt else None,
            "attempt_id": attempt.attempt_id if attempt else None,
            "run_id": inspection.run_id if inspection else None,
            "completed_steps": [step.id for step in result.proposal.plan.steps
                                if step.id in {c.step_id for c in (*inspection.completions, *inspection.operation_completions)}]
                               if inspection and result.proposal else [],
            **({'reviewed_steps': [step.step_id for step in inspection.operation_completions]}
               if args.review_inspection and inspection else {}),
            "stopped_at": inspection.stopped_at if inspection else None,
            "read_failure": inspection.read_failure if inspection else None,
            "actions_reserved": inspection.budget.actions_reserved if inspection else 0,
            **({'job_runtime': runtime.snapshot()} if runtime is not None else {}),
        }, indent=2))
        return 0 if result.status == "completed" else 1
    except (EOFError, KeyboardInterrupt):
        interrupt_attempt("operator_interrupted")
        print("\nInspection stopped by operator.")
        return 130
    except JobRuntimeBudgetError as exc:
        if attempt is not None and store is not None:
            store.finish_job_attempt(attempt.attempt_id, 'budget_exhausted', reason=exc.code)
        print('Inspection setup refused:', exc.code)
        return 1
    except (ValueError, StudioProtocolError, InspectionCheckpointError, TargetLockError) as exc:
        print("Inspection setup refused:", exc)
        return 1
    finally:
        try:
            if run is not None:
                run.cancel()
            if server is not None:
                server.close()
        finally:
            cleanup.close()


if __name__ == "__main__":
    raise SystemExit(main())
