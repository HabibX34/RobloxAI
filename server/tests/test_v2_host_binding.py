# ============================================================================
# ROBLOXAI | V2 HOST BINDING AND CORRELATION TESTS
# File: server/tests/test_v2_host_binding.py
# Version: 0.1.0
# Purpose: Validate real host snapshot continuity and durable source-free traces.
# ============================================================================
import concurrent.futures
import json
from pathlib import Path
import subprocess
import sys
from uuid import uuid4
import pytest
from app.tools.studio_bridge import StudioBridge
from app.services.readonly_bridge_snapshot import ReadonlyBridgeSnapshotAdapter
from app.services.v2_host_binding import HostReadBinding,CorrelationJournal,HostBindingError,CONTEXT
from app.tools.v2_session_prototype import SessionPrototype,PrototypeJournal,PrototypeError


class Clock:
    value=1000.
    def __call__(self):return self.value


class Rig:
    def __init__(self,path):
        self.clock=Clock();self.bridge=StudioBridge(clock=self.clock)
        # Synthetic authenticated-host state only. This is not a Studio peer.
        with self.bridge._lock:
            self.bridge._session_id=str(uuid4());self.bridge._last_seen=self.clock.value
        self.adapter=ReadonlyBridgeSnapshotAdapter(bridge=self.bridge)
        self.binding=HostReadBinding(self.adapter)
        self.journal=PrototypeJournal(path);self.trace=CorrelationJournal(path)
        self.coordinator=SessionPrototype(enabled=True,journal=self.journal,host_binding=self.binding,
            correlation=self.trace,clock=self.clock)
        self.session=None;self.context=None
    def pair(self):
        token,challenge=self.coordinator.local_pairing_material()
        result,self.session=self.coordinator.pair(token,{'protocol':'robloxai-v2-session-prototype-1','kind':'hello',
            'plugin_nonce':str(uuid4()),'pair_challenge':challenge})
        self.context={k:result[k] for k in CONTEXT};return result
    def poll(self,seq=1,kind='poll'):
        return self.coordinator.exchange(self.session,kind,{'protocol':'robloxai-v2-session-prototype-1',
            'kind':kind,'seq':seq,**self.context})
    def close(self):
        try:self.coordinator.close()
        finally:self.trace.close();self.journal.close();self.bridge.stop()


@pytest.fixture
def rig(tmp_path):
    r=Rig(tmp_path)
    yield r
    r.close()


def test_host_mapping_and_source_free_durable_context(rig):
    result=rig.pair();assert result['read_binding']==rig.binding._label
    row=rig.trace._db.execute('SELECT * FROM correlation').fetchone()
    assert row[0]!=row[1] and json.loads(row[2])==rig.context and row[3:] == ('pending',0)
    assert rig.adapter._snapshot.session_tag not in str(row)
    assert rig.bridge._session_id not in str(row)
    assert rig.poll()['commands_enabled'] is False
    assert rig.poll(2,'probe')['lease_granted'] is False
    assert rig.trace.summary()=={'unresolved':1,'state':'correlated','last_sequence':2,'commands_enabled':False}


@pytest.mark.parametrize('fault',['disconnect','replace','expire','reverse','nonfinite','adapter-revoke'])
@pytest.mark.parametrize('phase',['before-pair','after-pair','after-poll'])
def test_host_fault_invalidates_session_and_retains_uncertainty(rig,fault,phase):
    if phase!='before-pair':rig.pair()
    if phase=='after-poll':rig.poll()
    if fault=='disconnect':
        with rig.bridge._lock:rig.bridge._drop_session()
    elif fault=='replace':
        with rig.bridge._lock:rig.bridge._session_id=str(uuid4())
    elif fault=='expire':rig.clock.value+=2.
    elif fault=='reverse':rig.clock.value-=.1
    elif fault=='nonfinite':rig.clock.value=float('nan')
    else:rig.adapter.revoke()
    with pytest.raises(PrototypeError):
        if phase=='before-pair':rig.pair()
        else:rig.poll(2 if phase=='after-poll' else 1)
    assert rig.coordinator.status()['closed']
    assert rig.trace.summary()['state']==('empty' if phase=='before-pair' else 'unknown')
    for _ in range(2):
        with pytest.raises(PrototypeError):rig.coordinator.local_pairing_material()


def test_replacement_during_durable_pair_is_caught(rig,monkeypatch):
    original=rig.trace.begin
    def changed(context):
        original(context)
        with rig.bridge._lock:rig.bridge._session_id=str(uuid4())
    monkeypatch.setattr(rig.trace,'begin',changed)
    with pytest.raises(PrototypeError):rig.pair()
    assert rig.trace.summary()['state']=='unknown'


def test_disconnect_during_correlation_commit_is_caught(rig,monkeypatch):
    rig.pair();original=rig.trace.observe
    def changed(context,seq):
        original(context,seq)
        with rig.bridge._lock:rig.bridge._drop_session()
    monkeypatch.setattr(rig.trace,'observe',changed)
    with pytest.raises(PrototypeError):rig.poll()
    assert rig.trace.summary()['state']=='unknown'


