# ============================================================================
# ROBLOXAI | MID-RUN REPORT REVIEW HTTP AND RECOVERY TESTS
# File: server/tests/test_midrun_review_http.py
# Purpose: Check review-dependent reads and fresh mixed-operation recovery.
# ============================================================================

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import asdict, replace
import hashlib
import json
import sqlite3
import time
import unittest
from unittest.mock import Mock, patch

from app.services.autonomy_policy import AutonomyPolicy, policy_from_config
from app.services.grounded_inspection_run import GroundedInspectionRun
from app.services.inspection_job import inspection_intent_fingerprint
from app.services.job_runtime import DurableJobRuntime, JobRuntimeLimits
from app.services.read_only_executor import ReadStepCompletion
from datetime import datetime, timezone
from app.storage.inspection_checkpoint_store import InspectionCheckpointError
from app.tools.studio_inspection import StudioInspector
from tests import test_job_runtime_http as base
from tests import test_inspection_question_review as peer


class MidrunHarness:
    def __init__(self, case):
        self.case = case
        self.fixture = base.RuntimeHTTPTests()
        self.fixture.setUp()
        case.addCleanup(self.fixture.doCleanups)
        self.store, self.owner = self.fixture.store, self.fixture.owner
        self.previews = []
        self.factory = Mock()
        self.modules = 2
        self.policy = self.fixture.policy
        self.limits = JobRuntimeLimits()
        self.intent = self.fingerprint()

    def fingerprint(self):
        return inspection_intent_fingerprint(self.policy, goal=peer.GOAL, project_name='Local',
            root=peer.ROOT, depth=2, discover_module=True, model_settings=None,
            runtime_limits=asdict(self.limits), durable_step_state=True, review_inspection=True,
            review_followup=True, interruptible_transports=True)

    def drive(self, attempt, runtime, *, decide=None, review_saved=None, resume_source=None, before_reply=None):
        def callback(preview):
            self.previews.append(preview)
            return decide(preview) if decide else preview.approval.approve_phrase
        with self.fixture.connected() as (bridge, server, session), ThreadPoolExecutor(max_workers=1) as pool:
            self.controller = GroundedInspectionRun(self.policy, StudioInspector(bridge), self.factory,
                discover_module=True, runtime=runtime, durable_step_state=True, review_inspection=True,
                review_followup=True, interruptible_transports=True, review_callback=callback)
            future = pool.submit(self.controller.run, peer.GOAL, project_name='Local', root=peer.ROOT,
                checkpoint_store=self.store, job_attempt_id=attempt.attempt_id, resume_source=resume_source,
                review_saved=review_saved)
            operations = []
            sequence = 0
            deadline = time.monotonic()+8
            try:
                while not future.done() and time.monotonic()<deadline:
                    sequence += 1
                    code, request = peer.post(server,'/v1/poll',{'type':'poll',
                        'session_id':session['session_id'],'sequence':sequence})
                    self.case.assertEqual(code,200)
                    if request['type']=='idle':
                        time.sleep(.005)
                        continue
                    operations.append((request['operation'],tuple(request['target'])))
                    if request['operation']=='studio.inspect_hierarchy':
                        names=['Checkpoint','CheckpointTwo'][:self.modules]
                        data={'root':list(peer.ROOT),'truncated':False,'nodes':[
                            {'path':list(peer.ROOT),'class_name':'ServerScriptService','child_count':len(names)},
                            *[{'path':[*peer.ROOT,name],'class_name':'ModuleScript','child_count':0} for name in reversed(names)]]}
                    else:
                        source='return "public mixed review fixture '+request['target'][-1]+'"'
                        data={'target':request['target'],'class_name':'ModuleScript','source':source,
                              'sha256':hashlib.sha256(source.encode()).hexdigest()}
                    if before_reply:
                        before_reply(request,data)
                    sequence += 1
                    peer.post(server,'/v1/result',{'type':'result','session_id':session['session_id'],
                        'sequence':sequence,'response':{'type':'response','version':1,'request_id':request['request_id'],
                            'operation':request['operation'],'status':'ok','result':data,'error':None}})
                if not future.done():
                    self.controller.cancel()
                try:
                    return future.result(timeout=3),operations
                except KeyboardInterrupt:
                    return None,operations
            finally:
                self.controller.cancel()

    def interrupted(self, *, approved=False, after_followup=False):
        def interrupt(*_):
            raise KeyboardInterrupt
        with self.owner.claim(self.intent) as attempt:
            runtime=DurableJobRuntime(self.store,attempt.attempt_id,self.limits)
            if after_followup:
                original=self.store.save_step
                def save_then_interrupt(run_id,step,**options):
                    original(run_id,step,**options)
                    if step.step_id=='S4':
                        raise KeyboardInterrupt
                with patch.object(self.store,'save_step',side_effect=save_then_interrupt):
                    result,ops=self.drive(attempt,runtime)
            else:
                result,ops=self.drive(attempt,runtime,decide=None if approved else interrupt,
                                      review_saved=interrupt if approved else None)
            self.case.assertIsNone(result)
            runtime.transition('interrupted')
            self.store.finish_job_attempt(attempt.attempt_id,'interrupted')
        run_id=self.store.get_job(attempt.job_id)['attempts'][0]['run_id']
        return attempt,self.store.get(run_id)


