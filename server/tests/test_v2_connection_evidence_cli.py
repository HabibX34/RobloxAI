# ============================================================================
# ROBLOXAI | CONNECTION EVIDENCE PROCESS TESTS
# File: server/tests/test_v2_connection_evidence_cli.py
# Purpose: Check disabled defaults, offline review and real serving subprocess.
# Notes: Ephemeral ports in a test-only bootstrap; no native Studio assertions.
# ============================================================================

import json
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from uuid import uuid4

from app.services.v2_connection_gate_report import aggregate, load_json, write_new
from app.tools.studio_contract import READ_OPERATIONS
from app.tools.v2_session_prototype import CONTEXT, PROTOCOL
from tests.test_v2_connection_evidence import symbolic_host
from tests.test_v2_connection_evidence_http import post, event
import try_v2_connection_evidence as cli


class EvidenceCliTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.command=[sys.executable,str(Path(cli.__file__).resolve())]

    def run_cli(self,*args,stdin=None):
        return subprocess.run([*self.command,*map(str,args)],cwd=self.root,
                              input=stdin,capture_output=True,text=True,timeout=15)

    def test_default_and_empty_report_create_no_files(self):
        result=self.run_cli();self.assertEqual(result.returncode,0)
        self.assertIn('DISABLED',result.stdout);self.assertFalse(list(self.root.iterdir()))
        result=self.run_cli('--report',self.root)
        self.assertEqual(result.returncode,0)
        self.assertFalse(json.loads(result.stdout)['native_gate_accepted'])
        self.assertFalse(list(self.root.iterdir()))

    def test_incomplete_writer_and_recovery_flags_refuse_before_effects(self):
        for flags in (['--serve'],['--journal-dir','unused'],['--review','missing'],['--write'],
                      ['--resolve'],['--serve','--scenario','invented'],['--audit','missing']):
            with self.subTest(flags=flags):
                result=self.run_cli(*flags);self.assertNotEqual(result.returncode,0)
                self.assertFalse(list(self.root.iterdir()))

    def test_review_creates_separate_exclusive_synthetic_declaration(self):
        host=symbolic_host();path=self.root/(host['experiment_id']+'.host.json');write_new(path,host)
        before=path.read_bytes()
        result=self.run_cli('--review',path,'--evidence-dir',self.root,
                            stdin='2\n1\n1\n1\n1\n1\n1\n1\n')
        self.assertEqual(result.returncode,0)
        self.assertEqual(path.read_bytes(),before)
        op=load_json(self.root/(host['experiment_id']+'.operator.json'))
        self.assertEqual(op['observations']['peer_kind'],'synthetic')
        self.assertFalse(aggregate(self.root)['coverage_complete_for_manual_review'])
        result=self.run_cli('--review',path,'--evidence-dir',self.root,stdin='')
        self.assertEqual(result.returncode,1)

    def test_invalid_review_input_does_not_echo_secret_or_create_record(self):
        host=symbolic_host();path=self.root/(host['experiment_id']+'.host.json');write_new(path,host)
        result=self.run_cli('--review',path,'--evidence-dir',self.root,stdin='DO_NOT_ECHO_TEST_SECRET\n')
        self.assertEqual(result.returncode,1)
        self.assertNotIn('DO_NOT_ECHO_TEST_SECRET',result.stdout+result.stderr)
        self.assertEqual(len(list(self.root.iterdir())),1)

    def test_offline_modes_refuse_malformed_input_without_traceback(self):
        path=self.root/'invalid.host.json';path.write_text('PRIVATE_TEST_PAYLOAD')
        result=self.run_cli('--report',self.root)
        self.assertEqual(result.returncode,1)
        self.assertNotIn('PRIVATE_TEST_PAYLOAD',result.stdout+result.stderr)
        self.assertNotIn('Traceback',result.stdout+result.stderr)

    def test_serve_rejects_shared_or_nonempty_directories_before_setup(self):
        evidence=self.root/'evidence';evidence.mkdir()
        for journal in (evidence,self.root):
            with self.subTest(journal=journal.name):
                result=self.run_cli('--serve','--journal-dir',journal,'--evidence-dir',evidence,'--scenario','idle_timeout')
                self.assertEqual(result.returncode,1)
                self.assertFalse(list(evidence.iterdir()))

    def test_real_serving_process_captures_only_source_free_receipt(self):
        journals=self.root/'journals';journals.mkdir()
        evidence=self.root/'evidence';evidence.mkdir()
        # No production port override exists. This test-only subprocess bootstrap
        # announces OS-assigned ports while otherwise using the real CLI/host.
        bootstrap='''
import sys
sys.path.insert(0,sys.argv.pop(1))
import try_v2_connection_evidence as cli
from app.services.v2_connection_evidence import ConnectionEvidenceSession
class LocalTestSession(ConnectionEvidenceSession):
    def __init__(self,directory,scenario):
        super().__init__(directory,scenario,read_port=0,peer_port=0)
    def __enter__(self):
        result=super().__enter__()
        print('TEST_READ_PORT:'+str(self.lab.read_server.port),flush=True)
        return result
    def arm(self):
        result=super().arm()
        print('TEST_PEER_PORT:'+str(self.lab.peer.port),flush=True)
        return result
cli.ConnectionEvidenceSession=LocalTestSession
raise SystemExit(cli.main())
'''
        cmd=[sys.executable,'-u','-c',bootstrap,str(Path(cli.__file__).parent),
             '--serve','--journal-dir',str(journals),'--evidence-dir',str(evidence),'--scenario','v2_disconnect']
        with subprocess.Popen(cmd,cwd=self.root,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE,text=True) as process:
            lines=queue.Queue()
            def drain():
                for line in process.stdout:lines.put(line.rstrip())
                lines.put(None)
            reader=threading.Thread(target=drain);reader.start()
            secrets={};ports={};read_paired=False;v2_paired=False
            try:
                deadline=time.monotonic()+12
                while time.monotonic()<deadline:
                    try:line=lines.get(timeout=1)
                    except queue.Empty:continue
                    if line is None:break
                    if 'TEST_READ_PORT:' in line:ports['read']=int(line.split('TEST_READ_PORT:')[1])
                    if 'TEST_PEER_PORT:' in line:ports['peer']=int(line.split('TEST_PEER_PORT:')[1])
                    if 'PRIVATE READ TOKEN (do not share): ' in line:
                        secrets['read']=line.split('PRIVATE READ TOKEN (do not share): ')[1]
                    if 'PRIVATE V2 TOKEN (do not share): ' in line:
                        secrets['v2']=line.split('PRIVATE V2 TOKEN (do not share): ')[1]
                    if 'V2 PAIR CHALLENGE: ' in line:secrets['challenge']=line.split('V2 PAIR CHALLENGE: ')[1]
                    if not read_paired and 'read' in secrets and 'read' in ports:
                        status,_,_=post(ports['read'],'/v1/connect',{'type':'hello','versions':[1],
                            'capabilities':sorted(READ_OPERATIONS),'plugin_version':'synthetic-process-test'},
                            secrets['read'],'X-RobloxAI-Token',str(uuid4()))
                        self.assertEqual(status,200);read_paired=True
                        process.stdin.write('ARM CONNECTION ONLY\n');process.stdin.flush()
                    if not v2_paired and all(k in secrets for k in ('v2','challenge')) and 'peer' in ports:
                        status,body,bearer=post(ports['peer'],'/v2/pair',{'protocol':PROTOCOL,'kind':'hello',
                            'plugin_nonce':str(uuid4()),'pair_challenge':secrets['challenge']},secrets['v2'],'X-RobloxAI-Token')
                        self.assertEqual(status,200);context={key:body[key] for key in CONTEXT}
                        self.assertEqual(post(ports['peer'],'/v2/poll',event(context,1),bearer)[0],200)
                        self.assertEqual(post(ports['peer'],'/v2/disconnect',event(context,2,'disconnect'),bearer)[0],200)
                        secrets['bearer']=bearer;v2_paired=True
                self.assertTrue(read_paired and v2_paired)
                self.assertEqual(process.wait(timeout=5),0)
            finally:
                if process.poll() is None:process.kill();process.wait(timeout=5)
                reader.join(timeout=5)
            self.assertFalse(reader.is_alive())
            self.assertEqual(process.stderr.read(),'')
        receipts=list(evidence.glob('*.host.json'));self.assertEqual(len(receipts),1)
        receipt=load_json(receipts[0]);encoded=receipts[0].read_text()
        self.assertEqual(receipt['max_idle_sequence'],1)
        self.assertTrue(receipt['restart']['refused_before_listener'])
        for secret in secrets.values():self.assertNotIn(secret,encoded)
        report=self.run_cli('--report',evidence);self.assertEqual(report.returncode,0)
        self.assertFalse(json.loads(report.stdout)['coverage_complete_for_manual_review'])
        audit=self.run_cli('--audit',journals);self.assertEqual(audit.returncode,0)
        self.assertFalse(json.loads(audit.stdout)['journal_modified'])


if __name__=='__main__':unittest.main()
