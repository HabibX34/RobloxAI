# ============================================================================
# ROBLOXAI | MIXED REVIEW CLI CRASH/RECOVERY TESTS
# File: server/tests/test_midrun_review_cli.py
# Purpose: Exercise real process loss before/after review and follow-up commit.
# ============================================================================

import hashlib
import json
from pathlib import Path
from queue import Queue, Empty
import subprocess
import sys
import tempfile
from threading import Thread
import time
import unittest
from uuid import uuid4

from app.storage.inspection_checkpoint_store import InspectionCheckpointStore
from tests.test_job_runtime_cli import _post


SERVER=Path(__file__).resolve().parents[1]
CRASH_AFTER_READ='''
import os
from app.storage.inspection_checkpoint_store import InspectionCheckpointStore
from try_grounded_inspection_run import main
original=InspectionCheckpointStore.save_step
def crash(self,run_id,step,**options):
    original(self,run_id,step,**options)
    if step.step_id=='S4':
        os._exit(23)
InspectionCheckpointStore.save_step=crash
raise SystemExit(main())
'''


class MidrunReviewCLITests(unittest.TestCase):
    def drive(self,path,options,*,mode='complete',old_phrase=None):
        args=['--project','Mixed CLI fixture','--root','ServerScriptService','--discover-module',
              '--checkpoint-db',str(path),'--port','0','--cumulative-job-budget','--durable-step-state',
              '--review-inspection','--review-followup','--interruptible-transports',*options]
        if mode=='approved':
            args+=['--pause-after-review']
        command=[sys.executable,'-u','-c',CRASH_AFTER_READ,*args] if mode=='checkpoint' else [
            sys.executable,'-u','try_grounded_inspection_run.py',*args]
        store=InspectionCheckpointStore(path)
        with subprocess.Popen(command,cwd=SERVER,text=True,stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE,stderr=subprocess.PIPE) as child:
            initial=Queue()
            def read_header():
                for _ in range(4):
                    initial.put(child.stdout.readline())
            reader=Thread(target=read_header,daemon=True)
            reader.start()
            try:
                try:
                    lines=[initial.get(timeout=5) for _ in range(4)]
                except Empty:
                    self.fail('Mixed review CLI did not reach pairing')
                reader.join(timeout=1)
                job=lines[0].strip().split(': ',1)[1]
                port=int(lines[2].strip().rsplit(':',1)[1])
                token=lines[3].strip().split(': ',1)[1]
                session=_post(port,token,'/v1/connect',{'type':'hello','versions':[1],
                    'plugin_version':'mixed-cli-test','capabilities':['studio.inspect_hierarchy','studio.read_script']},str(uuid4()))
                child.stdin.write('\n');child.stdin.flush()
                operations=[];sequence=0;pending=None;approved=False;deadline=time.monotonic()+10
                while time.monotonic()<deadline:
                    # The pending request commits before the prompt. Only
                    # this explicit synthetic operator sends the new phrase.
                    if len(operations)==2 and pending is None:
                        reviews=store.get_job(job)['attempts'][-1].get('operation_reviews',[])
                        if reviews:
                            pending=reviews[0]
                            if mode=='pending':
                                break
                            phrase=old_phrase or ('APPROVE '+pending['request']['request_id'])
                            child.stdin.write(phrase+'\n');child.stdin.flush();approved=True
                            if mode=='approved':
                                break
                    sequence+=1
                    request=_post(port,token,'/v1/poll',{'type':'poll','session_id':session['session_id'],'sequence':sequence})
                    if request['type']=='idle':
                        if old_phrase is not None and approved:
                            break
                        time.sleep(.005)
                        continue
                    operations.append((request['operation'],request['target']))
                    if len(operations)==3 and mode=='inflight':
                        child.kill();child.wait(timeout=5)
                        break
                    if request['operation']=='studio.inspect_hierarchy':
                        root=request['target']
                        data={'root':root,'truncated':False,'nodes':[
                            {'path':root,'class_name':'ServerScriptService','child_count':2},
                            *[{'path':[*root,n],'class_name':'ModuleScript','child_count':0}
                              for n in ('CheckpointTwo','Checkpoint')]]}
                    else:
                        source='return "public mixed CLI '+request['target'][-1]+'"'
                        data={'target':request['target'],'class_name':'ModuleScript','source':source,
                              'sha256':hashlib.sha256(source.encode()).hexdigest()}
                    sequence+=1
                    _post(port,token,'/v1/result',{'type':'result','session_id':session['session_id'],
                        'sequence':sequence,'response':{'type':'response','version':1,'request_id':request['request_id'],
                            'operation':request['operation'],'status':'ok','result':data,'error':None}})
                    if len(operations)==3:
                        break
                else:
                    self.fail('Mixed review CLI timed out')
                output,errors=child.communicate(timeout=5)
                self.assertEqual(errors,'')
                self.assertNotIn(token,output)
                if mode in ('pending','approved','inflight','checkpoint'):
                    self.assertNotEqual(child.returncode,0)
                    if mode in ('pending','approved'):
                        self.assertEqual(child.returncode,130)
                    if mode=='checkpoint':
                        self.assertEqual(child.returncode,23)
                    return job,pending,None,operations
                result=json.loads(output[output.index('{'):])
                self.assertEqual(child.returncode,1 if old_phrase else 0)
                return job,pending,result,operations
            finally:
                if child.poll() is None:
                    child.kill();child.wait(timeout=5)
                reader.join(timeout=2)

    def test_new_review_after_pending_approved_inflight_and_committed_read_crashes(self):
        for mode in ('pending','approved','inflight','checkpoint'):
            with self.subTest(boundary=mode),tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/'mixed.sqlite3'
                job,old_request,_,old_ops=self.drive(path,['--durable-job'],mode=mode)
                same,new_request,result,ops=self.drive(path,['--resume-job',job])
                self.assertEqual(same,job)
                self.assertEqual(result['inspection_status'],'completed')
                self.assertEqual(result['completed_steps'],['S1','S2','S3','S4'])
                self.assertEqual(result['reviewed_steps'],['S3'])
                self.assertEqual(result['actions_reserved'],3)
                self.assertEqual(result['job_runtime']['actions_reserved'],len(old_ops)+3)
                self.assertEqual(result['model_calls'],0)
                self.assertEqual([r['step_id'] for r in result['observed_reads']],['S1','S2','S4'])
                self.assertEqual(ops[-1][1],['ServerScriptService','CheckpointTwo'])
                self.assertNotEqual(old_request['request']['request_id'],new_request['request']['request_id'])
                self.assertEqual(new_request['request']['supersedes_request_id'],old_request['request']['request_id'])
                # History is queried by a separate interpreter after the
                # resumed owner has recovered any journal and finalized.
                history=json.loads(subprocess.check_output([sys.executable,'try_read_only_executor.py',
                    '--checkpoint-db',str(path),'--show-job',job],cwd=SERVER,text=True,timeout=5))
                self.assertEqual([a['status'] for a in history['attempts']],['interrupted','completed'])
                store=InspectionCheckpointStore(path)
                old=store.get(history['attempts'][0]['run_id'])
                current=store.get(history['attempts'][-1]['run_id'])
                self.assertEqual(current['schedule']['sequence'],8)
                self.assertEqual([s['state'] for s in current['schedule']['steps']],['verified']*4)
                self.assertEqual(current['discovery_checkpoint']['refreshed_from_run_id'],old['run_id'])
                self.assertEqual(current['s2_checkpoint_sha256'],old['s2_checkpoint_sha256'])
                self.assertFalse(current['operation_reviews'][0]['can_authorize_execution'])
                if mode=='checkpoint':
                    self.assertEqual(current['read_checkpoint_sha256']['S4'],old['read_checkpoint_sha256']['S4'])
                self.assertNotIn(b'public mixed CLI',path.read_bytes())

    def test_old_phrase_after_resume_cannot_release_followup(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'replay.sqlite3'
            job,old,_,_=self.drive(path,['--durable-job'],mode='pending')
            _,_,result,ops=self.drive(path,['--resume-job',job],old_phrase='APPROVE '+old['request']['request_id'])
            self.assertEqual(result['reason'],'review_confirmation_refused')
            self.assertEqual(len(ops),2)
            self.assertNotIn('S4',result['completed_steps'])
            self.assertEqual(result['job_runtime']['actions_reserved'],4)

    def test_invalid_followup_flags_refused_before_listener_or_storage(self):
        for flags in (['--review-followup'],['--pause-after-review'],
                      ['--review-followup','--pause-after-review','--review-inspection','--cumulative-job-budget','--durable-step-state']):
            with self.subTest(flags=flags),tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/'absent.sqlite3'
                result=subprocess.run([sys.executable,'try_grounded_inspection_run.py','--project','Fixture',
                    '--root','ServerScriptService','--discover-module','--checkpoint-db',str(path),*flags],
                    cwd=SERVER,capture_output=True,text=True,timeout=5)
                self.assertEqual(result.returncode,2)
                self.assertNotIn('pairing token',result.stdout)
                self.assertFalse(path.exists())


if __name__=='__main__':
    unittest.main()
