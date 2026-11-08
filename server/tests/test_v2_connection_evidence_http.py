# ============================================================================
# ROBLOXAI | CONNECTION EVIDENCE REAL LOOPBACK TESTS
# File: server/tests/test_v2_connection_evidence_http.py
# Purpose: Observe unchanged host lifecycle, redaction and restart quarantine.
# Notes: Python synthetic peers; no Studio or Luau execution is claimed.
# ============================================================================

from contextlib import closing
import http.client
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

from app.services.v2_connection_evidence import (
    ConnectionEvidenceError, ConnectionEvidenceSession, audit_journals, probe_restart,
)
from app.services.v2_connection_gate_report import checked_host
from app.tools.studio_contract import READ_OPERATIONS
from app.tools.v2_session_prototype import CONTEXT, PROTOCOL


def post(port,path,body,secret,header='X-RobloxAI-Session',nonce=None):
    headers={'Content-Type':'application/json',header:secret}
    if nonce:headers['X-RobloxAI-Nonce']=nonce
    with closing(http.client.HTTPConnection('127.0.0.1',port,timeout=3)) as conn:
        conn.request('POST',path,json.dumps(body),headers)
        response=conn.getresponse()
        return response.status,json.loads(response.read()),response.getheader('X-RobloxAI-Session')


def read_pair(session):
    return post(session.lab.read_server.port,'/v1/connect',
        {'type':'hello','versions':[1],'capabilities':sorted(READ_OPERATIONS),
         'plugin_version':'synthetic-evidence-test'},session.lab.bridge.pairing_token,
        'X-RobloxAI-Token',str(uuid4()))


def v2_pair(session):
    token,challenge=session.arm()
    status,body,secret=post(session.lab.peer.port,'/v2/pair',
        {'protocol':PROTOCOL,'kind':'hello','plugin_nonce':str(uuid4()),'pair_challenge':challenge},
        token,'X-RobloxAI-Token')
    if status!=200:raise AssertionError('synthetic V2 pairing failed')
    return {key:body[key] for key in CONTEXT},secret,token,challenge


def event(context,sequence,kind='poll'):
    return {'protocol':PROTOCOL,'kind':kind,'seq':sequence,**context}


class EvidenceHttpTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)

    def session(self,scenario='v2_disconnect',seconds=20):
        return ConnectionEvidenceSession(self.root,scenario,read_port=0,peer_port=0,run_seconds=seconds)

    def test_increasing_idle_disconnect_redaction_and_restart_before_listener(self):
        with self.session() as session:
            status,read,_=read_pair(session);self.assertEqual(status,200)
            context,secret,token,challenge=v2_pair(session)
            read_token=session.lab.bridge.pairing_token
            for seq,kind in ((1,'poll'),(2,'probe')):
                status,body,_=post(session.lab.peer.port,'/v2/'+kind,event(context,seq,kind),secret)
                self.assertEqual(status,200);self.assertEqual(body['kind'],'idle')
                self.assertFalse(session.observe())
            self.assertEqual(post(session.lab.peer.port,'/v2/disconnect',event(context,3,'disconnect'),secret)[0],200)
            # Fail the test if the restart path even constructs a read listener.
            with patch('app.services.v2_connection_lab.LocalStudioBridgeServer',side_effect=AssertionError('listener constructed')):
                receipt=checked_host(session.finish())
        self.assertEqual(receipt['max_idle_sequence'],2)
        self.assertEqual(receipt['summary'],{'unresolved':1,'state':'unknown','last_sequence':2})
        self.assertEqual(receipt['restart'],{'attempted':True,'refused_before_listener':True})
        self.assertEqual(receipt['end_reason'],'peer_or_protocol_closed')
        encoded=json.dumps(receipt)
        for private in (secret,token,challenge,read_token,read['session_id'],*context.values()):
            self.assertNotIn(private,encoded)
        before={p.name:p.read_bytes() for p in self.root.iterdir()}
        self.assertEqual(audit_journals(self.root),receipt['audit'])
        self.assertEqual(probe_restart(self.root,receipt['audit']),receipt['restart'])
        self.assertEqual(before,{p.name:p.read_bytes() for p in self.root.iterdir()})

    def test_authenticated_read_disconnect_is_distinguished(self):
        with self.session('read_disconnect') as session:
            _,read,_=read_pair(session);context,secret,_,_=v2_pair(session)
            self.assertEqual(post(session.lab.peer.port,'/v2/poll',event(context,1),secret)[0],200)
            session.observe()
            self.assertEqual(post(session.lab.read_server.port,'/v1/disconnect',
                {'type':'disconnect','session_id':read['session_id'],'sequence':1},
                session.lab.bridge.pairing_token,'X-RobloxAI-Token')[0],200)
            self.assertTrue(session.observe())
            receipt=checked_host(session.finish())
        self.assertTrue(receipt['read_connection_lost'])
        self.assertEqual(receipt['end_reason'],'read_binding_lost')

    def test_watchdog_expiry_and_late_request_never_revive(self):
        with self.session('idle_timeout',1) as session:
            read_pair(session);context,secret,_,_=v2_pair(session)
            self.assertEqual(post(session.lab.peer.port,'/v2/poll',event(context,1),secret)[0],200)
            session.lab.watchdog.join(timeout=3)
            self.assertFalse(session.lab.watchdog.is_alive())
            self.assertEqual(post(session.lab.peer.port,'/v2/poll',event(context,2),secret)[0],400)
            self.assertTrue(session.observe());receipt=checked_host(session.finish())
        self.assertTrue(receipt['window_expired_observed'])
        self.assertEqual(receipt['end_reason'],'window_expired')

    def test_no_pair_setup_and_early_manual_close_are_incomplete(self):
        with self.session() as session:receipt=checked_host(session.finish())
        self.assertFalse(receipt['armed']);self.assertFalse(receipt['restart']['attempted'])
        self.assertEqual(receipt['end_reason'],'setup_incomplete')
        other=self.root/'other';other.mkdir()
        with ConnectionEvidenceSession(other,'v2_disconnect',read_port=0,peer_port=0) as session:
            read_pair(session);context,secret,_,_=v2_pair(session)
            post(session.lab.peer.port,'/v2/poll',event(context,1),secret)
            receipt=checked_host(session.finish())
        self.assertFalse(receipt['host_closed_observed'])
        self.assertEqual(receipt['end_reason'],'host_observation_incomplete')

    def test_active_owner_audit_is_refused_and_cleanup_releases_owner(self):
        with self.session() as session:
            with self.assertRaises(ConnectionEvidenceError):audit_journals(self.root)
        self.assertEqual(audit_journals(self.root)['correlation']['rows'],0)
        with patch('app.services.v2_connection_evidence.ConnectionLab',side_effect=AssertionError('empty probe opened')):
            self.assertFalse(probe_restart(self.root,audit_journals(self.root))['attempted'])

    def test_forged_probe_audit_cannot_open_empty_directory(self):
        with self.session():pass
        forged=audit_journals(self.root);forged['correlation']['rows']=1
        with patch('app.services.v2_connection_evidence.ConnectionLab',side_effect=AssertionError('probe opened')):
            with self.assertRaises(ConnectionEvidenceError):probe_restart(self.root,forged)

    def test_sidecar_and_corrupt_schema_audits_do_not_modify_database(self):
        with self.session():pass
        database=self.root/'v2_host_correlation.sqlite';before=database.read_bytes()
        sidecar=Path(str(database)+'-wal');sidecar.write_bytes(b'not a database')
        with self.assertRaises(ConnectionEvidenceError):audit_journals(self.root)
        self.assertEqual(database.read_bytes(),before)
        sidecar.unlink()
        with closing(sqlite3.connect(database)) as db:
            db.execute('PRAGMA user_version=99');db.commit()
        before=database.read_bytes()
        with self.assertRaises(ConnectionEvidenceError):audit_journals(self.root)
        self.assertEqual(database.read_bytes(),before)

    def test_invalid_scenario_refuses_before_creating_journals(self):
        with self.assertRaises(ConnectionEvidenceError):self.session('deliver_commands')
        self.assertFalse(list(self.root.iterdir()))


if __name__=='__main__':unittest.main()
