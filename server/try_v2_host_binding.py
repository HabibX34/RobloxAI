# ============================================================================
# ROBLOXAI | V2 HOST BINDING SELF-TEST
# File: server/try_v2_host_binding.py
# Version: 0.1.0
# Purpose: Owned synthetic Bridge/session/HTTP/correlation exercise only.
# Notes: Default off. Fake host state is explicitly confined to this diagnostic.
# ============================================================================
import argparse
import http.client
import json
from pathlib import Path
import tempfile
from uuid import uuid4
from app.tools.studio_bridge import StudioBridge
from app.services.readonly_bridge_snapshot import ReadonlyBridgeSnapshotAdapter
from app.services.v2_host_binding import HostReadBinding,CorrelationJournal
from app.tools.v2_session_prototype import PrototypeJournal,SessionPrototype,LocalPrototypeServer,CONTEXT,PROTOCOL


def self_test():
    with tempfile.TemporaryDirectory(prefix='robloxai-bound-synthetic-') as folder:
        bridge=StudioBridge()
        # Artificial host session, not authentication with Roblox Studio.
        with bridge._lock:
            bridge._session_id=str(uuid4());bridge._last_seen=bridge._clock()
        binding=HostReadBinding(ReadonlyBridgeSnapshotAdapter(bridge=bridge,ttl_ms=5000,max_activity_age_ms=5000))
        journal=PrototypeJournal(Path(folder));trace=CorrelationJournal(Path(folder))
        coordinator=SessionPrototype(enabled=True,journal=journal,host_binding=binding,correlation=trace)
        server=None
        try:
            server=LocalPrototypeServer(coordinator,port=0);server.start()
            def request(kind,body,header,secret):
                conn=http.client.HTTPConnection('127.0.0.1',server.port,timeout=3)
                try:
                    conn.request('POST','/v2/'+kind,json.dumps(body),{'Content-Type':'application/json',header:secret})
                    response=conn.getresponse();return response.status,json.loads(response.read()),response.getheader('X-RobloxAI-Session')
                finally:conn.close()
            token,challenge=coordinator.local_pairing_material()
            status,paired,session=request('pair',{'protocol':PROTOCOL,'kind':'hello','plugin_nonce':str(uuid4()),'pair_challenge':challenge},'X-RobloxAI-Token',token)
            assert status==200
            context={k:paired[k] for k in CONTEXT}
            status,body,_=request('poll',{'protocol':PROTOCOL,'kind':'poll','seq':1,**context},'X-RobloxAI-Session',session)
            assert status==200 and body['commands_enabled'] is False
            assert trace.summary()['last_sequence']==1
            with bridge._lock:bridge._drop_session()
            status,_,_=request('probe',{'protocol':PROTOCOL,'kind':'probe','seq':2,**context},'X-RobloxAI-Session',session)
            assert status==400 and trace.summary()['state']=='unknown'
        finally:
            try:
                if server:server.close()
                else:coordinator.close()
            finally:trace.close();journal.close();bridge.stop()
        reopened=CorrelationJournal(Path(folder))
        try:assert reopened.unresolved()==1
        finally:reopened.close()
    return {'self_test_passed':True,'evidence_kind':'real_classes_synthetic_peer_and_host_state',
        'host_snapshot_checked':True,'durable_context_correlated':True,'disconnect_revoked':True,
        'restart_quarantine_observed':True,'studio_connected':False,'commands_enabled':False,
        'lease_granted':False,'independently_attested':False,'atomic_crash_fence_proven':False,
        'temporary_synthetic_journal_written':True}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--self-test',action='store_true');args=parser.parse_args()
    if not args.self_test:
        print('ROBLOXAI V2 HOST BINDING: DISABLED. No listener, journal or Studio.');return 0
    try:print(json.dumps(self_test(),sort_keys=True,indent=2));return 0
    except Exception:print(json.dumps({'self_test_passed':False,'reason':'synthetic_check_failed'}));return 1


if __name__=='__main__':raise SystemExit(main())
