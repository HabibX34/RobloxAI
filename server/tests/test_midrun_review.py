# ============================================================================
# ROBLOXAI | MIXED REVIEW PLAN AND TRUST BOUNDARY TESTS
# File: server/tests/test_midrun_review.py
# Purpose: Validate exact supported graphs, intent binding and typed evidence.
# ============================================================================

from dataclasses import asdict, replace
from datetime import datetime, timezone
import unittest
from unittest.mock import Mock

from app.assistant.orchestrator import Orchestrator
from app.assistant.planner import PlanStep
from app.services.action_service import ActionService
from app.services.approval_service import ApprovalService, proposal_fingerprint
from app.services.autonomy_policy import AutonomyPolicy, policy_from_config
from app.services.grounded_inspection_run import GroundedInspectionRun, _ModuleDiscoveryPlanner
from app.services.inspection_job import inspection_intent_fingerprint
from app.services.inspection_review_workflow import supported_review_plan
from app.services.job_runtime import JobRuntimeLimits
from app.services.operation_adapters import ReportReviewAdapter
from app.services.read_only_executor import TrustedReadOnlyExecutor, ReadStepCompletion
from app.storage.inspection_checkpoint_store import InspectionCheckpointError
from app.tools.studio_bridge import StudioBridge
from app.tools.studio_inspection import StudioInspector


class MidrunReviewTests(unittest.TestCase):
    def setUp(self):
        self.plan=_ModuleDiscoveryPlanner(True,True).create_plan('Public read/review fixture')
        self.policy=AutonomyPolicy(policy_from_config({}))

    def test_only_explicit_review_chains_are_supported(self):
        self.assertTrue(supported_review_plan(self.plan))
        self.assertTrue(supported_review_plan(self.plan,followup_only=True))
        self.assertTrue(supported_review_plan(_ModuleDiscoveryPlanner(True).create_plan('terminal')))
        self.assertFalse(supported_review_plan(_ModuleDiscoveryPlanner(True).create_plan('terminal'),followup_only=True))
        bad=[None,replace(self.plan,open_questions=('Unresolved operator question',)),
             replace(self.plan,steps=self.plan.steps[:2]),
             replace(self.plan,steps=(*self.plan.steps,PlanStep('S5','Extra','Unsupported extra work','inspect',('S4',))))]
        bad += [replace(self.plan,steps=(*self.plan.steps[:3],replace(self.plan.steps[3],kind=kind)))
                for kind in ('implement','test','design','review')]
        bad += [replace(self.plan,steps=(*self.plan.steps[:3],replace(self.plan.steps[3],depends_on=deps)))
                for deps in ((),('S2',),('S1','S3'))]
        for candidate in bad:
            with self.subTest(candidate=candidate):
                self.assertFalse(supported_review_plan(candidate))

    def test_intent_binds_the_followup_without_changing_existing_default(self):
        common=dict(goal='Public fixture',project_name='Local',root=('ServerScriptService',),depth=2,
                    discover_module=True,model_settings=None,runtime_limits=asdict(JobRuntimeLimits()),
                    durable_step_state=True,review_inspection=True)
        default=inspection_intent_fingerprint(self.policy,**common)
        self.assertEqual(default,inspection_intent_fingerprint(self.policy,**common,review_followup=False))
        self.assertNotEqual(default,inspection_intent_fingerprint(self.policy,**common,review_followup=True))
        for flags in ({'review_followup':1},{'review_followup':True,'review_inspection':False}):
            with self.subTest(flags=flags),self.assertRaises(InspectionCheckpointError):
                inspection_intent_fingerprint(self.policy,**{**common,**flags})

    def test_followup_without_explicit_review_is_refused_by_controller(self):
        with self.assertRaises(ValueError):
            GroundedInspectionRun(self.policy,StudioInspector(StudioBridge()),Mock(),review_followup=True)

    def test_forged_read_completion_cannot_satisfy_review_prerequisite(self):
        orchestrator=Orchestrator(_ModuleDiscoveryPlanner(True,True))
        proposal=orchestrator.propose('Public fixture',project_name='Local')
        executor=TrustedReadOnlyExecutor(ActionService(orchestrator),orchestrator,self.policy,StudioInspector(StudioBridge()))
        executor._completions[(proposal.proposal_id,'S3')]=ReadStepCompletion(proposal.proposal_id,'S3',
            proposal_fingerprint(proposal),'b'*64,1,datetime.now(timezone.utc))
        self.assertFalse(executor.step_completed(proposal.proposal_id,'S3'))
        self.assertFalse(executor.step_completed(proposal.proposal_id,'S4'))

    def test_review_adapter_from_another_registry_is_refused(self):
        a,b=Orchestrator(_ModuleDiscoveryPlanner(True,True)),Orchestrator(_ModuleDiscoveryPlanner(True,True))
        proposal=a.propose('Public fixture',project_name='Local')
        executor=TrustedReadOnlyExecutor(ActionService(a),a,self.policy,StudioInspector(StudioBridge()))
        adapter=ReportReviewAdapter(ApprovalService(b),lambda p:p.approval.approve_phrase)
        with self.assertRaises(ValueError):
            executor.run_inspection_plan(proposal.proposal_id,durable_step_state=True,job_attempt_id='fixture',
                checkpoint_store=Mock(),review_adapter=adapter)


if __name__=='__main__':
    unittest.main()