class MidrunReviewHTTPTests(unittest.TestCase):
    def setUp(self):
        self.h=MidrunHarness(self)

    def complete(self, **options):
        with self.h.owner.claim(self.h.intent) as attempt:
            runtime=DurableJobRuntime(self.h.store,attempt.attempt_id,self.h.limits)
            result,ops=self.h.drive(attempt,runtime,**options)
            return attempt,runtime,result,ops

    def test_approval_releases_only_the_scoped_followup_read(self):
        _,runtime,result,ops=self.complete()
        self.assertEqual(result.status,'completed',result)
        self.assertEqual([p[-1] for _,p in ops],['ServerScriptService','Checkpoint','CheckpointTwo'])
        self.assertEqual([c.step_id for c in result.inspection.completions],['S1','S2','S4'])
        self.assertEqual([c.step_id for c in result.inspection.operation_completions],['S3'])
        self.assertEqual(runtime.snapshot()['actions_reserved'],3)
        self.assertEqual(result.model_calls,0)
        self.h.factory.assert_not_called()
        self.assertEqual(len(self.h.previews[0].observations),2)
        saved=self.h.store.get(result.inspection.run_id)
        self.assertEqual([s['state'] for s in saved['schedule']['steps']],['verified']*4)
        self.assertEqual(saved['schedule']['sequence'],8)
        self.assertEqual([s['step_id'] for s in saved['historical_steps']],['S1','S2','S4'])
        self.assertIn('S4',saved['read_checkpoint_sha256'])
        self.assertFalse(saved['operation_reviews'][0]['can_authorize_execution'])

    def test_pending_request_is_durable_before_any_followup_dispatch(self):
        def decide(preview):
            pending=self.h.store.get_job(active.job_id)['attempts'][-1]
            current=self.h.store.get(pending['run_id'])
            self.assertEqual(current['operation_reviews'][0]['status'],'pending')
            self.assertEqual(current['schedule']['steps'][3]['state'],'pending')
            self.assertEqual([d['step_id'] for d in current['read_decisions']],['S1','S2'])
            return preview.approval.approve_phrase
        with self.h.owner.claim(self.h.intent) as active:
            runtime=DurableJobRuntime(self.h.store,active.attempt_id,self.h.limits)
            result,_=self.h.drive(active,runtime,decide=decide)
            self.assertEqual(result.status,'completed')

    def test_rejection_and_invalid_phrase_never_dispatch_followup(self):
        for decision,reason in [('reject','operator_rejected_review'),('invalid','review_confirmation_refused')]:
            with self.subTest(decision=decision):
                _,runtime,result,ops=self.complete(decide=lambda p:p.approval.reject_phrase if decision=='reject' else True)
                self.assertEqual(result.reason,reason)
                self.assertEqual(len(ops),2)
                self.assertEqual(runtime.snapshot()['actions_reserved'],2)
                saved=self.h.store.get(result.inspection.run_id)
                self.assertFalse(any(d['step_id']=='S4' for d in saved['read_decisions']))

    def test_both_approval_preferences_still_require_requested_review(self):
        for required in (True,False):
            with self.subTest(required=required):
                self.h.policy=AutonomyPolicy(policy_from_config({'assistant':{'require_approval':required}}))
                self.h.intent=self.h.fingerprint()
                before=len(self.h.previews)
                _,_,result,_=self.complete()
                self.assertEqual(result.status,'completed')
                self.assertEqual(len(self.h.previews),before+1)

    def test_missing_second_module_blocks_without_inventing_target(self):
        self.h.modules=1
        _,runtime,result,ops=self.complete()
        self.assertEqual(result.reason,'no_module_observed')
        self.assertEqual(len(ops),2)
        self.assertEqual(runtime.snapshot()['actions_reserved'],2)
        self.assertEqual(self.h.store.get(result.inspection.run_id)['operation_reviews'][0]['status'],'approved')

    def test_fresh_review_is_required_after_pending_or_approved_interruption(self):
        for approved in (False,True):
            with self.subTest(approved=approved):
                h=MidrunHarness(self)
                first,old=h.interrupted(approved=approved)
                with h.owner.claim(h.intent,resume_job=first.job_id,model_planned_resume=True) as second:
                    runtime=DurableJobRuntime(h.store,second.attempt_id,h.limits)
                    result,ops=h.drive(second,runtime,resume_source=second.resume_source)
                    self.assertEqual(result.status,'completed',result)
                    self.assertEqual(len(ops),3)
                    self.assertEqual(runtime.snapshot()['actions_reserved'],5)
                    new=h.store.get(result.inspection.run_id)
                    a,b=old['operation_reviews'][0],new['operation_reviews'][0]
                    self.assertEqual(a['status'],'approved' if approved else 'pending')
                    self.assertEqual(b['status'],'approved')
                    self.assertNotEqual(a['request']['request_id'],b['request']['request_id'])
                    self.assertEqual(b['request']['supersedes_request_id'],a['request']['request_id'])
                    self.assertEqual(new['discovery_checkpoint']['refreshed_from_run_id'],old['run_id'])
                    self.assertEqual(new['s2_checkpoint_sha256'],old['s2_checkpoint_sha256'])

    def test_followup_checkpoint_survives_crash_before_run_finalization(self):
        first,old=self.h.interrupted(after_followup=True)
        with self.h.owner.claim(self.h.intent,resume_job=first.job_id,model_planned_resume=True) as second:
            runtime=DurableJobRuntime(self.h.store,second.attempt_id,self.h.limits)
            result,ops=self.h.drive(second,runtime,resume_source=second.resume_source)
            self.assertEqual(result.status,'completed',result)
            self.assertEqual(runtime.snapshot()['actions_reserved'],6)
            new=self.h.store.get(result.inspection.run_id)
            self.assertEqual(new['read_checkpoint_sha256']['S4'],old['read_checkpoint_sha256']['S4'])
            self.assertEqual(len(ops),3)

    def test_review_expiry_after_commit_blocks_the_followup(self):
        def expire():
            request=self.h.previews[-1].approval.request
            self.h.controller._review_adapter.approvals._clock=lambda:request.expires_at
        _,runtime,result,ops=self.complete(review_saved=expire)
        self.assertNotEqual(result.status,'completed')
        self.assertEqual(result.reason,'evidence_changed')
        self.assertEqual(len(ops),2)
        self.assertEqual(runtime.snapshot()['actions_reserved'],2)

    def test_evidence_drift_after_review_cannot_release_followup(self):
        _,_,result,ops=self.complete(review_saved=lambda:self.h.controller._executor._completions.clear())
        self.assertEqual(result.reason,'evidence_changed')
        self.assertEqual(len(ops),2)

    def test_durable_stop_after_approval_fences_followup(self):
        with self.h.owner.claim(self.h.intent) as active:
            runtime=DurableJobRuntime(self.h.store,active.attempt_id,self.h.limits)
            result,ops=self.h.drive(active,runtime,review_saved=lambda:self.h.store.request_job_cancel(active.job_id))
            self.assertEqual((result.status,result.reason),('cancelled','operator_cancelled'))
            self.assertEqual(len(ops),2)
            saved=self.h.store.get(result.inspection.run_id)
            self.assertFalse(any(d['step_id']=='S4' for d in saved['read_decisions']))

    def test_action_budget_exhaustion_after_review_prevents_followup(self):
        self.h.limits=JobRuntimeLimits(actions=2)
        self.h.intent=self.h.fingerprint()
        _,runtime,result,ops=self.complete()
        self.assertEqual((result.status,result.reason),('budget_exhausted','job_action_budget_exhausted'))
        self.assertEqual(len(ops),2)
        self.assertEqual(runtime.snapshot()['actions_reserved'],2)

    def test_current_policy_can_deny_followup_despite_approved_report(self):
        evaluate=self.h.policy.evaluate
        def deny(req):
            decision=evaluate(req)
            return replace(decision,outcome='blocked') if req.target[-1]=='CheckpointTwo' else decision
        with patch.object(self.h.policy,'evaluate',side_effect=deny):
            _,runtime,result,ops=self.complete()
        self.assertNotEqual(result.status,'completed')
        self.assertEqual(len(ops),2)
        self.assertEqual(runtime.snapshot()['actions_reserved'],2)

    def test_followup_class_drift_cannot_be_marked_complete(self):
        def change(request,data):
            if request['target'][-1]=='CheckpointTwo':
                data['class_name']='Script'
        _,_,result,ops=self.complete(before_reply=change)
        self.assertEqual(result.reason,'observed_module_changed')
        self.assertEqual(len(ops),3)
        self.assertFalse(any(c.step_id=='S4' for c in result.inspection.completions))

    def test_saved_followup_source_is_revalidated_after_new_review(self):
        first,old=self.h.interrupted(after_followup=True)
        with self.h.owner.claim(self.h.intent,resume_job=first.job_id,model_planned_resume=True) as second:
            runtime=DurableJobRuntime(self.h.store,second.attempt_id,self.h.limits)
            def change(request,data):
                if request['target'][-1]=='CheckpointTwo':
                    data['source']='return "changed public fixture"'
                    data['sha256']=hashlib.sha256(data['source'].encode()).hexdigest()
            result,_=self.h.drive(second,runtime,resume_source=second.resume_source,before_reply=change)
            self.assertEqual(result.reason,'resume_evidence_changed')
            self.assertEqual(len(self.h.previews),2)

    def test_saved_plan_dependency_bypass_and_read_gap_refuse_resume(self):
        for damage in ('dependency_bypass','missing_read_checkpoint'):
            with self.subTest(damage=damage):
                h=MidrunHarness(self)
                first,_=h.interrupted(after_followup=True)
                with closing(sqlite3.connect(h.fixture.path)) as db,db:
                    if damage=='missing_read_checkpoint':
                        db.execute("DELETE FROM inspection_read_checkpoints WHERE step_id='S4'")
                    else:
                        raw=db.execute('SELECT plan_json FROM inspection_resume_plans').fetchone()[0]
                        plan=json.loads(raw)
                        plan['steps'][3]['depends_on']=['S2']
                        changed=json.dumps(plan,ensure_ascii=True,sort_keys=True,separators=(',',':'))
                        db.execute('UPDATE inspection_resume_plans SET plan_json=?,plan_sha256=?',
                                   (changed,hashlib.sha256(changed.encode('ascii')).hexdigest()))
                with self.assertRaises(InspectionCheckpointError):
                    with h.owner.claim(h.intent,resume_job=first.job_id,model_planned_resume=True):
                        self.fail('Invalid mixed prefix resumed')
                with closing(sqlite3.connect(h.fixture.path)) as db:
                    self.assertEqual(db.execute('SELECT count(*) FROM inspection_job_attempts').fetchone()[0],1)

    def test_read_receipt_cannot_replace_the_started_review_operation(self):
        with self.h.owner.claim(self.h.intent) as active:
            runtime=DurableJobRuntime(self.h.store,active.attempt_id,self.h.limits)
            def decide(preview):
                run_id=self.h.store.get_job(active.job_id)['attempts'][-1]['run_id']
                request=preview.approval.request
                forged=ReadStepCompletion(request.proposal_id,'S3',request.fingerprint,'b'*64,1,datetime.now(timezone.utc))
                with self.assertRaises(InspectionCheckpointError):
                    self.h.store.save_step(run_id,forged)
                self.assertEqual(self.h.store.get(run_id)['operation_reviews'][0]['status'],'pending')
                return preview.approval.approve_phrase
            result,_=self.h.drive(active,runtime,decide=decide)
            self.assertEqual(result.status,'completed')

    def test_original_job_deadline_still_fences_read_after_committed_review(self):
        now=[1000]
        self.h.limits=JobRuntimeLimits(seconds=10)
        self.h.intent=self.h.fingerprint()
        with patch.object(self.h.store,'_runtime_now',side_effect=lambda:now[0]):
            def expire():
                now[0]=1010
            _,runtime,result,ops=self.complete(review_saved=expire)
        self.assertEqual((result.status,result.reason),('budget_exhausted','job_deadline_exhausted'))
        self.assertEqual(len(ops),2)
        self.assertEqual(runtime.snapshot()['actions_reserved'],2)

    def test_missing_approved_review_history_refuses_mixed_resume(self):
        first,_=self.h.interrupted(after_followup=True)
        with closing(sqlite3.connect(self.h.fixture.path)) as db, db:
            db.execute('DELETE FROM inspection_operation_reviews')
        before=1
        with self.assertRaises(InspectionCheckpointError):
            with self.h.owner.claim(self.h.intent,resume_job=first.job_id,model_planned_resume=True):
                self.fail('Damaged mixed history resumed')
        with closing(sqlite3.connect(self.h.fixture.path)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM inspection_job_attempts').fetchone()[0],before)


if __name__=='__main__':
    unittest.main()
