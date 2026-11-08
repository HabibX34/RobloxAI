# ============================================================================
# ROBLOXAI | INTERRUPTIBLE TRANSPORT CLI TESTS
# File: server/tests/test_interruptible_transport_cli.py
# Purpose: Verify real worker/Bridge processes and durable stop accounting.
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
from tests.test_interruptible_ollama import model_server
from tests.test_job_runtime_cli import _post
from tests.test_inspection_question_review import plan


SERVER = Path(__file__).resolve().parents[1]
BOOTSTRAP = '''
import sys
from unittest.mock import patch
from app.core.config import load_config
from try_grounded_inspection_run import main
url = sys.argv.pop(1)
config = load_config()
config['llm'].update(base_url=url, model='public-transport-fixture', timeout_seconds=20)
with patch('try_grounded_inspection_run.load_config', return_value=config):
    raise SystemExit(main())
'''


class TransportCLITests(unittest.TestCase):
    def launch(self, path, *, url=None):
        args = ['--project','Transport CLI fixture','--root','ServerScriptService', '--checkpoint-db',str(path),
                '--port','0','--cumulative-job-budget','--durable-step-state','--interruptible-transports','--durable-job']
        if url is None:
            command = [sys.executable,'-u','try_grounded_inspection_run.py',*args,'--discover-module']
        else:
            command = [sys.executable,'-u','-c',BOOTSTRAP,url,*args,'--goal','Inspect the public fixture']
        child = subprocess.Popen(command,cwd=SERVER,text=True,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        self.addCleanup(self.cleanup_child, child)
        lines = Queue()
        def read_header():
            for _ in range(4):
                lines.put(child.stdout.readline())
        reader = Thread(target=read_header,daemon=True)
        reader.start()
        try:
            header = [lines.get(timeout=5) for _ in range(4)]
        except Empty:
            self.fail('CLI did not reach pairing')
        reader.join(timeout=2)
        job_id = header[0].strip().split(': ',1)[1]
        port = int(header[2].strip().rsplit(':',1)[1])
        token = header[3].strip().split(': ',1)[1]
        session = _post(port,token,'/v1/connect',{'type':'hello','versions':[1],
            'plugin_version':'interruptible-cli-test','capabilities':['studio.inspect_hierarchy','studio.read_script']},str(uuid4()))
        child.stdin.write('\n')
        child.stdin.flush()
        return child,job_id,port,token,session

    @staticmethod
    def cleanup_child(child):
        if child.poll() is None:
            child.kill()
        child.communicate(timeout=5)
        for stream in (child.stdin,child.stdout,child.stderr):
            stream.close()

    def read_result(self, child):
        output, errors = child.communicate(timeout=6)
        self.assertEqual(errors,'')
        return json.loads(output[output.index('{'):])

    def test_model_stop_from_second_cli_preserves_reservation_and_reaps_worker(self):
        with tempfile.TemporaryDirectory() as folder, model_server(held=True) as (url,received,release,requests):
            path = Path(folder)/'model-stop.sqlite3'
            child,job,port,token,session = self.launch(path,url=url)
            self.assertTrue(received.wait(5))
            stop = subprocess.run([sys.executable,'try_read_only_executor.py','--checkpoint-db',str(path),
                '--cancel-job',job],cwd=SERVER,capture_output=True,text=True,timeout=5)
            self.assertEqual(stop.returncode,0,stop.stderr)
            result = self.read_result(child)
            self.assertEqual(child.returncode,1)
            self.assertEqual((result['inspection_status'],result['reason']),('cancelled','operator_cancelled'))
            self.assertEqual(result['model_calls'],1)
            self.assertEqual(result['model_output_tokens_reserved'],2048)
            self.assertEqual(result['actions_reserved'],0)
            self.assertIsNone(result['run_id'])
            self.assertFalse(release.is_set())
            report = result['model_transport_reports'][0]
            self.assertEqual(report['status'],'abandoned')
            self.assertTrue(report['local_worker_reaped'])
            self.assertFalse(report['remote_quiescence_confirmed'])
            self.assertEqual(len(requests),1)
            store = InspectionCheckpointStore(path)
            history = store.get_job(job)
            self.assertEqual(history['attempts'][-1]['status'],'cancelled')
            self.assertEqual(history['runtime']['phase'],'cancelled')
            self.assertEqual(history['runtime']['model_calls'],1)
            self.assertEqual(history['runtime']['output_tokens_reserved'],2048)
            self.assertEqual(history['runtime']['actions_reserved'],0)
            self.assertNotIn(b'Inspect the public fixture',path.read_bytes())
            refused = subprocess.run([sys.executable,'try_grounded_inspection_run.py','--project','Transport CLI fixture',
                '--root','ServerScriptService','--goal','Inspect the public fixture','--checkpoint-db',str(path),
                '--restart-job',job,'--cumulative-job-budget','--durable-step-state','--interruptible-transports'],
                cwd=SERVER,capture_output=True,text=True,timeout=5)
            self.assertNotEqual(refused.returncode,0)
            self.assertIn('durable operator stop',refused.stdout)

    def test_model_success_keeps_existing_question_checkpoint_behavior(self):
        with tempfile.TemporaryDirectory() as folder, model_server(reply={'response':plan(('Fixture operator choice?',))}) as (url,*_):
            path = Path(folder)/'model-success.sqlite3'
            child,job,*_ = self.launch(path,url=url)
            result = self.read_result(child)
            self.assertEqual((result['inspection_status'],result['reason']),('blocked','open_questions'))
            self.assertEqual(result['model_transport_reports'][0]['status'],'completed')
            self.assertTrue(result['model_transport_reports'][0]['local_worker_reaped'])
            self.assertEqual(result['job_runtime']['phase'],'awaiting_decision')
            history = InspectionCheckpointStore(path).get_job(job)
            self.assertEqual(history['runtime']['model_calls'],1)
            self.assertEqual(history['attempts'][-1]['planning_questions'],{'Q1':'Fixture operator choice?'})

    def test_discovery_cli_still_completes_two_authenticated_reads(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'reads.sqlite3'
            child,job,port,token,session = self.launch(path)
            sequence = 0
            operations = []
            deadline = time.monotonic()+6
            while len(operations)<2 and time.monotonic()<deadline:
                sequence += 1
                request = _post(port,token,'/v1/poll',{'type':'poll','session_id':session['session_id'],'sequence':sequence})
                if request['type']=='idle':
                    time.sleep(.005)
                    continue
                operations.append(request['operation'])
                if request['operation']=='studio.inspect_hierarchy':
                    root=request['target']
                    data={'root':root,'truncated':False,'nodes':[
                        {'path':root,'class_name':'ServerScriptService','child_count':1},
                        {'path':[*root,'Checkpoint'],'class_name':'ModuleScript','child_count':0}]}
                else:
                    source='return "public transport fixture"'
                    data={'target':request['target'],'class_name':'ModuleScript','source':source,
                          'sha256':hashlib.sha256(source.encode()).hexdigest()}
                sequence += 1
                _post(port,token,'/v1/result',{'type':'result','session_id':session['session_id'],'sequence':sequence,
                    'response':{'type':'response','version':1,'request_id':request['request_id'],
                        'operation':request['operation'],'status':'ok','result':data,'error':None}})
            result=self.read_result(child)
            self.assertEqual(child.returncode,0)
            self.assertEqual(operations,['studio.inspect_hierarchy','studio.read_script'])
            self.assertEqual(result['inspection_status'],'completed')
            self.assertEqual(result['completed_steps'],['S1','S2'])
            self.assertEqual(result['job_runtime']['actions_reserved'],2)
            self.assertEqual(result['model_transport_reports'],[])

    def test_cli_rejects_mode_without_runtime_before_listener_or_storage(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'absent.sqlite3'
            result=subprocess.run([sys.executable,'try_grounded_inspection_run.py','--project','Fixture',
                '--root','ServerScriptService','--discover-module','--checkpoint-db',str(path),
                '--interruptible-transports','--port','0'],cwd=SERVER,capture_output=True,text=True,timeout=5)
            self.assertEqual(result.returncode,2)
            self.assertIn('requires --cumulative-job-budget',result.stderr)
            self.assertNotIn('pairing token',result.stdout)
            self.assertFalse(path.exists())


if __name__=='__main__':
    unittest.main()