@pytest.mark.parametrize('committed',[False,True])
def test_pair_journal_failure_never_returns_authority(rig,monkeypatch,committed):
    original=rig.trace.begin
    def fail(ctx):
        if committed:original(ctx)
        raise OSError('private-sentinel')
    monkeypatch.setattr(rig.trace,'begin',fail)
    with pytest.raises(PrototypeError) as caught:rig.pair()
    assert 'private-sentinel' not in str(caught.value)
    assert rig.coordinator.status()['closed']
    assert rig.trace.unresolved()==int(committed)


def test_binding_cannot_be_shared(rig):
    with pytest.raises(HostBindingError):rig.binding.claim()


def test_no_fresh_snapshot_no_binding():
    bridge=StudioBridge()
    try:
        with pytest.raises(HostBindingError):HostReadBinding(ReadonlyBridgeSnapshotAdapter(bridge=bridge))
    finally:bridge.stop()


def test_replay_wrong_context_and_no_peer_transaction_fields(rig):
    rig.pair();body={'protocol':'robloxai-v2-session-prototype-1','kind':'poll','seq':1,
                    **rig.context,'transaction_id':str(uuid4())}
    with pytest.raises(PrototypeError):rig.coordinator.exchange(rig.session,'poll',body)
    assert rig.trace.summary()['state']=='unknown'


def test_duplicate_request_cannot_correlate_twice(rig):
    rig.pair()
    def call(_):
        try:return rig.poll()['kind']
        except PrototypeError:return 'denied'
    with concurrent.futures.ThreadPoolExecutor(2) as pool:out=list(pool.map(call,range(2)))
    assert sorted(out)==['denied','idle']
    assert rig.trace.summary()['last_sequence']==1 and rig.trace.summary()['state']=='unknown'


def test_restart_blocks_even_clean_correlated_close(rig,tmp_path):
    rig.pair();rig.poll();rig.close()
    trace=CorrelationJournal(tmp_path)
    try:
        assert trace.unresolved()==1 and trace.summary()['state']=='unknown'
        # No prior in-memory identity is restored to the reopened journal.
        with pytest.raises(HostBindingError):trace.observe({k:str(uuid4()) for k in CONTEXT},1)
    finally:trace.close()


def test_child_exit_preserves_context_and_restart_barrier(tmp_path):
    code='import sys,os;from pathlib import Path;from uuid import uuid4;from app.services.v2_host_binding import CorrelationJournal,CONTEXT;j=CorrelationJournal(Path(sys.argv[1]));j.begin({k:str(uuid4()) for k in CONTEXT});os._exit(24)'
    result=subprocess.run([sys.executable,'-c',code,str(tmp_path)],capture_output=True,timeout=10)
    assert result.returncode==24
    trace=CorrelationJournal(tmp_path)
    try:assert trace.unresolved()==1 and trace.summary()['state']=='pending'
    finally:trace.close()


def test_journal_process_ownership(rig,tmp_path):
    code='import sys;from pathlib import Path;from app.services.v2_host_binding import CorrelationJournal;CorrelationJournal(Path(sys.argv[1]))'
    result=subprocess.run([sys.executable,'-c',code,str(tmp_path)],capture_output=True,timeout=10)
    assert result.returncode!=0


def test_unknown_is_sticky_and_no_resolution_api(rig):
    rig.pair();rig.trace.mark_unknown()
    with pytest.raises(PrototypeError):rig.poll()
    assert rig.trace.summary()['state']=='unknown'
    for name in ('resolve','retry','rollback','delete','queue','apply'):assert not hasattr(rig.trace,name)


def test_no_second_unlinked_intent_on_bound_session(rig):
    rig.pair()
    with pytest.raises(PrototypeError):rig.coordinator.record_diagnostic_intent()
    assert rig.journal.unresolved()==0 and rig.trace.unresolved()==1


@pytest.mark.parametrize('committed',[False,True])
def test_observation_io_failure_preserves_unknown(rig,monkeypatch,committed):
    rig.pair();original=rig.trace.observe
    def failed(ctx,seq):
        if committed:original(ctx,seq)
        raise OSError('private-io-detail')
    monkeypatch.setattr(rig.trace,'observe',failed)
    with pytest.raises(PrototypeError) as caught:rig.poll()
    assert 'private-io-detail' not in str(caught.value)
    assert rig.trace.summary()['state']=='unknown'
    assert rig.trace.summary()['last_sequence']==int(committed)


def test_persisted_identity_tamper_cannot_correlate(rig):
    rig.pair()
    rig.trace._db.execute('UPDATE correlation SET request_id=?',(str(uuid4()),))
    with pytest.raises(PrototypeError):rig.poll()
    assert rig.trace.summary()['state']=='unknown'


def test_no_partial_binding_configuration(rig):
    with pytest.raises(PrototypeError):SessionPrototype(enabled=True,journal=rig.journal,host_binding=rig.binding)
    with pytest.raises(PrototypeError):SessionPrototype(enabled=True,journal=rig.journal,correlation=rig.trace)
    with pytest.raises(HostBindingError):HostReadBinding(object())


def test_corrupt_correlation_file_fails_closed(tmp_path):
    (tmp_path/'v2_host_correlation.sqlite').write_bytes(b'invalid database')
    with pytest.raises(HostBindingError):CorrelationJournal(tmp_path)


def test_binding_and_adapter_repr_do_not_disclose_snapshot(rig):
    rig.pair()
    for value in (rig.bridge._session_id,rig.adapter._snapshot.session_tag,rig.binding._label):
        assert value not in repr(rig.binding) and value not in repr(rig.trace)
