# ============================================================================
# ROBLOXAI | COMMAND-FREE PROTOTYPE CLI
# File: server/try_v2_session_prototype.py
# Version: 0.1.0
# Purpose: Default disabled status or owned temporary synthetic HTTP check.
# ============================================================================
import argparse
import http.client
import json
from pathlib import Path
import tempfile
from uuid import uuid4
from app.tools.v2_session_prototype import PROTOCOL,CONTEXT,PrototypeError,PrototypeJournal,SessionPrototype,LocalPrototypeServer


def self_test():
    with tempfile.TemporaryDirectory(prefix='robloxai-v2-synthetic-') as folder:
        j=PrototypeJournal(Path(folder));c=SessionPrototype(enabled=True,journal=j)
        host=None
        try:
            host=LocalPrototypeServer(c,port=0);host.start()
            token,challenge=c.local_pairing_material()
            def request(kind,body,header,credential):
                conn=http.client.HTTPConnection('127.0.0.1',host.port,timeout=3)
                try:
                    conn.request('POST','/v2/'+kind,json.dumps(body),{'Content-Type':'application/json',header:credential})
                    r=conn.getresponse();out=json.loads(r.read())
                    if r.status!=200:raise PrototypeError('self_test_request_failed')
                    return out,r.getheader('X-RobloxAI-Session')
                finally:conn.close()
            paired,s=request('pair',{'protocol':PROTOCOL,'kind':'hello','plugin_nonce':str(uuid4()),'pair_challenge':challenge},'X-RobloxAI-Token',token)
            ctx={k:paired[k] for k in CONTEXT}
            for seq,kind in enumerate(('poll','probe'),1):
                out,_=request(kind,{'protocol':PROTOCOL,'kind':kind,'seq':seq,**ctx},'X-RobloxAI-Session',s)
                if out['commands_enabled'] is not False or out['lease_granted'] is not False:raise PrototypeError('authority_violation')
            c.record_diagnostic_intent()
            if j.unresolved()!=1:raise PrototypeError('intent_missing')
        finally:
            try:
                if host:host.close()
                else:c.close()
            finally:j.close()
        reopened=PrototypeJournal(Path(folder))
        try:
            try:SessionPrototype(enabled=True,journal=reopened)
            except PrototypeError:quarantined=reopened.unresolved()==1
            else:quarantined=False
            if not quarantined:raise PrototypeError('quarantine_missing')
        finally:reopened.close()
    return {'self_test_passed':True,'evidence_kind':'synthetic_loopback_and_temporary_sqlite',
        'authenticated_requests_checked':3,'restart_quarantine_observed':True,
        'temporary_synthetic_journal_written':True,'studio_connected':False,
        'commands_enabled':False,'permits_studio_mutation':False,'production_writes_enabled':False,
        'independently_attested':False,'atomic_crash_fence_proven':False}


def main():
    parser=argparse.ArgumentParser(description='Default disabled; owned synthetic self-test only')
    parser.add_argument('--self-test',action='store_true');args=parser.parse_args()
    if not args.self_test:
        print('ROBLOXAI V2 SESSION PROTOTYPE: DISABLED. No listener, journal, Studio or writes.')
        return 0
    try:print(json.dumps(self_test(),sort_keys=True,indent=2));return 0
    except Exception:print(json.dumps({'self_test_passed':False,'reason':'synthetic_check_failed'}));return 1


if __name__=='__main__':raise SystemExit(main())
